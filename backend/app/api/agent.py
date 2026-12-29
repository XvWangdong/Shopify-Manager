from __future__ import annotations

import json
from typing import Any, AsyncIterator, Literal

from fastapi import APIRouter, Body, Depends, Header, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.adapters.agent_runtime import agent_runtime_stub
from app.auth import ActorContext, get_actor
from app.envelope import ok
from app.errors import DomainError

router = APIRouter(prefix="/api/v1/agent", tags=["agent"])


class AgentDirectRunRequest(BaseModel):
    agent: str = "product"
    subgraph: str
    input: dict[str, Any] = {}
    idempotency_key: str | None = None


class AgentResumeRequest(BaseModel):
    decision: Literal["approved", "rejected", "confirmed", "cancelled"] | None = None
    approved: bool | None = None
    interrupt_id: str | None = None
    approval_id: str | None = None
    note: str | None = None
    data: dict[str, Any] | None = None


def _get_run_or_404(run_id: str) -> dict[str, Any]:
    run = agent_runtime_stub.get_run(run_id)
    if run is None:
        raise DomainError("AGENT_RUN_NOT_FOUND", "Agent 运行不存在", 404)
    return run


def _sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _sse_frames(run: dict[str, Any]) -> list[str]:
    run_id = run.get("run_id")
    status = run.get("status")
    frames: list[str] = [
        _sse("run.started", {"run_id": run_id, "status": status}),
    ]
    steps = run.get("steps")
    if steps:
        frames.append(_sse("task.updated", {"run_id": run_id, "steps": steps}))

    interrupt = run.get("interrupt")
    if status == "waiting_approval" and interrupt:
        frames.append(
            _sse(
                "run.interrupted",
                {"run_id": run_id, "status": "waiting_approval", "interrupt": interrupt},
            )
        )
        inner = interrupt.get("value") if isinstance(interrupt, dict) else None
        if isinstance(inner, dict) and inner.get("interrupt_type") == "approval":
            approval_data = dict(inner)
            approval_data.setdefault("run_id", run_id)
            approval_data.setdefault("interrupt_id", interrupt.get("id"))
            frames.append(_sse("approval.requested", approval_data))
    elif status == "succeeded":
        frames.append(
            _sse(
                "run.completed",
                {"run_id": run_id, "status": "succeeded", "output": run.get("output")},
            )
        )
    elif status == "failed":
        frames.append(
            _sse(
                "run.failed",
                {
                    "run_id": run_id,
                    "status": "failed",
                    "error_code": run.get("error_code"),
                    "error_message": run.get("error_message"),
                },
            )
        )
    elif status == "cancelled":
        frames.append(_sse("run.cancelled", {"run_id": run_id, "status": "cancelled"}))

    frames.append(_sse("done", {}))
    return frames


@router.post("/internal/runs")
def post_internal_run(
    request: Request,
    payload: AgentDirectRunRequest,
    actor: ActorContext = Depends(get_actor),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    actor.require("agent:use")
    run = agent_runtime_stub.create_direct_run(
        actor=actor,
        agent=payload.agent,
        subgraph=payload.subgraph,
        input_data=payload.input,
        idempotency_key=payload.idempotency_key or idempotency_key,
    )
    data: dict[str, Any] = {
        "run_id": run.get("run_id"),
        "task_id": run.get("task_id"),
        "status": run.get("status"),
        "poll_url": run.get("poll_url"),
    }
    if run.get("interrupt") is not None:
        data["interrupt"] = run["interrupt"]
    return ok(request, data)


@router.get("/runs/{run_id}")
def get_run(
    request: Request,
    run_id: str,
    actor: ActorContext = Depends(get_actor),
):
    actor.require("agent:use")
    return ok(request, _get_run_or_404(run_id))


@router.post("/runs/{run_id}/actions/resume")
def post_run_resume(
    request: Request,
    run_id: str,
    payload: AgentResumeRequest | None = Body(default=None),
    actor: ActorContext = Depends(get_actor),
):
    actor.require("agent:use")
    payload = payload or AgentResumeRequest()
    if payload.data is not None:
        resume_payload: dict[str, Any] = dict(payload.data)
    else:
        approved = (
            payload.approved
            if payload.approved is not None
            else payload.decision in {"approved", "confirmed"}
        )
        resume_payload = {
            "approved": approved,
            "decision": payload.decision,
            "note": payload.note,
            "approval_id": payload.approval_id,
            "interrupt_id": payload.interrupt_id,
        }
    run = agent_runtime_stub.resume_run(run_id, resume_payload)
    return ok(request, run)


@router.post("/runs/{run_id}/actions/cancel")
def post_run_cancel(
    request: Request,
    run_id: str,
    actor: ActorContext = Depends(get_actor),
):
    actor.require("agent:use")
    run = agent_runtime_stub.cancel_run(run_id)
    return ok(request, run)


@router.get("/runs/{run_id}/events")
async def get_run_events(
    run_id: str,
    actor: ActorContext = Depends(get_actor),
) -> StreamingResponse:
    actor.require("agent:use")
    run = _get_run_or_404(run_id)

    async def event_stream() -> AsyncIterator[str]:
        for frame in _sse_frames(run):
            yield frame

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
