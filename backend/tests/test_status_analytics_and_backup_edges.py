from conftest import wait_until


def _create_shell_job(api, token, name, command, env_vars="{}", enabled=0):
    response = api.post_json(
        "/api/jobs/",
        {
            "name": name,
            "command": command,
            "job_type": "shell",
            "cron_expr": "* * * * *",
            "enabled": enabled,
            "env_vars": env_vars,
            "tags": "[]",
            "retry_count": 0,
            "retry_delay": 1,
            "timeout_seconds": 10,
            "notify_on_fail": 0,
            "notify_on_recover": 0,
        },
        token=token,
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_status_badge_and_analytics_filters(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    admin_token = admin.json()["token"]

    alice = api.register("alice", "Alice123!")
    assert alice.status_code == 201
    alice_token = alice.json()["token"]

    admin_job_id = _create_shell_job(
        api,
        admin_token,
        "Analytics Admin",
        "echo injected_value",
        env_vars='{"TRACE":"admin"}',
    )
    alice_job_id = _create_shell_job(api, alice_token, "Analytics Alice", "echo alice")

    run_admin = api.post_json(f"/api/jobs/{admin_job_id}/run", {}, token=admin_token)
    assert run_admin.status_code == 200

    wait_until(
        lambda: (
            response
            if (
                response := api.get(f"/api/executions/job/{admin_job_id}", token=admin_token)
            ).status_code
            == 200
            and response.json()
            else None
        ),
        timeout=10,
    )

    status_jobs = api.get("/api/status/jobs", token=admin_token)
    assert status_jobs.status_code == 200
    assert any(row["id"] == admin_job_id for row in status_jobs.json())

    status_detail = api.get(f"/api/status/jobs/{admin_job_id}", token=admin_token)
    assert status_detail.status_code == 200
    assert status_detail.json()["job"]["id"] == admin_job_id
    assert status_detail.json()["job"]["ssh_password"] is False
    assert status_detail.json()["job"]["webhook_enabled"] is False
    assert "env_vars" not in status_detail.json()["job"]
    assert status_detail.json()["job"]["has_env_vars"] is True
    assert "webhook_secret" not in status_detail.json()["job"]
    assert len(status_detail.json()["executions"]) >= 1

    status_denied = api.get(f"/api/status/jobs/{admin_job_id}", token=alice_token)
    assert status_denied.status_code == 403

    badge = api.get(f"/api/status/badge/{admin_job_id}")
    assert badge.status_code == 200
    assert "<svg" in badge.text

    executions_search = api.get("/api/executions/?q=injected_value", token=admin_token)
    assert executions_search.status_code == 200
    assert any(row["job_id"] == admin_job_id for row in executions_search.json())

    executions_pass = api.get("/api/executions/?status=pass", token=admin_token)
    assert executions_pass.status_code == 200
    assert all(row["exit_code"] == 0 for row in executions_pass.json())

    summary_admin = api.get("/api/analytics/summary", token=admin_token)
    summary_alice = api.get("/api/analytics/summary", token=alice_token)
    assert summary_admin.status_code == 200
    assert summary_alice.status_code == 403
    assert summary_admin.json()["total_runs"] >= 1

    spark_admin = api.get(f"/api/analytics/sparkline/{admin_job_id}", token=admin_token)
    assert spark_admin.status_code == 200

    spark_denied = api.get(f"/api/analytics/sparkline/{admin_job_id}", token=alice_token)
    assert spark_denied.status_code == 403

    alice_execs = api.get("/api/executions/", token=alice_token)
    assert alice_execs.status_code == 200
    assert (
        all(row["job_id"] == alice_job_id for row in alice_execs.json())
        if alice_execs.json()
        else True
    )


def test_backup_import_edges(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    admin_token = admin.json()["token"]

    job_id = _create_shell_job(
        api,
        admin_token,
        "Backup Source",
        "echo backup",
        env_vars='{"SECRET":"value"}',
    )

    exported = api.get("/api/backup/export", token=admin_token)
    assert exported.status_code == 200
    body = exported.json()
    assert body["count"] >= 1
    assert all("id" not in row for row in body["jobs"])
    assert all("env_vars" not in row for row in body["jobs"])
    assert all("webhook_secret" not in row for row in body["jobs"])
    assert any(row.get("has_env_vars") for row in body["jobs"])

    one_job = {"version": "1.0", "jobs": [body["jobs"][0]]}
    imported = api.post_json("/api/backup/import", one_job, token=admin_token)
    assert imported.status_code == 200
    assert imported.json()["imported"] == 1
    assert imported.json()["errors"] == []

    invalid = api.post_json("/api/backup/import", {"not_jobs": True}, token=admin_token)
    assert invalid.status_code == 400

    listed = api.get("/api/jobs/", token=admin_token)
    assert listed.status_code == 200
    assert len(listed.json()) >= 2
    assert any(row["id"] == job_id for row in listed.json())
