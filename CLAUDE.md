# Project rules: Predictive Logistics Intelligence

## Product definition

Build a client-facing and sales-facing logistics intelligence platform. It is not a news dashboard and not a generic BI dashboard.

The platform must investigate past shipments, explain operational delays with traceable evidence, evaluate future routing options, and support better logistics decisions.

Primary workflows:

1. Shipment Investigation: search or select an HBL/MBL, retrieve authorized tracking information, reconstruct the journey, identify delays and contributing factors, and present an evidence-based explanation.
2. Predictive Routing and Spot Intelligence: enter supplier postal code/address, cargo details, origin/destination, required dates and commercial constraints; compare feasible gateways and routes; explain trade-offs and recommend options.
3. Scenario Simulation: compare alternatives such as Milan versus Lisbon gateway, different ports, carriers, schedules, transport modes or routing strategies.
4. Customer Presentation: generate a clear, visual, evidence-based story suitable for a meeting with a customer.

## Non-negotiable principles

- Evidence before explanation.
- Never invent tracking events, schedules, transit times, prices, route availability or causal relationships.
- Never claim that the forwarder was not responsible unless the available evidence supports that conclusion.
- Distinguish confirmed facts, probable contributing factors, hypotheses and unknowns.
- Every external data point must retain source, source URL when available, collection timestamp and freshness.
- Show uncertainty and confidence. Do not present estimates as facts.
- Do not use an LLM as the primary calculation or routing engine.
- Use deterministic rules, statistical methods and optimization logic for calculations.
- Use LLMs for extraction, summarization and explanation, with references to underlying evidence.
- Never scrape websites in violation of terms, bypass login, CAPTCHA, paywalls or access controls.
- Use official APIs, licensed providers, or user-authorized files.
- Keep API keys and credentials on the backend, never in frontend code or Git.
- Treat customer and shipment data as confidential. Enforce tenant and role separation.
- Build accessible, responsive and performant interfaces. 3D must improve understanding, not become decoration.

## Development workflow

Before coding:
1. Inspect the repository and existing implementation.
2. Summarize requirements and assumptions.
3. Identify data dependencies and API licensing constraints.
4. Propose architecture, database schema, API contracts and UI flows.
5. Identify what can be demonstrated with public data and what requires authorized shipment data.
6. Present a phased implementation plan.

Implement incrementally. Add tests for data normalization, event correlation, risk calculations, route comparison and API failure handling. Do not mark mock data as live data.

## Suggested architecture

- Frontend: React, TypeScript and a maintainable component system.
- Backend: Python with FastAPI, or justify an alternative.
- Database: PostgreSQL with PostGIS when geospatial queries are needed.
- Mapping: MapLibre GL or a comparable map engine.
- 3D: Three.js / React Three Fiber only where a 3D representation adds analytical value.
- Analytics: Python, Pandas and explainable statistical models.
- Background jobs: scheduled ingestion with retries, caching and observability.
- External data: modular provider adapters with a normalized internal schema.

Keep provider-specific code separate from business logic. The platform must continue to work when one provider is unavailable.
