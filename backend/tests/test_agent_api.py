from __future__ import annotations

API = "/api/v1/agent"
PRODUCT_API = "/api/v1/product"


def _seed_due_diligence(client) -> str:
    resp = client.post(
        f"{PRODUCT_API}/crawl-tasks",
        headers={"Idempotency-Key": "agent-api-dd-seed"},
        json={
            "source_type": "meta_ad_library",
            "query": {"keyword": "protein powder"},
            "max_items": 10,
        },
    )
    assert resp.status_code == 202
    task_id = resp.json()["data"]["task_id"]
    preview = client.get(f"{PRODUCT_API}/crawl-tasks/{task_id}/preview").json()["data"]["items"]
    confirmed = client.post(
        f"{PRODUCT_API}/crawl-tasks/{task_id}/actions/confirm",
        json={"preview_item_ids": [item["id"] for item in preview]},
    )
    assert confirmed.status_code == 200
    candidate_id = confirmed.json()["data"]["candidates"][0]["id"]
    dd = client.post(f"{PRODUCT_API}/due-diligences", json={"candidate_id": candidate_id}).json()["data"]
    client.patch(
        f"{PRODUCT_API}/due-diligences/{dd['id']}",
        json={
            "product_cost": "6.8",
            "logistics_cost": "2.1",
            "sale_price": "21.99",
            "target_roas": "3.2",
            "platform_fee_pct": "0.03",
            "refund_rate_pct": "0.02",
        },
    )
    return dd["id"]


def _create_waiting_run(client) -> dict:
    resp = client.post(
        f"{API}/internal/runs",
        json={
            "agent": "product",
            "subgraph": "discovery",
            "input": {
                "source_type": "meta_ad_library",
                "query": {"keyword": "api confirm"},
                "max_items": 5,
                "require_confirm": True,
            },
        },
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]


def test_agent_api_due_diligence_direct_run_and_sse(client):
    dd_id = _seed_due_diligence(client)

    resp = client.post(
        f"{API}/internal/runs",
        json={
            "agent": "product",
            "subgraph": "due_diligence",
            "input": {"due_diligence_id": dd_id, "force": False},
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["run_id"]
    assert data["task_id"]
    assert data["status"] == "succeeded"
    assert data["poll_url"] == f"{API}/runs/{data['run_id']}"

    got = client.get(f"{API}/runs/{data['run_id']}")
    assert got.status_code == 200
    run = got.json()["data"]
    assert run["status"] == "succeeded"
    assert run["output"]["subgraph"] == "due_diligence"

    events = client.get(
        f"{API}/runs/{data['run_id']}/events",
        headers={"Accept": "text/event-stream"},
    )
    assert events.status_code == 200
    assert "text/event-stream" in events.headers["content-type"]
    assert events.headers.get("cache-control") == "no-cache"
    text = events.text
    assert "event: run.started" in text
    assert "event: run.completed" in text
    assert "event: done" in text


def test_agent_api_discovery_human_confirm_interrupt_and_resume(client):
    data = _create_waiting_run(client)
    assert data["status"] == "waiting_approval"
    assert data["interrupt"]
    run_id = data["run_id"]

    events = client.get(
        f"{API}/runs/{run_id}/events",
        headers={"Accept": "text/event-stream"},
    )
    assert events.status_code == 200
    assert "event: run.interrupted" in events.text

    resumed = client.post(
        f"{API}/runs/{run_id}/actions/resume",
        json={"approved": False},
    )
    assert resumed.status_code == 200, resumed.text
    run = resumed.json()["data"]
    assert run["status"] == "succeeded"
    assert run["output"]["confirmed"] is False
    assert run["interrupt"] is None


def test_agent_api_cancel_run_and_idempotent(client):
    data = _create_waiting_run(client)
    run_id = data["run_id"]

    cancelled = client.post(f"{API}/runs/{run_id}/actions/cancel")
    assert cancelled.status_code == 200, cancelled.text
    run = cancelled.json()["data"]
    assert run["status"] == "cancelled"
    assert run["error_code"] == "AGENT_RUN_CANCELLED"

    got = client.get(f"{API}/runs/{run_id}")
    assert got.json()["data"]["status"] == "cancelled"

    again = client.post(f"{API}/runs/{run_id}/actions/cancel")
    assert again.status_code == 200
    assert again.json()["data"]["status"] == "cancelled"


def test_agent_api_sse_last_event_id_replays_only_newer_frames(client):
    dd_id = _seed_due_diligence(client)
    resp = client.post(
        f"{API}/internal/runs",
        json={
            "agent": "product",
            "subgraph": "due_diligence",
            "input": {"due_diligence_id": dd_id, "force": False},
        },
    )
    run_id = resp.json()["data"]["run_id"]
    full = client.get(f"{API}/runs/{run_id}/events")
    assert full.status_code == 200
    text = full.text
    ids = [line.split(":", 1)[1].strip() for line in text.splitlines() if line.startswith("id:")]
    assert ids == [str(i) for i in range(1, len(ids) + 1)]
    assert len(ids) >= 3
    assert "event: run.started" in text

    resumed = client.get(f"{API}/runs/{run_id}/events", headers={"Last-Event-ID": ids[0]})
    assert resumed.status_code == 200
    assert "event: run.started" not in resumed.text
    assert "event: done" in resumed.text
    resumed_ids = [line.split(":", 1)[1].strip() for line in resumed.text.splitlines() if line.startswith("id:")]
    assert resumed_ids == ids[1:]

    via_query = client.get(f"{API}/runs/{run_id}/events", params={"last_event_id": ids[-1]})
    assert via_query.status_code == 200
    assert "event: done" not in via_query.text
    assert via_query.text == ""


def test_agent_api_resume_missing_run_returns_404_envelope(client):
    resp = client.post(
        f"{API}/runs/does-not-exist/actions/resume",
        json={"approved": False},
    )
    assert resp.status_code == 404
    body = resp.json()
    assert body["code"] == "AGENT_RUN_NOT_FOUND"
