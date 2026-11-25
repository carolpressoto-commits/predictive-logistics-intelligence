"""AISStream.io: live AIS over WebSocket, server-side only (the provider forbids browser connections).

Two pure, testable pieces plus a collector loop:
- normalize_message(): AISStream JSON -> VesselPosition
- PortCallDetector: positions + port geofences -> area entry / anchored / moored / exit events.
  These are AIS-derived observations, labelled as such; they do not replace official berth calls.
AISStream keeps no history: the platform builds its own by storing what the collector observes."""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.models import NavStatus, PortCallEvent, Provenance, VesselPosition

SOURCE = "AISStream.io (AIS terrestre)"
SOURCE_URL = "https://aisstream.io"

# ITU-R M.1371 navigational status codes
_NAV = {0: NavStatus.under_way, 8: NavStatus.under_way, 1: NavStatus.at_anchor, 5: NavStatus.moored}


def _parse_time(meta: dict) -> datetime:
    """AISStream time_utc looks like '2026-12-12 06:10:00.123456789 +0000 UTC' (always UTC)."""
    raw = meta.get("time_utc") or meta.get("TimeUtc")
    if raw:
        m = re.match(r"(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2}:\d{2})", str(raw))
        if m:
            return datetime.fromisoformat(f"{m.group(1)}T{m.group(2)}").replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc)


def normalize_message(msg: dict | str) -> VesselPosition | None:
    if isinstance(msg, str):
        msg = json.loads(msg)
    if msg.get("MessageType") != "PositionReport":
        return None
    meta = msg.get("MetaData") or {}
    pr = (msg.get("Message") or {}).get("PositionReport") or {}
    lat = pr.get("Latitude", meta.get("Latitude", meta.get("latitude")))
    lon = pr.get("Longitude", meta.get("Longitude", meta.get("longitude")))
    if lat is None or lon is None or not pr.get("Valid", True):
        return None
    sog = pr.get("Sog")
    return VesselPosition(
        mmsi=str(meta.get("MMSI") or pr.get("UserID")), name=(meta.get("ShipName") or "").strip() or None,
        lat=float(lat), lon=float(lon), sog_kn=None if sog is None or sog >= 102.3 else float(sog),
        cog_deg=pr.get("Cog"), nav_status=_NAV.get(pr.get("NavigationalStatus"), NavStatus.other
                                                   if pr.get("NavigationalStatus") is not None else NavStatus.unknown),
        observed_at=_parse_time(meta), provenance=Provenance(source=SOURCE, source_url=SOURCE_URL))


def haversine_km(a_lat, a_lon, b_lat, b_lon) -> float:
    r = 6371.0
    p1, p2 = math.radians(a_lat), math.radians(b_lat)
    dp, dl = p2 - p1, math.radians(b_lon - a_lon)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


@dataclass(frozen=True)
class PortArea:
    """Circular approximation of a port + anchorage area. Replace with official polygons when available."""
    unlocode: str
    lat: float
    lon: float
    radius_km: float


@dataclass
class _State:
    inside: str | None = None
    anchored: bool = False
    moored: bool = False
    slow_since: datetime | None = None


@dataclass
class PortCallDetector:
    areas: list[PortArea]
    anchor_speed_kn: float = 0.5
    anchor_min_minutes: int = 30
    _st: dict[str, _State] = field(default_factory=dict)

    def _area(self, p: VesselPosition) -> PortArea | None:
        for a in self.areas:
            if haversine_km(p.lat, p.lon, a.lat, a.lon) <= a.radius_km:
                return a
        return None

    def update(self, p: VesselPosition) -> list[PortCallEvent]:
        st = self._st.setdefault(p.mmsi, _State())
        out: list[PortCallEvent] = []
        prov = Provenance(source=f"{p.provenance.source} + geofence", source_url=p.provenance.source_url,
                          data_as_of=p.observed_at, notes="Evento derivado de AIS; não é berth call oficial")
        area = self._area(p)

        def ev(kind: str, port: str):
            out.append(PortCallEvent(mmsi=p.mmsi, port=port, event=kind, at=p.observed_at, provenance=prov))

        if area and st.inside != area.unlocode:
            if st.inside:
                ev("area_exit", st.inside)
            st.inside, st.anchored, st.moored, st.slow_since = area.unlocode, False, False, None
            ev("area_entry", area.unlocode)
        elif not area and st.inside:
            ev("area_exit", st.inside)
            self._st[p.mmsi] = _State()
            return out
        if not area:
            return out
        slow = p.sog_kn is not None and p.sog_kn < self.anchor_speed_kn
        if p.nav_status == NavStatus.moored and not st.moored:
            st.moored = True
            ev("moored", area.unlocode)
        elif not st.anchored and not st.moored:
            if p.nav_status == NavStatus.at_anchor:
                st.anchored = True
                ev("anchored", area.unlocode)
            elif slow:
                st.slow_since = st.slow_since or p.observed_at
                if (p.observed_at - st.slow_since).total_seconds() >= self.anchor_min_minutes * 60:
                    st.anchored = True
                    ev("anchored", area.unlocode)
            else:
                st.slow_since = None
        return out


def subscription_message(api_key: str, mmsi: list[str] | None = None,
                         boxes: list[list[list[float]]] | None = None) -> str:
    """Must be sent within 3 s of opening the socket (provider rule). Max 200 MMSI per subscription."""
    if mmsi and len(mmsi) > 200:
        raise ValueError("AISStream aceita no máximo 200 MMSI por assinatura")
    body = {"APIKey": api_key, "BoundingBoxes": boxes or [[[-90, -180], [90, 180]]],
            "FilterMessageTypes": ["PositionReport"]}
    if mmsi:
        body["FiltersShipMMSI"] = [str(m) for m in mmsi]
    return json.dumps(body)
