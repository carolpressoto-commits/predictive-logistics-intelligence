"""Probability of missing a transshipment connection. Deterministic and explainable; no LLM.

Mechanism: the container misses the mother vessel when the feeder's arrival delay, minus any delay
of the mother vessel's departure, exceeds the planned buffer:

    buffer_h = planned mother departure (or vessel cut-off) - planned feeder arrival - min transfer time
    miss  <=>  feeder_delay_h - mother_departure_delay_h  >  buffer_h

Methods, in order of preference:
1. empirical: all pairs of observed feeder arrival delays x mother departure delays (AIS vs schedule,
   collected by the platform). Requires n >= MIN_SAMPLES feeder observations.
2. reference_prior: when history is too short, a low-confidence estimate from the carrier's published
   reliability and average late delay, under an explicit exponential-tail assumption.

Context signals (hub queue, blank sailings) are reported next to the number but do NOT change it:
coefficients for them can only come from calibration against the forwarder's own shipment history.
Roll-overs caused by overbooking are outside what vessel data can see; the result says so."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from datetime import datetime

MIN_SAMPLES = 10


@dataclass
class ConnectionInput:
    hub: str
    feeder_planned_arrival: datetime
    mother_planned_departure: datetime
    min_transfer_h: float = 0.0
    vessel_cutoff: datetime | None = None          # if the carrier publishes it, it replaces departure
    feeder_arrival_delays_h: list[float] = field(default_factory=list)
    mother_departure_delays_h: list[float] = field(default_factory=list)
    carrier_reliability_pct: float | None = None   # published on-time share for the feeder's carrier
    avg_late_delay_days: float | None = None       # published average delay of late arrivals
    reliability_source: str | None = None
    next_sailing_days: float | None = None         # days until the next mother vessel of the service
    context_signals: list[str] = field(default_factory=list)


@dataclass
class ConnectionRisk:
    hub: str
    probability: float | None
    method: str
    confidence: str
    buffer_h: float
    n_feeder: int
    n_mother: int
    expected_extra_days_if_missed: float | None
    drivers: list[str]
    assumptions: list[str]
    limitations: list[str]
    context_signals: list[str]

    def as_dict(self) -> dict:
        return asdict(self)


def buffer_hours(inp: ConnectionInput) -> float:
    limit = inp.vessel_cutoff or inp.mother_planned_departure
    return round((limit - inp.feeder_planned_arrival).total_seconds() / 3600 - inp.min_transfer_h, 1)


def empirical_probability(feeder: list[float], mother: list[float], buffer_h: float) -> float:
    m = mother or [0.0]
    misses = sum(1 for f in feeder for d in m if f - d > buffer_h)
    return misses / (len(feeder) * len(m))


def prior_probability(reliability_pct: float, avg_late_days: float, buffer_h: float) -> float:
    """P(late) x P(delay > buffer | late), with late delays ~ exponential(mean = avg_late_days).
    The exponential tail is an assumption, disclosed in the result."""
    if buffer_h <= 0:      # the published plan itself does not leave time for the transfer
        return 1.0
    p_late = 1 - reliability_pct / 100
    return p_late * math.exp(-(buffer_h / 24) / avg_late_days)


def _confidence(n: int) -> str:
    return "alta" if n >= 60 else "média" if n >= 25 else "baixa"


def assess(inp: ConnectionInput) -> ConnectionRisk:
    buf = buffer_hours(inp)
    limitations = ["Dados de navio não mostram overbooking ou prioridade de carga: o risco de roll-over "
                   "comercial só se calibra com o histórico de embarques da empresa."]
    drivers = [f"Folga planejada em {inp.hub}: {buf:.0f} h"
               + (" (cut-off do navio publicado pelo armador)" if inp.vessel_cutoff else "")]
    if buf <= 0:
        drivers.append("Folga nula ou negativa: a conexão já nasce inviável no schedule")
    nf, nm = len(inp.feeder_arrival_delays_h), len(inp.mother_departure_delays_h)

    if nf >= MIN_SAMPLES:
        p = empirical_probability(inp.feeder_arrival_delays_h, inp.mother_departure_delays_h, buf)
        late_share = sum(1 for f in inp.feeder_arrival_delays_h if f > buf) / nf
        drivers.append(f"{late_share:.0%} das {nf} chegadas observadas do feeder atrasaram mais que a folga")
        assumptions = [] if nm else ["Sem histórico de partida do navio-mãe: assumida partida no horário"]
        method, conf = "empirical", _confidence(nf)
    elif inp.carrier_reliability_pct is not None and inp.avg_late_delay_days:
        p = prior_probability(inp.carrier_reliability_pct, inp.avg_late_delay_days, buf)
        drivers.append(f"Pontualidade publicada do armador: {inp.carrier_reliability_pct:.1f}%"
                       + (f" ({inp.reliability_source})" if inp.reliability_source else ""))
        assumptions = ["Histórico próprio insuficiente (n < %d): estimativa por referência pública" % MIN_SAMPLES,
                       "Atrasos das chegadas atrasadas modelados com cauda exponencial "
                       f"(média {inp.avg_late_delay_days:.2f} dias)",
                       "Pontualidade global do armador usada como proxy do feeder"]
        method, conf = "reference_prior", "baixa"
    else:
        return ConnectionRisk(inp.hub, None, "insufficient_data", "n/d", buf, nf, nm, inp.next_sailing_days,
                              drivers + ["Sem histórico nem referência publicada para estimar"], [],
                              limitations, inp.context_signals)

    return ConnectionRisk(inp.hub, round(p, 4), method, conf, buf, nf, nm, inp.next_sailing_days,
                          drivers, assumptions, limitations, inp.context_signals)


def route_on_time_probability(connection_probs: list[float]) -> float:
    """Connections treated as independent (disclosed): P(all made) = product of (1 - p_i)."""
    out = 1.0
    for p in connection_probs:
        out *= (1 - p)
    return round(out, 4)
