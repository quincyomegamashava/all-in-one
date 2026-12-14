from datetime import timedelta

from app.database import SessionLocal
from app.models import Project, Task
from app.timeutil import today_local


def test_project_and_task_crud_validation_archive_and_progress(client, admin):
    blank = client.post("/api/v1/projects", headers=admin["headers"], json={"name": "   "})
    assert blank.status_code == 422
    assert "name" in blank.json()["error"]["fields"]

    bad_dates = client.post(
        "/api/v1/projects",
        headers=admin["headers"],
        json={"name": "Dates", "start_date": "2026-05-10", "target_date": "2026-05-01"},
    )
    assert bad_dates.status_code == 422
    assert "target_date" in bad_dates.json()["error"]["fields"]

    created = client.post(
        "/api/v1/projects",
        headers=admin["headers"],
        json={
            "name": "Portal",
            "status": "Active",
            "priority": "High",
            "currency": "ZiG",
            "budget": 900,
            "tax_rate": 15,
            "objectives": "Ship the first page",
        },
    )
    assert created.status_code == 201, created.text
    project_id = created.json()["id"]
    assert created.json()["currency"] == "ZiG"
    assert created.json()["tax_rate"] == 15
    assert created.json()["progress"] == 0

    today = today_local("Africa/Harare")
    open_task = client.post(
        "/api/v1/tasks",
        headers=admin["headers"],
        json={"title": "Layout", "project_id": project_id, "status": "To Do", "due_date": (today + timedelta(days=2)).isoformat(), "tags": ["Design", "design"]},
    )
    assert open_task.status_code == 201, open_task.text
    done = client.post(
        "/api/v1/tasks",
        headers=admin["headers"],
        json={"title": "Copy", "project_id": project_id, "status": "Completed", "priority": "Low"},
    )
    assert done.status_code == 201
    detail = client.get(f"/api/v1/projects/{project_id}", headers=admin["headers"])
    assert detail.json()["progress"] == 50
    assert detail.json()["task_count"] == 2

    overridden = client.patch(f"/api/v1/projects/{project_id}", headers=admin["headers"], json={"progress_override": 40})
    assert overridden.json()["progress"] == 40

    listed = client.get("/api/v1/tasks", headers=admin["headers"], params={"project_id": project_id, "sort": "title"})
    assert listed.json()["total"] == 2
    layout = next(item for item in listed.json()["items"] if item["title"] == "Layout")
    assert layout["tags"] == ["design"]

    moved = client.patch(f"/api/v1/tasks/{open_task.json()['id']}/status", headers=admin["headers"], json={"status": "In Progress"})
    assert moved.status_code == 200
    assert moved.json()["status"] == "In Progress"
    assert moved.json()["completed_at"] is None

    archived = client.post(f"/api/v1/projects/{project_id}/archive", headers=admin["headers"])
    assert archived.status_code == 200
    default_list = client.get("/api/v1/projects", headers=admin["headers"])
    assert project_id not in {item["id"] for item in default_list.json()["items"]}
    restored = client.post(f"/api/v1/projects/{project_id}/restore", headers=admin["headers"])
    assert restored.json()["archived_at"] is None

    removed = client.delete(f"/api/v1/projects/{project_id}", headers=admin["headers"])
    assert removed.status_code == 204
    assert client.get(f"/api/v1/projects/{project_id}", headers=admin["headers"]).status_code == 404
    assert client.get("/api/v1/tasks", headers=admin["headers"], params={"project_id": project_id}).json()["total"] == 0


def test_rows_survive_a_new_database_session(client, admin):
    created = client.post("/api/v1/projects", headers=admin["headers"], json={"name": "Persisted", "status": "Active"})
    project_id = created.json()["id"]
    task = client.post("/api/v1/tasks", headers=admin["headers"], json={"title": "Still here", "project_id": project_id})
    task_id = task.json()["id"]
    fresh = SessionLocal()
    try:
        assert fresh.get(Project, project_id).name == "Persisted"
        assert fresh.get(Task, task_id).title == "Still here"
    finally:
        fresh.close()
