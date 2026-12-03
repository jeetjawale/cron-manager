import sys
from pathlib import Path

from flask import Flask

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def test_connection_context_closes_connection_on_success(monkeypatch):
    import models.database as database

    events = []

    class FakeConn:
        def rollback(self):
            events.append("rollback")

        def close(self):
            events.append("close")

    fake_conn = FakeConn()
    monkeypatch.setattr(database, "get_connection", lambda: fake_conn)

    with database.connection_context() as conn:
        assert conn is fake_conn

    assert events == ["close"]


def test_connection_context_rolls_back_and_closes_on_error(monkeypatch):
    import models.database as database

    events = []

    class FakeConn:
        def rollback(self):
            events.append("rollback")

        def close(self):
            events.append("close")

    fake_conn = FakeConn()
    monkeypatch.setattr(database, "get_connection", lambda: fake_conn)

    try:
        with database.connection_context():
            raise RuntimeError("boom")
    except RuntimeError:
        pass
    else:
        assert False, "connection_context should re-raise inner exceptions"

    assert events == ["rollback", "close"]


def test_backup_import_rolls_back_failed_rows_and_continues(monkeypatch):
    import routes.backup as backup

    calls = {"rollback": 0, "commit": 0, "close": 0}

    class FakeConn:
        def __init__(self):
            self.aborted = False

        def execute(self, query, params=None):
            if "INSERT INTO jobs" in query:
                if self.aborted:
                    raise RuntimeError("current transaction is aborted")
                if params["name"] == "Bad Job":
                    self.aborted = True
                    raise RuntimeError("duplicate key value violates unique constraint")
            return self

        def commit(self):
            calls["commit"] += 1

        def rollback(self):
            calls["rollback"] += 1
            self.aborted = False

        def close(self):
            calls["close"] += 1

    fake_conn = FakeConn()
    monkeypatch.setattr(
        backup, "get_request_user", lambda: {"id": 1, "role": "admin", "username": "admin"}
    )
    monkeypatch.setattr(backup, "request_has_permission", lambda user, perm: True)
    monkeypatch.setattr(backup, "get_connection", lambda: fake_conn)
    monkeypatch.setattr(backup, "record_audit_event", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        backup,
        "import_job_params",
        lambda job, user_id: {"user_id": user_id, "name": job["name"]},
    )

    app = Flask(__name__)
    with app.test_request_context(
        "/api/backup/import",
        method="POST",
        json={"jobs": [{"name": "Bad Job"}, {"name": "Good Job"}]},
    ):
        response = backup.import_jobs.__wrapped__()

    assert response.status_code == 200
    body = response.get_json()
    assert body["imported"] == 1
    assert body["rejected"] == 1
    assert "Bad Job" in body["errors"][0]
    assert calls == {"rollback": 1, "commit": 1, "close": 1}


def test_rewrite_positional_params_preserves_literals():
    import models.database as database

    assert (
        database._rewrite_positional_params("SELECT * FROM tbl WHERE id = ?")
        == "SELECT * FROM tbl WHERE id = %s"
    )
    assert (
        database._rewrite_positional_params("SELECT * FROM tbl WHERE msg = 'What?' AND id = ?")
        == "SELECT * FROM tbl WHERE msg = 'What?' AND id = %s"
    )
    assert (
        database._rewrite_positional_params("WHERE a = 'it''s ?' AND b = ?")
        == "WHERE a = 'it''s ?' AND b = %s"
    )
    assert (
        database._rewrite_positional_params('SELECT "col_?" FROM tbl WHERE x = ?')
        == 'SELECT "col_?" FROM tbl WHERE x = %s'
    )
