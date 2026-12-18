from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from open_admin.app import create_app
from open_admin.core.utils import encode_web_password, process_uptime_seconds
from helpers import make_settings


def test_process_uptime_seconds_is_monotonic_and_non_negative():
    first = process_uptime_seconds()
    assert first >= 0
    assert process_uptime_seconds() >= first


def test_sys_config_system_ignores_overridden_started_at(tmp_path: Path):
    app = create_app(make_settings(tmp_path, "started.db"))
    client = TestClient(app)
    pwd = app.state.initial_admin_password
    r = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": encode_web_password(pwd)},
    )
    assert r.json()["success"] is True

    r = client.get("/api/sys-config/system")
    assert r.status_code == 200 and r.json()["success"] is True
    items = {i["key"]: i for i in r.json()["data"]["items"]}
    assert items["sys.start-time"]["value"].endswith("秒")

    # 业务代码覆盖 app.state.started_at 不应影响框架运行时长（与 Java SystemParamService 一致）
    app.state.started_at = time.time()
    r = client.get("/api/sys-config/system")
    assert r.status_code == 200 and r.json()["success"] is True
    assert "sys.start-time" in {i["key"] for i in r.json()["data"]["items"]}

    app.state.started_at = None
    r = client.get("/api/sys-config/system")
    assert r.status_code == 200 and r.json()["success"] is True
