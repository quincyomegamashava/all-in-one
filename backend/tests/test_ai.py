import json
from datetime import timedelta
from decimal import Decimal

from app.ai.providers import ChatResult, ProviderError
from app.ai.service import ProjectAnalysis, complete_json
from app.config import get_settings
from app.models import AIUsage, Task
from app.security import utcnow
from app.timeutil import today_local


def test_assistant_lists_real_overdue_tasks_and_cites_them(client, admin, db):
    today = today_local("Africa/Harare")
    project = client.post("/api/v1/projects", headers=admin["headers"], json={"name": "Billing", "status": "Active"}).json()
    overdue = client.post(
        "/api/v1/tasks",
        headers=admin["headers"],
        json={"title": "Send the invoice", "project_id": project["id"], "status": "To Do", "due_date": (today - timedelta(days=3)).isoformat()},
    ).json()
    future = client.post(
        "/api/v1/tasks",
        headers=admin["headers"],
        json={"title": "Plan next quarter", "project_id": project["id"], "status": "To Do", "due_date": (today + timedelta(days=20)).isoformat()},
    ).json()
    conversation = client.post("/api/v1/ai/conversations", headers=admin["headers"], json={"title": "New conversation", "scope_type": "project", "scope_id": project["id"]})
    assert conversation.status_code == 201, conversation.text
    streamed = client.post(
        f"/api/v1/ai/conversations/{conversation.json()['id']}/messages",
        headers=admin["headers"],
        json={"content": "What tasks are overdue?"},
    )
    assert streamed.status_code == 200, streamed.text
    assert "text/event-stream" in streamed.headers["content-type"]
    answer_text = _sse_text(streamed.text).split("Sources:")[0]
    assert "Send the invoice" in answer_text
    assert overdue["id"] in answer_text
    assert "Plan next quarter" not in answer_text
    assert f"[task:{overdue['id']}]" in answer_text
    saved = client.get(f"/api/v1/ai/conversations/{conversation.json()['id']}", headers=admin["headers"]).json()
    answer = next(item for item in saved["messages"] if item["role"] == "assistant")
    assert overdue["id"] in {ref["id"] for ref in answer["context_refs"]}
    assert future["id"] not in answer["content"].split("Sources:")[0]
    assert db.get(Task, overdue["id"]).status == "To Do"


def _sse_text(raw: str) -> str:
    parts = []
    for block in raw.split("\n\n"):
        event = ""
        data = ""
        for line in block.splitlines():
            if line.startswith("event:"):
                event = line.split(":", 1)[1].strip()
            elif line.startswith("data:"):
                data = line.split(":", 1)[1].strip()
        if event == "delta" and data:
            parts.append(json.loads(data)["content"])
    return "".join(parts)


def test_analyse_project_saves_structured_result(client, admin):
    project = client.post(
        "/api/v1/projects",
        headers=admin["headers"],
        json={"name": "Workshop site", "status": "Planning", "objectives": "Publish the course page", "currency": "USD", "budget": 400},
    ).json()
    analysed = client.post("/api/v1/ai/features/analyse-project", headers=admin["headers"], json={"entity_type": "project", "entity_id": project["id"]})
    assert analysed.status_code == 201, analysed.text
    output = analysed.json()["output"]
    ProjectAnalysis.model_validate(output)
    assert "Workshop site" in output["summary"]
    again = client.get("/api/v1/ai/recommendations", headers=admin["headers"], params={"entity_type": "project", "entity_id": project["id"]})
    assert again.json()["items"][0]["id"] == analysed.json()["id"]
    edited = client.patch(f"/api/v1/ai/recommendations/{analysed.json()['id']}", headers=admin["headers"], json={"output_text": "Edited by Quincy."})
    assert edited.json()["output_text"] == "Edited by Quincy."
    summary = client.get("/api/v1/dashboard/summary", headers=admin["headers"]).json()
    assert summary["ai_recommendations"][0]["entity_id"] == project["id"]


def test_missing_provider_and_budget_keep_the_rest_of_the_app_working(client, admin, db, monkeypatch):
    project = client.post("/api/v1/projects", headers=admin["headers"], json={"name": "Still here", "status": "Active"}).json()
    monkeypatch.setenv("AI_PROVIDER", "caimex")
    monkeypatch.setenv("CAIMEX_API_KEY", "")
    get_settings.cache_clear()
    failed = client.post("/api/v1/ai/features/analyse-project", headers=admin["headers"], json={"entity_type": "project", "entity_id": project["id"]})
    assert failed.status_code == 503
    assert failed.json()["error"]["code"] == "ai_not_configured"
    assert "key" not in failed.json()["error"]["message"].lower() or "not configured" in failed.json()["error"]["message"].lower()
    assert client.get("/api/v1/projects", headers=admin["headers"]).status_code == 200
    status = client.get("/api/v1/ai/providers/status", headers=admin["headers"])
    assert status.json()["configured"] is False
    assert "sk-" not in status.text

    monkeypatch.setenv("AI_PROVIDER", "mock")
    monkeypatch.setenv("AI_MONTHLY_BUDGET_USD", "1")
    get_settings.cache_clear()
    db.add(
        AIUsage(
            organisation_id=admin["user"]["organisation_id"],
            user_id=admin["user"]["id"],
            provider="mock",
            model="mock",
            feature="assistant",
            tokens_in=1,
            tokens_out=1,
            cost_usd=Decimal("1"),
            created_at=utcnow(),
        )
    )
    db.commit()
    blocked = client.post("/api/v1/ai/features/analyse-project", headers=admin["headers"], json={"entity_type": "project", "entity_id": project["id"]})
    assert blocked.status_code == 402
    assert blocked.json()["error"]["code"] == "ai_budget_exceeded"
    assert client.get(f"/api/v1/projects/{project['id']}", headers=admin["headers"]).status_code == 200


def test_json_validation_retries_once():
    valid = {
        "summary": "Ready",
        "feasibility": {"score": 6, "reasons": ["Clear."]},
        "complexity": {"level": "Low", "reasons": ["Small."]},
        "recommended_stack": ["FastAPI"],
        "phases": [{"name": "One", "goals": ["Start"], "tasks": ["Write it"]}],
        "risks": [{"risk": "Delay", "likelihood": "Low", "mitigation": "Cut scope"}],
        "improvements": ["Ship smaller"],
        "monetization": ["Fixed price"],
        "cost_reduction": ["Reuse the stack"],
    }

    class Scripted:
        name = "scripted"

        def __init__(self):
            self.calls = 0

        def chat(self, messages, **kwargs):
            self.calls += 1
            content = "{}" if self.calls == 1 else __import__("json").dumps(valid)
            return ChatResult(content=content, model="m", tokens_in=1, tokens_out=1, cost_usd=Decimal("0.1"))

    provider = Scripted()
    parsed, result = complete_json(provider, [{"role": "user", "content": "PROJECT_NAME: Demo"}], ProjectAnalysis)
    assert provider.calls == 2
    assert parsed.summary == "Ready"
    assert result.cost_usd == Decimal("0.2")

    class Broken:
        name = "broken"

        def chat(self, messages, **kwargs):
            return ChatResult(content="not-json", model="m", tokens_in=1, tokens_out=1, cost_usd=Decimal("0"))

    try:
        complete_json(Broken(), [{"role": "user", "content": "x"}], ProjectAnalysis)
        assert False, "expected failure"
    except ProviderError as exc:
        assert "structure" in str(exc)
