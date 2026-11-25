"""ANTAQ Estatístico Aquaviário: berthing and waiting times for Brazilian ports.

The ANTAQ site blocks automated downloads, so this adapter reads the official yearly files that a
user downloads ({ano}Atracacao and {ano}TemposAtracacao: UTF-8 with BOM, ';' separated, quoted,
dd/mm/aaaa dates, comma decimals). Columns are located by header name, accent- and case-insensitive,
because naming can shift between years. Confirm the headers on the first real file."""
from __future__ import annotations

import csv
import io
import statistics
import unicodedata
from datetime import datetime
from pathlib import Path

from app.models import BerthWaitRecord, Provenance

SOURCE = "ANTAQ · Estatístico Aquaviário"
SOURCE_URL = "https://web3.antaq.gov.br/ea/sense/download.html"

COLS = {
    "id": ["idatracacao"],
    "port": ["portoatracacao", "porto"],
    "terminal": ["terminal"],
    "berth": ["berco"],
    "arrival": ["datachegada"],
    "berthed": ["dataatracacao"],
    "wait": ["tesperaatracacao"],
}


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return "".join(ch for ch in s.lower() if ch.isalnum())


def _find(header: list[str], key: str) -> int | None:
    normed = [_norm(h) for h in header]
    for cand in COLS[key]:
        for i, h in enumerate(normed):
            if h == cand:
                return i
    return None


def _num(v: str | None) -> float | None:
    if v is None:
        return None
    v = v.strip()
    if not v or _norm(v) == "valordiscrepante":
        return None
    try:
        return float(v.replace(".", "").replace(",", ".")) if "," in v else float(v)
    except ValueError:
        return None


def _date(v: str | None) -> datetime | None:
    if not v or not v.strip():
        return None
    for fmt in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y"):
        try:
            return datetime.strptime(v.strip(), fmt)
        except ValueError:
            continue
    return None


def _rows(text: str) -> list[list[str]]:
    return list(csv.reader(io.StringIO(text.lstrip("﻿")), delimiter=";", quotechar='"'))


def parse(atracacao_text: str, tempos_text: str | None = None, file_label: str = "") -> list[BerthWaitRecord]:
    rows = _rows(atracacao_text)
    if not rows:
        return []
    h = rows[0]
    idx = {k: _find(h, k) for k in COLS}
    if idx["id"] is None:
        raise ValueError("coluna IDAtracacao não encontrada; confira o arquivo da ANTAQ")
    waits: dict[str, float | None] = {}
    if tempos_text:
        t_rows = _rows(tempos_text)
        th = t_rows[0]
        ti, tw = _find(th, "id"), _find(th, "wait")
        if ti is not None and tw is not None:
            waits = {r[ti]: _num(r[tw]) for r in t_rows[1:] if len(r) > max(ti, tw)}

    def g(r, k):
        i = idx[k]
        return r[i] if i is not None and i < len(r) else None

    prov = Provenance(source=SOURCE, source_url=SOURCE_URL, notes=f"arquivo oficial {file_label}".strip())
    out = []
    for r in rows[1:]:
        bid = g(r, "id")
        if not bid:
            continue
        out.append(BerthWaitRecord(
            berthing_id=bid, port=g(r, "port"), terminal=g(r, "terminal"), berth=g(r, "berth"),
            arrival_at=_date(g(r, "arrival")), berthed_at=_date(g(r, "berthed")),
            wait_to_berth_h=waits.get(bid, _num(g(r, "wait"))), provenance=prov))
    return out


def load_files(atracacao: Path, tempos: Path | None = None) -> list[BerthWaitRecord]:
    return parse(atracacao.read_text(encoding="utf-8-sig"),
                 tempos.read_text(encoding="utf-8-sig") if tempos else None, atracacao.name)


def wait_summary(records: list[BerthWaitRecord], port_contains: str, month: str | None = None) -> dict:
    """Median and P90 of hours waiting to berth for a port (and optionally a YYYY-MM)."""
    key = _norm(port_contains)
    w = [r.wait_to_berth_h for r in records
         if r.wait_to_berth_h is not None and r.port and key in _norm(r.port)
         and (month is None or (r.arrival_at and r.arrival_at.strftime("%Y-%m") == month))]
    if not w:
        return {"port": port_contains, "n": 0}
    w.sort()
    p90 = w[min(len(w) - 1, int(round(0.9 * (len(w) - 1))))]
    return {"port": port_contains, "month": month, "n": len(w), "median_h": round(statistics.median(w), 1),
            "p90_h": round(p90, 1), "source": SOURCE, "source_url": SOURCE_URL}
