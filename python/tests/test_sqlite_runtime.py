from __future__ import annotations

import os
import sqlite3
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from open_admin.app import create_app
from open_admin.core import security
from open_admin.core.security import resolve_session
from open_admin.core.utils import encode_web_password, now
from open_admin.models import SysSession
from helpers import make_settings

pytestmark = pytest.mark.skipif(bool(os.environ.get("TEST_DATABASE_URL")), reason="SQLite 专用运行时测试")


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


def test_session_touch_commits_before_long_request(tmp_path: Path):
    app = create_app(make_settings(tmp_path, "touch_lock.db"))
    client = TestClient(app)
    password = app.state.initial_admin_password
    r = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": encode_web_password(password)},
    )
    assert r.json()["success"] is True
    token = client.cookies.get("JSESSIONID")
    with app.state.session_factory() as db:
        sess = db.get(SysSession, token)
        assert sess is not None
        stale = now() - timedelta(seconds=security.SESSION_TOUCH_INTERVAL_SECONDS + 5)
        sess.last_active_time = stale
        assert sess.expires_at is not None
        sess.expires_at = stale + timedelta(minutes=1)
        db.commit()
    request = SimpleNamespace(
        cookies={"JSESSIONID": token},
        app=SimpleNamespace(state=app.state),
        state=SimpleNamespace(),
    )
    with app.state.session_factory() as db:
        sess, user = resolve_session(request, db, touch=True)
        assert sess is not None and user is not None
        # Any pending ORM change would otherwise hold the SQLite write lock.
        db.flush()
        # The touch was committed inside resolve_session; another connection can write immediately.
        other = sqlite3.connect(str(tmp_path / "touch_lock.db"), timeout=0.2, isolation_level=None)
        try:
            other.execute("BEGIN IMMEDIATE")
            other.execute("ROLLBACK")
        finally:
            other.close()
