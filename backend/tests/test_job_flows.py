from conftest import wait_until


def test_manual_job_run_persists_execution_and_live_events(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    token = admin.json()["token"]

    create_job = api.post_json(
        "/api/jobs/",
        {
            "name": "Fast Echo",
            "command": "echo val_is_$TEST_VAR",
            "job_type": "shell",
            "cron_expr": "* * * * *",
            "enabled": 0,
            "env_vars": '{"TEST_VAR":"injected"}',
            "tags": "[]",
            "retry_count": 0,
            "retry_delay": 1,
            "timeout_seconds": 10,
            "notify_on_fail": 0,
            "notify_on_recover": 0,
        },
        token=token,
    )
    assert create_job.status_code == 201
    job_id = create_job.json()["id"]

    queued = api.post_json(f"/api/jobs/{job_id}/run", {}, token=token)
    assert queued.status_code == 200
    queue_id = queued.json()["queue_id"]

    executions = wait_until(
        lambda: (
            response
            if (response := api.get(f"/api/executions/job/{job_id}", token=token)).status_code
            == 200
            and response.json()
            else None
        ),
        timeout=10,
    )
    assert executions is not None
    latest = executions.json()[0]
    assert latest["exit_code"] == 0
    assert "injected" in latest["stdout"]

    live = api.get(f"/api/executions/job/{job_id}/live?queue_id={queue_id}", token=token)
    assert live.status_code == 200
    assert len(live.json()) > 0

    listed = api.get("/api/jobs/", token=token)
    assert listed.status_code == 200
    stored = next(row for row in listed.json() if row["id"] == job_id)
    assert "env_vars" not in stored
    assert stored["has_env_vars"] is True


def test_sync_manual_job_run_returns_queued_result_outside_inline_debug(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    token = admin.json()["token"]

    create_job = api.post_json(
        "/api/jobs/",
        {
            "name": "Queued sync run",
            "command": "echo queued-result",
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
        token=token,
    )
    assert create_job.status_code == 201
    job_id = create_job.json()["id"]

    response = api.post_json(f"/api/jobs/{job_id}/run?wait=1", {}, token=token)
    assert response.status_code == 200
    result = response.json()
    assert result["job_id"] == job_id
    assert result["exit_code"] == 0
    assert result["stdout"].strip() == "queued-result"
