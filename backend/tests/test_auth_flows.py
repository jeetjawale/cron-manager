from conftest import wait_until


def test_invites_and_api_keys(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    admin_token = admin.json()["token"]

    alice = api.register("alice", "Alice123!")
    assert alice.status_code == 201

    invite = api.post_json(
        "/api/auth/invites",
        {"role": "manager", "email": "bob@example.com", "expires_hours": 24},
        token=admin_token,
    )
    assert invite.status_code == 201
    invite_body = invite.json()
    assert invite_body["token"].startswith("cmi_")

    bob = api.register("bob", "Bob1234!", invite_token=invite_body["token"])
    assert bob.status_code == 201
    assert bob.json()["role"] == "manager"

    reused = api.register("bobby", "Bobby123!", invite_token=invite_body["token"])
    assert reused.status_code in {400, 409, 429}
    if reused.status_code != 429:
        assert "Invite token" in reused.json()["error"] or "already used" in reused.json()["error"]

    api_key_response = api.post_json(
        "/api/auth/api-keys",
        {"name": "suite-key", "permissions": ["view_own_jobs", "edit_jobs"]},
        token=admin_token,
    )
    assert api_key_response.status_code == 201
    api_key = api_key_response.json()["api_key"]

    me = api.get("/api/auth/me", api_key=api_key)
    assert me.status_code == 200
    assert me.json()["username"] == "admin"

    invites = wait_until(lambda: api.get("/api/auth/invites", token=admin_token))
    assert invites is not None
    assert invites.status_code == 200
    assert all(row["email"] != "bob@example.com" for row in invites.json())


def test_invite_creation_validates_expires_hours(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    admin_token = admin.json()["token"]

    invalid = api.post_json(
        "/api/auth/invites",
        {"role": "user", "expires_hours": "abc"},
        token=admin_token,
    )
    assert invalid.status_code == 400
    assert "expires_hours must be an integer" in invalid.json()["error"]
