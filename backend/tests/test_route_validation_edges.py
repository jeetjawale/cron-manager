def test_executions_query_validation(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    token = admin.json()["token"]

    bad_limit = api.get("/api/executions/?limit=abc", token=token)
    assert bad_limit.status_code == 400
    assert "limit must be an integer" in bad_limit.json()["error"]

    bad_since = api.get("/api/executions/job/999/live?since_id=abc", token=token)
    assert bad_since.status_code == 400
    assert "since_id must be an integer" in bad_since.json()["error"]


def test_audit_query_validation(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    token = admin.json()["token"]

    bad_limit = api.get("/api/audit/?limit=abc", token=token)
    assert bad_limit.status_code == 400
    assert "limit must be an integer" in bad_limit.json()["error"]


def test_node_port_validation(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    token = admin.json()["token"]

    created = api.post_json(
        "/api/nodes/",
        {
            "name": "Bad Port",
            "host": "127.0.0.1",
            "port": "not-a-port",
            "username": "root",
            "password": "",
            "ssh_key_path": "",
        },
        token=token,
    )
    assert created.status_code == 400
    assert "port must be an integer" in created.json()["error"]

    ok = api.post_json(
        "/api/nodes/",
        {
            "name": "Good Node",
            "host": "127.0.0.1",
            "port": 22,
            "username": "root",
            "password": "",
            "ssh_key_path": "/tmp/test-node-key",
        },
        token=token,
    )
    assert ok.status_code == 201
    node_id = ok.json()["id"]

    updated = api.put_json(
        f"/api/nodes/{node_id}",
        {"port": "still-not-a-port"},
        token=token,
    )
    assert updated.status_code == 400
    assert "port must be an integer" in updated.json()["error"]


def test_node_ssh_key_path_must_stay_within_configured_root(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    token = admin.json()["token"]

    created = api.post_json(
        "/api/nodes/",
        {
            "name": "Bad Key Path",
            "host": "127.0.0.1",
            "port": 22,
            "username": "root",
            "password": "",
            "ssh_key_path": "/etc/ssh/id_rsa",
        },
        token=token,
    )
    assert created.status_code == 400
    assert "ssh_key_path must stay within" in created.json()["error"]


def test_job_ssh_key_path_must_stay_within_configured_root(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    token = admin.json()["token"]

    created = api.post_json(
        "/api/jobs/",
        {
            "name": "Bad Job Key Path",
            "command": "echo nope",
            "job_type": "ssh",
            "ssh_host": "127.0.0.1",
            "ssh_user": "root",
            "ssh_key_path": "/etc/ssh/id_rsa",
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
    assert created.status_code == 400
    assert "ssh_key_path must stay within" in created.json()["error"]


def test_node_host_validation(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    token = admin.json()["token"]

    bad_url = api.post_json(
        "/api/nodes/",
        {
            "name": "Bad Host",
            "host": "https://example.com/path",
            "port": 22,
            "username": "root",
            "password": "secret",
            "ssh_key_path": "",
        },
        token=token,
    )
    assert bad_url.status_code == 400
    assert "host must be a hostname or IP, not a URL" in bad_url.json()["error"]

    bad_user_host = api.post_json(
        "/api/nodes/",
        {
            "name": "Bad Host 2",
            "host": "root@example.com",
            "port": 22,
            "username": "root",
            "password": "secret",
            "ssh_key_path": "",
        },
        token=token,
    )
    assert bad_user_host.status_code == 400
    assert "host must not include a username" in bad_user_host.json()["error"]


def test_backup_import_requires_jobs_list(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    token = admin.json()["token"]

    invalid = api.post_json("/api/backup/import", {"jobs": {}}, token=token)
    assert invalid.status_code == 400
    assert "Invalid backup format" in invalid.json()["error"]


def test_backup_import_rejects_secret_bearing_payloads(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    token = admin.json()["token"]

    invalid = api.post_json(
        "/api/backup/import",
        {
            "jobs": [
                {
                    "name": "Unsafe Import",
                    "command": "echo nope",
                    "job_type": "shell",
                    "env_vars": '{"API_KEY":"secret"}',
                }
            ]
        },
        token=token,
    )
    assert invalid.status_code == 200
    assert invalid.json()["imported"] == 0
    assert "raw env_vars" in invalid.json()["errors"][0]


def test_initial_admin_requires_explicit_bootstrap_token(api):
    rejected = api.register("admin", "Admin123!", bootstrap_token="wrong-token")
    assert rejected.status_code == 403
    assert "bootstrap_token" in rejected.json()["error"]


def test_password_based_node_is_rejected_in_production_runtime(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    token = admin.json()["token"]

    created = api.post_json(
        "/api/nodes/",
        {
            "name": "Password Node",
            "host": "127.0.0.1",
            "port": 22,
            "username": "root",
            "password": "secret",
            "ssh_key_path": "",
        },
        token=token,
    )
    assert created.status_code == 400
    assert (
        "SSH key path" in created.json()["error"]
        or "password-based remote nodes" in created.json()["error"]
    )


def test_node_test_connection_failure_returns_error_status(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    token = admin.json()["token"]

    created = api.post_json(
        "/api/nodes/",
        {
            "name": "Unreachable Node",
            "host": "127.0.0.1",
            "port": 65022,
            "username": "root",
            "password": "",
            "ssh_key_path": "/tmp/test-node-key",
        },
        token=token,
    )
    assert created.status_code == 201
    node_id = created.json()["id"]

    tested = api.post_json(f"/api/nodes/{node_id}/test", {}, token=token)
    assert tested.status_code == 400
    assert tested.json()["status"] == "error"
    assert "Connection failed" in tested.json()["message"]


def test_analytics_scope_applies_to_recent_failures_and_sparkline(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    token = admin.json()["token"]

    job = api.post_json(
        "/api/jobs/",
        {
            "name": "Analytics Job",
            "command": "echo analytics",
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

    limited = api.post_json(
        "/api/auth/api-keys",
        {"name": "jobs-only-key", "permissions": ["view_own_jobs"]},
        token=token,
    )
    assert limited.status_code == 201
    api_key = limited.json()["api_key"]

    denied_failures = api.get("/api/analytics/recent_failures", api_key=api_key)
    assert denied_failures.status_code == 403

    denied_sparkline = api.get(f"/api/analytics/sparkline/{job_id}", api_key=api_key)
    assert denied_sparkline.status_code == 403
