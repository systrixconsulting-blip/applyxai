"""Mock interview completion stays queued when a broker accepts the task."""

import uuid
from types import SimpleNamespace

from backend.app.core.config import settings
from backend.app.services.mock_interview_feedback_jobs import dispatch_feedback_job


def test_development_queue_does_not_fabricate_feedback(db, monkeypatch):
    monkeypatch.setattr(settings, "MOCK_INTERVIEW_FEEDBACK_INLINE", False)
    published = []

    def delay(job_id):
        published.append(job_id)

    from backend.app import worker

    monkeypatch.setattr(worker.run_mock_interview_feedback_job, "delay", delay)
    job = SimpleNamespace(id=uuid.uuid4(), status="queued")
    result = dispatch_feedback_job(db, job)
    assert published == [str(job.id)]
    assert result.status == "queued"
