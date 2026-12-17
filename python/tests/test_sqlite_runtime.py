from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import text

from open_admin.app import create_app
from open_admin.core import security
from open_admin.core.utils import encode_web_password, now
from open_admin.models import SysSession
from helpers import make_settings


def test_sqlite_wal_mode(tmp_path: Path):
    app = create_app(make_settings(tmp_path, "wal.db"))
    with app.state.engine.connect() as conn:
        mode = conn.execute(text("PRAGMA journal_mode")).scalar()
    assert str(mode).lower() == "wal"


def test_session_touch_is_throttled(tmp_path: Path):
    app = create_app(make_settings(tmp_path, "touch.db"))
    client = TestClient(app)
    password = app.state.initial_admin_password
    r = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": encode_web_password(password)},
    )
    assert r.json()["success"] is True
    token = client.cookies.get("JSESSIONID")
    assert token
    with app.state.session_factory() as db:
        sess = db.get(SysSession, token)
        assert sess is not None
        sess.last_active_time = now()
        sess.expires_at = now() + timedelta(minutes=180)
        before_expiry = sess.expires_at
        db.commit()
    assert client.get("/api/user-center/info").json()["success"] is True
    with app.state.session_factory() as db:
        sess = db.get(SysSession, token)
        assert sess.last_active_time == sess.login_time or sess.expires_at == before_expiry
    with app.state.session_factory() as db:
        sess = db.get(SysSession, token)
        stale = now() - timedelta(seconds=security.SESSION_TOUCH_INTERVAL_SECONDS + 5)
        sess.last_active_time = stale
        old_expiry = stale + timedelta(minutes=10)
        sess.expires_at = old_expiry
        db.commit()
    assert client.get("/api/user-center/info").json()["success"] is True
    with app.state.session_factory() as db:
        sess = db.get(SysSession, token)
        assert sess.last_active_time is not None and sess.last_active_time > stale
        assert sess.expires_at is not None and sess.expires_at > old_expiry
