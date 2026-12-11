# Portal capability matrix (evidence-based)

**Live certification:** DEFERRED  
**Mock certification:** internal mock portals only

## Mock / internal

| Portal key | Account required | Guest | Existing reuse | Verification | Adapter | Mock cert | Live cert |
| --- | --- | --- | --- | --- | --- | --- | --- |
| mock.applyxai.test | yes | no | no | email OTP mock | mock_adapter | YES | NO |
| mock-ats.applyxai.test | yes | no | no | OTP + CAPTCHA handoff | mock_adapter | YES | NO |
| mock-guest.applyxai.test | no | yes | n/a | none | mock_adapter | YES | NO |
| mock-existing.applyxai.test | reuse | no | yes | none | mock_adapter | YES | NO |

## External destinations (not classified functional)

| Destination | Account | Guest | Existing adapter | Live |
| --- | --- | --- | --- | --- |
| Workday | usually | rare | partial_existing | DEFERRED |
| SAP SuccessFactors | usually | rare | none | DEFERRED |
| Oracle Recruiting | usually | rare | none | DEFERRED |
| Taleo | usually | rare | none | DEFERRED |
| Greenhouse | sometimes | common | partial_existing | DEFERRED |
| Lever | sometimes | common | partial_existing | DEFERRED |
| SmartRecruiters | sometimes | varies | none | DEFERRED |
| LinkedIn | yes | no | existing_destination | DEFERRED |
| Naukri | yes | no | existing_destination | DEFERRED |
| Indeed | sometimes | varies | partial_existing | DEFERRED |
| Custom career pages | varies | varies | case_by_case | DEFERRED |

Unsupported or untested portals must not be advertised as functional.
