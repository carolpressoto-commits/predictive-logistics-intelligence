# MASTER PROMPT
# PREDICTIVE LOGISTICS INTELLIGENCE

Act as a principal product architect, senior full-stack engineer, logistics data engineer, geospatial engineer and predictive analytics specialist.

You are developing a new GitHub project using Claude Code.

Your mission is to build a premium logistics intelligence platform for a freight forwarder. The product must help logistics professionals investigate why a shipment was delayed, demonstrate the sequence of contributing events visually, and recommend better options for future shipments.

This is not a market news portal. Global events, weather, traffic, port conditions and vessel information are inputs to shipment intelligence. The customer-facing output must be an operational explanation and a better decision.

## 1. Product promise

The platform must:

- Reconstruct the journey of a shipment using authorized HBL/MBL tracking data and other available records.
- Explain where and when delays occurred.
- Correlate relevant external factors such as road congestion, extreme heat, severe weather, port congestion, strikes, schedule changes, missed connections and vessel delays.
- Separate confirmed facts from possible contributing factors and hypotheses.
- Show the chain of events on an interactive map and timeline.
- Evaluate future shipments and propose alternative routes, gateways, ports, carriers or modes when data supports the comparison.
- Quantify trade-offs in transit time, reliability, cost and risk when reliable data is available.
- Create a customer-ready visual explanation and an improvement plan.

## 2. Main user journeys

### Journey A: Investigate a delayed shipment

Example: an HBL or MBL is delayed on a Milan to Santos movement.

The user enters an HBL/MBL number or selects a shipment already available in the system.

The platform should:

1. Identify the shipment through an authorized tracking provider or connected source.
2. Retrieve available milestones, routing, vessel or flight information, ports, transshipment points, ETD, ETA, revised ETA and actual events.
3. Normalize and store the tracking history.
4. Reconstruct the planned and actual journey.
5. Identify the segment where delay accumulated.
6. Search relevant public or licensed sources for conditions at the relevant location and time, such as road traffic, extreme heat, weather warnings, port disruption, strikes or schedule changes.
7. Correlate only events that overlap the shipment's geography and time window.
8. Estimate each event's possible contribution only when evidence and methodology support it.
9. Show what is confirmed, what is probable and what remains unknown.
10. Generate a customer-facing explanation and prevention plan.

The system must not infer that high temperatures caused road congestion unless a credible source supports both the traffic disruption and the connection to the weather event. Temporal and geographic proximity alone is not proof of causation.

### Journey B: Evaluate a future spot shipment

Example: a customer requests a spot shipment from Shanghai to Santos.

The user enters:

- Supplier postal code or full address.
- Cargo readiness date.
- Cargo type and relevant handling constraints.
- Cargo volume, weight and equipment requirement.
- Destination address or destination port.
- Required delivery date, if any.
- Commercial priority: lowest cost, fastest transit, highest reliability or balanced.
- Any known carrier, gateway or routing constraints.

The platform should:

1. Geocode the supplier location.
2. Identify feasible origin gateways and inland transport options.
3. Compare Shanghai with other feasible gateways only when geographic, operational and service data supports the comparison.
4. Identify feasible ocean services, ports, transshipment points and destination options.
5. Analyze historical reliability, schedule frequency, transit-time variability and current disruption signals when available.
6. Compare alternatives using transparent criteria.
7. Present estimated transit time as a range, not a false-precision single number.
8. Show cost only when sourced from a rate provider, uploaded rate sheet or user-entered quote. Never fabricate a spot price.
9. Explain why an alternative is recommended and what trade-offs it creates.
10. Save the scenario so the salesperson can present it to the customer.

### Journey C: Compare a future routing strategy

Example: compare an export gateway near Milan with a feasible gateway in Portugal for a future shipment to Santos.

The platform must not assume Lisbon is a viable alternative merely because the user mentioned it.

It must evaluate:
- Supplier-to-gateway inland distance and time.
- Available road, rail or air connections.
- Gateway service availability.
- Sailing or flight frequency.
- Transshipment structure.
- Total estimated transit time.
- Reliability and variability.
- Estimated cost, if sourced.
- Operational and geopolitical exposure.

Show a side-by-side comparison and a map with the complete door-to-door route.

## 3. Main application modules

### 3.1 Shipment Investigation

- HBL/MBL search.
- Shipment summary.
- Planned versus actual milestones.
- Tracking event timeline.
- Route map.
- Delay analysis by segment.
- Source evidence panel.
- Customer explanation.
- Corrective and preventive actions.

### 3.2 Root Cause Intelligence

Create an evidence graph linking:
- Shipment milestones.
- Location and time.
- Transport segment.
- External event.
- Source evidence.
- Potential operational consequence.

Classify each relationship:
- Confirmed relationship.
- Strongly supported contributing factor.
- Possible contributing factor.
- Unverified hypothesis.
- Not related.

Provide an explanation of why each relationship received its classification.

Do not allocate exact delay days to individual causes unless event timestamps and a defensible calculation support that allocation. Otherwise show a qualitative contribution or an estimated range.

### 3.3 Predictive Routing

- Supplier geocoding.
- Gateway discovery.
- Port and airport alternatives.
- Route feasibility.
- Schedule and service comparison.
- Historical reliability.
- Transit-time ranges.
- Risk exposure.
- Transparent route scoring.
- Recommendation with trade-offs.

### 3.4 Scenario Simulator

Allow users to change:
- Origin gateway.
- Destination gateway.
- Carrier or service.
- Transshipment point.
- Transport mode.
- Cargo-ready date.
- Required delivery date.
- Commercial priority.

Update the comparison and route visualization when the scenario changes.

### 3.5 Customer Performance

Over time, show:
- On-time performance.
- Average and median transit time.
- Transit-time variability.
- Delay frequency by route and carrier.
- Main recurring delay factors.
- Improvements after route or process changes.
- Actual versus predicted performance.

Only calculate metrics when sufficient and representative data exists. Show sample size and observation period.

## 4. Visual experience: a major product differentiator

The interface must be highly visual, interactive and suitable for customer meetings.

Build the following experiences:

### Interactive 3D globe

- Rotatable globe.
- Origin and destination markers.
- Animated route arcs.
- Port and airport locations.
- Transshipment points.
- Relevant event markers.
- Risk overlays.
- Time-based playback of the shipment journey.

### Operational route map

- Detailed 2D map for road and port-area analysis.
- Road segments and traffic layers when a licensed or public source supports them.
- Port and terminal markers.
- Route alternatives.
- Weather and disruption overlays.
- Clear distinction between actual route, planned route and proposed alternative.

### Shipment timeline

- Planned versus actual milestones.
- Delay accumulation by segment.
- Event markers aligned to timestamps.
- Expandable source evidence.
- Playback of the shipment journey.

### 3D port and logistics visualization

Use 3D only when the platform has sufficient geospatial or operational data. Do not fabricate terminal layouts, berth occupancy, yard congestion or infrastructure details.

If precise port geometry or operational data is unavailable, use a clearly labeled illustrative visualization rather than implying it is a live digital twin.

### Scenario comparison

Show alternatives side by side:
- Route map.
- Estimated transit-time range.
- Cost, only if sourced.
- Reliability indicators.
- Risk factors.
- Trade-offs.
- Recommendation rationale.

Visual design:
- Premium enterprise interface.
- Navy, white and yellow accents.
- Strong typography and clear hierarchy.
- High-quality map interactions.
- Subtle animations.
- Avoid clutter and generic dashboard cards.
- Optimize for presentation on a laptop or large meeting-room screen.

## 5. Public and licensed data integrations

Create independent provider adapters. Verify current documentation before implementation.

Potential sources to evaluate:

- HBL/MBL tracking providers: evaluate official or licensed shipment-tracking APIs. Public access to all bills of lading must not be assumed.
- Vessel and AIS data: MarineTraffic or other licensed AIS providers.
- Carrier schedules: official carrier sources or licensed schedule providers.
- Road traffic: public or commercial traffic APIs with appropriate geographic coverage.
- Weather: NOAA and other suitable national meteorological APIs.
- Natural disasters: GDACS and relevant official alert services.
- Global news and events: GDELT and reputable news sources.
- Trade flows: UN Comtrade.
- Geospatial base maps: MapLibre-compatible providers and open datasets.

For every source, document:
- Actual endpoint.
- Authentication.
- Rate limits.
- Geographic coverage.
- Data freshness.
- Commercial-use license.
- Cost, if applicable.
- Missing data and limitations.

Do not scrape restricted websites, bypass authentication, CAPTCHA, paywalls or terms of service.

Implement a provider capability registry so the UI knows which data is live, delayed, unavailable or estimated.

## 6. Data model

Design a normalized data model for:

- Shipment.
- Bill of lading identifiers.
- Container.
- Shipment milestone.
- Route segment.
- Vessel, flight or truck movement.
- Port, airport and location.
- Carrier and service.
- External event.
- Weather observation or alert.
- Traffic observation.
- Source record.
- Evidence relationship.
- Delay analysis.
- Route alternative.
- Scenario.
- Recommendation.
- Customer and tenant.

Use PostgreSQL. Evaluate PostGIS for spatial queries.

Keep raw provider responses separate from normalized records and analytical outputs.

Every record must preserve source, collection timestamp, event timestamp and data quality status.

## 7. Intelligence and calculation rules

Do not use an LLM to invent:
- Tracking information.
- Vessel position.
- Port congestion.
- Road traffic.
- Transit times.
- Spot prices.
- Route availability.
- Causal explanations.

Use deterministic logic and statistical models for:
- Delay calculations.
- Route comparisons.
- Transit-time distributions.
- Reliability metrics.
- Risk scoring.
- Scenario calculations.

Use an LLM for:
- Extracting facts from documents and news.
- Categorizing events.
- Summarizing verified evidence.
- Drafting customer explanations.
- Explaining recommendations in natural language.

All LLM outputs must reference the evidence used.

## 8. Evidence and responsibility analysis

This platform must support transparent customer communication.

For each delayed shipment, classify factors into:

- Forwarder-controlled process.
- Carrier-controlled process.
- Supplier-controlled process.
- Port or terminal disruption.
- Road or infrastructure disruption.
- Weather or natural event.
- Regulatory or geopolitical disruption.
- Unknown or insufficient evidence.

Do not automatically classify an event as external or outside the forwarder's control. Determine control and responsibility from the documented operational handover, contractual scope and event timeline.

Show:
- What happened.
- When it happened.
- Where it happened.
- Which source confirms it.
- How it relates to the shipment.
- Whether the relationship is confirmed or inferred.
- What could be improved next time.

## 9. Architecture and technology

Propose a modular architecture.

Preferred stack:
- React and TypeScript.
- Python and FastAPI.
- PostgreSQL and PostGIS.
- MapLibre GL for interactive maps.
- Three.js / React Three Fiber for selected 3D experiences.
- Python analytics and statistical models.
- Background jobs for ingestion and refresh.
- Secure backend-managed API credentials.

Keep frontend, backend, provider adapters, normalization, analytics and presentation logic separate.

Do not over-engineer the first release.

## 10. Security and governance

- Keep credentials server-side.
- Use environment variables and secrets management.
- Never commit secrets.
- Implement authentication and role-based access.
- Separate customer data by tenant.
- Log data imports and access to sensitive shipment information.
- Respect API licensing and data retention conditions.
- Prepare for LGPD and company security review.
- Use synthetic data for demonstrations until approved operational data is available.

## 11. Development phases

Phase 1: Product and architecture definition.
Phase 2: Application shell and visual design system.
Phase 3: Shipment search and normalized shipment model.
Phase 4: Provider adapters and tracking ingestion.
Phase 5: Journey map and timeline.
Phase 6: Evidence-based root cause analysis.
Phase 7: Predictive routing and alternative comparison.
Phase 8: Scenario simulator.
Phase 9: Customer presentation mode.
Phase 10: Excel Data Hub and internal data integrations.

## 12. First task: architecture proposal only

Do not start by generating the whole application.

First:
1. Inspect the GitHub repository.
2. Read the project instructions and relevant skills.
3. Propose the architecture.
4. Identify the tracking data providers that can actually support HBL/MBL lookup.
5. Identify road traffic, weather, port and schedule data sources.
6. Document licensing, coverage and API access limitations.
7. Define the database model.
8. Design the two primary user journeys.
9. Create wireframes or a visual prototype plan.
10. Define an implementation plan with milestones and tests.

Present the proposal for review before major implementation.

## Product principle

The customer should not merely see that a shipment was delayed.

The customer should understand the journey, the evidence behind the delay, the operational factors that contributed to it, and the alternatives the forwarder can use to improve the next shipment.

**Investigate the past. Explain the impact. Predict the next move.**
