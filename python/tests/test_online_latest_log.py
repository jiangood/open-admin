from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from open_admin.app import create_app
from open_admin.core.utils import encode_web_password, now
from open_admin.models import SysLog, SysSession, uuid7
from helpers import make_settings


def _setup_admin(app) -> TestClient:
    client = TestClient(app)
    password = app.state.initial_admin_password
    r = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": encode_web_password(password)},
    )
    assert r.json()["success"] is True
    r = client.post(
        "/api/user-center/update-pwd", json={"newPassword": "Admin@1234"}
    )
    assert r.json()["success"] is True
    r = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": encode_web_password("Admin@1234")},
    )
    assert r.json()["success"] is True
    return client


def _log_at(user_id: str, ip: str, operation: str, when) -> SysLog:
    return SysLog(
        id=uuid7(),
        operation=operation,
        operation_time=when,
        user_id=user_id,
        username="admin",
        ip=ip,
    )


def test_online_page_selects_latest_log_per_user_and_ip(tmp_path: Path):
    app = create_app(make_settings(tmp_path, "online-latest.db"))
    client = _setup_admin(app)
    base = now().replace(microsecond=0)
    latest_time = base - timedelta(minutes=1)
    other_time = base - timedelta(minutes=2)
    with app.state.session_factory() as db:
        session = db.query(SysSession).filter(SysSession.user_id == "1").first()
        assert session is not None
        session.ip = "10.0.0.1"
        db.add(
            SysSession(
                id="sid-other-ip",
                user_id="1",
                username="admin",
                name="管理员",
                ip="10.0.0.2",
                login_time=base,
                last_active_time=base,
                expires_at=base + timedelta(minutes=30),
                remember_me=False,
            )
        )
        db.add_all(
            [
                _log_at("1", "10.0.0.1", "旧操作", base - timedelta(minutes=30)),
                _log_at("1", "10.0.0.1", "最新操作", latest_time),
                _log_at("1", "10.0.0.2", "另一IP操作", other_time),
            ]
        )
        db.commit()

    page = client.get("/api/sys-online-user/page").json()["data"]
    rows = {
        item["ip"]: item
        for item in page["content"]
        if item["userId"] == "1"
    }
    assert rows["10.0.0.1"]["lastOperation"] == "最新操作"
    assert rows["10.0.0.1"]["lastOperationTime"] == latest_time.strftime(
        "%Y-%m-%d %H:%M:%S"
    )
    assert rows["10.0.0.2"]["lastOperation"] == "另一IP操作"
    assert rows["10.0.0.2"]["lastOperationTime"] == other_time.strftime(
        "%Y-%m-%d %H:%M:%S"
    )
