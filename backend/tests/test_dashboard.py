from datetime import timedelta

from app.security import utcnow
from app.timeutil import today_local


def test_dashboard_counts_match_the_seeded_dataset(client, admin, db):
    today = today_local("Africa/Harare")
    active = client.post("/api/v1/projects", headers=admin["headers"], json={"name": "Active one", "status": "Active"}).json()["id"]
    client.post("/api/v1/projects", headers=admin["headers"], json={"name": "Active two", "status": "Active"})
    client.post("/api/v1/projects", headers=admin["headers"], json={"name": "Done project", "status": "Completed"})
    archived = client.post("/api/v1/projects", headers=admin["headers"], json={"name": "Shelved", "status": "Active"}).json()["id"]
    client.post(f"/api/v1/projects/{archived}/archive", headers=admin["headers"])

    client.post("/api/v1/tasks", headers=admin["headers"], json={"title": "Overdue", "project_id": active, "status": "To Do", "due_date": (today - timedelta(days=2)).isoformat(), "priority": "High"})
    client.post("/api/v1/tasks", headers=admin["headers"], json={"title": "Soon", "project_id": active, "status": "In Progress", "due_date": (today + timedelta(days=3)).isoformat()})
    client.post("/api/v1/tasks", headers=admin["headers"], json={"title": "Later", "project_id": active, "status": "Under Review", "due_date": (today + timedelta(days=12)).isoformat()})
    finished = client.post("/api/v1/tasks", headers=admin["headers"], json={"title": "Finished", "project_id": active, "status": "To Do"}).json()
    client.patch(f"/api/v1/tasks/{finished['id']}/status", headers=admin["headers"], json={"status": "Completed"})

    summary = client.get("/api/v1/dashboard/summary", headers=admin["headers"])
    assert summary.status_code == 200, summary.text
    body = summary.json()
    assert body["active_projects"] == 2
    assert body["completed_projects"] == 1
    assert body["pending_tasks"] == 3
    assert body["overdue_tasks"] == 1
    assert body["weekly_tasks_completed"] == 1
    titles = {item["title"] for item in body["upcoming_deadlines"]}
    assert "Soon" in titles
    assert "Later" not in titles
    progress = next(item for item in body["project_progress"] if item["id"] == active)
    assert progress["progress"] == 25
    assert body["task_status_counts"]["Completed"] == 1
    assert body["recent_activity"]
    assert utcnow()
