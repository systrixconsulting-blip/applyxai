# Phase 15.1 — Mock interview feedback contract

Completion is asynchronous in development and production.

`POST /api/mock-interviews/sessions/{id}/complete` persists a feedback job and then:

- Publishes `applyxai.mock_interview_feedback` when `APP_ENV` is `development` or `production`.
- Returns HTTP 202 with `session` and `feedback` null and the job status `queued` when the broker accepts the task.
- Runs the job in the request session when the broker raises, then returns HTTP 200 with the saved feedback.
- Runs the job in the request session when `MOCK_INTERVIEW_FEEDBACK_INLINE` is true. Tests set that flag. Development and production leave it false.

A queued response is not feedback. The client already polls `GET /api/mock-interviews/feedback-jobs/{job_id}` until `succeeded` or `failed` (`finishMockInterviewAction` in `frontend/src/services/endpoints.ts`). Failure becomes an API error. The report is loaded from the session after success.

`test_feedback_dispatch.py` publishes a fake task in development mode and asserts the job stays `queued`. `test_mock_interviews_api.py::test_full_flow` covers the test-mode inline path. No employer site is involved.
