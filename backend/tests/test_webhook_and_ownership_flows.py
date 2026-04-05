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
