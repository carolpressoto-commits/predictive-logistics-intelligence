"""Adapter tests. Payloads are synthetic test fixtures shaped after each provider's documented format."""
import asyncio
import json
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest

from app.config import Settings
from app.models import NavStatus
from app.providers import antaq
from app.providers.aisstream import PortArea, PortCallDetector, normalize_message, subscription_message
from app.providers.base import ProviderError, ProviderNotConfigured
from app.providers.dcsa_schedules import DCSAScheduleProvider, normalize_routes
from app.providers.portwatch import PortWatchProvider, normalize

UTC = timezone.utc


def run(c):
    return asyncio.run(c)


# ---------------- PortWatch ----------------
def _pw_feature(day, calls):
    ms = int(datetime(2026, 11, day, tzinfo=UTC).timestamp() * 1000)
    return {"attributes": {"portid": "port1114", "portname": "Valencia", "date": ms,
                           "portcalls": calls + 10, "portcalls_container": calls}}


def test_portwatch_normalize_epoch_ms_and_freshness():
    rows = normalize([_pw_feature(3, 7), _pw_feature(2, 5), {"attributes": {"portid": None}}], "L")
    assert [r.date.day for r in rows] == [2, 3]
    assert rows[0].portcalls_container == 5
    assert all(r.provenance.data_as_of.day == 3 for r in rows)   # freshness = latest published day


def test_portwatch_pagination_and_arcgis_error():
    calls = {"n": 0}

    def handler(req):
        calls["n"] += 1
        off = int(req.url.params["resultOffset"])
        if off == 0:
            return httpx.Response(200, json={"features": [_pw_feature(1, 4)], "exceededTransferLimit": True})
        return httpx.Response(200, json={"features": [_pw_feature(2, 6)]})

    p = PortWatchProvider(Settings(), httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    rows = run(p.port_activity("port1114", date(2026, 11, 1), date(2026, 11, 2)))
    assert len(rows) == 2 and calls["n"] == 2 and p.health.as_dict()["status"] == "ok"

    bad = PortWatchProvider(Settings(), httpx.AsyncClient(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, json={"error": {"code": 400, "message": "Invalid query"}}))))
    with pytest.raises(ProviderError):
        run(bad.port_activity("port1114", date(2026, 11, 1), date(2026, 11, 2)))
    assert bad.health.as_dict()["status"] == "degraded"


def test_portwatch_retries_then_fails_and_rejects_bad_id():
    n = {"c": 0}

    def handler(req):
        n["c"] += 1
        return httpx.Response(503)

    s = Settings()
    object.__setattr__(s, "http_retries", 3)
    p = PortWatchProvider(s, httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    with pytest.raises(ProviderError):
        run(p.port_activity("port1114", date(2026, 11, 1), date(2026, 11, 2)))
    assert n["c"] == 3
    with pytest.raises(ProviderError):
        run(p.port_activity("x'; DROP", date(2026, 11, 1), date(2026, 11, 2)))


# ---------------- DCSA Commercial Schedules ----------------
def _p2p_fixture():
    return {"results": [{
        "placeOfReceipt": {"location": {"UNLocationCode": "ITGOA"}, "dateTime": "2026-12-10T08:00:00Z"},
        "placeOfDelivery": {"location": {"UNLocationCode": "BRSSZ"}, "dateTime": "2027-01-02T06:00:00Z"},
        "carrierCode": "MSCU", "transitTime": 23,
        "cutOffTimes": [{"cutOffDateTimeCode": "VCO", "cutOffDateTime": "2026-12-08T12:00:00Z"}],
        "legs": [
            {"sequenceNumber": 1, "transport": {"modeOfTransport": "VESSEL", "vesselName": "FEEDER A",
             "vesselIMONumber": "9000001", "servicePartners": [{"carrierServiceCode": "FDR1"}]},
             "departure": {"location": {"UNLocationCode": "ITGOA"}, "dateTime": "2026-12-10T08:00:00Z"},
             "arrival": {"location": {"UNLocationCode": "ESVLC"}, "dateTime": "2026-12-12T06:00:00Z"}},
            {"sequenceNumber": 2, "transport": {"modeOfTransport": "VESSEL", "vesselName": "MOTHER B",
             "vesselIMONumber": "9000002", "servicePartners": [{"carrierServiceCode": "SAEC"}]},
             "departure": {"location": {"UNLocationCode": "ESVLC"}, "dateTime": "2026-12-13T12:00:00Z"},
             "arrival": {"location": {"UNLocationCode": "BRSSZ"}, "dateTime": "2027-01-02T06:00:00Z"}}]}]}


def test_dcsa_normalize_detects_transshipment_hub():
    r = normalize_routes(_p2p_fixture(), "MSCU", "https://carrier.example/cs")[0]
    assert r.transshipments == 1 and r.cutoffs[0].code == "VCO"
    (a, b), = r.transshipment_hubs()
    assert a.arrival.unlocode == "ESVLC" and b.service_code == "SAEC" and a.vessel_imo == "9000001"


def test_dcsa_not_configured_and_missing_secret(monkeypatch):
    p = DCSAScheduleProvider(Settings(carrier_endpoints_json="[]"))
    assert not p.is_configured()
    with pytest.raises(ProviderNotConfigured):
        run(p.point_to_point("MSCU", "ITGOA", "BRSSZ", date(2026, 12, 1), date(2026, 12, 20)))
    monkeypatch.delenv("MSC_TOKEN", raising=False)
    cfg = json.dumps([{"scac": "MSCU", "base_url": "https://carrier.example/cs", "auth_env": "MSC_TOKEN"}])
    p2 = DCSAScheduleProvider(Settings(carrier_endpoints_json=cfg))
    with pytest.raises(ProviderNotConfigured):
        run(p2.point_to_point("MSCU", "ITGOA", "BRSSZ", date(2026, 12, 1), date(2026, 12, 20)))


def test_dcsa_sends_auth_and_version_headers(monkeypatch):
    seen = {}

    def handler(req):
        seen.update(dict(req.headers)); seen["params"] = dict(req.url.params)
        return httpx.Response(200, json=_p2p_fixture())

    monkeypatch.setenv("MSC_TOKEN", "secret-x")
    cfg = json.dumps([{"scac": "MSCU", "base_url": "https://carrier.example/cs", "auth_env": "MSC_TOKEN"}])
    p = DCSAScheduleProvider(Settings(carrier_endpoints_json=cfg),
                             httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    routes = run(p.point_to_point("MSCU", "ITGOA", "BRSSZ", date(2026, 12, 1), date(2026, 12, 20)))
    assert routes and seen["authorization"] == "secret-x" and seen["api-version"] == "1"
    assert seen["params"]["placeOfReceipt"] == "ITGOA" and seen["params"]["placeOfDelivery"] == "BRSSZ"


# ---------------- AISStream ----------------
def _pos(mmsi, lat, lon, sog, nav, t):
    return {"MessageType": "PositionReport",
            "MetaData": {"MMSI": mmsi, "ShipName": "FEEDER A  ", "time_utc": t},
            "Message": {"PositionReport": {"Latitude": lat, "Longitude": lon, "Sog": sog, "Cog": 90,
                                           "NavigationalStatus": nav, "Valid": True}}}


def test_ais_normalize_and_filters():
    p = normalize_message(_pos(636019825, 39.4, -0.3, 0.2, 1, "2026-12-12 06:10:00.123 +0000 UTC"))
    assert p.mmsi == "636019825" and p.nav_status == NavStatus.at_anchor and p.name == "FEEDER A"
    assert p.observed_at == datetime(2026, 12, 12, 6, 10, tzinfo=UTC)
    assert normalize_message({"MessageType": "ShipStaticData"}) is None
    assert normalize_message(_pos(1, 0, 0, 102.3, 0, "2026-12-12 06:10:00 +0000 UTC")).sog_kn is None


def test_ais_port_call_detector_sequence():
    det = PortCallDetector([PortArea("ESVLC", 39.44, -0.31, 18)])
    t0 = datetime(2026, 12, 12, 6, 0, tzinfo=UTC)
    seq = [(39.2, 1.2, 14, 0, 0), (39.40, -0.25, 0.3, 0, 5), (39.40, -0.25, 0.2, 0, 40),
           (39.44, -0.32, 0.0, 5, 600), (39.0, 0.9, 12, 0, 900)]
    kinds = []
    for lat, lon, sog, nav, mins in seq:
        t = (t0 + timedelta(minutes=mins)).strftime("%Y-%m-%d %H:%M:%S +0000 UTC")
        kinds += [e.event for e in det.update(normalize_message(_pos(1, lat, lon, sog, nav, t)))]
    assert kinds == ["area_entry", "anchored", "moored", "area_exit"]


def test_ais_subscription_rules():
    body = json.loads(subscription_message("k", ["1", "2"]))
    assert body["APIKey"] == "k" and body["FiltersShipMMSI"] == ["1", "2"]
    with pytest.raises(ValueError):
        subscription_message("k", [str(i) for i in range(201)])


# ---------------- ANTAQ ----------------
ATR = ('﻿"IDAtracacao";"Porto Atracação";"Berço";"Data Chegada";"Data Atracação"\n'
       '"1";"Santos";"35";"01/09/2026 10:00:00";"03/09/2026 06:00:00"\n'
       '"2";"Santos";"35";"05/09/2026 08:00:00";"05/09/2026 20:00:00"\n'
       '"3";"Paranaguá";"212";"06/09/2026 08:00:00";"07/09/2026 08:00:00"\n'
       '"4";"Santos";"36";"10/10/2026 08:00:00";"10/10/2026 09:00:00"\n')
TMP = ('﻿"IDAtracacao";"TEsperaAtracacao"\n"1";"44,0"\n"2";"12,0"\n"3";"24,0"\n"4";"Valor Discrepante"\n')


def test_antaq_parse_and_summary():
    recs = antaq.parse(ATR, TMP, "2026Atracacao.txt")
    assert len(recs) == 4 and recs[0].wait_to_berth_h == 44.0 and recs[3].wait_to_berth_h is None
    assert recs[0].arrival_at == datetime(2026, 9, 1, 10)
    s = antaq.wait_summary(recs, "santos", "2026-09")
    assert s["n"] == 2 and s["median_h"] == 28.0 and s["p90_h"] == 44.0
    with pytest.raises(ValueError):
        antaq.parse('"Outra";"Coluna"\n"1";"2"\n')
