def _fake_private_key(label):
    marker = "PRIVATE " "KEY"
    return (
        "-----BEGIN OPENSSH "
        f"{marker}-----\n{label}\n"
        "-----END OPENSSH "
        f"{marker}-----"
    )


def test_create_list_and_delete_ssh_credentials(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    token = admin.json()["token"]

    created = api.post_json(
        "/api/ssh-credentials/",
        {
            "name": "Deploy Key",
            "private_key": _fake_private_key("abc123"),
        },
        token=token,
    )
    assert created.status_code == 201
    body = created.json()
    assert body["name"] == "Deploy Key"
    assert "private_key" not in body
    assert body["fingerprint"]

    listed = api.get("/api/ssh-credentials/", token=token)
    assert listed.status_code == 200
    assert any(row["id"] == body["id"] for row in listed.json())

    deleted = api.delete(f"/api/ssh-credentials/{body['id']}", token=token)
    assert deleted.status_code == 200


def test_node_can_use_managed_ssh_credential(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    token = admin.json()["token"]

    credential = api.post_json(
        "/api/ssh-credentials/",
        {
            "name": "Node Key",
            "private_key": _fake_private_key("nodekey"),
        },
        token=token,
    )
    assert credential.status_code == 201
    credential_id = credential.json()["id"]

    node = api.post_json(
        "/api/nodes/",
        {
            "name": "Managed Node",
            "host": "127.0.0.1",
            "port": 22,
            "username": "root",
            "password": "",
            "ssh_key_path": "",
            "ssh_credential_id": credential_id,
        },
        token=token,
    )
    assert node.status_code == 201
    assert node.json()["ssh_credential_id"] == credential_id
    assert node.json()["ssh_credential_name"] == "Node Key"


def test_ssh_job_can_reference_managed_credential(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    token = admin.json()["token"]

    credential = api.post_json(
        "/api/ssh-credentials/",
        {
            "name": "SSH Job Key",
            "private_key": _fake_private_key("sshjob"),
        },
        token=token,
    )
    assert credential.status_code == 201

    job = api.post_json(
        "/api/jobs/",
        {
            "name": "Managed SSH Job",
            "command": "uptime",
            "job_type": "ssh",
            "ssh_host": "127.0.0.1",
            "ssh_port": 22,
            "ssh_user": "root",
            "ssh_credential_id": credential.json()["id"],
            "ssh_key_path": "",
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
    assert job.json()["ssh_credential_id"] == credential.json()["id"]
    assert job.json()["has_ssh_credential"] is True
