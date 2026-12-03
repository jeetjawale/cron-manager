def test_pipeline_routes_validate_required_name_and_steps(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    token = admin.json()["token"]
    job = api.post_json(
        "/api/jobs/",
        {
            "name": "Pipe Job",
            "command": "echo pipe",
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
    assert job.status_code == 201
    job_id = job.json()["id"]

    missing_name = api.post_json(
        "/api/pipelines/",
        {"steps": [], "enabled": 1},
        token=token,
    )
    assert missing_name.status_code == 400
    assert "name is required" in missing_name.json()["error"]

    bad_steps = api.post_json(
        "/api/pipelines/",
        {"name": "Broken", "steps": "not-a-list", "enabled": 1},
        token=token,
    )
    assert bad_steps.status_code == 400
    assert "steps must be a list" in bad_steps.json()["error"]

    missing_job = api.post_json(
        "/api/pipelines/",
        {"name": "Broken", "steps": [{"job_id": 999999, "stop_on_fail": True}], "enabled": 1},
        token=token,
    )
    assert missing_job.status_code == 400
    assert "does not exist" in missing_job.json()["error"]

    duplicate_job = api.post_json(
        "/api/pipelines/",
        {
            "name": "Broken",
            "steps": [
                {"job_id": job_id, "stop_on_fail": True},
                {"job_id": job_id, "stop_on_fail": True},
            ],
            "enabled": 1,
        },
        token=token,
    )
    assert duplicate_job.status_code == 400
    assert "duplicates an earlier step" in duplicate_job.json()["error"]

    bad_stop_on_fail = api.post_json(
        "/api/pipelines/",
        {"name": "Broken", "steps": [{"job_id": job_id, "stop_on_fail": "yes"}], "enabled": 1},
        token=token,
    )
    assert bad_stop_on_fail.status_code == 400
    assert "stop_on_fail must be a boolean" in bad_stop_on_fail.json()["error"]


def test_pipeline_update_validates_required_name_and_steps(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    token = admin.json()["token"]
    job = api.post_json(
        "/api/jobs/",
        {
            "name": "Pipe Job",
            "command": "echo pipe",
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
    assert job.status_code == 201
    job_id = job.json()["id"]

    created = api.post_json(
        "/api/pipelines/",
        {"name": "Valid Pipe", "steps": [{"job_id": job_id, "stop_on_fail": True}], "enabled": 1},
        token=token,
    )
    assert created.status_code == 201
    pipeline_id = created.json()["id"]

    missing_name = api.put_json(
        f"/api/pipelines/{pipeline_id}",
        {"steps": [], "enabled": 1},
        token=token,
    )
    assert missing_name.status_code == 400
    assert "name is required" in missing_name.json()["error"]

    bad_steps = api.put_json(
        f"/api/pipelines/{pipeline_id}",
        {"name": "Still Valid", "steps": {"job_id": 1}, "enabled": 1},
        token=token,
    )
    assert bad_steps.status_code == 400
    assert "steps must be a list" in bad_steps.json()["error"]

    bad_enabled = api.put_json(
        f"/api/pipelines/{pipeline_id}",
        {
            "name": "Still Valid",
            "steps": [{"job_id": job_id, "stop_on_fail": True}],
            "enabled": "yes",
        },
        token=token,
    )
    assert bad_enabled.status_code == 400
    assert "enabled must be a boolean" in bad_enabled.json()["error"]


def test_pipeline_rejects_inaccessible_step_jobs_for_regular_users(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    admin_token = admin.json()["token"]

    alice = api.register("alice", "Alice123!")
    assert alice.status_code == 201
    alice_token = alice.json()["token"]

    admin_job = api.post_json(
        "/api/jobs/",
        {
            "name": "Admin Only Job",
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

    created = api.post_json(
        "/api/pipelines/",
        {
            "name": "Bad Pipe",
            "steps": [{"job_id": admin_job_id, "stop_on_fail": True}],
            "enabled": 1,
        },
        token=alice_token,
    )
    assert created.status_code == 403
    assert "not accessible" in created.json()["error"]
