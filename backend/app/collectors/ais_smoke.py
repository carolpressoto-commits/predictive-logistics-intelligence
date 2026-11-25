"""First live check of the AISStream key: listens for N seconds around Santos and Valência and
reports what arrived, so field names and the normalizer are validated against real messages.

    AISSTREAM_API_KEY=... python -m app.collectors.ais_smoke --seconds 60
"""
from __future__ import annotations

import argparse
import asyncio
import json
import time
from collections import Counter

import websockets

from app.config import get_settings
from app.providers.aisstream import normalize_message

# [[lat_min, lon_min], [lat_max, lon_max]] boxes covering port + anchorage areas (approximate)
BOXES = {"BRSSZ": [[-24.30, -46.55], [-23.85, -46.10]], "ESVLC": [[39.25, -0.45], [39.60, -0.10]]}


async def main(seconds: int) -> None:
    s = get_settings()
    if not s.aisstream_api_key:
        raise SystemExit("AISSTREAM_API_KEY ausente.")
    sub = {"APIKey": s.aisstream_api_key, "BoundingBoxes": list(BOXES.values()),
           "FilterMessageTypes": ["PositionReport", "ShipStaticData"]}
    types, ok, bad, ships, sample = Counter(), 0, 0, set(), []
    ws, attempts = None, []
    for attempt in range(1, 4):                      # handshake can be slow; retry with longer timeout
        t0 = time.time()
        try:
            ws = await websockets.connect(s.aisstream_url, open_timeout=45, ping_interval=20)
            attempts.append({"tentativa": attempt, "resultado": "ok", "segundos": round(time.time() - t0, 1)})
            break
        except Exception as e:                       # noqa: BLE001 - report any connection failure
            attempts.append({"tentativa": attempt, "resultado": type(e).__name__, "detalhe": str(e)[:200],
                             "segundos": round(time.time() - t0, 1)})
            await asyncio.sleep(5 * attempt)
    if ws is None:
        print(json.dumps({"conectou": False, "tentativas": attempts}, ensure_ascii=False, indent=2))
        return
    end = time.time() + seconds
    async with ws:
        await ws.send(json.dumps(sub))
        while time.time() < end:
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=max(0.1, end - time.time()))
            except asyncio.TimeoutError:
                break
            msg = json.loads(raw)
            if "error" in msg:
                raise SystemExit(f"AISStream recusou a assinatura: {msg['error']}")
            types[msg.get("MessageType")] += 1
            if msg.get("MessageType") == "PositionReport":
                p = normalize_message(msg)
                if p:
                    ok += 1; ships.add(p.mmsi)
                    if len(sample) < 5:
                        sample.append(p.model_dump(include={"mmsi", "name", "lat", "lon", "sog_kn", "nav_status", "observed_at"}))
                else:
                    bad += 1
                    if bad == 1:
                        print("Mensagem não normalizada (verificar campos):", json.dumps(msg)[:600])
    print(json.dumps({"conectou": True, "tentativas": attempts, "segundos": seconds, "mensagens_por_tipo": types, "posicoes_validas": ok,
                      "posicoes_rejeitadas": bad, "navios_distintos": len(ships), "amostra": sample},
                     default=str, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=int, default=60)
    asyncio.run(main(ap.parse_args().seconds))
