"""Carrier sailing schedules in the DCSA Commercial Schedules 1.0 format.

Each carrier publishes the standard behind its own portal, credentials and base URL, so every
carrier is configured explicitly (DLI_CARRIER_ENDPOINTS). The parser accepts the documented
DCSA shapes (placeOfReceipt/placeOfDelivery with location.UNLocationCode and dateTime, legs,
cutOffTimes with cutOffDateTimeCode) and tolerates minor carrier variations. Validate the field
mapping against each carrier's published spec before enabling it in production."""
from __future__ import annotations

from datetime import date, datetime

from app.config import CarrierScheduleEndpoint, Settings
from app.models import CutOff, Location, Provenance, ScheduleLeg, ScheduleRoute
from app.providers.base import BaseProvider, ProviderError, ProviderNotConfigured, get_json


def _dt(v) -> datetime | None:
    if not v:
        return None
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return None


def _place(p: dict | None) -> tuple[Location, datetime | None]:
    p = p or {}
    loc = p.get("location") or {}
    if isinstance(loc.get("facility"), dict):        # some carriers nest the code under facility
        loc = {**loc.get("facility", {}), **loc}
    return (Location(unlocode=loc.get("UNLocationCode") or loc.get("unLocationCode"),
                     name=loc.get("locationName") or loc.get("facilityName")),
            _dt(p.get("dateTime")))


def _leg(raw: dict, i: int) -> ScheduleLeg:
    t = raw.get("transport") or {}
    vessel = t.get("vessel") or {}
    partners = t.get("servicePartners") or []
    sp = partners[0] if partners else {}
    dep_loc, dep_at = _place(raw.get("departure"))
    arr_loc, arr_at = _place(raw.get("arrival"))
    return ScheduleLeg(
        sequence=raw.get("sequenceNumber", i + 1),
        mode=t.get("modeOfTransport"),
        vessel_name=t.get("vesselName") or vessel.get("vesselName") or vessel.get("name"),
        vessel_imo=str(t.get("vesselIMONumber") or vessel.get("vesselIMONumber") or "") or None,
        service_code=sp.get("carrierServiceCode") or t.get("carrierServiceCode"),
        voyage=sp.get("carrierExportVoyageNumber") or t.get("carrierExportVoyageNumber"),
        departure=dep_loc, departure_at=dep_at, arrival=arr_loc, arrival_at=arr_at)


def normalize_routes(payload, scac: str, source_url: str) -> list[ScheduleRoute]:
    items = payload.get("results", payload) if isinstance(payload, dict) else payload
    routes: list[ScheduleRoute] = []
    for r in items or []:
        o_loc, o_at = _place(r.get("placeOfReceipt"))
        d_loc, d_at = _place(r.get("placeOfDelivery"))
        legs = [_leg(l, i) for i, l in enumerate(r.get("legs") or [])]
        if not legs:
            continue
        cut = [CutOff(code=c.get("cutOffDateTimeCode", "?"), at=_dt(c.get("cutOffDateTime")))
               for c in r.get("cutOffTimes") or [] if _dt(c.get("cutOffDateTime"))]
        route = ScheduleRoute(
            carrier_scac=(r.get("carrierCode") or scac).upper(), origin=o_loc, destination=d_loc,
            departure_at=o_at or legs[0].departure_at, arrival_at=d_at or legs[-1].arrival_at,
            transit_days=r.get("transitTime"), transshipments=0, legs=legs, cutoffs=cut,
            provenance=Provenance(source=f"{scac} · DCSA Commercial Schedules", source_url=source_url))
        route.transshipments = r.get("transshipmentCount", len(route.transshipment_hubs()))
        routes.append(route)
    return routes


class DCSAScheduleProvider(BaseProvider):
    name = "dcsa_schedules"

    def __init__(self, settings: Settings, client=None):
        self.endpoints: dict[str, CarrierScheduleEndpoint] = settings.carrier_endpoints()
        super().__init__(settings, client)

    def is_configured(self) -> bool:
        return bool(self.endpoints)

    def carriers(self) -> list[str]:
        return sorted(self.endpoints)

    async def point_to_point(self, scac: str, origin: str, destination: str,
                             dep_from: date, dep_to: date) -> list[ScheduleRoute]:
        ep = self.endpoints.get(scac.upper())
        if not ep:
            raise ProviderNotConfigured(self.name, f"armador {scac} sem endpoint configurado")
        secret = self.settings.secret(ep.auth_env)
        if ep.auth_env and not secret:
            raise ProviderNotConfigured(self.name, f"variável {ep.auth_env} ausente")
        key = f"p2p:{scac}:{origin}:{destination}:{dep_from}:{dep_to}"
        if (hit := self.cache.get(key)) is not None:
            return hit
        url = ep.base_url.rstrip("/") + ep.p2p_path
        headers = {"API-Version": ep.api_version}
        if secret:
            headers[ep.auth_header] = secret
        try:
            data = await get_json(self.client, f"{self.name}:{scac}", url, headers=headers,
                                  retries=self.settings.http_retries, params={
                                      ep.origin_param: origin, ep.destination_param: destination,
                                      "departureStartDate": dep_from.isoformat(),
                                      "departureEndDate": dep_to.isoformat()})
        except ProviderError as e:
            self._fail(e)
            raise
        routes = normalize_routes(data, scac, url)
        self._ok()
        self.cache.set(key, routes)
        return routes
