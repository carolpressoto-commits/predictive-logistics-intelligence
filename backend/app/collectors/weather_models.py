"""Previsão meteorológica de modelo para os gateways, só com fontes de licença comercial documentada.

Fontes (verificadas em 07/12/2026, doc "Fontes de dados: análise estratégica"):
  - ECMWF IFS Open Data (HRES, 0,25°): CC BY 4.0 + ECMWF Terms of Use. Atribuição obrigatória.
  - NOAA/NCEP GFS (1,0°, via NOMADS): domínio público (aviso legal do NWS). Sem endosso, sem marca.

Natureza do dado: PREVISÃO DE MODELO (classe de evidência "estimado"). Não é observação.
As séries de cada produto ficam separadas; nada é misturado nem convertido em observação.
Os alertas usam limites de premissa versionados (WX_RULES), registrados no arquivo de saída.

  python -m app.collectors.weather_models --out ../prototype/data/weather.json
"""
from __future__ import annotations

import argparse
import json
import math
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

HERE = Path(__file__).parent
UA = {"User-Agent": "brazil-trade-intelligence weather collector (github.com/carolpressoto-commits)"}
KN = 1.943844  # m/s -> nós

ECMWF_STEPS = list(range(0, 145, 6)) + list(range(156, 241, 12))
GFS_STEPS = list(range(0, 241, 6))

# Premissas de alerta, versão 1. Toda mudança cria nova versão.
WX_RULES = {
    "version": "wx-rules-v1",
    "ecmwf_wind_kn": {"atencao": 22, "alto": 30},     # vento médio a 10 m
    "gfs_gust_kn": {"atencao": 25, "alto": 34},       # rajada à superfície
    "ecmwf_precip_24h_mm": {"atencao": 25, "alto": 50},
    "alert_window_h": 72,
}


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def gateways() -> list[dict]:
    gw = json.loads((HERE / "risk_gateways.json").read_text())
    return [{**a, "kind": "airport"} for a in gw["airports"]] + [{**p, "kind": "port"} for p in gw["ports"]]


# ---------------------------------------------------------------- leitura de GRIB em grade regular
def grib_points(path: str, pts: list[dict]) -> list[dict]:
    """Lê cada mensagem do GRIB e devolve o valor no ponto de grade mais próximo de cada gateway."""
    import eccodes
    out = []
    with open(path, "rb") as f:
        while True:
            h = eccodes.codes_grib_new_from_file(f)
            if h is None:
                break
            try:
                if eccodes.codes_get(h, "gridType") != "regular_ll":
                    continue
                ni, nj = eccodes.codes_get(h, "Ni"), eccodes.codes_get(h, "Nj")
                lat0 = eccodes.codes_get(h, "latitudeOfFirstGridPointInDegrees")
                lon0 = eccodes.codes_get(h, "longitudeOfFirstGridPointInDegrees")
                di = eccodes.codes_get(h, "iDirectionIncrementInDegrees")
                dj = eccodes.codes_get(h, "jDirectionIncrementInDegrees")
                jpos = eccodes.codes_get(h, "jScansPositively")
                vals = eccodes.codes_get_values(h)
                rec = {"param": eccodes.codes_get(h, "shortName"), "step": int(eccodes.codes_get(h, "endStep")),
                       "values": {}}
                for p in pts:
                    i = int(round(((p["lon"] - lon0) % 360) / di)) % ni
                    j = int(round((p["lat"] - lat0) / dj)) if jpos else int(round((lat0 - p["lat"]) / dj))
                    j = min(max(j, 0), nj - 1)
                    rec["values"][p["code"]] = float(vals[j * ni + i])
                out.append(rec)
            finally:
                eccodes.codes_release(h)
    return out


def iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------- ECMWF
def ecmwf(pts: list[dict], workdir: Path) -> dict:
    from ecmwf.opendata import Client
    params = ["10u", "10v", "2t", "tp"]
    last_err = None
    for source in ("ecmwf", "aws"):
        try:
            cl = Client(source=source, model="ifs", resol="0p25")
            run = cl.latest(type="fc", step=240, param="2t")
            target = workdir / "ecmwf.grib2"
            cl.retrieve(date=run.strftime("%Y%m%d"), time=run.hour, type="fc", step=ECMWF_STEPS, param=params,
                        target=str(target))
            recs = grib_points(str(target), pts)
            break
        except Exception as e:  # noqa: BLE001
            last_err = e
            recs = None
    if recs is None:
        raise RuntimeError(f"ECMWF indisponível: {last_err}")
    run = run.replace(tzinfo=timezone.utc)
    by = {}
    for r in recs:
        by.setdefault(r["param"], {})[r["step"]] = r["values"]
    steps = sorted(set(by.get("2t", {})) & set(by.get("10u", {})) & set(by.get("10v", {})) & set(by.get("tp", {})))
    series = {}
    for p in pts:
        c = p["code"]
        wind = [round(math.hypot(by["10u"][s][c], by["10v"][s][c]) * KN, 1) for s in steps]
        t2m = [round(by["2t"][s][c] - 273.15, 1) for s in steps]
        tp_acc = [by["tp"][s][c] * 1000 for s in steps]
        prec = [None] + [round(max(tp_acc[k] - tp_acc[k - 1], 0.0), 1) for k in range(1, len(steps))]
        series[c] = {"wind_kn": wind, "t2m_c": t2m, "precip_mm": prec}
    meta = {
        "name": "ECMWF IFS Open Data (HRES)", "run": iso(run), "steps_h": steps, "resolution": "0,25°",
        "nature": "previsão de modelo", "evidence_class": "estimado",
        "variables": {"wind_kn": "vento médio a 10 m (nós), instantâneo no horário",
                      "t2m_c": "temperatura a 2 m (°C)",
                      "precip_mm": "precipitação acumulada no intervalo desde o passo anterior (mm)"},
        "licence": "CC BY 4.0 + ECMWF Terms of Use", "licence_url": "https://creativecommons.org/licenses/by/4.0/",
        "terms_url": "https://apps.ecmwf.int/datasets/licences/general",
        "attribution": "Adaptado de \"ECMWF IFS Open Data\" por ECMWF, licenciado sob CC BY 4.0 "
                       "(https://www.ecmwf.int/en/forecasts/datasets/open-data). Valores extraídos no ponto de grade "
                       "mais próximo e convertidos de unidade.",
        "source_url": "https://www.ecmwf.int/en/forecasts/datasets/open-data",
    }
    return {"meta": meta, "series": series}


# ---------------------------------------------------------------- NOAA GFS
NOMADS = "https://nomads.ncep.noaa.gov/cgi-bin/filter_gfs_1p00.pl"


def gfs_url(run: datetime, fh: int) -> str:
    q = (f"?file=gfs.t{run:%H}z.pgrb2.1p00.f{fh:03d}&lev_surface=on&var_GUST=on"
         f"&dir=%2Fgfs.{run:%Y%m%d}%2F{run:%H}%2Fatmos")
    return NOMADS + q


def gfs(client: httpx.Client, pts: list[dict], workdir: Path) -> dict:
    t = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    t = t.replace(hour=t.hour - t.hour % 6)
    run = None
    for k in range(1, 6):
        cand = t - timedelta(hours=6 * k)
        r = client.get(gfs_url(cand, GFS_STEPS[-1]), timeout=60)
        if r.status_code == 200 and r.content[:4] == b"GRIB":
            run = cand
            break
        time.sleep(1)
    if run is None:
        raise RuntimeError("nenhuma rodada GFS completa encontrada nas últimas 30 h")
    target = workdir / "gfs.grib2"
    with open(target, "wb") as f:
        for fh in GFS_STEPS:
            r = client.get(gfs_url(run, fh), timeout=60)
            r.raise_for_status()
            if r.content[:4] != b"GRIB":
                raise RuntimeError(f"resposta não GRIB no passo {fh}")
            f.write(r.content)
            time.sleep(0.6)  # respeita o limite de requisições do NOMADS
    recs = [r for r in grib_points(str(target), pts) if r["param"] in ("gust", "10fg", "GUST")]
    by = {r["step"]: r["values"] for r in recs}
    steps = sorted(by)
    series = {p["code"]: {"gust_kn": [round(by[s][p["code"]] * KN, 1) for s in steps]} for p in pts}
    meta = {
        "name": "NOAA/NCEP GFS", "run": iso(run), "steps_h": steps, "resolution": "1,0°",
        "nature": "previsão de modelo", "evidence_class": "estimado",
        "variables": {"gust_kn": "rajada de vento à superfície (nós), instantânea no horário"},
        "licence": "Domínio público (dado gerado pelo NWS)", "terms_url": "https://www.weather.gov/disclaimer",
        "attribution": "Fonte: NOAA/NCEP Global Forecast System (GFS). Material do NWS incorporado, não sujeito a "
                       "direito autoral; valores extraídos no ponto de grade mais próximo. Sem endosso da NOAA/NWS.",
        "source_url": "https://www.nco.ncep.noaa.gov/pmb/products/gfs/",
    }
    return {"meta": meta, "series": series}


# ---------------------------------------------------------------- alertas (premissas)
def flags(res: dict, run_ref: str) -> dict:
    out = {}
    R = WX_RULES
    for prod in ("ecmwf", "gfs"):
        if prod not in res:
            continue
        meta, S = res[prod]["meta"], res[prod]["series"]
        t0 = datetime.strptime(meta["run"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        nowt = datetime.now(timezone.utc)
        for code, s in S.items():
            f = out.setdefault(code, [])
            times = [t0 + timedelta(hours=h) for h in meta["steps_h"]]
            win = [k for k, t in enumerate(times) if nowt - timedelta(hours=3) <= t <= nowt + timedelta(hours=R["alert_window_h"])]
            if not win:
                continue
            if prod == "ecmwf":
                w = [(s["wind_kn"][k], k) for k in win]
                mx, k = max(w)
                lv = 2 if mx >= R["ecmwf_wind_kn"]["alto"] else 1 if mx >= R["ecmwf_wind_kn"]["atencao"] else 0
                if lv:
                    f.append({"lv": lv, "product": "ecmwf", "t": f"Vento médio previsto de {round(mx)} nós",
                              "when": iso(times[k])})
                acc, best = 0.0, (0.0, None)
                for k in win:
                    hrs = [j for j in win if times[k] - timedelta(hours=24) < times[j] <= times[k]]
                    acc = sum((s["precip_mm"][j] or 0) for j in hrs)
                    if acc > best[0]:
                        best = (acc, k)
                lv = 2 if best[0] >= R["ecmwf_precip_24h_mm"]["alto"] else 1 if best[0] >= R["ecmwf_precip_24h_mm"]["atencao"] else 0
                if lv:
                    f.append({"lv": lv, "product": "ecmwf", "t": f"Chuva prevista de {round(best[0])} mm em 24 h",
                              "when": iso(times[best[1]])})
            else:
                g = [(s["gust_kn"][k], k) for k in win]
                mx, k = max(g)
                lv = 2 if mx >= R["gfs_gust_kn"]["alto"] else 1 if mx >= R["gfs_gust_kn"]["atencao"] else 0
                if lv:
                    f.append({"lv": lv, "product": "gfs", "t": f"Rajadas previstas de {round(mx)} nós", "when": iso(times[k])})
    return out


def main(out_path: str) -> dict:
    import tempfile
    pts = gateways()
    res, status = {}, {}
    with tempfile.TemporaryDirectory() as td, httpx.Client(headers=UA, follow_redirects=True) as c:
        for key, fn in (("ecmwf", lambda: ecmwf(pts, Path(td))), ("gfs", lambda: gfs(c, pts, Path(td)))):
            try:
                res[key] = fn()
                status[key] = {"ok": True, "at": now(), "run": res[key]["meta"]["run"], "n": len(res[key]["series"])}
            except Exception as e:  # noqa: BLE001
                status[key] = {"ok": False, "at": now(), "error": f"{type(e).__name__}: {str(e)[:160]}"}
    prev = None
    if Path(out_path).exists():
        try:
            prev = json.loads(Path(out_path).read_text())
        except Exception:  # noqa: BLE001
            prev = None
    # Fonte que falhou: mantém a rodada anterior, marcada como tal, em vez de apagar o dado.
    for key in ("ecmwf", "gfs"):
        if key not in res and prev and key in prev.get("products", {}):
            res[key] = {"meta": {**prev["products"][key], "stale": True},
                        "series": {c: g[key] for c, g in prev.get("gateways", {}).items() if key in g}}
    G = {}
    for p in pts:
        G[p["code"]] = {k: res[k]["series"][p["code"]] for k in res if p["code"] in res[k]["series"]}
    for code, fl in flags(res, now()).items():
        G[code]["flags"] = fl
    doc = {"generated_at": now(), "rules": WX_RULES, "status": status,
           "products": {k: res[k]["meta"] for k in res}, "gateways": G,
           "notice": "Previsão de modelo numérico, não observação. Não substitui boletim oficial."}
    Path(out_path).write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
    return status


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="../prototype/data/weather.json")
    a = ap.parse_args()
    print(json.dumps(main(a.out), ensure_ascii=False, indent=1))
