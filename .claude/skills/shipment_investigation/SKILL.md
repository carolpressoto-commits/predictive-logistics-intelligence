---
name: shipment_investigation
description: Use when building or changing HBL/MBL lookup, tracking ingestion, shipment reconstruction, milestone timelines, delay analysis or customer shipment investigation.
---

# Shipment Investigation Skill

Build an evidence-based shipment investigation workflow.

## Workflow

1. Accept HBL, MBL, container number or internal shipment identifier, according to provider capabilities.
2. Search only authorized tracking sources.
3. Record the provider, query time, response time and source identifier.
4. Normalize milestones into a common event model.
5. Reconstruct planned and actual movement.
6. Identify the segment where delay accumulated.
7. Compare planned ETA, revised ETA and actual arrival.
8. Show missing or conflicting milestones.
9. Link relevant external conditions only when location and time overlap.
10. Produce a clear customer-facing narrative with source references.

## Required output

Shipment overview:
- Identifier.
- Origin and destination.
- Mode.
- Carrier or service.
- Planned milestones.
- Actual milestones.
- Current status.
- ETA variance.

Journey:
- Ordered route segments.
- Planned and actual dates.
- Transshipment points.
- Delay accumulation.

Investigation:
- Confirmed facts.
- Supported contributing factors.
- Possible contributing factors.
- Unknowns.
- Evidence references.

Customer output:
- What happened.
- Where the delay accumulated.
- What evidence supports the explanation.
- What can be improved next time.

Never infer that a tracking provider can retrieve every HBL or MBL. Provider coverage varies. Never fabricate events when a lookup fails.
