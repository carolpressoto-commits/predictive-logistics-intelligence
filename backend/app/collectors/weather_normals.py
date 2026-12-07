"""Climatologia mensal por gateway a partir do NASA POWER (licença verificada em 07/12/2026).

Natureza do dado: MÉDIA CLIMATOLÓGICA derivada de reanálise e satélite (classe "estimado", subtipo
climatologia). Não é observação nem previsão. Usada só para datas fora do horizonte da previsão.

Licença: sem restrições de uso (NASA Earth Science / POWER); citação solicitada; sem sugerir endosso.

  python -m app.collectors.weather_normals --out ../prototype/data/weather-normals.json
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

from .weather_models import UA, gateways, now

API = "https://power.larc.nasa.gov/api/temporal/climatology/point"
PARAMS = ["PRECTOTCORR", "WS10M", "WS10M_MAX"]
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
KN = 1.943844


def main(out_path: str) -> dict:
    pts = gateways()
    G, errs, header = {}, [], None
    with httpx.Client(headers=UA, follow_redirects=True, timeout=90) as c:
        for p in pts:
            try:
                r = c.get(API, params={"parameters": ",".join(PARAMS), "community": "AG", "latitude": p["lat"],
                                       "longitude": p["lon"], "format": "JSON"})
                r.raise_for_status()
                j = r.json()
                header = header or j.get("header")
                par = j["properties"]["parameter"]
                G[p["code"]] = {
                    "precip_mm_day": [round(par["PRECTOTCORR"][m], 1) for m in MONTHS],
                    "wind_kn": [round(par["WS10M"][m] * KN, 1) for m in MONTHS],
                    "wind_max_kn": [round(par["WS10M_MAX"][m] * KN, 1) for m in MONTHS],
                }
            except Exception as e:  # noqa: BLE001
                errs.append(f"{p['code']}: {type(e).__name__} {str(e)[:80]}")
            time.sleep(1.0)
    doc = {
        "generated_at": now(),
        "product": {
            "name": "NASA POWER, climatologia mensal", "nature": "climatologia (média de longo prazo)",
            "evidence_class": "estimado",
            "period": next((str((header or {}).get(k)) for k in ("range", "time_range", "climatology_period") if (header or {}).get(k)),
                           " / ".join(f"{k}: {v}" for k, v in (header or {}).items() if k in ("title", "start", "end")) or "não informado pela API"),
            "api_header": header,
            "variables": {"precip_mm_day": "precipitação média (mm/dia)", "wind_kn": "vento médio a 10 m (nós)",
                          "wind_max_kn": "média do vento máximo diário a 10 m (nós)"},
            "licence": "Sem restrições de uso (política de dados NASA Earth Science); citação solicitada",
            "terms_url": "https://www.earthdata.nasa.gov/learn/use-data/data-use-policy",
            "attribution": "Dados obtidos do NASA Langley Research Center (LaRC) POWER Project, financiado pelo "
                           "NASA Earth Science/Applied Science Program. Sem endosso da NASA.",
            "source_url": "https://power.larc.nasa.gov/",
        },
        "status": {"ok": len(G) > 0, "n": len(G), "errors": errs[:10]},
        "gateways": G,
    }
    Path(out_path).write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
    return doc["status"]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="../prototype/data/weather-normals.json")
    a = ap.parse_args()
    print(json.dumps(main(a.out), ensure_ascii=False, indent=1))
