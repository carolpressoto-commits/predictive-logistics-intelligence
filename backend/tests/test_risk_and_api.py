from datetime import datetime, timedelta, timezone

import pytest

from app.analytics.connection_risk import (ConnectionInput, assess, buffer_hours, empirical_probability,
                                           prior_probability, route_on_time_probability)
from app.models import PortCallEvent, Provenance
from app.providers.dcsa_schedules import normalize_routes
from app.storage import Store
from tests.test_providers import _p2p_fixture

UTC = timezone.utc
T = datetime(2026, 12, 12, 6, tzinfo=UTC)


def test_buffer_uses_cutoff_and_transfer_time():
    inp = ConnectionInput("ESVLC", T, T + timedelta(hours=30), min_transfer_h=6)
    assert buffer_hours(inp) == 24.0
    inp.vessel_cutoff = T + timedelta(hours=20)
    assert buffer_hours(inp) == 14.0


def test_empirical_probability_exact_pairs():
    # feeder delays vs mother delays, buffer 24h: pairs (f-d > 24) -> (30-0),(40-0),(40-12) = 3 of 8
    assert empirical_probability([0, 10, 30, 40], [0, 12], 24) == pytest.approx(3 / 8)


def test_assess_empirical_with_enough_history():
    delays = [0, 2, 4, 6, 8, 12, 18, 26, 30, 50]      # n = 10
    r = assess(ConnectionInput("ESVLC", T, T + timedelta(hours=24), feeder_arrival_delays_h=delays))
    assert r.method == "empirical" and r.probability == pytest.approx(0.3) and r.confidence == "baixa"
    assert any("Sem histórico de partida" in a for a in r.assumptions)
    assert r.limitations  # overbooking caveat always present


def test_assess_prior_fallback_is_disclosed():
    r = assess(ConnectionInput("ESVLC", T, T + timedelta(hours=24), feeder_arrival_delays_h=[1, 2],
                               carrier_reliability_pct=57.7, avg_late_delay_days=6.06))
    assert r.method == "reference_prior" and r.confidence == "baixa"
    assert r.probability == pytest.approx(prior_probability(57.7, 6.06, 24.0), abs=1e-4)
    assert any("exponencial" in a for a in r.assumptions)


def test_assess_insufficient_and_infeasible_plan():
    r = assess(ConnectionInput("ESVLC", T, T + timedelta(hours=24)))
    assert r.probability is None and r.method == "insufficient_data"
    assert prior_probability(60, 5, -2) == 1.0


def test_route_probability_product():
    assert route_on_time_probability([0.2, 0.1]) == pytest.approx(0.72)


def test_store_computes_delays_from_plan_and_ais():
    s = Store()
    routes = normalize_routes(_p2p_fixture(), "MSCU", "u")
    s.add_planned_from_routes(routes, T)
    s.link_vessel("111", "9000001", "FEEDER A", T)
    prov = Provenance(source="test")
    s.add_events([PortCallEvent(mmsi="111", port="ESVLC", event="area_entry",
                                at=datetime(2026, 12, 13, 8, tzinfo=UTC), provenance=prov)])
    assert s.arrival_delays_h("ESVLC", "MSCU", "FDR1") == [26.0]       # planned 12/12 06:00 -> AIS 13/12 08:00
    assert s.departure_delays_h("ESVLC") == []


# ---------------- API ----------------
@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("DLI_DB_PATH", str(tmp_path / "t.db"))
    import importlib
    import app.main as m
    importlib.reload(m)
    from fastapi.testclient import TestClient
    return TestClient(m.app), m


def test_api_health_and_reference(client):
    c, _ = client
    h = c.get("/health/providers").json()
    names = {p["provider"]: p for p in h["providers"]}
    assert names["dcsa_schedules"]["status"] == "not_configured"
    ref = c.get("/reference/metrics").json()
    assert any(r["key"] == "glp.reliability.MSCU" and r["provenance"]["source_url"] for r in ref)


def test_api_routing_search_validates_brazilian_port(client):
    c, _ = client
    body = {"pickup": "Milano 20121", "origin_port": "ITGOA", "destination_port": "USNYC",
            "cargo_ready": "2026-12-07T00:00:00Z"}
    assert c.post("/routing/search", json=body).status_code == 422


def test_api_routing_search_end_to_end(client, monkeypatch):
    c, m = client

    async def fake_p2p(scac, origin, dest, d1, d2):
        return normalize_routes(_p2p_fixture(), scac, "https://carrier.example/cs")

    monkeypatch.setattr(m.schedules, "point_to_point", fake_p2p)
    body = {"pickup": "Milano 20121", "origin_port": "ITGOA", "destination_port": "BRSSZ",
            "cargo_ready": "2026-12-07T00:00:00Z", "required_delivery": "2027-01-15T00:00:00Z",
            "carriers": ["MSCU"]}
    r = c.post("/routing/search", json=body)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["destination_port_name"] == "Santos" and d["pickup_note"]
    conn = d["results"][0]["connections"][0]
    assert conn["hub"] == "ESVLC" and conn["buffer_h"] == 30.0 and conn["method"] == "reference_prior"
    assert 0 < d["results"][0]["p_all_connections_made"] < 1
    assert d["results"][0]["planned_days_vs_required"] < 0


def test_api_routing_search_reports_provider_failure(client, monkeypatch):
    c, m = client
    from app.providers.base import ProviderError

    async def boom(*a):
        raise ProviderError("dcsa_schedules:MSCU", "HTTP 503", retryable=True)

    monkeypatch.setattr(m.schedules, "point_to_point", boom)
    body = {"origin_port": "ITGOA", "destination_port": "BRSSZ", "cargo_ready": "2026-12-07T00:00:00Z",
            "carriers": ["MSCU"]}
    d = c.post("/routing/search", json=body).json()
    assert d["results"] == [] and d["errors"][0]["kind"] == "provider_error"
