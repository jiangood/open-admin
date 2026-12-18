from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from open_admin.app import create_app
from open_admin.core.utils import encode_web_password
from helpers import make_settings
from open_admin.core.utils import now as oa_now


def make_client(tmp_path: Path, **kwargs):
    settings = make_settings(tmp_path, "more.db", **kwargs)
    app = create_app(settings)
    return app, TestClient(app)


def login(client, password, username="admin", **params):
    return client.post(
        "/api/auth/login",
        json={"username": username, "password": encode_web_password(password)},
        params=params,
    )


def login_admin(app, client):
    pw = app.state.initial_admin_password
    assert login(client, pw).json()["success"] is True
    assert client.post(
        "/api/user-center/update-pwd", json={"newPassword": "Admin@1234"}
    ).json()["success"] is True
    assert login(client, "Admin@1234").json()["success"] is True


def test_remaining_system_endpoints(tmp_path: Path):
    app, client = make_client(tmp_path)
    login_admin(app, client)

    # role grant users / option endpoints
    assert client.get("/api/sys-role/biz-tree").json()["data"][0]["key"] == "1"
    assert client.get("/api/sys-role/options", params={"searchText": "管理"}).json()["data"]
    assert client.get("/api/sys-role/page", params={"keyword": "管理"}).json()["data"]["totalElements"] == 1
    assert client.get("/api/sys-role/user-list", params={"id": "1"}).json()["data"]["selectedKeys"] == ["1"]
    r = client.get("/api/sys-role/user-page", params={"name": "管理"})
    assert r.json()["data"]["totalElements"] == 1
    assert client.get("/api/sys-role/user-by-ids", params={"ids": "1"}).json()["data"][0]["account"] == "admin"
    r = client.post("/api/sys-role/grant-users", json={"id": "1", "userIdList": ["1"]})
    assert r.json()["success"] is True

    # user options / tree / by-ids / pwd-strength
    opts = client.get("/api/sys-user/options").json()["data"]
    assert opts[0]["value"] == "1"
    assert client.get("/api/sys-user/by-ids", params={"ids": ["1"]}).json()["data"][0]["account"] == "admin"
    user_tree = client.get("/api/sys-user/tree").json()["data"]
    assert user_tree[0]["key"] == "1"
    assert client.get(
        "/api/sys-user/pwd-strength", params={"password": "Admin@1234"}
    ).json()["success"] is True
    assert client.get(
        "/api/sys-user/pwd-strength", params={"password": "GEN-abcdef123456"}
    ).json()["success"] is False
    assert client.get(
        "/api/sys-user/pwd-strength", params={"password": "123456"}
    ).json()["success"] is False

    # org trees and options
    assert len(client.get("/api/sys-org/type-options").json()["data"]) == 2
    assert client.get("/api/sys-org/unit-tree").json()["data"][0]["key"] == "1"
    dept_tree = client.get("/api/sys-org/dept-tree").json()["data"]
    assert dept_tree[0]["key"] == "1" and dept_tree[0]["children"][0]["key"] == "2"
    assert client.get("/api/sys-org/all-tree").json()["data"][0]["key"] == "1"

    # org & dict & config update endpoints not covered elsewhere
    r = client.post(
        "/api/sys-org/create", json={"pid": "1", "name": "临时部门", "type": 2, "enabled": True}
    )
    org_id = next(
        c["key"]
        for c in client.get("/api/sys-org/tree").json()["data"][0]["children"]
        if c["title"] == "临时部门"
    )
    assert client.post(
        "/api/sys-org/update",
        json={"id": org_id, "pid": "1", "name": "临时部门2", "type": 2, "enabled": True, "seq": 9},
    ).json()["success"] is True
    assert client.post("/api/sys-org/delete", json={"id": org_id}).json()["success"] is True

    type_id = client.post(
        "/api/dict/type-create",
        json={"typeCode": "customType", "typeLabel": "自定义类型", "enabled": True},
    ).json()["data"]
    assert client.post(
        "/api/dict/type-update",
        json={"id": type_id, "typeCode": "customType", "typeLabel": "自定义类型2", "enabled": True, "seq": 8},
    ).json()["success"] is True
    type_options = client.get("/api/dict/type-options", params={"searchText": "自定义"}).json()["data"]
    assert type_options[0]["value"] == "customType"
    assert client.post("/api/dict/type-delete", json={"id": type_id}).json()["success"] is True

    val = client.get("/api/sys-config/value", params={"key": "sys.ui.menu-mode"}).json()["data"]
    assert val["value"] == "top_side"

    # shell endpoints
    my_orgs = client.get("/api/my-orgs").json()["data"]
    assert my_orgs["currentOrgId"] == "1"
    assert my_orgs["tree"][0]["title"] == "默认单位"
    assert client.post("/api/switch-org", json={"orgId": "999"}).json()["success"] is False
    assert client.post("/api/switch-org", json={"orgId": "1"}).json()["success"] is True
    menu_tree = client.get("/api/sys-menu/menu-tree").json()["data"]
    assert menu_tree[0]["key"] == "sys"

    # file upload plain field (used by DirectUploader fallback)
    r = client.post(
        "/api/sys-file/upload",
        files={"file": ("doc.pdf", b"%PDF-1.4 test", "application/pdf")},
        data={"isPublic": "false"},
    )
    payload = r.json()
    assert payload["success"] is True
    obj = payload["data"]["objectName"]
    assert obj.startswith("private/")
    assert payload["location"] == f"/api/file/{obj}"
    assert client.get("/api/sys-file/detail", params={"objectName": obj}).json()["data"]["status"] == "TEMP"

    # upload disallowed type
    r = client.post(
        "/api/sys-file/upload",
        files={"file": ("evil.exe", b"MZ", "application/octet-stream")},
    )
    assert r.json()["success"] is False
    assert "不允许上传" in r.json()["message"]

    # dateRange filter parsing on log page and center logs
    today = oa_now().strftime("%Y-%m-%d")
    r = client.get("/api/sys-log/page", params={"dateRange": f"{today}/{today}"})
    assert r.json()["data"]["totalElements"] >= 1
    center_logs = client.get("/api/user-center/logs").json()["data"]
    assert center_logs["totalElements"] >= 1

    # config value error for unknown key
    assert client.get("/api/sys-config/value", params={"key": "nope"}).json()["success"] is False


def test_login_lockout_and_session_limit(tmp_path: Path):
    app, client = make_client(
        tmp_path, login_lock_max_attempts=2, login_lock_minutes=5, max_sessions=1
    )
    pw = app.state.initial_admin_password
    assert login(client, pw).json()["success"] is True
    # force password change so we know a stable password
    client.post("/api/user-center/update-pwd", json={"newPassword": "Admin@1234"})
    assert login(client, "Admin@1234").json()["success"] is True

    # second client blocked by max_sessions=1
    client2 = TestClient(app)
    r = login(client2, "Admin@1234")
    assert r.json()["success"] is False
    assert r.json()["code"] == 10005
    assert "别处登录" in r.json()["message"]

    # after logout, login works
    client.post("/api/auth/logout")
    assert login(client2, "Admin@1234").json()["success"] is True

    # lockout after failed attempts
    client3 = TestClient(app)
    assert login(client3, "Wrong@1234").json()["code"] == 10001
    assert login(client3, "Wrong@1234").json()["code"] == 10001
    r = login(client3, "Admin@1234")
    assert r.json()["success"] is False
    assert r.json()["code"] == 10002
    assert "锁定" in r.json()["message"]


def test_auto_load_menus_from_resources_dir(monkeypatch, tmp_path: Path):
    resources = tmp_path / "resources"
    resources.mkdir()
    (resources / "menu-biz.yml").write_text(
        """
menus:
  biz:
    name: 业务模块
    seq: 10
  biz-auto:
    pid: biz
    name: 自动加载
    path: /biz/auto
    icon: AppstoreOutlined
""",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    settings = make_settings(tmp_path, "menu-auto.db")
    app = create_app(settings)
    client = TestClient(app)
    login_admin(app, client)
    info = client.get("/api/menu-info").json()["data"]
    assert info["pathMenuMap"]["/biz/auto"]["id"] == "biz-auto"

    settings_explicit = make_settings(tmp_path, "menu-explicit.db", resources_dir=resources)
    app2 = create_app(settings_explicit)
    client2 = TestClient(app2)
    login_admin(app2, client2)
    info2 = client2.get("/api/menu-info").json()["data"]
    assert info2["pathMenuMap"]["/biz/auto"]["id"] == "biz-auto"


def test_custom_menu_dir_and_reset_admin_password(tmp_path: Path):
    menu_dir = tmp_path / "menus"
    menu_dir.mkdir()
    (menu_dir / "menu-biz.yml").write_text(
        """
menus:
  biz:
    name: 业务模块
    seq: 10
  biz-demo:
    pid: biz
    name: 示例业务
    path: /biz/demo
    icon: AppstoreOutlined
    perms:
      - {name: 读取, code: read}
""",
        encoding="utf-8",
    )
    settings = make_settings(tmp_path, "menu.db", menu_dir=menu_dir)
    app = create_app(settings)
    client = TestClient(app)
    login_admin(app, client)
    info = client.get("/api/menu-info").json()["data"]
    assert info["pathMenuMap"]["/biz/demo"]["id"] == "biz-demo"
    roots = [n["key"] for n in info["menuTree"]]
    assert "biz" in roots and "sys" in roots
    # admin has wildcard plus custom menu perms
    perms = client.get("/api/public/login-info").json()["data"]["loginInfo"]["permissions"]
    assert "biz-demo:read" in perms

    # reset admin password via helper preserves forced-change semantics
    from open_admin.core.seed import reset_admin_password
    from open_admin.database import make_engine, make_session_factory

    engine = make_engine(settings.db_url)
    factory = make_session_factory(engine)
    with factory() as db:
        new_password = reset_admin_password(db, settings)
        db.commit()
    assert new_password and new_password.startswith("GEN-")
    client2 = TestClient(app)
    assert login(client2, new_password).json()["success"] is True
    assert client2.get("/api/public/login-info").json()["data"]["needUpdatePwd"] is True
