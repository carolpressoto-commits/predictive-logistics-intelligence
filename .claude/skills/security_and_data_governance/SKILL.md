---
name: security_and_data_governance
description: Use when handling customer shipment data, API credentials, authentication, tenant separation, file uploads, audit logs, privacy or production deployment.
---

# Security and Data Governance Skill

Treat shipment identifiers, supplier addresses, cargo details, customer names, rates and operational records as confidential business data.

## Mandatory controls

- Backend-only secret storage.
- Environment variables or managed secrets.
- No secrets in Git history.
- Authentication and role-based authorization.
- Tenant-level data separation.
- Server-side authorization on every sensitive endpoint.
- Audit logs for lookup, import, update and export.
- Encryption in transit.
- Appropriate encryption at rest.
- Input validation and file scanning.
- Rate limiting and abuse protection.
- Data retention and deletion policies.
- Least-privilege access.

## External data governance

Verify API terms, commercial usage rights, attribution, storage and redistribution conditions.

Do not assume that public availability means unrestricted commercial reuse.

## Demo and development

Use synthetic data until real company data is authorized.

Clearly label synthetic, sample, cached, stale and live data.

Prepare the application for LGPD and internal company security review. Do not claim compliance certification without formal assessment.
