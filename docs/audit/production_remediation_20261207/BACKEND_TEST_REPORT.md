# Backend test report — R0/R1 focused

## Command

```text
venv\Scripts\python.exe -m pytest backend/tests/test_external_actions_containment.py backend/tests/test_isolation.py backend/tests/test_resumes_api.py backend/tests/test_portal_system.py::test_allowlist_blocks_private_and_linkedin backend/tests/test_settings.py backend/tests/test_playwright_runtime.py::test_runtime_stays_off_and_rejects_external_destinations -q --tb=short --junitxml=docs/audit/production_remediation_20261207/evidence/r0_r1_junit.xml
```

## Result

| Metric | Value |
| --- | --- |
| Tests | 50 |
| Passed | 50 |
| Failed | 0 |
| Errors | 0 |
| Log | `evidence/r0_r1_pytest.txt` |
| JUnit | `evidence/r0_r1_junit.xml` |

## Adjacent pack

`test_destination_integration` + `test_job_discovery`: 1 failure in `test_matching_authorization_and_catalogue` (explanation string `"not a guarantee"`) — appears unrelated to R0 gates; tracked for R2 triage.

## Full suite

Not re-run yet this wave (audit baseline: 54 fail / 23 err). Full regression deferred after further DEF triage.
