def test_login_create_project_complete_task_updates_dashboard(client, admin):
    before = client.get("/api/v1/dashboard/summary", headers=admin["headers"]).json()
    project = client.post("/api/v1/projects", headers=admin["headers"], json={"name": "E2E", "status": "Active"})
    assert project.status_code == 201, project.text
    task = client.post("/api/v1/tasks", headers=admin["headers"], json={"title": "Finish the loop", "project_id": project.json()["id"], "status": "To Do"})
    assert task.status_code == 201, task.text
    mid = client.get("/api/v1/dashboard/summary", headers=admin["headers"]).json()
    assert mid["active_projects"] == before["active_projects"] + 1
    assert mid["pending_tasks"] == before["pending_tasks"] + 1
    done = client.patch(f"/api/v1/tasks/{task.json()['id']}/status", headers=admin["headers"], json={"status": "Completed"})
    assert done.status_code == 200
    after = client.get("/api/v1/dashboard/summary", headers=admin["headers"]).json()
    assert after["pending_tasks"] == before["pending_tasks"]
    assert after["weekly_tasks_completed"] == before["weekly_tasks_completed"] + 1
    progress = next(item for item in after["project_progress"] if item["id"] == project.json()["id"])
    assert progress["progress"] == 100
    client.post("/api/v1/auth/logout", headers=admin["headers"])
    assert client.get("/api/v1/dashboard/summary").status_code == 401
