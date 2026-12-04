"""Daily IMF PortWatch collection for the platform's lane ports into Supabase (core.port_activity).

PortWatch is public and keyless (ArcGIS FeatureServer), published weekly with a lag of several days:
values are stored with their own date and never shown as real time. Port names are matched by
country + name; the matched PortWatch name and id are stored so a wrong match is visible.

  python -m app.collectors.portwatch_daily --days 60            # writes to Supabase
  python -m app.collectors.portwatch_daily --days 14 --dry-run  # prints only (no database)
"""
from __future__ import annotations

import argparse
import json
from datetime import date, datetime, timedelta, timezone

import httpx

from app.config import Settings

# unlocode -> (ISO3, candidate PortWatch names, lowercase)
PORTS = {
    "BRSSZ": ("BRA", ["santos"]), "BRPNG": ("BRA", ["paranagua", "paranaguá"]),
    "BRITJ": ("BRA", ["itajai", "itajaí", "navegantes"]), "BRIOA": ("BRA", ["itapoa", "itapoá"]),
    "BRRIG": ("BRA", ["rio grande"]), "ESVLC": ("ESP", ["valencia"]),
    "ITGOA": ("ITA", ["genoa", "genova"]), "ITSPE": ("ITA", ["la spezia", "spezia"]),
    "PTLIS": ("PRT", ["lisbon", "lisboa"]), "CNSHA": ("CHN", ["shanghai"]),
    "CNNGB": ("CHN", ["ningbo"]), "SGSIN": ("SGP", ["singapore"]), "KRPUS": ("KOR", ["busan", "pusan"]),
}


def pick_port(rows: list[dict], names: list[str]) -> tuple[str, str] | None:
    """Choose the PortWatch port whose name equals a candidate, else the one with most container calls."""
    by_id: dict[str, tuple[str, int]] = {}
    for a in rows:
        pid, pn = a.get("portid"), (a.get("portname") or "")
        if not pid:
            continue
        tot = by_id.get(pid, (pn, 0))[1] + int(a.get("portcalls_container") or 0)
        by_id[pid] = (pn, tot)
    if not by_id:
        return None
    exact = [(pid, pn) for pid, (pn, _) in by_id.items() if pn.lower() in names]
    if exact:
        return exact[0]
    pid = max(by_id, key=lambda k: by_id[k][1])
    return pid, by_id[pid][0]


def _day(a: dict) -> date | None:
    v = a.get("date")
    if isinstance(v, (int, float)):
        return datetime.fromtimestamp(v / 1000, tz=timezone.utc).date()
    y, m, d = a.get("year"), a.get("month"), a.get("day")
    return date(int(y), int(m), int(d)) if y and m and d else None


def fetch(client: httpx.Client, layer: str, iso3: str, names: list[str], since: date) -> list[dict]:
    like = " OR ".join(f"LOWER(portname) LIKE '%{n}%'" for n in names)
    r = client.get(f"{layer}/query", params={
        "where": f"ISO3 = '{iso3}' AND ({like}) AND date >= DATE '{since.isoformat()}'",
        "outFields": "date,year,month,day,portid,portname,portcalls,portcalls_container",
        "returnGeometry": "false", "resultRecordCount": 2000, "f": "json"}, timeout=40)
    r.raise_for_status()
    data = r.json()
    if "error" in data:
        raise RuntimeError(f"ArcGIS: {data['error']}")
    return [f.get("attributes", {}) for f in data.get("features", [])]


def main(days: int, dry: bool) -> dict:
    layer = Settings().portwatch_ports_layer
    since = date.today() - timedelta(days=days)
    out, rows_db = {}, []
    with httpx.Client(headers={"User-Agent": "PLI-prototype"}) as c:
        for loc, (iso3, names) in PORTS.items():
            try:
                rows = fetch(c, layer, iso3, names, since)
                pick = pick_port(rows, names)
                if not pick:
                    out[loc] = {"status": "sem correspondência"}
                    continue
                pid, pn = pick
                mine = [a for a in rows if a.get("portid") == pid and _day(a)]
                for a in mine:
                    rows_db.append((_day(a), pid, pn, loc, a.get("portcalls"), a.get("portcalls_container"), layer))
                last = max((_day(a) for a in mine), default=None)
                out[loc] = {"portwatch": pn, "portid": pid, "dias": len(mine), "ultimo_dia": str(last) if last else None}
            except Exception as e:  # noqa: BLE001
                out[loc] = {"status": "erro", "detalhe": str(e)[:160]}
    if not dry and rows_db:
        from app.collectors.ais_hourly import connect_db
        db = connect_db()
        run_id = db.execute("insert into raw.ingestions(source_id, params) values ('imf_portwatch', %s) returning id",
                            (json.dumps({"days": days, "layer": layer}),)).fetchone()[0]
        rows_db = [r + (run_id,) for r in rows_db]
        with db.cursor() as cur:
            cur.executemany("""insert into core.port_activity(date, portid, portname, unlocode, portcalls, portcalls_container, source_url, ingestion_id)
                               values (%s,%s,%s,%s,%s,%s,%s,%s) on conflict (date, portid) do update set
                               portcalls=excluded.portcalls, portcalls_container=excluded.portcalls_container,
                               portname=excluded.portname, unlocode=excluded.unlocode, ingestion_id=excluded.ingestion_id,
                               collected_at=now()""", rows_db)
        db.execute("update raw.ingestions set finished_at=now(), status='ok', rows=%s where id=%s", (len(rows_db), run_id))
        db.close()
    return {"desde": str(since), "linhas": len(rows_db), "gravado": not dry, "portos": out}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=60)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    print(json.dumps(main(a.days, a.dry_run), ensure_ascii=False, indent=1))
