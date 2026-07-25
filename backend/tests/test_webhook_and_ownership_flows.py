from conftest import wait_until


def test_webhook_generate_trigger_and_revoke(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    admin_token = admin.json()["token"]

    alice = api.register("alice", "Alice123!")
    assert alice.status_code == 201
    alice_token = alice.json()["token"]

    job = api.post_json(
        "/api/jobs/",
        {
            "name": "Webhook Job",
            "command": "echo webhook_ok",
            "job_type": "shell",
            "cron_expr": "* * * * *",
            "enabled": 1,
            "env_vars": "{}",
            "tags": "[]",
            "retry_count": 0,
            "retry_delay": 1,
            "timeout_seconds": 10,
            "notify_on_fail": 0,
            "notify_on_recover": 0,
        },
        token=admin_token,
    )
    assert job.status_code == 201
    job_id = job.json()["id"]

    denied = api.post_json(f"/api/webhooks/generate/{job_id}", {}, token=alice_token)
    assert denied.status_code == 403

    generated = api.post_json(f"/api/webhooks/generate/{job_id}", {}, token=admin_token)
    assert generated.status_code == 200
    secret = generated.json()["webhook_secret"]

    triggered = api.post_json(f"/api/webhooks/trigger/{secret}", {})
    assert triggered.status_code == 200
    assert triggered.json()["triggered_by"] == "webhook"

    executions = wait_until(
        lambda: (
            response
            if (response := api.get(f"/api/executions/job/{job_id}", token=admin_token)).status_code
            == 200
            and response.json()
            else None
        ),
        timeout=10,
    )
    assert executions is not None
    assert executions.json()[0]["triggered_by"] == "webhook"

    revoked = api.delete(f"/api/webhooks/revoke/{job_id}", token=admin_token)
    assert revoked.status_code == 200

    invalid = api.post_json(f"/api/webhooks/trigger/{secret}", {})
    assert invalid.status_code == 404


def test_webhook_trigger_rejects_invalid_payloads(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    admin_token = admin.json()["token"]

    job = api.post_json(
        "/api/jobs/",
        {
            "name": "Webhook Validation Job",
            "command": "echo webhook_validation",
            "job_type": "shell",
            "cron_expr": "* * * * *",
            "enabled": 1,
            "env_vars": "{}",
            "tags": "[]",
            "retry_count": 0,
            "retry_delay": 1,
            "timeout_seconds": 10,
            "notify_on_fail": 0,
            "notify_on_recover": 0,
        },
        token=admin_token,
    )
    assert job.status_code == 201

    generated = api.post_json(f"/api/webhooks/generate/{job.json()['id']}", {}, token=admin_token)
    assert generated.status_code == 200
    secret = generated.json()["webhook_secret"]

    invalid_json = api.request(
        "POST",
        f"/api/webhooks/trigger/{secret}",
        data="not-json",
        headers={"Content-Type": "text/plain"},
    )
    assert invalid_json.status_code == 400
    assert "valid JSON" in invalid_json.json()["error"]

    invalid_shape = api.post_json(f"/api/webhooks/trigger/{secret}", ["bad"])
    assert invalid_shape.status_code == 400
    assert "JSON object" in invalid_shape.json()["error"]


def test_role_and_ownership_enforcement(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    admin_token = admin.json()["token"]

    alice = api.register("alice", "Alice123!")
    assert alice.status_code == 201
    alice_token = alice.json()["token"]

    admin_job = api.post_json(
        "/api/jobs/",
        {
            "name": "Admin Job",
            "command": "echo admin",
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
        token=admin_token,
    )
    assert admin_job.status_code == 201
    admin_job_id = admin_job.json()["id"]

    update = api.put_json(
        f"/api/jobs/{admin_job_id}",
        {
            "name": "Hacked",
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
        token=alice_token,
    )
    assert update.status_code == 403

    run = api.post_json(f"/api/jobs/{admin_job_id}/run", {}, token=alice_token)
    assert run.status_code == 403

    users = api.get("/api/auth/users", token=admin_token)
    assert users.status_code == 200
    alice_id = next(row["id"] for row in users.json() if row["username"] == "alice")
    admin_id = next(row["id"] for row in users.json() if row["username"] == "admin")

    cannot_self_delete = api.delete(f"/api/auth/users/{alice_id}", token=alice_token)
    assert cannot_self_delete.status_code == 403

    admin_cannot_self_delete = api.delete(f"/api/auth/users/{admin_id}", token=admin_token)
    assert admin_cannot_self_delete.status_code == 400

    pipeline = api.post_json(
        "/api/pipelines/",
        {
            "name": "Admin Pipe",
            "steps": [{"job_id": admin_job_id, "stop_on_fail": True}],
            "enabled": 1,
        },
        token=admin_token,
    )
    assert pipeline.status_code == 201
    pipeline_id = pipeline.json()["id"]

    alice_pipeline_view = api.get(f"/api/pipelines/{pipeline_id}/runs", token=alice_token)
    assert alice_pipeline_view.status_code == 403


def test_user_cannot_bind_job_to_another_users_node(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    admin_token = admin.json()["token"]

    alice = api.register("alice", "Alice123!")
    assert alice.status_code == 201
    alice_token = alice.json()["token"]

    node = api.post_json(
        "/api/nodes/",
        {
            "name": "Admin Node",
            "host": "127.0.0.1",
            "port": 22,
            "username": "root",
            "password": "",
            "ssh_key_path": "/tmp/admin-node-key",
        },
        token=admin_token,
    )
    assert node.status_code == 201
    node_id = node.json()["id"]

    created = api.post_json(
        "/api/jobs/",
        {
            "name": "Hijack Node",
            "command": "echo nope",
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
    assert created.status_code == 403
    assert "node_id is not accessible" in created.json()["error"]


def test_bulk_actions_reject_missing_job_ids(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    admin_token = admin.json()["token"]

    job = api.post_json(
        "/api/jobs/",
        {
            "name": "Bulk Job",
            "command": "echo bulk",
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
        token=admin_token,
    )
    assert job.status_code == 201
    job_id = job.json()["id"]

    bulk = api.post_json(
        "/api/jobs/bulk",
        {"action": "enable", "ids": [job_id, 999999]},
        token=admin_token,
    )
    assert bulk.status_code == 404
    assert "not found" in bulk.json()["error"]
