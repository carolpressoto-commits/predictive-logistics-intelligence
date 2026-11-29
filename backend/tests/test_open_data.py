from app.collectors.ais_hourly import AREAS, keep_vessel
from app.collectors.portwatch_daily import PORTS, pick_port


def test_keep_only_large_cargo_ships():
    assert keep_vessel(71, 300.0)
    assert not keep_vessel(71, 90.0)        # small cargo
    assert not keep_vessel(52, 300.0)       # tug
    assert not keep_vessel(None, 300.0)     # identity not yet seen
    assert not keep_vessel(75, None)


def test_areas_do_not_overlap_and_cover_portwatch_list():
    from app.providers.aisstream import haversine_km
    for i, a in enumerate(AREAS):
        for b in AREAS[i + 1:]:
            assert haversine_km(a.lat, a.lon, b.lat, b.lon) > a.radius_km + b.radius_km
    assert {a.unlocode for a in AREAS} == set(PORTS)


def test_pick_port_prefers_exact_name_then_volume():
    rows = [{"portid": "port1", "portname": "Santos", "portcalls_container": 3},
            {"portid": "port2", "portname": "Santos Dumont", "portcalls_container": 9}]
    assert pick_port(rows, ["santos"]) == ("port1", "Santos")
    rows2 = [{"portid": "p1", "portname": "Genova Pra", "portcalls_container": 2},
             {"portid": "p2", "portname": "Genova", "portcalls_container": 1},
             {"portid": "p3", "portname": "Genova Sampierdarena", "portcalls_container": 8}]
    assert pick_port(rows2, ["genoa"]) == ("p3", "Genova Sampierdarena")
    assert pick_port([], ["x"]) is None
