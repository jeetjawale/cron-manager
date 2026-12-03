def test_notifications_and_api_key_lifecycle(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    admin_token = admin.json()["token"]

    defaults = api.get("/api/auth/me/notifications", token=admin_token)
    assert defaults.status_code == 200
    assert defaults.json()["email"] == ""
    assert defaults.json()["telegram_chat_id"] == ""

    updated = api.put_json(
        "/api/auth/me/notifications",
        {"email": "admin@example.com", "telegram_chat_id": "123456789"},
        token=admin_token,
    )
    assert updated.status_code == 200
    assert updated.json()["email"] == "admin@example.com"
    assert updated.json()["telegram_chat_id"] == "123456789"

    invalid = api.put_json(
        "/api/auth/me/notifications",
        {"email": "not-an-email", "telegram_chat_id": ""},
        token=admin_token,
    )
    assert invalid.status_code == 400

    created = api.post_json(
        "/api/auth/api-keys",
        {"name": "cli-key", "permissions": ["view_own_jobs", "edit_jobs"]},
        token=admin_token,
    )
    assert created.status_code == 201
    api_key = created.json()["api_key"]

    listed = api.get("/api/auth/api-keys", token=admin_token)
    assert listed.status_code == 200
    rows = listed.json()
    assert len(rows) >= 1
    key_id = rows[0]["id"]

    via_key = api.get("/api/auth/me", api_key=api_key)
    assert via_key.status_code == 200
    assert via_key.json()["username"] == "admin"

    revoked = api.delete(f"/api/auth/api-keys/{key_id}", token=admin_token)
    assert revoked.status_code == 200


def test_api_key_permissions_are_scoped_and_filtered(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    admin_token = admin.json()["token"]

    created = api.post_json(
        "/api/auth/api-keys",
        {
            "name": "limited-key",
            "permissions": ["view_own_jobs", "manage_users", "view_analytics"],
        },
        token=admin_token,
    )
    assert created.status_code == 201
    api_key = created.json()["api_key"]
    assert created.json()["meta"]["permissions"] == [
        "view_own_jobs",
        "manage_users",
        "view_analytics",
    ]

    me = api.get("/api/auth/me", api_key=api_key)
    assert me.status_code == 200

    own_jobs = api.get("/api/jobs/", api_key=api_key)
    assert own_jobs.status_code == 200

    analytics = api.get("/api/analytics/summary", api_key=api_key)
    assert analytics.status_code == 200

    users = api.get("/api/auth/users", api_key=api_key)
    assert users.status_code == 200

    create_job = api.post_json(
        "/api/jobs/",
        {
            "name": "Blocked by API key scope",
            "command": "echo nope",
            "job_type": "shell",
            "cron_expr": "* * * * *",
            "enabled": 0,
            "env_vars": "{}",
            "tags": "[]",
            "retry_count": 0,
            "retry_delay": 1,
            "timeout_seconds": 10,
            "notify_on_fail": 0,
            "notify_on_recover": 0,
        },
        api_key=api_key,
    )
    assert create_job.status_code == 403

    limited = api.post_json(
        "/api/auth/api-keys",
        {"name": "jobs-only-key", "permissions": ["view_own_jobs", "manage_users"]},
        token=admin_token,
    )
    assert limited.status_code == 201
    limited_key = limited.json()["api_key"]
    assert limited.json()["meta"]["permissions"] == ["view_own_jobs", "manage_users"]

    denied_analytics = api.get("/api/analytics/summary", api_key=limited_key)
    assert denied_analytics.status_code == 403


def test_user_management_onboarding_and_audit(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    admin_token = admin.json()["token"]

    alice = api.register("alice", "Alice123!")
    assert alice.status_code == 201
    alice_token = alice.json()["token"]

    users = api.get("/api/auth/users", token=admin_token)
    assert users.status_code == 200
    alice_id = next(row["id"] for row in users.json() if row["username"] == "alice")

    promote = api.put_json(
        f"/api/auth/users/{alice_id}/role", {"role": "manager"}, token=admin_token
    )
    assert promote.status_code == 200
    assert promote.json()["role"] == "manager"

    invalid_role = api.put_json(
        f"/api/auth/users/{alice_id}/role", {"role": "superadmin"}, token=admin_token
    )
    assert invalid_role.status_code == 400

    denied_list = api.get("/api/auth/users", token=alice_token)
    assert denied_list.status_code == 403

    newguy = api.register("newguy", "Newguy123!")
    assert newguy.status_code == 201
    newguy_token = newguy.json()["token"]
    assert newguy.json()["onboarded"] is False

    complete = api.post_json("/api/auth/onboarding/complete", {}, token=newguy_token)
    assert complete.status_code == 200
    assert complete.json()["onboarded"] is True

    users_after = api.get("/api/auth/users", token=admin_token)
    assert users_after.status_code == 200
    newguy_id = next(row["id"] for row in users_after.json() if row["username"] == "newguy")

    reset = api.post_json(f"/api/auth/onboarding/reset/{newguy_id}", {}, token=admin_token)
    assert reset.status_code == 200
    assert reset.json()["onboarded"] is False

    audit_admin = api.get("/api/audit/", token=admin_token)
    assert audit_admin.status_code == 200
    assert len(audit_admin.json()) > 0
    assert all("action" in row for row in audit_admin.json())

    audit_denied = api.get("/api/audit/", token=newguy_token)
    assert audit_denied.status_code == 403


def test_user_delete_transfers_owned_resources_to_admin(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    admin_token = admin.json()["token"]

    alice = api.register("alice", "Alice123!")
    assert alice.status_code == 201
    alice_token = alice.json()["token"]

    node = api.post_json(
        "/api/nodes/",
        {
            "name": "Alice Node",
            "host": "127.0.0.1",
            "port": 22,
            "username": "root",
            "password": "",
            "ssh_key_path": "/tmp/alice-node-key",
        },
        token=alice_token,
    )
    assert node.status_code == 201
    node_id = node.json()["id"]

    job = api.post_json(
        "/api/jobs/",
        {
            "name": "Alice Job",
            "command": "echo alice",
            "job_type": "shell",
            "node_id": node_id,
            "cron_expr": "* * * * *",
            "enabled": 0,
            "env_vars": "{}",
            "tags": "[]",
            "retry_count": 0,
            "retry_delay": 1,
            "timeout_seconds": 10,
            "notify_on_fail": 0,
            "notify_on_recover": 0,
        },
        token=alice_token,
    )
    assert job.status_code == 201
    job_id = job.json()["id"]

    pipeline = api.post_json(
        "/api/pipelines/",
        {
            "name": "Alice Pipe",
            "steps": [{"job_id": job_id, "stop_on_fail": True}],
            "enabled": 1,
        },
        token=alice_token,
    )
    assert pipeline.status_code == 201
    pipeline_id = pipeline.json()["id"]

    owned_jobs = api.get("/api/jobs/", token=alice_token)
    assert owned_jobs.status_code == 200
    owned_job_count = len(owned_jobs.json())

    users = api.get("/api/auth/users", token=admin_token)
    assert users.status_code == 200
    alice_id = next(row["id"] for row in users.json() if row["username"] == "alice")

    deleted = api.delete(f"/api/auth/users/{alice_id}", token=admin_token)
    assert deleted.status_code == 200

    jobs = api.get("/api/jobs/", token=admin_token)
    assert jobs.status_code == 200
    transferred_job = next(row for row in jobs.json() if row["id"] == job_id)
    assert transferred_job["owner_username"] == "admin"

    pipelines = api.get("/api/pipelines/", token=admin_token)
    assert pipelines.status_code == 200
    assert any(row["id"] == pipeline_id for row in pipelines.json())

    nodes = api.get("/api/nodes/", token=admin_token)
    assert nodes.status_code == 200
    assert any(row["id"] == node_id for row in nodes.json())

    audit_admin = api.get("/api/audit/", token=admin_token)
    assert audit_admin.status_code == 200
    delete_event = next(row for row in audit_admin.json() if row["action"] == "user.deleted")
    assert delete_event["details"]["transferred_jobs"] == owned_job_count
    assert delete_event["details"]["transferred_pipelines"] == 1
    assert delete_event["details"]["transferred_nodes"] == 1
    assert delete_event["details"]["transferred_to_username"] == "admin"
