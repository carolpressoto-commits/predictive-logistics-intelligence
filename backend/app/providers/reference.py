"""Published reference figures (carrier reliability, average delay) with their citation."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from app.models import Provenance, ReferenceMetric

DEFAULT_FILE = Path(__file__).resolve().parent.parent / "data" / "reference_metrics.json"


def load(path: Path = DEFAULT_FILE) -> list[ReferenceMetric]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    out = []
    for m in raw["metrics"]:
        y, mo = map(int, m["period"].split("-"))
        out.append(ReferenceMetric(
            key=m["key"], value=m["value"], unit=m["unit"], period=m["period"], definition=m.get("definition"),
            provenance=Provenance(source=m["source"], source_url=m.get("source_url"),
                                  data_as_of=datetime(y, mo, 1, tzinfo=timezone.utc))))
    return out


def latest(metrics: list[ReferenceMetric], key: str) -> ReferenceMetric | None:
    hits = [m for m in metrics if m.key == key]
    return max(hits, key=lambda m: m.period) if hits else None
