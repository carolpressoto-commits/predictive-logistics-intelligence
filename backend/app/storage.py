"""Local store for what the platform observes over time (AIS-derived port events, planned calls).
SQLite for development; the schema maps 1:1 to PostgreSQL/PostGIS for production."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta

from app.models import PortCallEvent, ScheduleRoute

SCHEMA = """
CREATE TABLE IF NOT EXISTS port_events(
  mmsi TEXT, port TEXT, event TEXT, at TEXT, source TEXT,
  PRIMARY KEY(mmsi, port, event, at));
CREATE TABLE IF NOT EXISTS vessel_ids(mmsi TEXT PRIMARY KEY, imo TEXT, name TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS planned_calls(
  carrier TEXT, service TEXT, voyage TEXT, vessel_imo TEXT, port TEXT,
  kind TEXT CHECK(kind IN ('arrival','departure')), planned_at TEXT, source TEXT, captured_at TEXT,
  PRIMARY KEY(vessel_imo, port, kind, voyage));
"""


class Store:
    def __init__(self, path: str = ":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.executescript(SCHEMA)

    # ---- writes ----
    def add_events(self, events: list[PortCallEvent]) -> None:
        self.db.executemany("INSERT OR IGNORE INTO port_events VALUES(?,?,?,?,?)",
                            [(e.mmsi, e.port, e.event, e.at.isoformat(), e.provenance.source) for e in events])
        self.db.commit()

    def link_vessel(self, mmsi: str, imo: str | None, name: str | None, at: datetime) -> None:
        self.db.execute("INSERT INTO vessel_ids VALUES(?,?,?,?) ON CONFLICT(mmsi) DO UPDATE SET "
                        "imo=COALESCE(excluded.imo, imo), name=COALESCE(excluded.name, name), updated_at=excluded.updated_at",
                        (mmsi, imo, name, at.isoformat()))
        self.db.commit()

    def add_planned_from_routes(self, routes: list[ScheduleRoute], captured_at: datetime) -> int:
        """Keeps the FIRST planned time seen for each call, so later carrier revisions do not erase the plan."""
        rows = []
        for r in routes:
            for l in r.legs:
                if not l.vessel_imo:
                    continue
                if l.arrival.unlocode and l.arrival_at:
                    rows.append((r.carrier_scac, l.service_code, l.voyage or "", l.vessel_imo, l.arrival.unlocode,
                                 "arrival", l.arrival_at.isoformat(), r.provenance.source, captured_at.isoformat()))
                if l.departure.unlocode and l.departure_at:
                    rows.append((r.carrier_scac, l.service_code, l.voyage or "", l.vessel_imo, l.departure.unlocode,
                                 "departure", l.departure_at.isoformat(), r.provenance.source, captured_at.isoformat()))
        cur = self.db.executemany("INSERT OR IGNORE INTO planned_calls VALUES(?,?,?,?,?,?,?,?,?)", rows)
        self.db.commit()
        return cur.rowcount

    # ---- reads ----
    def arrival_delays_h(self, port: str, carrier: str | None = None, service: str | None = None,
                         window_days: int = 7) -> list[float]:
        """Observed AIS area entry minus planned arrival, per planned call (hours, + = late)."""
        return self._delays(port, "arrival", "area_entry", carrier, service, window_days)

    def departure_delays_h(self, port: str, carrier: str | None = None, service: str | None = None,
                           window_days: int = 7) -> list[float]:
        return self._delays(port, "departure", "area_exit", carrier, service, window_days)

    def _delays(self, port, kind, event, carrier, service, window_days) -> list[float]:
        q = ("SELECT p.planned_at, v.mmsi FROM planned_calls p JOIN vessel_ids v ON v.imo=p.vessel_imo "
             "WHERE p.port=? AND p.kind=?")
        args: list = [port, kind]
        if carrier:
            q += " AND p.carrier=?"; args.append(carrier)
        if service:
            q += " AND p.service=?"; args.append(service)
        out = []
        for planned_s, mmsi in self.db.execute(q, args).fetchall():
            planned = datetime.fromisoformat(planned_s)
            lo, hi = planned - timedelta(days=window_days), planned + timedelta(days=window_days)
            ev = self.db.execute("SELECT at FROM port_events WHERE mmsi=? AND port=? AND event=? "
                                 "AND at BETWEEN ? AND ? ORDER BY at LIMIT 1",
                                 (mmsi, port, event, lo.isoformat(), hi.isoformat())).fetchone()
            if ev:
                out.append(round((datetime.fromisoformat(ev[0]) - planned).total_seconds() / 3600, 2))
        return out
