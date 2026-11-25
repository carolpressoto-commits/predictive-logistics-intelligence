"""Scheduled AIS collection into Supabase (Postgres): listens for N seconds and stores positions,
vessel identities and AIS-derived port events. Designed for a short run every hour until a
permanent collector server exists.

Environment (secrets never printed):
  AISSTREAM_API_KEY         AISStream key
  SUPABASE_PROJECT_REF      project ref (not secret)
  SUPABASE_REGION           e.g. sa-east-1
  SUPABASE_INGEST_PASSWORD  password of the least-privilege role dli_ingest
"""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import time

import psycopg
import websockets

from app.providers.aisstream import PortArea, PortCallDetector, haversine_km, normalize_message

# Areas covering terminals + anchorages (approximate circles; boxes derived for the subscription).
AREAS = [PortArea("BRSSZ", -24.02, -46.30, 25.0), PortArea("ESVLC", 39.44, -0.31, 18.0)]


def _box(a: PortArea) -> list[list[float]]:
    dlat = a.radius_km / 111.0
    dlon = a.radius_km / (111.0 * max(0.2, abs(math.cos(math.radians(a.lat)))))
    return [[a.lat - dlat, a.lon - dlon], [a.lat + dlat, a.lon + dlon]]


def _area_of(lat: float, lon: float) -> str | None:
    for a in AREAS:
        if haversine_km(lat, lon, a.lat, a.lon) <= a.radius_km:
            return a.unlocode
    return None


def connect_db() -> psycopg.Connection:
    ref, pw = os.environ["SUPABASE_PROJECT_REF"], os.environ.get("SUPABASE_INGEST_PASSWORD", "")
    if not pw:
        raise SystemExit("Segredo SUPABASE_INGEST_PASSWORD vazio ou ausente no GitHub (confira o nome exato).")
    region = os.environ.get("SUPABASE_REGION", "sa-east-1")
    last = None
    for host in (f"aws-0-{region}.pooler.supabase.com", f"aws-1-{region}.pooler.supabase.com"):
        try:
            conn = psycopg.connect(host=host, port=5432, dbname="postgres", user=f"dli_ingest.{ref}",
                                   password=pw, sslmode="require", connect_timeout=15, autocommit=True)
            print(json.dumps({"db_host": host, "db": "conectado"}))
            return conn
        except psycopg.OperationalError as e:
            last = e
            print(json.dumps({"db_host": host, "db": "falhou", "erro": str(e).split("\n")[0][:160]}))
    raise SystemExit(f"Não conectou ao Supabase: {str(last).splitlines()[0][:200]}")


async def collect(seconds: int) -> dict:
    db = connect_db()
    run_id = db.execute("insert into dli.collector_runs(areas) values (%s) returning id",
                        ([a.unlocode for a in AREAS],)).fetchone()[0]
    det = PortCallDetector(AREAS)
    sub = {"APIKey": os.environ["AISSTREAM_API_KEY"], "BoundingBoxes": [_box(a) for a in AREAS],
           "FilterMessageTypes": ["PositionReport", "ShipStaticData"]}
    n_pos, n_ev, ships, end = 0, 0, set(), time.time() + seconds
    ws = None
    for attempt in range(3):
        try:
            ws = await websockets.connect(os.environ.get("AISSTREAM_URL", "wss://stream.aisstream.io/v0/stream"),
                                          open_timeout=45, ping_interval=20)
            break
        except Exception as e:  # noqa: BLE001
            print(json.dumps({"ais_tentativa": attempt + 1, "erro": type(e).__name__}))
            await asyncio.sleep(5 * (attempt + 1))
    if ws is None:
        db.execute("update dli.collector_runs set finished_at=now(), notes=%s where id=%s",
                   ("AISStream indisponível", run_id))
        raise SystemExit("AISStream indisponível")
    async with ws:
        await ws.send(json.dumps(sub))
        while time.time() < end:
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=max(0.1, end - time.time()))
            except asyncio.TimeoutError:
                break
            msg = json.loads(raw)
            mt = msg.get("MessageType")
            if mt == "ShipStaticData":
                meta = msg.get("MetaData") or {}
                sd = (msg.get("Message") or {}).get("ShipStaticData") or {}
                imo = sd.get("ImoNumber")
                db.execute("""insert into dli.vessel_ids(mmsi, imo, name, ship_type, updated_at)
                              values (%s,%s,%s,%s,now()) on conflict (mmsi) do update set
                              imo=coalesce(nullif(excluded.imo,'0'), dli.vessel_ids.imo),
                              name=coalesce(excluded.name, dli.vessel_ids.name),
                              ship_type=coalesce(excluded.ship_type, dli.vessel_ids.ship_type), updated_at=now()""",
                           (str(meta.get("MMSI")), str(imo) if imo else None,
                            (meta.get("ShipName") or "").strip() or None, sd.get("Type")))
            elif mt == "PositionReport" and (p := normalize_message(msg)):
                db.execute("""insert into dli.ais_positions(mmsi, observed_at, lat, lon, sog_kn, cog_deg, nav_status, area)
                              values (%s,%s,%s,%s,%s,%s,%s,%s) on conflict do nothing""",
                           (p.mmsi, p.observed_at, p.lat, p.lon, p.sog_kn, p.cog_deg, p.nav_status.value,
                            _area_of(p.lat, p.lon)))
                n_pos += 1
                ships.add(p.mmsi)
                for e in det.update(p):
                    db.execute("insert into dli.port_events values (%s,%s,%s,%s,%s) on conflict do nothing",
                               (e.mmsi, e.port, e.event, e.at, e.provenance.source))
                    n_ev += 1
    db.execute("update dli.collector_runs set finished_at=now(), seconds=%s, positions=%s, vessels=%s, events=%s where id=%s",
               (seconds, n_pos, len(ships), n_ev, run_id))
    db.close()
    return {"run_id": run_id, "segundos": seconds, "posicoes": n_pos, "navios": len(ships), "eventos": n_ev}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=int, default=600)
    print(json.dumps(asyncio.run(collect(ap.parse_args().seconds)), ensure_ascii=False))
