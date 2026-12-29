from __future__ import annotations

import threading
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.agent.graph import (
    actor_to_state,
    extract_interrupts,
    get_product_graph,
    resume_value,
)
from app.auth import ActorContext
from app.errors import DomainError


class AgentRuntimeStub:
    """In-process LangGraph runtime.

    Executes the compiled Product Agent graph (main graph + 5 subgraphs) with an
    in-memory LangGraph checkpointer and supports interrupt/resume for human
    confirmation and approval gates. Production replaces the local runner with
    the agent-runtime deployment unit (Celery + Postgres Checkpointer + SSE).
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.runs: dict[str, dict[str, Any]] = {}
        self.idempotency: dict[str, str] = {}

    def _apply_result(self, run: dict[str, Any], final_state: dict[str, Any]) -> dict[str, Any]:
        interrupts = extract_interrupts(final_state)
        if interrupts:
            run["status"] = "waiting_approval"
            run["interrupt"] = interrupts[0]
            run["output"] = final_state.get("result")
        else:
            run["status"] = "succeeded"
            run["interrupt"] = None
            run["output"] = final_state.get("result")
        if isinstance(final_state.get("steps"), list):
            run["steps"] = list(final_state.get("steps") or [])
        return dict(run)

    def create_direct_run(
        self,
        *,
        actor: ActorContext,
        agent: str,
        subgraph: str,
        input_data: dict[str, Any],
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        if agent != "product":
            raise DomainError("AGENT_NOT_FOUND", f"未知 Agent: {agent}", 404)

        key = idempotency_key or f"{agent}:{subgraph}:{uuid4().hex}"
        with self._lock:
            existing_run_id = self.idempotency.get(key)
            if existing_run_id is not None and existing_run_id in self.runs:
                return dict(self.runs[existing_run_id])

            run_id = str(uuid4())
            task_id = str(uuid4())
            run: dict[str, Any] = {
                "run_id": run_id,
                "task_id": task_id,
                "status": "running",
                "agent": agent,
                "subgraph": subgraph,
                "idempotency_key": key,
                "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "poll_url": f"/api/v1/agent/runs/{run_id}",
                "output": None,
                "interrupt": None,
                "error_code": None,
                "error_message": None,
            }
            self.runs[run_id] = run
            self.idempotency[key] = run_id

        payload = dict(input_data or {})
        initial_state = {
            "run_id": run_id,
            "conversation_id": f"direct:{run_id}",
            "actor": actor_to_state(actor),
            "params": {
                **payload,
                "subgraph": subgraph,
                "idempotency_key": key,
                "payload": payload,
            },
            "refs": {},
            "steps": [],
        }
        graph = get_product_graph()
        config = {"configurable": {"thread_id": run_id}}
        try:
            final_state = graph.invoke(initial_state, config=config)
        except DomainError as exc:
            with self._lock:
                run["status"] = "failed"
                run["error_code"] = exc.code
                run["error_message"] = exc.message
            raise
        except Exception as exc:  # noqa: BLE001
            with self._lock:
                run["status"] = "failed"
                run["error_code"] = "AGENT_RUN_FAILED"
                run["error_message"] = str(exc)
            raise DomainError("AGENT_RUN_FAILED", f"Agent 运行失败: {exc}", 503) from exc
        with self._lock:
            return self._apply_result(run, final_state)

    def resume_run(self, run_id: str, resume_data: Any) -> dict[str, Any]:
        with self._lock:
            run = self.runs.get(run_id)
            if run is None:
                raise DomainError("AGENT_RUN_NOT_FOUND", "Agent 运行不存在", 404)
            if run.get("status") != "waiting_approval":
                raise DomainError("AGENT_RUN_INVALID_STATE", "当前运行不在等待确认/审批状态", 422)
            run["status"] = "running"

        graph = get_product_graph()
        config = {"configurable": {"thread_id": run_id}}
        try:
            final_state = graph.invoke(resume_value(resume_data), config=config)
        except DomainError as exc:
            with self._lock:
                run["status"] = "failed"
                run["error_code"] = exc.code
                run["error_message"] = exc.message
            raise
        except Exception as exc:  # noqa: BLE001
            with self._lock:
                run["status"] = "failed"
                run["error_code"] = "AGENT_RUN_FAILED"
                run["error_message"] = str(exc)
            raise DomainError("AGENT_RUN_FAILED", f"Agent 恢复失败: {exc}", 503) from exc
        with self._lock:
            return self._apply_result(run, final_state)

    def cancel_run(self, run_id: str) -> dict[str, Any]:
        with self._lock:
            run = self.runs.get(run_id)
            if run is None:
                raise DomainError("AGENT_RUN_NOT_FOUND", "Agent 运行不存在", 404)
            if run.get("status") in {"succeeded", "failed", "cancelled"}:
                return dict(run)
            run["status"] = "cancelled"
            run["error_code"] = "AGENT_RUN_CANCELLED"
            run["error_message"] = "运行已取消"
            return dict(run)

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with self._lock:
            run = self.runs.get(run_id)
            return dict(run) if run is not None else None

    def reset(self) -> None:
        with self._lock:
            self.runs.clear()
            self.idempotency.clear()


agent_runtime_stub = AgentRuntimeStub()
