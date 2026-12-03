# Phase 15 — Security review

Safe review of the existing application. No request was sent to an employer site. No exploit was run against a third party. Live Nginx and DNS were not changed.

| ID | Severity | Component | Evidence | Remediation in this phase | Retest | Residual risk |
| --- | --- | --- | --- | --- | --- | --- |
| P15-01 | P1 | Production startup | Settings now reject SQLite, wildcard CORS, memory Redis, and SQL echo. Runtime probe refuses an unreachable database. | Implemented. `test_production_readiness.py` passed. | Passed | A production host was not started. |
| P15-02 | P1 | TLS edge | Prepared Nginx and HSTS exist. No live handshake. | Documented as blocked. HSTS was not weakened. | Not run | Certificates and proxy headers are unproven on the public host. |
| P15-03 | P1 | Malware scanning | `CLAMAV_HOST` empty. Diagnostic forces `malware_scanning_operational` false. | Reported honestly. | Diagnostic test checks the flag is false. | Uploads are not scanned by an operational daemon. |
| P15-04 | P2 | Statement timeout | Engine has `pool_pre_ping` only. | Documented. No silent timeout change. | Not applicable | A long query can hold a connection. |
| P15-05 | P1 | Encryption loss | Previous-key decrypt added. Dev key not rotated. | Round-trip test passed. | Passed | A lost key still cannot decrypt old ciphertext. |
| P15-06 | P1 | Tenant flag | `TENANT_ENFORCEMENT` remains false. Isolation tests stay in the suite. | Flag not enabled. | See regression audit. | Global enforcement is still off. |
| P15-07 | P2 | IDOR on resumes | Download uses `get_resume` for the current user. | No code change. Existing resume tests are in the full suite. | See regression audit. | Authorization bugs outside the covered tests are not ruled out by a full penetration test. |
| P15-08 | P1 | Employer submission | Adapters for non-mock methods raise `DESTINATION_BLOCKED`. Orchestrator does not set `submitted` from page content. Flags false. | Preserved. | Existing execution tests. | A future flag change could open a path. This phase did not flip any flag. |

Authentication cookies stay `HttpOnly` for access and refresh. CSRF remains required when an auth cookie is present. Production rejects insecure cookies. Dependency vulnerability scanning with an external advisory feed was not run in this phase.
