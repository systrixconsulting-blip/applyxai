# Phase 15.1 — Worker failure injection

Redis is listening on `127.0.0.1:6379`. That is the developer instance. It was not stopped, flushed, or pointed at a disposable broker. A live Redis or database kill against a running worker is **BLOCKED**.

What was tested:

- `MOCK_INTERVIEW_FEEDBACK_INLINE` runs mock-interview feedback in the test session, so a queued broker task cannot complete against the wrong database.
- A development-mode dispatch whose `delay` accepts the id leaves the job `queued` and does not write feedback.
- Existing execution tests still reject confirmation from an expired lease, a second claim, and a cancellation after navigation. Those tests passed with the rest of the suite when the suite exit code is 0.
- A PostgreSQL statement that slept past `statement_timeout` was cancelled and the next statement on that connection succeeded after rollback. That does not by itself prove a browser worker crash.

No execution was marked `submitted`. The local mock destination was the only browser target in the capacity run. No employer site was opened.
