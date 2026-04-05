from conftest import wait_until


def test_pipeline_run_and_backup_scope(api):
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

    alice_job = api.post_json(
        "/api/jobs/",
        {
            "name": "Alice Job",
            "command": "echo alice",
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
    assert alice_job.status_code == 201

    pipeline = api.post_json(
        "/api/pipelines/",
        {"name": "Main", "steps": [{"job_id": admin_job_id, "stop_on_fail": True}], "enabled": 1},
        token=admin_token,
    )
    assert pipeline.status_code == 201
    pipeline_id = pipeline.json()["id"]

    run = api.post_json(f"/api/pipelines/{pipeline_id}/run", {}, token=admin_token)
    assert run.status_code == 200

    runs = wait_until(
        lambda: (
            response
            if (
                response := api.get(f"/api/pipelines/{pipeline_id}/runs", token=admin_token)
            ).status_code
            == 200
            and response.json()
            and response.json()[0]["status"] in {"success", "failed", "cancelled"}
            else None
        ),
        timeout=10,
    )
    assert runs is not None
    assert runs.json()[0]["status"] == "success"

    admin_export = api.get("/api/backup/export", token=admin_token)
    alice_export = api.get("/api/backup/export", token=alice_token)
    assert admin_export.status_code == 200
    assert alice_export.status_code == 200
    assert admin_export.json()["count"] > alice_export.json()["count"]
