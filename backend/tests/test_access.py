from tests.conftest import invite


def test_staff_and_client_access_rules(client, admin):
    project = client.post("/api/v1/projects", headers=admin["headers"], json={"name": "Client site", "status": "Active", "budget": 1200, "currency": "USD", "tax_rate": 15})
    assert project.status_code == 201, project.text
    project_id = project.json()["id"]
    hidden = client.post("/api/v1/projects", headers=admin["headers"], json={"name": "Internal only", "status": "Active"})
    hidden_id = hidden.json()["id"]
    task = client.post("/api/v1/tasks", headers=admin["headers"], json={"title": "Write copy", "project_id": project_id, "priority": "High"})
    assert task.status_code == 201, task.text
    task_id = task.json()["id"]

    staff_client, staff_headers, _staff = invite(client, admin["headers"], "staff@example.com", "staff")
    client_login, client_headers, _person = invite(client, admin["headers"], "client@example.com", "client", name="Ada Client")

    assert staff_client.get(f"/api/v1/projects/{project_id}").status_code == 404
    assert client_login.get(f"/api/v1/projects/{project_id}").status_code == 404
    assert staff_client.get("/api/v1/users").status_code == 403

    shared_staff = client.post(f"/api/v1/projects/{project_id}/members", headers=admin["headers"], json={"user_id": _staff["id"], "access": "staff"})
    assert shared_staff.status_code == 201, shared_staff.text
    shared_client = client.post(f"/api/v1/projects/{project_id}/members", headers=admin["headers"], json={"user_id": _person["id"], "access": "client"})
    assert shared_client.status_code == 201, shared_client.text

    assert staff_client.get(f"/api/v1/projects/{project_id}", headers=staff_headers).status_code == 200
    assert staff_client.get(f"/api/v1/projects/{hidden_id}", headers=staff_headers).status_code == 404
    staff_tasks = staff_client.get("/api/v1/tasks", headers=staff_headers)
    assert task_id in {item["id"] for item in staff_tasks.json()["items"]}
    edited = staff_client.patch(f"/api/v1/tasks/{task_id}", headers=staff_headers, json={"title": "Write the copy"})
    assert edited.status_code == 200, edited.text

    seen = client_login.get(f"/api/v1/projects/{project_id}", headers=client_headers)
    assert seen.status_code == 200
    assert seen.json()["budget"] is None
    assert seen.json()["permissions"]["can_edit"] is False
    assert client_login.get(f"/api/v1/projects/{hidden_id}", headers=client_headers).status_code == 404
    forbidden = client_login.patch(f"/api/v1/projects/{project_id}", headers=client_headers, json={"name": "Hijack"})
    assert forbidden.status_code == 403
    assert client_login.post("/api/v1/tasks", headers=client_headers, json={"title": "Nope", "project_id": project_id}).status_code == 403
    assert client_login.get(f"/api/v1/projects/{project_id}/notes", headers=client_headers).status_code == 403
    comment = client_login.post(f"/api/v1/projects/{project_id}/comments", headers=client_headers, json={"body": "Looks good from our side."})
    assert comment.status_code == 201, comment.text
    task_comment = client_login.post(f"/api/v1/tasks/{task_id}/comments", headers=client_headers, json={"body": "Please keep the headline."})
    assert task_comment.status_code == 201, task_comment.text
    listed = client_login.get("/api/v1/tasks", headers=client_headers).json()["items"]
    assert {item["id"] for item in listed} == {task_id}

    own = staff_client.post("/api/v1/tasks", headers=staff_headers, json={"title": "Personal note"})
    assert own.status_code == 201, own.text
    assert client_login.get(f"/api/v1/tasks/{own.json()['id']}", headers=client_headers).status_code == 404
