from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient
from sqlalchemy import inspect

import open_admin
from open_admin import (
    ConfigGroupDef,
    ok,
    ConfigSpec,
    Settings,
    create_app,
    register_config_group,
    unregister_config_group,
    upgrade_database,
)
from open_admin.core.utils import encode_web_password
from open_admin.database import make_engine
from helpers import make_settings


def _login_admin(client: TestClient, app) -> None:
    r = client.post(
        "/api/auth/login",
        json={
            "username": "admin",
            "password": encode_web_password(app.state.initial_admin_password),
        },
    )
    assert r.json()["success"] is True
    assert client.post(
        "/api/user-center/update-pwd", json={"newPassword": "Admin@1234"}
    ).json()["success"] is True
    r = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": encode_web_password("Admin@1234")},
    )
    assert r.json()["success"] is True


def test_public_exports_and_version():
    assert re.fullmatch(r"\d+\.\d+\.\d+(?:(?:a|b|rc)\d+)?(?:\.dev\d+)?", open_admin.__version__)
    for name in [
        "create_app",
        "Settings",
        "ok",
        "err",
        "require_perm",
        "write_log",
        "register_job",
        "register_config_group",
        "Base",
        "AuditMixin",
        "upgrade_database",
    ]:
        assert hasattr(open_admin, name)


def test_business_config_group_registration(tmp_path: Path):
    group = ConfigGroupDef(
        code="biz-ext-test",
        label="业务扩展",
        description="测试注册的业务参数",
        seq=30,
        items=[
            ConfigSpec(
                key="biz.ext.greeting",
                label="提示语",
                type="string",
                default="hello",
                public=True,
            ),
            ConfigSpec(
                key="biz.ext.limit",
                label="上限",
                type="int",
                default=10,
                min=1,
                max=100,
            ),
        ],
    )
    register_config_group(group, replace=True)
    try:
        with pytest.raises(ValueError):
            register_config_group(group)
        with pytest.raises(ValueError):
            register_config_group(
                ConfigGroupDef(
                    code="biz-ext-dup",
                    label="重复键",
                    items=[ConfigSpec(key="biz.ext.greeting", label="重复", type="string")],
                )
            )
        with pytest.raises(ValueError):
            unregister_config_group("site")

        app = create_app(make_settings(tmp_path, "ext.db"))
        client = TestClient(app)
        r = client.get("/api/public/site-info")
        assert r.json()["data"]["config"]["biz.ext.greeting"] == "hello"

        _login_admin(client, app)
        groups = client.get("/api/sys-config/items").json()["data"]["groups"]
        codes = [g["code"] for g in groups]
        assert codes.index("mail") < codes.index("biz-ext-test")
        r = client.post(
            "/api/sys-config/update",
            json={
                "values": [
                    {"key": "biz.ext.greeting", "value": "changed"},
                    {"key": "biz.ext.limit", "value": 42},
                ]
            },
        )
        assert r.json()["success"] is True
        assert client.get("/api/public/site-info").json()["data"]["config"]["biz.ext.greeting"] == "changed"
        value = client.get("/api/sys-config/value", params={"key": "biz.ext.limit"}).json()["data"]
        assert value["value"] == 42
        r = client.post("/api/sys-config/reset", json={"keys": ["biz.ext.greeting"]})
        assert r.json()["success"] is True
        assert client.get("/api/public/site-info").json()["data"]["config"]["biz.ext.greeting"] == "hello"
    finally:
        unregister_config_group("biz-ext-test")
    from open_admin.core.config_specs import SPECS

    assert "biz.ext.greeting" not in SPECS


def test_upgrade_database_uses_packaged_migrations(tmp_path: Path):
    settings = Settings(
        data_dir=tmp_path,
        database_url=f"sqlite:///{tmp_path / 'migrated.db'}",
        debug=True,
    )
    settings.ensure_dirs()
    upgrade_database(settings)
    engine = make_engine(settings.db_url)
    tables = set(inspect(engine).get_table_names())
    engine.dispose()
    assert {"alembic_version", "sys_user", "sys_role", "sys_org", "sys_job", "sys_task_log"} <= tables


def test_business_router_added_after_create_app_beats_api_static_mount(tmp_path: Path):
    app = create_app(make_settings(tmp_path, "router.db"))
    router = APIRouter()

    @router.get("/ping")
    def ping():
        return ok("pong")

    app.include_router(router, prefix="/api")

    @app.get("/api/direct-ping")
    def direct_ping():
        return ok("direct-pong")

    client = TestClient(app)
    r = client.get("/api/ping")
    assert r.status_code == 200 and r.json()["data"] == "pong"
    r = client.get("/api/direct-ping")
    assert r.status_code == 200 and r.json()["data"] == "direct-pong"
    assert client.get("/api/avatars/avatar-1.svg").status_code == 200
