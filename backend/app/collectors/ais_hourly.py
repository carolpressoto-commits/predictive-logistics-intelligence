"""Scheduled AIS collection into Supabase (Postgres): listens for N seconds and stores positions,
vessel identities and AIS-derived port events. Designed for a short run every hour until a
permanent collector server exists.

Environment (secrets never printed):
  AISSTREAM_API_KEY         AISStream key
  SUPABASE_PROJECT_REF      project ref (not secret)
  SUPABASE_REGION           e.g. sa-east-1
  SUPABASE_INGEST_ROLE      least-privilege role (default bti_ingest)
  SUPABASE_INGEST_PASSWORD  its password (rotated by the workflow on every run)
Writes to core.vessel_ids / core.ais_positions; each run is logged in raw.ingestions.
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

from app.providers.aisstream import PortArea, haversine_km, normalize_message

# Areas covering terminals + anchorages (approximate circles; boxes derived for the subscription).
# Lane ports of the platform: Brazilian gateways, Mediterranean origins and Asian hubs.
AREAS = [
    PortArea("BRSSZ", -24.02, -46.30, 25.0), PortArea("BRPNG", -25.50, -48.48, 25.0),
    PortArea("BRITJ", -26.90, -48.64, 18.0), PortArea("BRIOA", -26.13, -48.58, 14.0),
    PortArea("BRRIG", -32.12, -52.08, 22.0),
    PortArea("ESVLC", 39.44, -0.31, 18.0), PortArea("ITGOA", 44.40, 8.90, 12.0),
    PortArea("ITSPE", 44.09, 9.86, 10.0), PortArea("PTLIS", 38.69, -9.17, 15.0),
    PortArea("CNSHA", 30.62, 122.06, 22.0), PortArea("CNNGB", 29.93, 121.88, 22.0),
    PortArea("SGSIN", 1.25, 103.82, 30.0), PortArea("KRPUS", 35.07, 128.95, 25.0),
]
# Only ocean-going cargo ships are kept (AIS type 70-79, length >= 150 m): container ships fall here,
# small craft and tugs do not. Keeps storage inside the free database tier.
MIN_LENGTH_M = 150.0


def keep_vessel(ship_type: int | None, length_m: float | None) -> bool:
    return ship_type is not None and 70 <= ship_type <= 79 and length_m is not None and length_m >= MIN_LENGTH_M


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
    role = os.environ.get("SUPABASE_INGEST_ROLE", "bti_ingest")
    last = None
    for host in (f"aws-0-{region}.pooler.supabase.com", f"aws-1-{region}.pooler.supabase.com"):
        try:
            conn = psycopg.connect(host=host, port=5432, dbname="postgres", user=f"{role}.{ref}",
                                   password=pw, sslmode="require", connect_timeout=15, autocommit=True)
            print(json.dumps({"db_host": host, "db": "conectado"}))
            return conn
        except psycopg.OperationalError as e:
            last = e
            print(json.dumps({"db_host": host, "db": "falhou", "erro": str(e).split("\n")[0][:160]}))
    raise SystemExit(f"Não conectou ao Supabase: {str(last).splitlines()[0][:200]}")


async def collect(seconds: int) -> dict:
    db = connect_db()
    run_id = db.execute("insert into raw.ingestions(source_id, params) values ('aisstream', %s) returning id",
                        (json.dumps({"areas": [a.unlocode for a in AREAS], "seconds": seconds}),)).fetchone()[0]
    known = {m: (t, l) for m, t, l in db.execute("select mmsi, ship_type, length_m from core.vessel_ids")}
    sub = {"APIKey": os.environ["AISSTREAM_API_KEY"], "BoundingBoxes": [_box(a) for a in AREAS],
           "FilterMessageTypes": ["PositionReport", "ShipStaticData"]}
    static: dict[str, tuple] = {}
    latest: dict[str, object] = {}
    n_msgs, end = 0, time.time() + seconds
    ws = None
    for attempt in range(3):
        try:
            ws = await websockets.connect(os.environ.get("AISSTREAM_URL", "wss://stream.aisstream.io/v0/stream"),
                                          open_timeout=45, ping_interval=20, max_size=2**22)
            break
        except Exception as e:  # noqa: BLE001
            print(json.dumps({"ais_tentativa": attempt + 1, "erro": type(e).__name__}))
            await asyncio.sleep(5 * (attempt + 1))
    if ws is None:
        db.execute("update raw.ingestions set finished_at=now(), status='failed', error=%s where id=%s",
                   ("AISStream indisponível", run_id))
        raise SystemExit("AISStream indisponível")
    async with ws:
        await ws.send(json.dumps(sub))
        while time.time() < end:
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=max(0.1, end - time.time()))
            except asyncio.TimeoutError:
                break
            n_msgs += 1
            msg = json.loads(raw)
            mt = msg.get("MessageType")
            if mt == "ShipStaticData":
                meta = msg.get("MetaData") or {}
                sd = (msg.get("Message") or {}).get("ShipStaticData") or {}
                dim = sd.get("Dimension") or {}
                length = (dim.get("A") or 0) + (dim.get("B") or 0)
                imo = sd.get("ImoNumber")
                static[str(meta.get("MMSI"))] = (str(imo) if imo else None, (meta.get("ShipName") or "").strip() or None,
                                                  sd.get("Type"), float(length) if length else None)
            elif mt == "PositionReport" and (p := normalize_message(msg)):
                latest[p.mmsi] = p   # one sample per vessel per run is enough for visit detection
    # vessel identities (all cargo-type static data seen, so later runs can filter positions)
    rows_v = [(m, imo, name, t, l) for m, (imo, name, t, l) in static.items() if t is not None and 70 <= t <= 79]
    with db.cursor() as cur:
        cur.executemany("""insert into core.vessel_ids(mmsi, imo, name, ship_type, length_m, updated_at)
                           values (%s,%s,%s,%s,%s,now()) on conflict (mmsi) do update set
                           imo=coalesce(nullif(excluded.imo,'0'), core.vessel_ids.imo),
                           name=coalesce(excluded.name, core.vessel_ids.name),
                           ship_type=coalesce(excluded.ship_type, core.vessel_ids.ship_type),
                           length_m=coalesce(excluded.length_m, core.vessel_ids.length_m), updated_at=now()""", rows_v)
        rows_p = []
        for m, p in latest.items():
            t, l = (static[m][2], static[m][3]) if m in static else known.get(m, (None, None))
            if keep_vessel(t, l):
                rows_p.append((p.mmsi, p.observed_at, p.lat, p.lon, p.sog_kn, p.cog_deg, p.nav_status.value,
                               _area_of(p.lat, p.lon), run_id))
        cur.executemany("""insert into core.ais_positions(mmsi, observed_at, lat, lon, sog_kn, cog_deg, nav_status, area, ingestion_id)
                           values (%s,%s,%s,%s,%s,%s,%s,%s,%s) on conflict do nothing""", rows_p)
    by_area: dict[str, int] = {}
    for r in rows_p:
        if r[7]:
            by_area[r[7]] = by_area.get(r[7], 0) + 1
    db.execute("update raw.ingestions set finished_at=now(), status='ok', rows=%s, params = params || %s::jsonb where id=%s",
               (len(rows_p), json.dumps({"mensagens": n_msgs, "navios_vistos": len(latest), "por_porto": by_area}), run_id))
    db.close()
    return {"run_id": run_id, "segundos": seconds, "mensagens": n_msgs, "navios_vistos": len(latest),
            "navios_carga_gravados": len(rows_p), "por_porto": by_area}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=int, default=600)
    print(json.dumps(asyncio.run(collect(ap.parse_args().seconds)), ensure_ascii=False))
