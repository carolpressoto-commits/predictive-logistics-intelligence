"""Predictive Logistics Intelligence API.

Run:  uvicorn app.main:app --reload   (from backend/)
Credentials live in environment variables only; see .env.example."""
from __future__ import annotations

from datetime import date, timedelta

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

from app.analytics.connection_risk import ConnectionInput, assess, route_on_time_probability
from app.config import get_settings
from app.models import SearchRequest, utcnow
from app.providers import reference
from app.providers.base import ProviderError, ProviderNotConfigured
from app.providers.dcsa_schedules import DCSAScheduleProvider
from app.providers.portwatch import PortWatchProvider
from app.storage import Store

settings = get_settings()
app = FastAPI(title="Predictive Logistics Intelligence API", version="0.1.0")
store = Store(settings.db_path)
portwatch = PortWatchProvider(settings)
schedules = DCSAScheduleProvider(settings)
REF = reference.load()

# Booking prefix vs SCAC used in published reliability rankings
SCAC_ALIAS = {"MEDU": "MSCU"}

BR_PORTS = {"BRSSZ": "Santos", "BRPNG": "Paranaguá", "BRITJ": "Itajaí", "BRNVT": "Navegantes",
            "BRIOA": "Itapoá", "BRRIG": "Rio Grande", "BRRIO": "Rio de Janeiro", "BRSUA": "Suape",
            "BRSSA": "Salvador", "BRPEC": "Pecém", "BRVIX": "Vitória"}


@app.get("/health/providers")
def providers_health():
    aisstream_cfg = bool(settings.aisstream_api_key)
    return {"checked_at": utcnow(), "providers": [
        portwatch.health.as_dict(), schedules.health.as_dict(),
        {"provider": "aisstream", "configured": aisstream_cfg,
         "status": "collector" if aisstream_cfg else "not_configured"},
        {"provider": "reference_metrics", "configured": True, "status": "ok", "items": len(REF)}]}


@app.get("/reference/metrics")
def reference_metrics():
    return [m.model_dump() | {"freshness_hours": m.provenance.freshness_hours} for m in REF]


@app.get("/ports/brazil")
def brazil_ports():
    return [{"unlocode": k, "name": v} for k, v in BR_PORTS.items()]


@app.get("/ports/{port_id}/activity")
async def port_activity(port_id: str, start: date, end: date):
    try:
        rows = await portwatch.port_activity(port_id, start, end)
    except ProviderError as e:
        raise HTTPException(502, detail={"provider": "portwatch", "error": str(e)})
    return {"port_id": port_id, "rows": [r.model_dump() for r in rows],
            "note": "PortWatch publica com defasagem de alguns dias; não é tempo real."}


class ConnectionBody(BaseModel):
    hub: str
    carrier: str | None = None
    feeder_service: str | None = None
    mother_service: str | None = None
    feeder_planned_arrival: str
    mother_planned_departure: str
    vessel_cutoff: str | None = None
    min_transfer_h: float = 0.0
    next_sailing_days: float | None = None


def _connection(hub, carrier, f_svc, m_svc, f_arr, m_dep, cutoff, min_transfer_h, next_days):
    from datetime import datetime
    ref_key = SCAC_ALIAS.get((carrier or "").upper(), (carrier or "").upper())
    rel = reference.latest(REF, f"glp.reliability.{ref_key}") or reference.latest(REF, "glp.reliability.GLOBAL")
    late = reference.latest(REF, "glp.avg_late_delay_days.GLOBAL")
    return assess(ConnectionInput(
        hub=hub,
        feeder_planned_arrival=f_arr if isinstance(f_arr, datetime) else datetime.fromisoformat(f_arr),
        mother_planned_departure=m_dep if isinstance(m_dep, datetime) else datetime.fromisoformat(m_dep),
        vessel_cutoff=(cutoff if isinstance(cutoff, datetime) else datetime.fromisoformat(cutoff)) if cutoff else None,
        min_transfer_h=min_transfer_h,
        feeder_arrival_delays_h=store.arrival_delays_h(hub, carrier, f_svc),
        mother_departure_delays_h=store.departure_delays_h(hub, carrier, m_svc),
        carrier_reliability_pct=rel.value if rel else None,
        avg_late_delay_days=late.value if late else None,
        reliability_source=f"{rel.provenance.source}, {rel.period}" if rel else None,
        next_sailing_days=next_days))


@app.post("/risk/connection")
def connection_risk(body: ConnectionBody):
    return _connection(body.hub, body.carrier, body.feeder_service, body.mother_service,
                       body.feeder_planned_arrival, body.mother_planned_departure, body.vessel_cutoff,
                       body.min_transfer_h, body.next_sailing_days).as_dict()


@app.post("/routing/search")
async def routing_search(req: SearchRequest, min_transfer_h: float = Query(0.0, ge=0)):
    """Pick-up + port of loading + Brazilian port of discharge -> carrier routes with connection risk."""
    if req.destination_port not in BR_PORTS:
        raise HTTPException(422, detail=f"{req.destination_port} não está na lista de portos brasileiros suportados")
    carriers = [c.upper() for c in (req.carriers or schedules.carriers())]
    if not carriers:
        raise HTTPException(503, detail="Nenhum armador com Commercial Schedules configurado (DLI_CARRIER_ENDPOINTS).")
    dep_from = req.cargo_ready.date()
    dep_to = dep_from + timedelta(days=21)
    results, errors = [], []
    for scac in carriers:
        try:
            routes = await schedules.point_to_point(scac, req.origin_port, req.destination_port, dep_from, dep_to)
        except ProviderNotConfigured as e:
            errors.append({"carrier": scac, "error": str(e), "kind": "not_configured"}); continue
        except ProviderError as e:
            errors.append({"carrier": scac, "error": str(e), "kind": "provider_error"}); continue
        store.add_planned_from_routes(routes, utcnow())
        for r in routes:
            conns = []
            # Route-level cutOffTimes refer to the port of origin, so hub buffers use leg times only.
            for a, b in r.transshipment_hubs():
                if a.arrival_at and b.departure_at:
                    conns.append(_connection(a.arrival.unlocode, r.carrier_scac, a.service_code, b.service_code,
                                             a.arrival_at, b.departure_at, None, min_transfer_h, None).as_dict())
            probs = [c["probability"] for c in conns if c["probability"] is not None]
            late = None
            if req.required_delivery and r.arrival_at:
                late = (r.arrival_at.replace(tzinfo=None) - req.required_delivery.replace(tzinfo=None)).days
            results.append({"route": r.model_dump(), "connections": conns,
                            "p_all_connections_made": route_on_time_probability(probs) if conns and len(probs) == len(conns) else (1.0 if not conns else None),
                            "planned_days_vs_required": late})
    return {"query": req.model_dump(), "destination_port_name": BR_PORTS[req.destination_port],
            "pickup_note": ("Trecho rodoviário do pick-up até o porto de origem: requer provedor de rotas "
                            "rodoviárias (não integrado). O pick-up é registrado para essa etapa.") if req.pickup else None,
            "results": results, "errors": errors,
            "method_note": "Conexões tratadas como independentes; ver 'assumptions' de cada conexão."}
