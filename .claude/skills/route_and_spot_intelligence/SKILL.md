---
name: route_and_spot_intelligence
description: Use when building supplier postal code lookup, origin gateway discovery, spot shipment evaluation, route alternatives, carrier comparisons or scenario simulation.
---

# Route and Spot Intelligence Skill

Build a decision-support engine for evaluating future shipments.

## Required user inputs

- Supplier postal code or address.
- Cargo-ready date.
- Origin and destination requirements.
- Destination address or port.
- Cargo type, weight, volume and equipment.
- Required delivery date, if any.
- Cost, speed, reliability or balanced priority.
- Operational constraints.

## Evaluation process

1. Geocode the supplier and destination.
2. Discover feasible gateways based on actual geography and available services.
3. Calculate inland access to each gateway using a valid routing source.
4. Retrieve schedule and service options where available.
5. Evaluate transshipment count and structure.
6. Analyze historical transit-time reliability when data exists.
7. Incorporate current weather, traffic, port and disruption signals.
8. Compare cost only when a valid rate source exists.
9. Score alternatives using transparent weights.
10. Explain the recommendation and trade-offs.

## Scoring

Allow configurable priorities:
- Transit time.
- Reliability.
- Cost.
- Disruption exposure.
- Schedule frequency.
- Operational feasibility.

Show the score components and weighting. Do not hide the decision logic in an opaque AI response.

## Critical safeguards

- Do not assume the nearest port is the best port.
- Do not assume a named alternative gateway is feasible.
- Do not invent service availability, sailing dates or prices.
- Present transit time as a range when uncertainty exists.
- Show the date and source of each schedule or rate.
- Distinguish a route hypothesis from a bookable service.
