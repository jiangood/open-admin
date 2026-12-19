from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from open_admin.app import create_app
from open_admin.core.utils import encode_web_password, now
from open_admin.models import SysSession, SysUser
from helpers import make_settings


def _login(client: TestClient, password: str) -> None:
    r = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": encode_web_password(password)},
    )
    assert r.json()["success"] is True


def test_expired_session_is_deleted_on_access(tmp_path: Path):
    app = create_app(make_settings(tmp_path, "expired-session.db"))
    client = TestClient(app)
    _login(client, app.state.initial_admin_password)
    token = client.cookies.get("JSESSIONID")
    assert token
    with app.state.session_factory() as db:
        sess = db.get(SysSession, token)
        sess.expires_at = now() - timedelta(minutes=1)
        db.commit()

    r = client.get("/api/menu-info")
    assert r.status_code == 401
    with app.state.session_factory() as db:
        assert db.get(SysSession, token) is None


def test_disabled_user_session_is_deleted_on_access(tmp_path: Path):
    app = create_app(make_settings(tmp_path, "disabled-session.db"))
    client = TestClient(app)
    _login(client, app.state.initial_admin_password)
    token = client.cookies.get("JSESSIONID")
    assert token
    with app.state.session_factory() as db:
        user = db.get(SysUser, "1")
        user.enabled = False
        db.commit()

    r = client.get("/api/menu-info")
    assert r.status_code == 401
    with app.state.session_factory() as db:
        assert db.get(SysSession, token) is None


def test_startup_cleanup_removes_expired_sessions(tmp_path: Path):
    settings = make_settings(tmp_path, "session-cleanup.db")
    app = create_app(settings)
    current = now()
    with app.state.session_factory() as db:
        db.add(
            SysSession(
                id="expired-sid",
                user_id="1",
                username="admin",
                login_time=current - timedelta(hours=4),
                expires_at=current - timedelta(minutes=1),
                remember_me=False,
            )
        )
        db.add(
            SysSession(
                id="active-sid",
                user_id="1",
                username="admin",
                login_time=current,
                expires_at=current + timedelta(minutes=30),
                remember_me=False,
            )
        )
        db.commit()

    app2 = create_app(settings)
    with app2.state.session_factory() as db:
        assert db.get(SysSession, "expired-sid") is None
        assert db.get(SysSession, "active-sid") is not None
