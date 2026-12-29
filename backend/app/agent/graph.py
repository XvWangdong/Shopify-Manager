from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from app.adapters import llm as llm_adapter  # noqa: F401  (keeps adapter import explicit for patchability)
from app.auth import ActorContext
from app.database import SessionLocal
from app.errors import DomainError
from app.models import Candidate, DueDiligence
from app.schemas import CrawlConfirmRequest
from app.services import crawl as crawl_service
from app.agent import subgraphs as subgraph_ops
from app.agent.checkpoint import build_checkpointer
from app.tools.context import ToolContext
from app.tools.registry import invoke_tool

SUPPORTED_SUBGRAPHS = ("discovery", "due_diligence", "content_draft", "asset_generation", "listing_publish")


class ProductFlowState(TypedDict, total=False):
    run_id: str
    conversation_id: str
    actor: dict[str, Any]
    page: str | None
    chips: list[dict[str, Any]]
    goal: str
    params: dict[str, Any]
    refs: dict[str, str]
    task: dict[str, Any] | None
    approval: dict[str, Any] | None
    interrupt: dict[str, Any] | None
    steps: Annotated[list[dict[str, Any]], operator.add]
    result: dict[str, Any] | None
    error: dict[str, Any] | None


_META_PARAM_KEYS = {"subgraph", "payload", "idempotency_key", "thread_id"}


def actor_to_state(actor: ActorContext) -> dict[str, Any]:
    return {
        "user_id": actor.user_id,
        "roles": sorted(actor.roles),
        "site_ids": sorted(actor.site_ids) if actor.site_ids is not None else None,
        "permissions": sorted(actor.permissions),
        "source": actor.source,
        "request_id": actor.request_id,
        "trace_id": actor.trace_id,
        "agent_run_id": actor.agent_run_id,
    }


def actor_from_state(state: ProductFlowState) -> ActorContext:
    data = state.get("actor") or {}
    site_ids = data.get("site_ids")
    return ActorContext(
        user_id=str(data.get("user_id") or "00000000-0000-0000-0000-000000000001"),
        roles=frozenset(data.get("roles") or ["admin"]),
        site_ids=frozenset(site_ids) if site_ids is not None else None,
        permissions=frozenset(data.get("permissions") or []),
        source=data.get("source") or "user",
        request_id=data.get("request_id") or "",
        trace_id=data.get("trace_id") or "",
        agent_run_id=state.get("run_id") or data.get("agent_run_id"),
    )


def _payload_from_params(state: ProductFlowState) -> dict[str, Any]:
    params = state.get("params") or {}
    if isinstance(params.get("payload"), dict):
        return dict(params["payload"])
    return {k: v for k, v in params.items() if k not in _META_PARAM_KEYS}


def _with_db(state: ProductFlowState, fn):
    actor = actor_from_state(state)
    db = SessionLocal()
    try:
        return fn(db, actor)
    finally:
        db.close()


def _step(node: str, status: str = "succeeded", **extra: Any) -> dict[str, Any]:
    return {"node": node, "status": status, **extra}


# --- subgraph nodes ---

def discovery_create_task(state: ProductFlowState) -> dict[str, Any]:
    payload = _payload_from_params(state)
    params = state.get("params") or {}
    result = _with_db(
        state,
        lambda db, actor: subgraph_ops.run_discovery(
            db,
            actor,
            payload,
            idempotency_key=params.get("idempotency_key"),
            agent_run_id=state.get("run_id"),
        ),
    )
    task = result.get("task") if isinstance(result, dict) else None
    refs = dict(state.get("refs") or {})
    if isinstance(task, dict):
        task_id = task.get("id") or task.get("task_id")
        if task_id:
            refs["crawl_task_id"] = str(task_id)
    return {
        "result": result,
        "task": task if isinstance(task, dict) else None,
        "refs": refs,
        "steps": [_step("discovery.create_task")],
    }


def discovery_confirm_gate(state: ProductFlowState) -> dict[str, Any]:
    params = state.get("params") or {}
    if not params.get("require_confirm"):
        return {}
    task_id = (state.get("refs") or {}).get("crawl_task_id")
    decision = interrupt(
        {
            "interrupt_type": "human_confirm",
            "action": "confirm_crawl_import",
            "task_id": task_id,
        }
    )
    approved = bool(decision.get("approved")) if isinstance(decision, dict) else bool(decision)
    if not approved:
        result = dict(state.get("result") or {})
        result["confirmed"] = False
        return {"result": result, "steps": [_step("discovery.confirm_gate", decision="rejected")]}

    payload = _payload_from_params(state)
    preview_ids = decision.get("preview_item_ids") if isinstance(decision, dict) else None
    decisions = decision.get("decisions", {}) if isinstance(decision, dict) else {}
    if preview_ids is None:
        preview_ids = params.get("preview_item_ids")

    confirm_payload = CrawlConfirmRequest.model_validate(
        {
            "preview_item_ids": preview_ids,
            "decisions": decisions or {},
        }
    )

    def _confirm(db, actor):
        return crawl_service.confirm_task(
            db,
            actor,
            task_id,
            confirm_payload,
            idempotency_key=params.get("idempotency_key"),
            agent_run_id=state.get("run_id"),
        )

    confirm_result = _with_db(state, _confirm)
    result = dict(state.get("result") or {})
    result["confirm"] = confirm_result
    result["confirmed"] = True
    return {"result": result, "steps": [_step("discovery.confirm_gate", decision="approved")]}


def due_diligence_generate(state: ProductFlowState) -> dict[str, Any]:
    params = state.get("params") or {}
    dd_id = params.get("due_diligence_id") or params.get("dd_id") or params.get("id")
    force = bool(params.get("force", False))
    result = _with_db(
        state,
        lambda db, actor: subgraph_ops.run_due_diligence_suggestion(
            db,
            actor,
            due_diligence_id=dd_id,
            force=force,
            agent_run_id=state.get("run_id"),
        ),
    )
    refs = dict(state.get("refs") or {})
    if isinstance(result, dict) and result.get("due_diligence_id"):
        refs["due_diligence_id"] = str(result["due_diligence_id"])
    return {"result": result, "refs": refs, "steps": [_step("due_diligence.generate")]}


def content_generate(state: ProductFlowState) -> dict[str, Any]:
    payload = _payload_from_params(state)
    result = _with_db(
        state,
        lambda db, actor: subgraph_ops.run_content_draft(
            db, actor, payload, agent_run_id=state.get("run_id")
        ),
    )
    refs = dict(state.get("refs") or {})
    content = result.get("content") if isinstance(result, dict) else None
    if isinstance(content, dict) and content.get("id"):
        refs["content_draft_id"] = str(content["id"])
    return {"result": result, "refs": refs, "steps": [_step("content_draft.generate")]}


def asset_submit(state: ProductFlowState) -> dict[str, Any]:
    payload = _payload_from_params(state)
    params = state.get("params") or {}
    result = _with_db(
        state,
        lambda db, actor: subgraph_ops.run_asset_generation(
            db,
            actor,
            payload,
            idempotency_key=params.get("idempotency_key"),
            agent_run_id=state.get("run_id"),
        ),
    )
    refs = dict(state.get("refs") or {})
    task = result.get("task") if isinstance(result, dict) else None
    if isinstance(task, dict) and task.get("id"):
        refs["media_task_id"] = str(task["id"])
    return {"result": result, "task": task if isinstance(task, dict) else None, "refs": refs, "steps": [_step("asset_generation.submit")]}


def listing_submit(state: ProductFlowState) -> dict[str, Any]:
    payload = _payload_from_params(state)
    params = state.get("params") or {}
    result = _with_db(
        state,
        lambda db, actor: subgraph_ops.run_listing_publish(
            db,
            actor,
            payload,
            idempotency_key=params.get("idempotency_key"),
            agent_run_id=state.get("run_id"),
        ),
    )
    approval_ids = []
    if isinstance(result, dict):
        inner = result.get("result") or {}
        approval_ids = inner.get("approval_ids") or []
    approval = None
    refs = dict(state.get("refs") or {})
    if approval_ids:
        approval = {"approval_id": str(approval_ids[0])}
        refs["approval_id"] = str(approval_ids[0])
    return {
        "result": result,
        "approval": approval,
        "refs": refs,
        "steps": [_step("listing_publish.submit")],
    }


def _route_after_listing_submit(state: ProductFlowState) -> str:
    approval = state.get("approval") or {}
    return "await_approval" if approval.get("approval_id") else "done"


def listing_await_approval(state: ProductFlowState) -> dict[str, Any]:
    approval = dict(state.get("approval") or {})
    result = state.get("result") or {}
    inner = result.get("result") if isinstance(result, dict) else {}
    record_id = None
    if isinstance(inner, dict) and inner.get("results"):
        record_id = (inner["results"][0] or {}).get("record_id")
    decision = interrupt(
        {
            "interrupt_type": "approval",
            "approval_id": approval.get("approval_id"),
            "record_id": record_id,
            "title": "Product listing publish approval",
            "wait_events": ["platform.approval.decided", "platform.approval.cancelled", "platform.approval.expired"],
        }
    )
    approval["decision"] = decision
    updated_result = dict(result) if isinstance(result, dict) else {}
    updated_result["approval_decision"] = decision
    return {
        "result": updated_result,
        "approval": approval,
        "steps": [_step("listing_publish.await_approval", decision=str(decision))],
    }


def clarify_node(state: ProductFlowState) -> dict[str, Any]:
    return {
        "result": {"subgraph": None, "status": "clarify", "reason": "未知子图"},
        "steps": [_step("router.clarify", status="skipped")],
    }


def _build_discovery_subgraph() -> StateGraph:
    graph = StateGraph(ProductFlowState)
    graph.add_node("create_task", discovery_create_task)
    graph.add_node("confirm_gate", discovery_confirm_gate)
    graph.add_edge(START, "create_task")
    graph.add_edge("create_task", "confirm_gate")
    graph.add_edge("confirm_gate", END)
    return graph


def _build_due_diligence_subgraph() -> StateGraph:
    graph = StateGraph(ProductFlowState)
    graph.add_node("generate", due_diligence_generate)
    graph.add_edge(START, "generate")
    graph.add_edge("generate", END)
    return graph


def _build_content_draft_subgraph() -> StateGraph:
    graph = StateGraph(ProductFlowState)
    graph.add_node("generate", content_generate)
    graph.add_edge(START, "generate")
    graph.add_edge("generate", END)
    return graph


def _build_asset_generation_subgraph() -> StateGraph:
    graph = StateGraph(ProductFlowState)
    graph.add_node("submit", asset_submit)
    graph.add_edge(START, "submit")
    graph.add_edge("submit", END)
    return graph


def _build_listing_publish_subgraph() -> StateGraph:
    graph = StateGraph(ProductFlowState)
    graph.add_node("submit_publish", listing_submit)
    graph.add_node("await_approval", listing_await_approval)
    graph.add_edge(START, "submit_publish")
    graph.add_conditional_edges(
        "submit_publish",
        _route_after_listing_submit,
        {"await_approval": "await_approval", "done": END},
    )
    graph.add_edge("await_approval", END)
    return graph


def _route_subgraph(state: ProductFlowState) -> str:
    params = state.get("params") or {}
    subgraph = params.get("subgraph") or state.get("goal")
    if subgraph in SUPPORTED_SUBGRAPHS:
        return subgraph
    return "clarify"


def build_product_graph(checkpointer=None):
    """Build the LangGraph Product Agent main graph with 5 subgraphs.

    Subgraphs are compiled without their own checkpointer and embedded as nodes;
    the main graph's checkpointer persists interrupted state per thread_id.
    """
    saver = checkpointer or build_checkpointer()
    graph = StateGraph(ProductFlowState)
    graph.add_node("discovery", _build_discovery_subgraph().compile())
    graph.add_node("due_diligence", _build_due_diligence_subgraph().compile())
    graph.add_node("content_draft", _build_content_draft_subgraph().compile())
    graph.add_node("asset_generation", _build_asset_generation_subgraph().compile())
    graph.add_node("listing_publish", _build_listing_publish_subgraph().compile())
    graph.add_node("clarify", clarify_node)
    graph.add_conditional_edges(
        START,
        _route_subgraph,
        {
            "discovery": "discovery",
            "due_diligence": "due_diligence",
            "content_draft": "content_draft",
            "asset_generation": "asset_generation",
            "listing_publish": "listing_publish",
            "clarify": "clarify",
        },
    )
    for name in (*SUPPORTED_SUBGRAPHS, "clarify"):
        graph.add_edge(name, END)
    return graph.compile(checkpointer=saver)


_compiled_product_graph = None
_checkpointer = None


def get_product_graph():
    global _compiled_product_graph, _checkpointer
    if _compiled_product_graph is None:
        _checkpointer = build_checkpointer()
        _compiled_product_graph = build_product_graph(_checkpointer)
    return _compiled_product_graph


def get_checkpointer():
    get_product_graph()
    return _checkpointer


def serialize_interrupt(value: Any) -> Any:
    """Serialize LangGraph Interrupt objects / payloads into JSON-friendly dicts."""
    if value is None:
        return None
    if isinstance(value, list):
        return [serialize_interrupt(item) for item in value]
    if isinstance(value, dict):
        return {k: serialize_interrupt(v) for k, v in value.items()}
    if hasattr(value, "value") and hasattr(value, "id"):
        return {"id": getattr(value, "id", None), "value": serialize_interrupt(value.value)}
    return value


def extract_interrupts(result: dict[str, Any]) -> list[dict[str, Any]]:
    raw = result.get("__interrupt__")
    if not raw:
        return []
    return serialize_interrupt(raw) if isinstance(raw, list) else [serialize_interrupt(raw)]


def resume_value(interrupt_payload: Any) -> Any:
    """Helper used by tests/adapters to build a LangGraph Command resume."""
    return Command(resume=interrupt_payload)
