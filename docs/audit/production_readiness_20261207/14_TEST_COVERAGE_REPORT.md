# Test coverage report — PR-20261207

## Executed coverage (counts, not line-%)

| Suite | Collected/run | Passed | Failed | Errors | Skipped |
|-------|--------------:|-------:|-------:|-------:|--------:|
| Backend full (excl. playwright_runtime) | 1058 | 979 | 54 | 23 | 2 |
| Backend core bundle | ~(120+) | majority | 16 listed | — | — |
| Frontend Vitest | 244 | 236 | 8 | 0 | 0 |

Line/branch coverage (`pytest-cov` / Istanbul) **was not generated** in this audit. Do not invent %.

## Gaps

- Playwright UI e2e smoke **not run**
- Root `tests/` automation suite **not run**
- Postgres migration matrix **blocked**
- Load / chaos **blocked**
- Dedicated security fuzz / OWASP ZAP **not run**
- AI workforce tests **N/A (missing product)**
