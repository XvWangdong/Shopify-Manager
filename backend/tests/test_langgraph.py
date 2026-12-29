from __future__ import annotations

import pytest

from app.adapters.agent_runtime import agent_runtime_stub
from app.agent import graph as agent_graph
from app.agent import subgraphs as subgraph_ops
from app.agent.graph import build_product_graph, get_checkpointer, get_product_graph

API = "/api/v1/product"


def test_langgraph_product_graph_contains_main_and_five_subgraphs():
    compiled = build_product_graph()
    node_names = set(compiled.get_graph().nodes.keys())
    for name in ("discovery", "due_diligence", "content_draft", "asset_generation", "listing_publish", "clarify"):
        assert name in node_names

    live = get_product_graph()
    assert live is get_product_graph()
    assert get_checkpointer() is get_checkpointer()


def test_langgraph_due_diligence_direct_run_persists_checkpoint(client):
    resp = client.post(
        f"{API}/crawl-tasks",
        headers={"Idempotency-Key": "lg-dd-seed"},
        json={"source_type": "meta_ad_library", "query": {"keyword": "protein powder"}, "max_items": 10},
    )
    assert resp.status_code == 202
    task_id = resp.json()["data"]["task_id"]
    preview = client.get(f"{API}/crawl-tasks/{task_id}/preview").json()["data"]["items"]
    confirmed = client.post(
        f"{API}/crawl-tasks/{task_id}/actions/confirm",
        json={"preview_item_ids": [item["id"] for item in preview]},
    )
    candidate_id = confirmed.json()["data"]["candidates"][0]["id"]
    dd = client.post(f"{API}/due-diligences", json={"candidate_id": candidate_id}).json()["data"]

    run = agent_runtime_stub.create_direct_run(
        actor=__import__("app.auth", fromlist=["system_actor"]).system_actor(),
        agent="product",
        subgraph="due_diligence",
        input_data={"due_diligence_id": dd["id"], "force": False},
        idempotency_key="lg-dd-run-1",
    )
    assert run["status"] == "succeeded"
    assert run["output"]["subgraph"] == "due_diligence"
    assert run["output"]["ai_suggestion"]["status"] == "generated"
    assert run["steps"][0]["node"] == "due_diligence.generate"

    state = get_product_graph().get_state({"configurable": {"thread_id": run["run_id"]}})
    assert state.values["run_id"] == run["run_id"]
    assert state.values["refs"]["due_diligence_id"] == dd["id"]


def test_langgraph_discovery_human_confirm_interrupt_and_resume(admin_actor, client):
    run = agent_runtime_stub.create_direct_run(
        actor=admin_actor,
        agent="product",
        subgraph="discovery",
        input_data={
            "source_type": "meta_ad_library",
            "query": {"keyword": "graph confirm"},
            "max_items": 5,
            "require_confirm": True,
        },
        idempotency_key="lg-disc-1",
    )
    assert run["status"] == "waiting_approval"
    intr = run["interrupt"]
    assert intr["value"]["interrupt_type"] == "human_confirm"
    assert intr["value"]["action"] == "confirm_crawl_import"
    assert intr["value"]["task_id"]

    # Same idempotency key returns the same waiting run.
    again = agent_runtime_stub.create_direct_run(
        actor=admin_actor,
        agent="product",
        subgraph="discovery",
        input_data={"source_type": "meta_ad_library", "query": {"keyword": "graph confirm"}, "max_items": 5},
        idempotency_key="lg-disc-1",
    )
    assert again["run_id"] == run["run_id"]
    assert again["status"] == "waiting_approval"

    resumed = agent_runtime_stub.resume_run(run["run_id"], {"approved": False})
    assert resumed["status"] == "succeeded"
    assert resumed["output"]["confirmed"] is False
    assert resumed["interrupt"] is None


def test_langgraph_listing_approval_interrupt_and_resume(admin_actor, monkeypatch, client):
    def fake_publish(db, actor, payload, *, idempotency_key=None, agent_run_id=None):
        return {
            "subgraph": "listing_publish",
            "result": {
                "results": [
                    {
                        "store_id": "store-s01",
                        "store_code": "S01",
                        "listing_id": "listing-1",
                        "record_id": "record-1",
                        "status": "awaiting_approval",
                        "approval_id": "approval-1",
                    }
                ],
                "approval_ids": ["approval-1"],
            },
        }

    monkeypatch.setattr(subgraph_ops, "run_listing_publish", fake_publish)

    run = agent_runtime_stub.create_direct_run(
        actor=admin_actor,
        agent="product",
        subgraph="listing_publish",
        input_data={"spu_id": "SPU-1001", "store_id": "store-s01"},
        idempotency_key="lg-listing-1",
    )
    assert run["status"] == "waiting_approval"
    assert run["interrupt"]["value"]["interrupt_type"] == "approval"
    assert run["interrupt"]["value"]["approval_id"] == "approval-1"
    assert run["interrupt"]["value"]["record_id"] == "record-1"

    resumed = agent_runtime_stub.resume_run(run["run_id"], {"decision": "approved"})
    assert resumed["status"] == "succeeded"
    assert resumed["output"]["approval_decision"] == {"decision": "approved"}
    assert resumed["steps"][-1]["node"] == "listing_publish.await_approval"
