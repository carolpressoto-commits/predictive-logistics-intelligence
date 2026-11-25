"""Normalized internal schema. Provider-specific shapes never leave the adapters.

Every external data point carries Provenance: source, source URL, collection time and freshness,
plus an explicit flag for demonstration data (mock data is never presented as live)."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Provenance(BaseModel):
    source: str
    source_url: str | None = None
    collected_at: datetime = Field(default_factory=utcnow)
    data_as_of: datetime | None = None          # latest timestamp the source itself reports
    is_mock: bool = False
    notes: str | None = None

    @property
    def freshness_hours(self) -> float | None:
        ref = self.data_as_of or self.collected_at
        return round((utcnow() - ref).total_seconds() / 3600, 1)


class Location(BaseModel):
    unlocode: str | None = None
    name: str | None = None
    lat: float | None = None
    lon: float | None = None


# ---------- vessel tracking ----------
class NavStatus(str, Enum):
    under_way = "under_way"
    at_anchor = "at_anchor"
    moored = "moored"
    other = "other"
    unknown = "unknown"


class VesselPosition(BaseModel):
    mmsi: str
    imo: str | None = None
    name: str | None = None
    lat: float
    lon: float
    sog_kn: float | None = None
    cog_deg: float | None = None
    nav_status: NavStatus = NavStatus.unknown
    observed_at: datetime
    provenance: Provenance


class PortCallEvent(BaseModel):
    """Derived from AIS positions + port geofence. Never a substitute for an official berth call."""
    mmsi: str
    port: str                     # UN/LOCODE of the configured geofence
    event: Literal["area_entry", "anchored", "moored", "area_exit"]
    at: datetime
    provenance: Provenance


class PortActivityDay(BaseModel):
    port_id: str
    port_name: str | None = None
    date: datetime
    portcalls_total: float | None = None
    portcalls_container: float | None = None
    provenance: Provenance


class BerthWaitRecord(BaseModel):
    """One berthing from the ANTAQ Estatístico Aquaviário (user-supplied official files)."""
    berthing_id: str
    port: str | None = None
    terminal: str | None = None
    berth: str | None = None
    arrival_at: datetime | None = None
    berthed_at: datetime | None = None
    wait_to_berth_h: float | None = None
    provenance: Provenance


# ---------- schedules ----------
class CutOff(BaseModel):
    code: str                     # e.g. VCO (vessel), DCO (documentation), as supplied by the carrier
    at: datetime


class ScheduleLeg(BaseModel):
    sequence: int
    mode: str | None = None       # VESSEL, BARGE, TRUCK, RAIL...
    vessel_name: str | None = None
    vessel_imo: str | None = None
    service_code: str | None = None
    voyage: str | None = None
    departure: Location
    departure_at: datetime | None = None
    arrival: Location
    arrival_at: datetime | None = None


class ScheduleRoute(BaseModel):
    carrier_scac: str
    origin: Location
    destination: Location
    departure_at: datetime | None = None
    arrival_at: datetime | None = None
    transit_days: float | None = None
    transshipments: int
    legs: list[ScheduleLeg]
    cutoffs: list[CutOff] = []
    provenance: Provenance

    def transshipment_hubs(self) -> list[tuple[ScheduleLeg, ScheduleLeg]]:
        """Consecutive vessel legs meeting at the same port = one transshipment connection."""
        vessel_legs = [l for l in sorted(self.legs, key=lambda l: l.sequence)
                       if (l.mode or "VESSEL").upper() in ("VESSEL", "BARGE")]
        return [(a, b) for a, b in zip(vessel_legs, vessel_legs[1:])
                if a.arrival.unlocode and a.arrival.unlocode == b.departure.unlocode]


# ---------- reference metrics ----------
class ReferenceMetric(BaseModel):
    """Published figures entered with their citation (no scraping of report sites)."""
    key: str                      # e.g. glp.reliability.MSC
    value: float
    unit: str
    period: str                   # e.g. 2026-09
    definition: str | None = None
    provenance: Provenance


class SearchRequest(BaseModel):
    """Predictive Routing search: pick-up, port of loading and Brazilian port of discharge."""
    pickup: str | None = Field(None, description="Endereço ou código postal do fornecedor")
    origin_port: str = Field(..., description="UN/LOCODE do porto de origem, ex. ITGOA")
    destination_port: str = Field(..., pattern=r"^BR[A-Z0-9]{3}$", description="UN/LOCODE do porto brasileiro, ex. BRSSZ")
    cargo_ready: datetime
    required_delivery: datetime | None = None
    carriers: list[str] | None = None
