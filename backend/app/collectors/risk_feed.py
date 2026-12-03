"""Live risk feed for the platform's gateways (airports and container ports), written as a static
JSON file the prototype reads from its own origin (no browser CORS, no keys in the frontend).

Sources (public, keyless):
  - Open-Meteo forecast: current conditions and next 72 h (storms, gusts, heavy rain, low visibility)
  - aviationweather.gov METAR (airports): flight category and reported weather
  - GDELT DOC 2.0: news in the last 72 h mentioning the gateway with disruption terms
  - GDACS: active global disaster alerts (cyclones, floods, earthquakes, volcanoes, wildfires)

Every item keeps source, URL and collection time. Signals are context, never a forecast of delay.

  python -m app.collectors.risk_feed --out ../prototype/data/live-risk.json [--no-news]
"""
from __future__ import annotations

import argparse
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

HERE = Path(__file__).parent
UA = {"User-Agent": "predictive-logistics-intelligence prototype (github.com/carolpressoto-commits)"}
STORM = {95, 96, 99}
WX_TXT = {45: "nevoeiro", 48: "nevoeiro com geada", 65: "chuva forte", 67: "chuva congelante forte", 75: "neve forte",
          82: "pancadas de chuva violentas", 86: "pancadas de neve fortes", 95: "trovoada", 96: "trovoada com granizo",
          99: "trovoada com granizo forte"}
NEWS_PT = '(fechado OR fechamento OR greve OR paralisação OR atrasos OR suspensos OR interditado OR congestionamento OR fila OR acidente OR apagão OR temporal)'
NEWS_EN = '(closed OR closure OR strike OR delays OR suspended OR disruption OR shutdown OR congestion OR outage OR accident OR storm)'


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def km(a, b, c, d) -> float:
    r, t = 6371.0, math.pi / 180
    h = math.sin((c - a) * t / 2) ** 2 + math.cos(a * t) * math.cos(c * t) * math.sin((d - b) * t / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def weather(client: httpx.Client, pts: list[dict]) -> dict:
    out = {}
    for i in range(0, len(pts), 50):
        chunk = pts[i:i + 50]
        r = client.get("https://api.open-meteo.com/v1/forecast", params={
            "latitude": ",".join(str(p["lat"]) for p in chunk), "longitude": ",".join(str(p["lon"]) for p in chunk),
            "current": "weather_code,wind_speed_10m,wind_gusts_10m,precipitation,visibility,temperature_2m",
            "hourly": "weather_code,wind_gusts_10m,precipitation,visibility", "forecast_days": 3,
            "wind_speed_unit": "kn", "timezone": "UTC"}, timeout=45)
        r.raise_for_status()
        data = r.json()
        data = data if isinstance(data, list) else [data]
        for p, d in zip(chunk, data):
            cur, hr = d.get("current", {}), d.get("hourly", {})
            flags = []
            times = hr.get("time", [])
            nowh = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:00")
            def first(cond):
                for k, t in enumerate(times):
                    if t >= nowh and cond(k):
                        return t
                return None
            codes, gust, prec, vis = hr.get("weather_code", []), hr.get("wind_gusts_10m", []), hr.get("precipitation", []), hr.get("visibility", [])
            t = first(lambda k: codes[k] in STORM)
            if t: flags.append({"lv": 2, "t": "Trovoada prevista", "when": t})
            t = first(lambda k: (gust[k] or 0) >= 34)
            if t: flags.append({"lv": 2, "t": f"Rajadas de vento ≥ 34 nós (máx. {round(max((g or 0) for k, g in enumerate(gust) if times[k] >= nowh))} nós)", "when": t})
            elif (t := first(lambda k: (gust[k] or 0) >= 25)):
                flags.append({"lv": 1, "t": f"Rajadas de vento ≥ 25 nós (máx. {round(max((g or 0) for k, g in enumerate(gust) if times[k] >= nowh))} nós)", "when": t})
            t = first(lambda k: (prec[k] or 0) >= 8)
            if t: flags.append({"lv": 1, "t": f"Chuva forte (até {max((x or 0) for k, x in enumerate(prec) if times[k] >= nowh):.0f} mm/h)", "when": t})
            if p.get("kind") == "airport":
                t = first(lambda k: vis[k] is not None and vis[k] < 1000)
                if t: flags.append({"lv": 1, "t": "Visibilidade abaixo de 1 km (nevoeiro)", "when": t})
            out[p["code"]] = {"now": {"wx": WX_TXT.get(cur.get("weather_code")), "code": cur.get("weather_code"),
                                      "wind_kn": cur.get("wind_speed_10m"), "gust_kn": cur.get("wind_gusts_10m"),
                                      "vis_m": cur.get("visibility"), "temp_c": cur.get("temperature_2m"), "at": cur.get("time")},
                              "flags": flags}
        time.sleep(1)
    return out


def metar(client: httpx.Client, airports: list[dict]) -> dict:
    out = {}
    ids = [a["icao"] for a in airports if a.get("icao")]
    for i in range(0, len(ids), 60):
        r = client.get("https://aviationweather.gov/api/data/metar", params={"ids": ",".join(ids[i:i + 60]), "format": "json"}, timeout=60)
        if r.status_code == 204:
            continue
        r.raise_for_status()
        for m in r.json():
            out[m.get("icaoId")] = {"raw": m.get("rawOb"), "cat": m.get("fltCat"), "wx": m.get("wxString"),
                                    "obs": m.get("reportTime") or m.get("obsTime"), "vis": m.get("visib")}
        time.sleep(1)
    return out


BR_AIR = {"GRU": "Guarulhos", "VCP": "Viracopos", "GIG": "Galeão", "SDU": "Santos Dumont", "CNF": "Confins", "CGH": "Congonhas",
          "POA": "Salgado Filho", "CWB": "Afonso Pena", "FLN": "Hercílio Luz", "REC": "Guararapes", "SSA": "aeroporto de Salvador",
          "FOR": "aeroporto de Fortaleza", "BSB": "aeroporto de Brasília", "MAO": "aeroporto de Manaus", "VIX": "aeroporto de Vitória",
          "NVT": "aeroporto de Navegantes", "JOI": "aeroporto de Joinville"}


def news_query(g: dict) -> str:
    if g["kind"] == "airport" and g["code"] in BR_AIR:
        n = BR_AIR[g["code"]]
        return (f'"{n}" (aeroporto OR voos OR cargas) {NEWS_PT}' if not n.startswith("aeroporto") else f'"{n}" {NEWS_PT}')
    if g["kind"] == "airport":
        city = (g.get("city") or "").split("/")[0].strip()
        if g["cc"] == "BR":
            base = f'("aeroporto de {city}" OR "aeroporto {g["name"].split("–")[0].split("/")[-1].strip()}")' if city else f'"{g["name"]}"'
            return f"{base} {NEWS_PT}"
        return f'"{city} airport" {NEWS_EN}'
    if g["cc"] == "BR":
        return f'"porto de {g["name"]}" {NEWS_PT}'
    return f'"port of {g["name"]}" {NEWS_EN}'


PRIORITY = ["GRU", "VCP", "GIG", "BRSSZ", "BRPNG", "BRITJ", "BRNVT", "BRIOA", "BRRIG", "BRRIO", "BRSPB", "CNF", "POA", "CWB",
            "FLN", "REC", "SSA", "FOR", "BSB", "MAO", "VIX", "NVT", "JOI", "BRSUA", "BRSSA", "BRPEC", "BRVIX", "BRMAO", "BRVDC",
            "IST", "FRA", "AMS", "CDG", "MXP", "MAD", "LIS", "DXB", "DOH", "PVG", "HKG", "ICN", "SIN", "MIA", "JFK", "EZE", "SCL",
            "CNSHA", "CNNGB", "SGSIN", "NLRTM", "BEANR", "DEHAM", "ESVLC", "ITGOA", "PTLIS", "USSAV", "AEJEA", "KRPUS"]


def news(client: httpx.Client, gws: list[dict], budget_s: int = 420) -> tuple[dict, list]:
    out, errs = {}, []
    rank = {c: i for i, c in enumerate(PRIORITY)}
    gws = sorted(gws, key=lambda g: rank.get(g["code"], 999))
    t0 = time.time()
    for g in gws:
        if time.time() - t0 > budget_s:
            errs.append("tempo esgotado: restantes sem consulta")
            break
        q = news_query(g)
        try:
            r = client.get("https://api.gdeltproject.org/api/v2/doc/doc", params={
                "query": q, "mode": "artlist", "maxrecords": 5, "format": "json", "timespan": "72h", "sort": "DateDesc"}, timeout=15)
            ct = r.headers.get("content-type", "")
            if "json" not in ct:
                errs.append(f"{g['code']}: HTTP {r.status_code} {r.text[:120].strip()}")
                time.sleep(6)
                continue
            j = r.json()
            arts = [{"title": a.get("title"), "url": a.get("url"), "src": a.get("domain"), "date": a.get("seendate")}
                    for a in j.get("articles", [])]
            out[g["code"]] = {"q": q, "items": arts}
        except Exception as e:  # noqa: BLE001
            errs.append(f"{g['code']}: {type(e).__name__}")
        time.sleep(5.5)          # GDELT asks for at most one request every 5 seconds
    return out, errs


def gdacs(client: httpx.Client, gws: list[dict]) -> dict:
    feats, last = None, None
    for url in ("https://www.gdacs.org/gdacsapi/api/events/geteventlist/MAP",
                "https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH?eventlist=EQ;TC;FL;VO;DR;WF",
                "https://www.gdacs.org/gdacsapi/api/events/geteventlist/EVENTS4APP"):
        try:
            r = client.get(url, timeout=45)
            r.raise_for_status()
            feats = r.json().get("features", [])
            break
        except Exception as e:  # noqa: BLE001
            last = e
    if feats is None:
        raise RuntimeError(f"GDACS indisponível: {last}")
    out = {}
    for f in feats:
        p, geo = f.get("properties", {}), f.get("geometry", {})
        if geo.get("type") != "Point":
            continue
        lon, lat = geo["coordinates"][:2]
        lvl = (p.get("alertlevel") or "").lower()
        rad = 900 if p.get("eventtype") == "TC" else 400
        for g in gws:
            d = km(g["lat"], g["lon"], lat, lon)
            if d <= rad and lvl in ("orange", "red", "green"):
                out.setdefault(g["code"], []).append({"type": p.get("eventtype"), "name": p.get("name") or p.get("eventname"),
                                                      "level": lvl, "km": round(d), "from": p.get("fromdate"), "to": p.get("todate"),
                                                      "url": (p.get("url") or {}).get("report") if isinstance(p.get("url"), dict) else None})
    return out


ISO3 = {"BR": "BRA", "ES": "ESP", "IT": "ITA", "CN": "CHN", "NL": "NLD", "DE": "DEU", "SG": "SGP", "KR": "KOR", "US": "USA", "PT": "PRT",
        "FR": "FRA", "BE": "BEL", "AR": "ARG", "UY": "URY", "MA": "MAR", "AE": "ARE", "GB": "GBR", "PA": "PAN", "CO": "COL", "IN": "IND",
        "JP": "JPN", "TW": "TWN", "MY": "MYS", "VN": "VNM", "TH": "THA", "GR": "GRC", "TR": "TUR", "EG": "EGY", "CL": "CHL", "PE": "PER",
        "MX": "MEX", "HK": "HKG", "LK": "LKA", "ZA": "ZAF", "AU": "AUS", "ID": "IDN", "PH": "PHL", "CA": "CAN", "NG": "NGA", "KE": "KEN",
        "PL": "POL", "EC": "ECU"}
PW_ALIAS = {"BRSPB": ["itaguai", "sepetiba"], "BRIOA": ["itapoa"], "BRITJ": ["itajai"], "BRNVT": ["navegantes"], "BRPNG": ["paranagua"],
            "BRRIG": ["rio grande"], "BRSUA": ["suape"], "BRPEC": ["pecem"], "BRVDC": ["vila do conde"], "BRMAO": ["manaus"],
            "ITGOA": ["genova", "genoa"], "ITSPE": ["spezia"], "PTLIS": ["lisboa", "lisbon"], "CNNGB": ["ningbo"], "ESVLC": ["valencia"]}


def _strip(t: str) -> str:
    import unicodedata
    return "".join(ch for ch in unicodedata.normalize("NFD", t) if unicodedata.category(ch) != "Mn").lower()


def port_calls(client: httpx.Client, ports: list[dict]) -> dict:
    """Average weekly container-ship calls over the last 28 published days (IMF PortWatch)."""
    layer = "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/Daily_Ports_Data/FeatureServer/0/query"
    out = {}
    from datetime import timedelta
    since = (datetime.now(timezone.utc) - timedelta(days=60)).strftime("%Y-%m-%d")
    t0 = time.time()
    for p in ports:
        if time.time() - t0 > 360:
            break
        iso = ISO3.get(p["code"][:2])
        if not iso:
            continue
        names = PW_ALIAS.get(p["code"], [_strip(p["name"]).split(" ")[0]])
        like = " OR ".join(f"LOWER(portname) LIKE '%{n}%'" for n in names)
        try:
            r = client.get(layer, params={"where": f"ISO3='{iso}' AND ({like}) AND date >= DATE '{since}'", "outFields": "portid,portname,date,portcalls_container",
                                          "orderByFields": "date DESC", "resultRecordCount": 300, "returnGeometry": "false", "f": "json"}, timeout=15)
            feats = [f["attributes"] for f in r.json().get("features", [])]
            if not feats:
                continue
            by = {}
            for a in feats:
                by.setdefault(a["portid"], []).append(a)
            pid = max(by, key=lambda k: sum((x.get("portcalls_container") or 0) for x in by[k][:28]))
            rows = by[pid][:28]
            out[p["code"]] = {"name": rows[0]["portname"], "calls_wk": round(sum((x.get("portcalls_container") or 0) for x in rows) / max(1, len(rows)) * 7, 1),
                              "days": len(rows)}
        except Exception:  # noqa: BLE001
            continue
        time.sleep(0.3)
    return out


def main(out_path: str, with_news: bool) -> dict:
    gw = json.loads((HERE / "risk_gateways.json").read_text())
    gws = [{**a, "kind": "airport"} for a in gw["airports"]] + [{**p, "kind": "port"} for p in gw["ports"]]
    res = {"generated_at": now(), "status": {}, "sources": {
        "weather": {"name": "Open-Meteo", "url": "https://open-meteo.com", "note": "previsão; uso comercial exige plano pago"},
        "metar": {"name": "aviationweather.gov (NOAA)", "url": "https://aviationweather.gov"},
        "news": {"name": "GDELT DOC 2.0", "url": "https://www.gdeltproject.org", "note": "menções em notícias; não confirma ocorrência"},
        "gdacs": {"name": "GDACS (UE/ONU)", "url": "https://www.gdacs.org"},
        "pw": {"name": "IMF PortWatch", "url": "https://portwatch.imf.org", "note": "escalas semanais de porta-contêineres, média de 28 dias publicados"}}, "gateways": {}}
    G = res["gateways"]
    for g in gws:
        G[g["code"]] = {"kind": g["kind"], "name": g.get("city") or g["name"], "icao": g.get("icao")}
    with httpx.Client(headers=UA, follow_redirects=True) as c:
        for key, fn in (("weather", lambda: weather(c, gws)), ("metar", lambda: metar(c, [g for g in gws if g["kind"] == "airport"])),
                        ("gdacs", lambda: gdacs(c, gws)), ("pw", lambda: port_calls(c, [g for g in gws if g["kind"] == "port"]))):
            try:
                data = fn()
                if key == "metar":
                    for g in gws:
                        if g.get("icao") in data:
                            G[g["code"]]["metar"] = data[g["icao"]]
                else:
                    for code, v in data.items():
                        G[code][key] = v
                res["status"][key] = {"ok": True, "at": now(), "n": len(data)}
            except Exception as e:  # noqa: BLE001
                res["status"][key] = {"ok": False, "at": now(), "error": f"{type(e).__name__}: {str(e)[:120]}"}
        Path(out_path).write_text(json.dumps(res, ensure_ascii=False, separators=(",", ":")))
        if with_news:
            data, errs = news(c, [g for g in gws if g.get("news")])
            for code, v in data.items():
                G[code]["news"] = v
            res["status"]["news"] = {"ok": len(data) > 0, "at": now(), "consultados": len(data), "com_noticias": sum(1 for v in data.values() if v["items"]), "errors": errs[:10]}
    Path(out_path).write_text(json.dumps(res, ensure_ascii=False, separators=(",", ":")))
    return {k: v for k, v in res["status"].items()}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="../prototype/data/live-risk.json")
    ap.add_argument("--no-news", action="store_true")
    a = ap.parse_args()
    print(json.dumps(main(a.out, not a.no_news), ensure_ascii=False, indent=1))
