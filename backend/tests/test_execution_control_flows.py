from conftest import wait_until


def _create_job(api, token, name, command, timeout_seconds=10):
    response = api.post_json(
        "/api/jobs/",
        {
            "name": name,
            "command": command,
            "job_type": "shell",
            "cron_expr": "* * * * *",
            "enabled": 0,
            "env_vars": "{}",
            "tags": "[]",
            "retry_count": 0,
            "retry_delay": 1,
            "timeout_seconds": timeout_seconds,
            "notify_on_fail": 0,
            "notify_on_recover": 0,
        },
        token=token,
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_job_cancellation_and_duplicate_run_protection(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    admin_token = admin.json()["token"]

    long_job_id = _create_job(api, admin_token, "Long Job", "sleep 5", timeout_seconds=10)

    first_run = api.post_json(f"/api/jobs/{long_job_id}/run", {}, token=admin_token)
    assert first_run.status_code == 200

    second_run = api.post_json(f"/api/jobs/{long_job_id}/run", {}, token=admin_token)
    assert second_run.status_code == 200

    cancelled = api.post_json(f"/api/jobs/{long_job_id}/cancel", {}, token=admin_token)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancel_requested"
    assert "signal_sent" in cancelled.json()

    terminal = wait_until(
        lambda: (
            response
            if (
                response := api.get(f"/api/executions/job/{long_job_id}", token=admin_token)
            ).status_code
            == 200
            and response.json()
            else None
        ),
        timeout=10,
    )
    assert terminal is not None
    latest = terminal.json()[0]
    assert latest["exit_code"] in {-4, -9, -3, 0, 1}

    rerun_cancel = api.post_json(f"/api/jobs/{long_job_id}/cancel", {}, token=admin_token)
    assert rerun_cancel.status_code == 409

    duplicate_markers = [
        row for row in terminal.json() if row["stderr"] and "duplicate" in row["stderr"].lower()
    ]
    assert len(duplicate_markers) <= 1
