# Phase 16 — Tenant enforcement

**Hosted staging validation: BLOCKED.** `TENANT_ENFORCEMENT` was not turned on in development or production.

The enforced path is `backend/app/services/tenant_context.py`. It returns immediately when the flag is false. When the flag is on, it resolves the hostname, checks membership, and uses `institutes.id`. A client-supplied institute id is not the tenant key. Domain aliases are hostnames, not tenant ids.

`backend/tests/test_tenant_enforcement.py` turns the flag on inside the test process only. Those tests run as part of the full backend suite. They are not a staging-host proof of custom domains, suspended domains, or proxy headers on a public name.

Host-only cookies, resume ownership checks, and agent assignment rules stay in the existing services. They were not re-proven on a staging hostname because that hostname does not exist.
