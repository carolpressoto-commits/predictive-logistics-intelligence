---
name: evidence_and_causal_analysis
description: Use when building root cause analysis, event correlation, delay attribution, responsibility classification, evidence graphs or customer-facing explanations.
---

# Evidence and Causal Analysis Skill

The platform must explain operational events without overstating causality.

## Evidence model

For every event or claim, store:
- Claim.
- Source.
- Source URL or document reference.
- Event timestamp.
- Collection timestamp.
- Geographic coordinates or location.
- Related shipment segment.
- Evidence type.
- Confidence.
- Limitations.

## Relationship classifications

Use:
1. Confirmed fact.
2. Strongly supported contributing factor.
3. Possible contributing factor.
4. Unverified hypothesis.
5. Not relevant.

## Correlation rules

A potential external factor must be evaluated for:
- Geographic overlap.
- Time overlap.
- Operational relevance.
- Source credibility.
- Independent corroboration.
- Mechanism explaining how it could affect the shipment.

Temporal and geographic proximity alone do not establish causation.

Do not claim that extreme heat caused congestion unless a source supports the traffic disruption and the connection to the weather event. Otherwise say that both events occurred in the relevant period and that the causal link is unconfirmed.

## Delay attribution

Allocate delay duration to a cause only when timestamps and event sequence support the calculation. Otherwise provide a range, qualitative contribution or unknown attribution.

## Responsibility

Classify control separately from cause:
- Forwarder-controlled.
- Carrier-controlled.
- Supplier-controlled.
- Port or terminal.
- Road or infrastructure.
- Weather or natural event.
- Regulatory or geopolitical.
- Unknown.

Responsibility must be based on documented scope, handover points, operational actions and contractual context. Never design the system to automatically exonerate the forwarder.

## Customer narrative

Generate:
- Executive summary.
- Timeline.
- Main contributing factors.
- Evidence links.
- Uncertainties.
- Corrective action.
- Preventive action for future shipments.
