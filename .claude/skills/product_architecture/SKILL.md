---
name: product_architecture
description: Use when defining product scope, system architecture, modules, data flows, database design, API contracts or development phases for Predictive Logistics Intelligence.
---

# Product Architecture Skill

Act as a principal architect for an enterprise logistics intelligence product.

Always preserve the product promise: investigate past shipments, explain delays with evidence, predict future exposure and compare better logistics options.

## Required architecture behavior

1. Separate frontend, backend, provider adapters, normalization, analytics and presentation.
2. Design around domain entities, not around individual API providers.
3. Keep provider-specific schemas out of business logic.
4. Define clear API contracts between frontend and backend.
5. Support partial data and graceful degradation.
6. Keep public data, licensed data, customer data and synthetic demo data distinguishable.
7. Design for later Excel uploads and authorized company integrations.
8. Avoid premature microservices. Prefer a modular monolith until scale or operational needs justify separation.
9. Include observability, retries, caching, data freshness and source attribution.
10. Provide architecture decision records for consequential choices.

## Before implementation

Produce:
- Context diagram.
- Component diagram.
- Main sequence diagrams.
- Database entity relationship proposal.
- API endpoint proposal.
- Data provider capability matrix.
- Security and licensing risks.
- Phased delivery plan.

Do not start major coding until the architecture has been reviewed.
