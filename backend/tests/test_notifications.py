from datetime import timedelta

from app.config import get_settings
from app.timeutil import today_local


def test_due_task_creates_in_app_notification_and_email_when_smtp_is_set(client, admin, monkeypatch):
    today = today_local("Africa/Harare")
    project = client.post("/api/v1/projects", headers=admin["headers"], json={"name": "Reminders", "status": "Active"}).json()
    created = client.post(
        "/api/v1/tasks",
        headers=admin["headers"],
        json={"title": "Renew the domain", "project_id": project["id"], "due_date": (today + timedelta(days=1)).isoformat()},
    )
    assert created.status_code == 201, created.text
    notes = client.get("/api/v1/notifications", headers=admin["headers"])
    assert notes.status_code == 200, notes.text
    match = next(item for item in notes.json()["items"] if item["title"].startswith("Due soon"))
    assert match["email_status"] == "disabled"
    assert notes.json()["unread"] >= 1

    sent = {}

    def fake_send(to, subject, body):
        sent["to"] = to
        sent["subject"] = subject
        return "sent"

    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    get_settings.cache_clear()
    monkeypatch.setattr("app.notifications.send_email", fake_send)
    client.post(
        "/api/v1/tasks",
        headers=admin["headers"],
        json={"title": "Pay the host", "project_id": project["id"], "due_date": today.isoformat()},
    )
    assert sent["to"] == "owner@example.com"
    assert "Pay the host" in sent["subject"]
