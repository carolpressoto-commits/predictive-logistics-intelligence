"""IMF PortWatch: daily port calls from the public, keyless ArcGIS FeatureServer.

Notes kept with the data:
- Published weekly with a multi-day lag: never shown as real time.
- Commercial reuse terms must be confirmed with the IMF before client-facing production use.
- Field names follow the published layer; validate them on the first live call (see README)."""
from __future__ import annotations

from datetime import date, datetime, timezone

from app.models import PortActivityDay, Provenance
from app.providers.base import BaseProvider, ProviderError, get_json

SOURCE = "IMF PortWatch (AIS via UN Global Platform)"
PAGE = 1000


def _to_dt(attrs: dict) -> datetime | None:
    v = attrs.get("date")
    if isinstance(v, (int, float)):                     # ArcGIS esriFieldTypeDate = epoch ms
        return datetime.fromtimestamp(v / 1000, tz=timezone.utc)
    if isinstance(v, str):
        try:
            return datetime.fromisoformat(v.replace("Z", "+00:00")).replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    y, m, d = attrs.get("year"), attrs.get("month"), attrs.get("day")
    if y and m and d:
        return datetime(int(y), int(m), int(d), tzinfo=timezone.utc)
    return None


def normalize(features: list[dict], layer_url: str) -> list[PortActivityDay]:
    rows: list[PortActivityDay] = []
    for f in features:
        a = f.get("attributes", f)
        dt = _to_dt(a)
        if not a.get("portid") or dt is None:
            continue
        rows.append(PortActivityDay(
            port_id=a["portid"], port_name=a.get("portname"), date=dt,
            portcalls_total=a.get("portcalls"), portcalls_container=a.get("portcalls_container"),
            provenance=Provenance(source=SOURCE, source_url=layer_url, data_as_of=dt)))
    rows.sort(key=lambda r: r.date)
    if rows:
        latest = rows[-1].date
        for r in rows:
            r.provenance.data_as_of = latest
    return rows


class PortWatchProvider(BaseProvider):
    name = "portwatch"

    async def port_activity(self, port_id: str, start: date, end: date) -> list[PortActivityDay]:
        if not port_id.replace("port", "").isdigit():
            raise ProviderError(self.name, f"portid inválido: {port_id}")
        key = f"pa:{port_id}:{start}:{end}"
        if (hit := self.cache.get(key)) is not None:
            return hit
        url = f"{self.settings.portwatch_ports_layer}/query"
        where = (f"portid = '{port_id}' AND date >= DATE '{start.isoformat()}' "
                 f"AND date <= DATE '{end.isoformat()}'")
        feats, offset = [], 0
        try:
            while True:
                data = await get_json(self.client, self.name, url, retries=self.settings.http_retries, params={
                    "where": where, "outFields": "*", "returnGeometry": "false", "orderByFields": "date",
                    "resultOffset": offset, "resultRecordCount": PAGE, "f": "json"})
                if "error" in data:
                    raise ProviderError(self.name, f"ArcGIS: {data['error']}")
                page = data.get("features", [])
                feats += page
                if not data.get("exceededTransferLimit") or not page:
                    break
                offset += len(page)
        except ProviderError as e:
            self._fail(e)
            raise
        rows = normalize(feats, self.settings.portwatch_ports_layer)
        self._ok()
        self.cache.set(key, rows)
        return rows
