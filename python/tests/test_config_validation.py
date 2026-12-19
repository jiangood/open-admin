from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from open_admin import (
    ConfigGroupDef,
    ConfigSpec,
    create_app,
    register_config_group,
    unregister_config_group,
)
from open_admin.core.utils import encode_web_password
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


def test_config_update_validates_spec_constraints(tmp_path: Path):
    register_config_group(
        ConfigGroupDef(
            code="cfg-validation-test",
            label="配置校验测试",
            items=[
                ConfigSpec(key="cfgv.int", label="整数项", type="int", default=5, min=1, max=10),
                ConfigSpec(key="cfgv.float", label="小数项", type="float", default=1.5, min=0.5, max=2.5),
                ConfigSpec(key="cfgv.bool", label="布尔项", type="bool", default=False),
                ConfigSpec(
                    key="cfgv.select",
                    label="选项项",
                    type="select",
                    default="a",
                    options=[{"value": "a", "label": "A"}, {"value": "b", "label": "B"}],
                ),
                ConfigSpec(key="cfgv.list", label="列表项", type="list", default=[], required=True),
                ConfigSpec(key="cfgv.text", label="文本项", type="string", default="x", allow_empty=False),
            ],
        ),
        replace=True,
    )
    try:
        app = create_app(make_settings(tmp_path, "config-validation.db"))
        client = _setup_admin(app)

        def update(key: str, value):
            return client.post(
                "/api/sys-config/update",
                json={"values": [{"key": key, "value": value}]},
            ).json()

        r = update("cfgv.int", 11)
        assert r["success"] is False and "不能大于 10" in r["message"]
        r = update("cfgv.int", "abc")
        assert r["success"] is False and "需为整数" in r["message"]
        assert update("cfgv.int", "8")["success"] is True
        assert client.get("/api/sys-config/value", params={"key": "cfgv.int"}).json()["data"]["value"] == 8

        r = update("cfgv.float", 0.1)
        assert r["success"] is False and "不能小于 0.5" in r["message"]
        r = update("cfgv.float", "NaN")
        assert r["success"] is False and "需为数字" in r["message"]
        assert update("cfgv.float", "2.25")["success"] is True

        r = update("cfgv.bool", "maybe")
        assert r["success"] is False and "需为布尔值" in r["message"]
        assert update("cfgv.bool", "false")["success"] is True
        assert client.get("/api/sys-config/value", params={"key": "cfgv.bool"}).json()["data"]["value"] is False

        r = update("cfgv.select", "c")
        assert r["success"] is False and "取值不在可选范围内" in r["message"]
        assert update("cfgv.select", "b")["success"] is True

        r = update("cfgv.list", [])
        assert r["success"] is False and "不能为空" in r["message"]
        assert update("cfgv.list", "a, b")["success"] is True
        assert client.get("/api/sys-config/value", params={"key": "cfgv.list"}).json()["data"]["value"] == ["a", "b"]

        r = update("cfgv.text", " ")
        assert r["success"] is False and "不能为空" in r["message"]
    finally:
        unregister_config_group("cfg-validation-test")
