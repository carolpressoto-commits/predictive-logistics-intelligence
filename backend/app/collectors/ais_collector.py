"""Long-running AIS collector: AISStream -> port events in the store.

    AISSTREAM_API_KEY=... python -m app.collectors.ais_collector --mmsi 636019825,215123000

Reconnects with backoff, sends the subscription within the provider's 3-second window and never
exposes the key to clients. Port areas are circular approximations (see PORT_AREAS)."""
from __future__ import annotations

import argparse
import asyncio
import json
import logging

import websockets

from app.config import get_settings
from app.models import utcnow
from app.providers.aisstream import PortArea, PortCallDetector, normalize_message, subscription_message
from app.storage import Store

log = logging.getLogger("ais_collector")

# Approximate centres and radii covering terminals and anchorages. Replace with official polygons.
PORT_AREAS = [
    PortArea("ESVLC", 39.44, -0.31, 18.0),   # Valência + fundeadouro
    PortArea("BRSSZ", -24.02, -46.30, 25.0),  # Santos + fundeadouros
    PortArea("ITGOA", 44.40, 8.90, 12.0),    # Gênova
]


def _static_ids(msg: dict) -> tuple[str, str | None, str | None] | None:
    if msg.get("MessageType") != "ShipStaticData":
        return None
    meta = msg.get("MetaData") or {}
    sd = (msg.get("Message") or {}).get("ShipStaticData") or {}
    imo = sd.get("ImoNumber") or sd.get("IMO")
    return str(meta.get("MMSI")), (str(imo) if imo else None), (meta.get("ShipName") or "").strip() or None


async def run(mmsi: list[str] | None) -> None:
    s = get_settings()
    if not s.aisstream_api_key:
        raise SystemExit("AISSTREAM_API_KEY ausente: crie a chave gratuita em aisstream.io e exporte a variável.")
    store, det, backoff = Store(s.db_path), PortCallDetector(PORT_AREAS), 1
    sub = json.loads(subscription_message(s.aisstream_api_key, mmsi))
    sub["FilterMessageTypes"] = ["PositionReport", "ShipStaticData"]
    while True:
        try:
            async with websockets.connect(s.aisstream_url) as ws:
                await ws.send(json.dumps(sub))
                backoff = 1
                async for raw in ws:
                    msg = json.loads(raw)
                    if ids := _static_ids(msg):
                        store.link_vessel(ids[0], ids[1], ids[2], utcnow())
                        continue
                    if pos := normalize_message(msg):
                        if events := det.update(pos):
                            store.add_events(events)
        except (websockets.ConnectionClosed, OSError) as e:
            log.warning("AISStream desconectado (%s); nova tentativa em %ss", e, backoff)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mmsi", help="lista separada por vírgula (máx. 200)")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run(a.mmsi.split(",") if a.mmsi else None))
