import requests
from conftest import TEST_INITIAL_ADMIN_BOOTSTRAP_TOKEN


def _new_session_client(base_url):
    session = requests.Session()

    class SessionClient:
        def request(self, method, path, token=None, api_key=None, **kwargs):
            headers = kwargs.pop("headers", {})
            if token:
                headers["Authorization"] = f"Bearer {token}"
            if api_key:
                headers["X-API-Key"] = api_key
            return session.request(
                method,
                f"{base_url}{path}",
                headers=headers,
                timeout=10,
                **kwargs,
            )

        def post_json(self, path, payload, token=None, api_key=None):
            return self.request("POST", path, token=token, api_key=api_key, json=payload)

        def get(self, path, token=None, api_key=None):
            return self.request("GET", path, token=token, api_key=api_key)

        def delete(self, path, token=None):
            return self.request("DELETE", path, token=token)

        def login(self, username, password):
            return self.post_json("/api/auth/login", {"username": username, "password": password})

    return SessionClient()


def test_logout_sessions_and_password_reset(api):
    registered = api.register("admin", "Admin123!")
    assert registered.status_code == 201

    login = api.login("admin", "Admin123!")
    assert login.status_code == 200
    token = login.json()["token"]

    me = api.get("/api/auth/me", token=token)
    assert me.status_code == 200

    sessions = api.get("/api/auth/sessions", token=token)
    assert sessions.status_code == 200
    session_rows = sessions.json()
    assert len(session_rows) >= 1

    revoke = api.delete(f"/api/auth/sessions/{session_rows[0]['id']}", token=token)
    assert revoke.status_code == 200

    logout = api.post_json("/api/auth/logout", {}, token=token)
    assert logout.status_code == 200

    revoked_me = api.get("/api/auth/me", token=token)
    assert revoked_me.status_code == 401

    reset_request = api.post_json("/api/auth/password-reset/request", {"username": "admin"})
    assert reset_request.status_code == 200
    reset_token = reset_request.json()["reset_token"]

    reset_confirm = api.post_json(
        "/api/auth/password-reset/confirm",
        {"token": reset_token, "new_password": "Admin456!"},
    )
    assert reset_confirm.status_code == 200

    old_login = api.login("admin", "Admin123!")
    assert old_login.status_code == 401

    new_login = api.login("admin", "Admin456!")
    assert new_login.status_code == 200


def test_password_change_revokes_current_sessions(api):
    registered = api.register("admin", "Admin123!")
    assert registered.status_code == 201
    token = registered.json()["token"]

    sessions_before = api.get("/api/auth/sessions", token=token)
    assert sessions_before.status_code == 200
    assert len(sessions_before.json()) >= 1

    changed = api.post_json(
        "/api/auth/password/change",
        {"current_password": "Admin123!", "new_password": "Admin456!"},
        token=token,
    )
    assert changed.status_code == 200
    assert changed.json()["reauth_required"] is True

    me_after = api.get("/api/auth/me", token=token)
    assert me_after.status_code == 401

    refresh_after = api.post_json("/api/auth/refresh", {})
    assert refresh_after.status_code == 401

    old_login = api.login("admin", "Admin123!")
    assert old_login.status_code == 401

    new_login = api.login("admin", "Admin456!")
    assert new_login.status_code == 200


def test_revoking_one_session_only_blocks_that_refresh_token(api):
    bootstrap = _new_session_client(api.base_url)
    registered = bootstrap.post_json(
        "/api/auth/register",
        {
            "username": "admin",
            "password": "Admin123!",
            "bootstrap_token": TEST_INITIAL_ADMIN_BOOTSTRAP_TOKEN,
        },
    )
    assert registered.status_code == 201
    bootstrap_token = registered.json()["token"]
    bootstrap_logout = bootstrap.post_json("/api/auth/logout", {}, token=bootstrap_token)
    assert bootstrap_logout.status_code == 200

    current = _new_session_client(api.base_url)
    current_login = current.login("admin", "Admin123!")
    assert current_login.status_code == 200
    token = current_login.json()["token"]

    before_second_login = current.get("/api/auth/sessions", token=token)
    assert before_second_login.status_code == 200
    active_before = {
        row["id"] for row in before_second_login.json() if row["revoked_at"] is None
    }

    second = _new_session_client(api.base_url)
    second_login = second.login("admin", "Admin123!")
    assert second_login.status_code == 200

    sessions = current.get("/api/auth/sessions", token=token)
    assert sessions.status_code == 200
    rows = [row for row in sessions.json() if row["revoked_at"] is None]
    assert len(rows) == len(active_before) + 1

    second_session_id = next(row["id"] for row in rows if row["id"] not in active_before)
    revoked = current.delete(f"/api/auth/sessions/{second_session_id}", token=token)
    assert revoked.status_code == 200

    second_refresh = second.post_json("/api/auth/refresh", {})
    assert second_refresh.status_code == 401

    current_me = current.get("/api/auth/me", token=token)
    assert current_me.status_code == 200
    assert current_me.json()["username"] == "admin"

    sessions_after = current.get("/api/auth/sessions", token=token)
    assert sessions_after.status_code == 200
    active_after = [row for row in sessions_after.json() if row["revoked_at"] is None]
    assert all(row["id"] != second_session_id for row in active_after)


def test_password_change_forces_logout_across_multiple_protected_routes(api):
    registered = api.register("admin", "Admin123!")
    assert registered.status_code == 201
    token = registered.json()["token"]

    changed = api.post_json(
        "/api/auth/password/change",
        {"current_password": "Admin123!", "new_password": "Admin456!"},
        token=token,
    )
    assert changed.status_code == 200
    assert changed.json()["reauth_required"] is True

    me_after = api.get("/api/auth/me", token=token)
    assert me_after.status_code == 401

    sessions_after = api.get("/api/auth/sessions", token=token)
    assert sessions_after.status_code == 401

    jobs_after = api.get("/api/jobs/", token=token)
    assert jobs_after.status_code == 401

    refresh_after = api.post_json("/api/auth/refresh", {})
    assert refresh_after.status_code == 401


def test_admin_can_issue_password_reset_for_another_user(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    admin_token = admin.json()["token"]

    user = api.register("alice", "Alice123!")
    assert user.status_code == 201

    users = api.get("/api/auth/users", token=admin_token)
    assert users.status_code == 200
    alice_id = next(row["id"] for row in users.json() if row["username"] == "alice")

    issued = api.post_json(f"/api/auth/users/{alice_id}/password-reset", {}, token=admin_token)
    assert issued.status_code == 200
    assert issued.json()["message"] == "Password reset issued"
    reset_token = issued.json()["reset_token"]

    confirm = api.post_json(
        "/api/auth/password-reset/confirm",
        {"token": reset_token, "new_password": "Alice456!"},
    )
    assert confirm.status_code == 200

    old_login = api.login("alice", "Alice123!")
    assert old_login.status_code == 401

    new_login = api.login("alice", "Alice456!")
    assert new_login.status_code == 200
