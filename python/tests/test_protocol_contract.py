from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from open_admin.app import create_app
from open_admin.core.utils import encode_web_password
from helpers import make_settings


def _client(tmp_path: Path) -> TestClient:
    app = create_app(make_settings(tmp_path, "protocol.db"))
    client = TestClient(app)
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
    return client


def _walk(nodes):
    for node in nodes or []:
        yield node
        yield from _walk(node.get("children"))


def test_menu_info_matches_java_contract(tmp_path: Path):
    client = _client(tmp_path)
    data = client.get("/api/menu-info").json()["data"]
    user_menu = data["menuMap"]["sys-user"]
    assert user_menu["permCodes"] == [
        "sys-user:read",
        "sys-user:create",
        "sys-user:update",
        "sys-user:delete",
        "sys-user:reset-password",
        "sys-user:grant-permission",
    ]
    assert user_menu["permNames"] == [
        "读取",
        "创建",
        "更新",
        "删除",
        "重置密码",
        "分配权限",
    ]
    assert data["pathMenuMap"]["/system/user"]["permCodes"] == user_menu["permCodes"]
    for node in _walk(data["menuTree"]):
        assert isinstance(node.get("path"), str)
        assert "parentKey" not in node


def test_option_payloads_include_data_field(tmp_path: Path):
    client = _client(tmp_path)
    for path in (
        "/api/sys-user/options",
        "/api/sys-role/options",
        "/api/sys-org/type-options",
        "/api/dict/type-options",
        "/api/job/job-class-options",
    ):
        items = client.get(path).json()["data"]
        assert items, path
        assert all("data" in item for item in items), path
    groups = client.get("/api/sys-config/items").json()["data"]["groups"]
    for group in groups:
        for item in group["items"]:
            for option in item.get("options") or []:
                assert "data" in option


def test_dict_type_tree_includes_audit_columns(tmp_path: Path):
    client = _client(tmp_path)
    rows = client.get("/api/dict/type-tree").json()["data"]
    nodes = list(_walk(rows))
    assert nodes
    assert all("createUser" in node and "updateUser" in node for node in nodes)
