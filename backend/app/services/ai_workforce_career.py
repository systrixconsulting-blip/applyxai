"""Career Manager + Career Analyst (MP-S5.11–12)."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models.ai_workforce import AiConversation, AiMessage, AiTask, AiWorkflow
from backend.app.models.user import User
from backend.app.services import ai_workforce_engine as engine
from backend.app.services import ai_workforce_memory as memory
from backend.app.services import ai_workforce_provider as provider
from backend.app.services.ai_workforce_registry import assert_workforce_enabled, ensure_registry


def ensure_conversation(db: Session, *, candidate_user_id: uuid.UUID, workflow_id: uuid.UUID | None = None) -> AiConversation:
    assert_workforce_enabled()
    row = db.scalar(
        select(AiConversation).where(
            AiConversation.candidate_user_id == candidate_user_id,
            AiConversation.status == "open",
        )
    )
    if row:
        if workflow_id and row.workflow_id is None:
            row.workflow_id = workflow_id
            db.flush()
        return row
    row = AiConversation(candidate_user_id=candidate_user_id, workflow_id=workflow_id, title="Career Analyst")
    db.add(row)
    db.flush()
    return row


def _post_analyst(db: Session, *, conversation: AiConversation, body: str, structured: dict | None = None) -> AiMessage:
    msg = AiMessage(
        conversation_id=conversation.id,
        candidate_user_id=conversation.candidate_user_id,
        sender="career_analyst",
        body=body,
        structured_json=structured or {},
    )
    db.add(msg)
    db.flush()
    return msg


def _post_candidate(db: Session, *, conversation: AiConversation, body: str) -> AiMessage:
    msg = AiMessage(
        conversation_id=conversation.id,
        candidate_user_id=conversation.candidate_user_id,
        sender="candidate",
        body=body,
        structured_json={},
    )
    db.add(msg)
    db.flush()
    return msg


def analyst_handle_objective(
    db: Session,
    *,
    user: User,
    objective_text: str,
) -> dict:
    """Career Analyst clarifies/stores objective and asks Career Manager to plan (mock provider)."""
    assert_workforce_enabled()
    goal = memory.create_goal(
        db,
        candidate_user_id=user.id,
        title=(objective_text or "Career objective")[:120],
        summary=objective_text,
        structured={"raw": objective_text},
    )
    memory.upsert_memory(
        db,
        candidate_user_id=user.id,
        memory_key="primary_objective",
        memory_kind="preference",
        value={"text": objective_text, "goal_id": str(goal.id)},
        provenance="candidate",
    )
    conversation = ensure_conversation(db, candidate_user_id=user.id)
    _post_candidate(db, conversation=conversation, body=objective_text)
    resp = provider.complete_structured(
        db,
        provider.ProviderRequest(
            task_key="career_analyst_chat",
            messages=[{"role": "user", "content": objective_text}],
            response_schema={"required": ["reply"], "properties": {"reply": {"type": "string"}}},
            candidate_user_id=user.id,
        ),
    )
    _post_analyst(db, conversation=conversation, body=str(resp.content.get("reply") or ""), structured={"provider_mode": resp.mode.value})

    plan_resp = provider.complete_structured(
        db,
        provider.ProviderRequest(
            task_key="career_manager_plan",
            messages=[{"role": "user", "content": objective_text}],
            response_schema={
                "required": ["tasks", "target_titles"],
                "properties": {
                    "tasks": {"type": "array"},
                    "target_titles": {"type": "array"},
                },
            },
            candidate_user_id=user.id,
        ),
    )
    workflow = career_manager_create_workflow(
        db,
        candidate_user_id=user.id,
        goal_summary=objective_text,
        plan=plan_resp.content,
    )
    conversation.workflow_id = workflow.id
    db.flush()
    _post_analyst(
        db,
        conversation=conversation,
        body=(
            f"I created workflow {workflow.id} with a validated mock plan for titles "
            f"{', '.join(plan_resp.content.get('target_titles') or [])}. "
            "I will only report verified task outcomes."
        ),
        structured={"workflow_id": str(workflow.id), "plan": plan_resp.content},
    )
    return {
        "goal_id": str(goal.id),
        "conversation_id": str(conversation.id),
        "workflow_id": str(workflow.id),
        "plan": plan_resp.content,
    }


def career_manager_create_workflow(
    db: Session,
    *,
    candidate_user_id: uuid.UUID,
    goal_summary: str,
    plan: dict,
) -> AiWorkflow:
    """Materialize plan tasks with dependencies — schemas/tools only, no arbitrary code."""
    ensure_registry(db)
    allowed_workers = {w.worker_key for w in ensure_registry(db)}
    tasks_spec = plan.get("tasks") or []
    for item in tasks_spec:
        if item.get("worker_key") not in allowed_workers:
            raise AppError("INVALID_PLAN", f"Plan references unknown worker {item.get('worker_key')}.", 400)

    workflow = engine.create_workflow(
        db,
        candidate_user_id=candidate_user_id,
        goal_summary=goal_summary,
        plan_json=plan,
        template_key="mock_vertical_v1",
    )
    created: list[AiTask] = []
    prev: AiTask | None = None
    for idx, item in enumerate(tasks_spec):
        task = engine.create_task(
            db,
            workflow=workflow,
            worker_key=item["worker_key"],
            task_type=item.get("task_type") or item["worker_key"],
            idempotency_key=f"{workflow.id}:{idx}:{item['worker_key']}:{item.get('task_type')}",
            input_json={"plan_index": idx, "target_titles": plan.get("target_titles") or []},
            priority=10 + idx,
            initial_status="CREATED",
        )
        if prev is not None:
            kind = "quality_gate" if prev.task_type.startswith("qc_") else "required"
            engine.add_dependency(db, task=task, depends_on=prev, kind=kind)
        created.append(task)
        prev = task
    engine.enqueue_ready(db, workflow.id)
    return workflow


def analyst_report_verified(db: Session, *, candidate_user_id: uuid.UUID, workflow_id: uuid.UUID) -> AiMessage:
    conversation = ensure_conversation(db, candidate_user_id=candidate_user_id, workflow_id=workflow_id)
    tasks = db.scalars(select(AiTask).where(AiTask.workflow_id == workflow_id).order_by(AiTask.created_at.asc())).all()
    lines = []
    for t in tasks:
        worker = None
        from backend.app.models.ai_workforce import AiWorker

        worker = db.get(AiWorker, t.worker_id)
        lines.append(f"- {worker.display_name if worker else t.task_type}: {t.status}")
    body = "Verified workflow status:\n" + "\n".join(lines)
    return _post_analyst(db, conversation=conversation, body=body, structured={"workflow_id": str(workflow_id)})
