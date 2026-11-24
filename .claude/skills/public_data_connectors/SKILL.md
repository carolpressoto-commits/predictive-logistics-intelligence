---
name: public_data_connectors
description: Use when researching, implementing, testing or maintaining public and licensed data integrations for tracking, vessel AIS, schedules, road traffic, weather, port conditions, news or trade data.
---

# Public Data Connectors Skill

Build independent, testable provider adapters.

## Provider research checklist

Before coding any connector, verify:
- Official documentation.
- Actual endpoint and response schema.
- Authentication requirements.
- Rate limits.
- Geographic coverage.
- Update frequency.
- Historical data availability.
- Commercial-use license.
- Attribution requirements.
- Pricing and trial restrictions.
- Data retention restrictions.

## Connector design

Each adapter must expose:
- Provider name.
- Supported capabilities.
- Coverage limitations.
- Authentication status.
- Health status.
- Last successful retrieval.
- Data freshness.
- Normalized output.
- Error details.

Keep raw payloads for audit when permitted. Normalize them into internal domain objects.

Implement:
- Timeouts.
- Retries with backoff.
- Rate limiting.
- Caching.
- Deduplication.
- Schema validation.
- Circuit breaker or graceful degradation.
- Mock provider for automated tests.

Never:
- Invent API endpoints.
- Put secrets in browser code.
- Commit credentials.
- Bypass login, CAPTCHA, paywalls or access controls.
- Scrape against provider terms.
- Present stale data as live.

When a source is unavailable, show that limitation clearly and keep other modules functional.
