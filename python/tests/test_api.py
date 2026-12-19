from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from open_admin.app import create_app
from open_admin.core.utils import encode_web_password
from open_admin.models import SysRole
from helpers import make_settings


@pytest.fixture()
def app(tmp_path: Path):
    return create_app(make_settings(tmp_path, "test.db"))


@pytest.fixture()
def client(app):
    return TestClient(app)


def login(client, password: str, username: str = "admin", **params):
    return client.post(
        "/api/auth/login",
        json={"username": username, "password": encode_web_password(password)},
        params=params,
    )


def setup_admin(client, app):
    password = app.state.initial_admin_password
    r = login(client, password)
    assert r.status_code == 200 and r.json()["success"] is True
    r = client.post(
        "/api/user-center/update-pwd",
        json={"newPassword": "Admin@1234"},
    )
    assert r.json()["success"] is True
    r = login(client, "Admin@1234")
    assert r.json()["success"] is True
    return client


def test_public_and_login_flow(client, app):
    r = client.get("/api/public/site-info")
    data = r.json()["data"]
    assert data["title"] == "管理系统"
    assert data["rememberMeDays"] == 7
    assert data["config"]["sys.ui.menu-mode"] == "top_side"

    r = client.get("/api/public/avatar-presets")
    presets = r.json()["data"]["presets"]
    assert len(presets) == 12
    assert presets[0]["key"] == "preset:avatar-1"
    assert presets[0]["url"] == "/api/avatars/avatar-1.svg"

    r = client.get("/api/public/login-info")
    assert r.status_code == 200
    assert r.json()["success"] is False
    assert r.json()["message"] == "未登录"

    r = client.get("/api/menu-info")
    assert r.status_code == 401
    assert r.json()["code"] == 401

    r = login(client, "Wrong@1234")
    assert r.json()["success"] is False
    assert r.json()["code"] == 10001

    # password strength check on login
    r = login(client, "123456")
    assert r.json()["success"] is False
    assert r.json()["code"] == 10004

    initial = app.state.initial_admin_password
    r = login(client, initial, rememberMe=True)
    assert r.json()["success"] is True
    assert client.cookies.get("JSESSIONID")

    r = client.get("/api/public/login-info")
    info = r.json()["data"]
    assert info["login"] is True
    assert info["needUpdatePwd"] is True
    assert info["loginInfo"]["account"] == "admin"
    assert info["loginInfo"]["permissions"] == ["*"] or "*" in info["loginInfo"]["permissions"]
    assert any(d["typeCode"] == "articlePosition" for d in info["dictInfo"])
    assert "HEADER_AVATAR_DROPDOWN" in info["siteArticles"]

    r = client.get("/api/menu-info")
    menu = r.json()["data"]
    assert any(item["key"] == "sys" for item in menu["menuTree"])
    assert menu["pathMenuMap"]["/system/article"]["id"] == "article"

    r = client.get("/api/user-center/info")
    assert r.json()["data"]["account"] == "admin"
    assert r.json()["data"]["lastLoginTime"] is not None

    r = client.get("/api/user-center/shortcuts")
    assert r.json()["data"] == []
    r = client.get("/api/user-center/shortcut-options")
    options = r.json()["data"]
    assert any(node["key"] == "sys" for node in options)

    # change forced password without old password, invalidates session
    r = client.post("/api/user-center/update-pwd", json={"newPassword": "Admin@1234"})
    assert r.json()["success"] is True
    r = client.get("/api/public/login-info")
    assert r.json()["success"] is False
    r = client.get("/api/menu-info")
    assert r.status_code == 401

    assert login(client, "Admin@1234").json()["success"] is True
    r = client.get("/api/public/login-info")
    assert r.json()["data"]["needUpdatePwd"] is False

    # changing password later requires old password
    r = client.post(
        "/api/user-center/update-pwd",
        json={"oldPassword": "Wrong@1234", "newPassword": "Admin@5678"},
    )
    assert r.json()["success"] is False
    assert r.json()["message"] == "旧密码不正确"
    r = client.post(
        "/api/user-center/update-pwd",
        json={"oldPassword": "Admin@1234", "newPassword": "Admin@5678"},
    )
    assert r.json()["success"] is True
    assert login(client, "Admin@5678").json()["success"] is True

    r = client.post("/api/auth/logout")
    assert r.json()["success"] is True
    assert client.get("/api/menu-info").status_code == 401


def test_article_and_file_flow(client, app):
    setup_admin(client, app)

    img_bytes = b"\xff\xd8\xff\xe0fake-jpeg"
    thumb_bytes = b"fake-thumb"
    r = client.post(
        "/api/sys-file/upload-image",
        files={
            "file": ("main.jpg", img_bytes, "image/jpeg"),
            "thumb": ("thumb.jpg", thumb_bytes, "image/jpeg"),
        },
        data={"isPublic": "true"},
    )
    uploaded = r.json()
    assert uploaded["success"] is True
    obj = uploaded["data"]["objectName"]
    thumb = uploaded["data"]["thumbObjectName"]
    assert obj.startswith("public/img/") and obj.endswith(".jpg")
    assert ".thumb." in thumb
    assert uploaded["location"] == f"/api/file/{obj}"

    r = client.post(
        "/api/sys-file/upload",
        files={"file": ("note.txt", b"hello python backend", "text/plain")},
        data={"isPublic": "true"},
    )
    uploaded_txt = r.json()
    txt_obj = uploaded_txt["data"]["objectName"]
    assert txt_obj.startswith("public/") and txt_obj.endswith(".txt")
    assert uploaded_txt["location"] == f"/api/file/{txt_obj}"

    # preview + download
    r = client.get(f"/api/file/{obj}")
    assert r.status_code == 200 and r.content == img_bytes
    r = client.get(f"/api/file/{obj}", params={"thumb": "true"})
    assert r.status_code == 200 and r.content == thumb_bytes
    r = client.get(f"/api/sys-file/download/{txt_obj}")
    assert r.status_code == 200 and r.content == b"hello python backend"

    # direct upload prepare must tell frontend to fall back to proxy upload
    r = client.post(
        "/api/sys-file/direct-upload/prepare",
        json={"originName": "a.txt", "size": 3, "isPublic": True},
    )
    assert r.json()["data"]["supported"] is False

    # uploaded files are temporary until attached
    r = client.get("/api/sys-file/page", params={"originName": "main.jpg"})
    assert r.json()["data"]["content"][0]["status"] == "TEMP"

    # create article attaching image + html content referencing text file
    content = f'<p>hello</p><img src="/api/file/{txt_obj}">'
    r = client.post(
        "/api/article/create",
        json={
            "code": "news-1",
            "title": "第一篇",
            "mainImage": obj,
            "content": content,
            "position": "HEADER_RIGHT",
            "seq": 1,
            "enabled": True,
        },
    )
    assert r.json()["success"] is True
    article_id = r.json()["data"]
    assert r.json()["message"] == "创建成功"

    # duplicate code
    r = client.post(
        "/api/article/create",
        json={"code": "news-1", "title": "重复", "position": "NONE"},
    )
    assert r.json()["success"] is False
    assert r.json()["message"] == "文章编码已存在"

    r = client.get("/api/article/page", params={"code": "news"})
    page = r.json()["data"]
    assert page["totalElements"] == 1
    row = page["content"][0]
    assert row["code"] == "news-1" and row["createUserLabel"] == "管理员"
    assert row["mainImage"] == obj
    assert row["position"] == "HEADER_RIGHT"

    r = client.get("/api/sys-file/detail", params={"objectName": obj})
    assert r.json()["data"]["status"] == "IN_USE"
    assert r.json()["data"]["joinTable"] == "sys_article"
    assert r.json()["data"]["joinId"] == article_id
    r = client.get("/api/sys-file/detail", params={"objectName": txt_obj})
    assert r.json()["data"]["status"] == "IN_USE"

    # second article cannot share the same file (atomic conflict, rollback)
    r = client.post(
        "/api/article/create",
        json={
            "code": "news-2",
            "title": "第二篇",
            "mainImage": obj,
            "position": "NONE",
        },
    )
    assert r.json()["success"] is False
    assert "文件已被其他业务记录引用" in r.json()["message"]
    r = client.get("/api/article/page", params={"code": "news-2"})
    assert r.json()["data"]["totalElements"] == 0

    # get-by-code (only enabled)
    r = client.get("/api/article/get-by-code", params={"code": "news-1"})
    assert r.json()["success"] is True
    assert r.json()["data"]["title"] == "第一篇"
    r = client.get("/api/article/list-by-position", params={"position": "HEADER_RIGHT"})
    assert len(r.json()["data"]) == 1

    # update article: replace main image; old image becomes PENDING_DELETE, new one IN_USE
    r = client.post(
        "/api/sys-file/upload-image",
        files={
            "file": ("new.png", b"new-image", "image/png"),
            "thumb": ("new-thumb.png", b"new-thumb", "image/png"),
        },
        data={"isPublic": "true"},
    )
    new_obj = r.json()["data"]["objectName"]
    r = client.post(
        "/api/article/update",
        json={
            "id": article_id,
            "code": "news-1",
            "title": "第一篇（改）",
            "mainImage": new_obj,
            "content": "<p>updated</p>",
            "position": "NONE",
            "seq": 2,
            "enabled": True,
        },
    )
    assert r.json()["success"] is True
    assert r.json()["message"] == "更新成功"
    r = client.get("/api/sys-file/detail", params={"objectName": obj})
    assert r.json()["data"]["status"] == "PENDING_DELETE"
    r = client.get("/api/sys-file/detail", params={"objectName": txt_obj})
    assert r.json()["data"]["status"] == "PENDING_DELETE"
    r = client.get("/api/sys-file/detail", params={"objectName": new_obj})
    assert r.json()["data"]["status"] == "IN_USE"

    # disable then get-by-code fails
    r = client.post(
        "/api/article/update",
        json={
            "id": article_id,
            "code": "news-1",
            "title": "第一篇（改）",
            "mainImage": new_obj,
            "content": "<p>updated</p>",
            "position": "NONE",
            "seq": 2,
            "enabled": False,
        },
    )
    assert r.json()["success"] is True
    r = client.get("/api/article/get-by-code", params={"code": "news-1"})
    assert r.json()["success"] is False and r.json()["message"] == "文章不存在"

    # delete article releases file
    r = client.post("/api/article/delete", json={"id": article_id})
    assert r.json()["success"] is True
    r = client.get("/api/sys-file/detail", params={"objectName": new_obj})
    assert r.json()["data"]["status"] == "PENDING_DELETE"

    # folder tree
    r = client.get("/api/sys-file/folder-tree")
    tree = r.json()["data"]
    assert tree[0]["key"] == "public"
    assert any(child["key"] == "public/img" for child in tree[0]["children"])

    # delete file record and batch delete
    r = client.post("/api/sys-file/delete", json={"value": obj})
    assert r.json()["success"] is True
    assert client.get("/api/sys-file/detail", params={"objectName": obj}).json()["data"] is None

    r = client.get("/api/sys-file/page")
    ids = [row["id"] for row in r.json()["data"]["content"]]
    assert ids
    r = client.post("/api/sys-file/delete-batch", json=ids)
    assert r.json()["data"] == len(ids)
    assert client.get("/api/sys-file/page").json()["data"]["totalElements"] == 0


def test_system_crud_and_permissions(client, app):
    setup_admin(client, app)
    login(client, "Wrong@1234")

    # config
    r = client.get("/api/sys-config/items")
    groups = r.json()["data"]["groups"]
    assert {"site", "ui", "mail"} <= {g["code"] for g in groups}
    title_item = next(i for g in groups for i in g["items"] if i["key"] == "sys.title")
    assert title_item["value"] == "管理系统" and title_item["overridden"] is False

    r = client.get("/api/sys-config/system")
    assert any(i["key"] == "sys.start-time" for i in r.json()["data"]["items"])

    r = client.post(
        "/api/sys-config/update",
        json={"values": [{"key": "sys.title", "value": "新标题"}, {"key": "sys.water-mark", "value": True}]},
    )
    assert r.json()["success"] is True
    site = client.get("/api/public/site-info").json()["data"]
    assert site["title"] == "新标题" and site["waterMark"] is True
    assert site["config"]["sys.water-mark"] is True

    r = client.post("/api/sys-config/reset", json={"keys": ["sys.title"]})
    assert client.get("/api/public/site-info").json()["data"]["title"] == "管理系统"
    r = client.post("/api/sys-config/reset", json={"keys": []})
    site = client.get("/api/public/site-info").json()["data"]
    assert site["waterMark"] is False

    # dict types & items
    r = client.get("/api/dict/type-tree")
    type_tree = r.json()["data"]
    assert type_tree[0]["typeLabel"] == "内置枚举"
    r = client.get("/api/dict/page", params={"typeCode": "articlePosition"})
    assert len(r.json()["data"]["content"]) == 4

    r = client.post(
        "/api/dict/type-create",
        json={"typeCode": "orderStatus", "typeLabel": "订单状态", "enabled": True, "seq": 10},
    )
    assert r.json()["success"] is True
    type_id = r.json()["data"]
    r = client.post(
        "/api/dict/type-create",
        json={"typeCode": "orderStatus", "typeLabel": "重复"},
    )
    assert r.json()["success"] is False
    r = client.post(
        "/api/dict/create",
        json={"typeCode": "orderStatus", "code": "DRAFT", "label": "草稿", "seq": 1},
    )
    assert r.json()["success"] is True
    item_id = r.json()["data"]
    r = client.post(
        "/api/dict/update",
        json={"id": item_id, "typeCode": "orderStatus", "code": "DRAFT", "label": "草稿箱", "seq": 2},
    )
    assert r.json()["success"] is True
    page = client.get("/api/dict/page", params={"typeCode": "orderStatus"}).json()["data"]
    assert page["content"][0]["label"] == "草稿箱"
    r = client.get("/api/public/login-info")
    assert any(d["label"] == "草稿箱" for d in r.json()["data"]["dictInfo"])
    r = client.post("/api/dict/delete", json={"id": item_id})
    assert r.json()["success"] is True
    r = client.post("/api/dict/type-delete", json={"id": type_id})
    assert r.json()["success"] is True
    assert client.get("/api/dict/page", params={"typeCode": "orderStatus"}).json()["data"]["content"] == []

    # org tree / CRUD / sort
    r = client.get("/api/sys-org/tree", params={"onlyShowEnabled": "true"})
    tree = r.json()["data"]
    assert tree[0]["key"] == "1" and tree[0]["title"] == "默认单位"
    r = client.get("/api/sys-org/detail", params={"id": "2"})
    assert r.json()["data"]["typeLabel"] == "部门"
    assert r.json()["data"]["parentName"] == "默认单位"

    r = client.post(
        "/api/sys-org/create",
        json={"pid": "1", "name": "研发部", "type": 2, "enabled": True, "seq": 5},
    )
    assert r.json()["success"] is True
    tree = client.get("/api/sys-org/tree").json()["data"]
    unit = tree[0]
    dev = next(child for child in unit["children"] if child["title"] == "研发部")
    r = client.post("/api/sys-org/delete", json={"id": dev["key"]})
    assert r.json()["success"] is True

    r = client.post(
        "/api/sys-org/create", json={"pid": "1", "name": "测试部", "type": 2, "enabled": True}
    )
    assert r.json()["success"] is True
    children = client.get("/api/sys-org/tree").json()["data"][0]["children"]
    detail = next(c for c in children if c["title"] == "测试部")
    test_dept_id = detail["key"]
    r = client.post(
        "/api/sys-org/update",
        json={"id": test_dept_id, "pid": "1", "name": "质量部", "type": 2, "enabled": False, "seq": 3},
    )
    assert r.json()["success"] is True
    detail = client.get("/api/sys-org/detail", params={"id": test_dept_id}).json()["data"]
    assert detail["name"] == "质量部" and detail["enabled"] is False
    # drag sort: move 质量部 before 默认部门 (dropPosition = -1)
    r = client.post(
        "/api/sys-org/sort",
        json={"dragKey": test_dept_id, "dropKey": "2", "dropPosition": -1, "dropToGap": True},
    )
    assert r.json()["success"] is True
    children = client.get("/api/sys-org/tree").json()["data"][0]["children"]
    assert children[0]["key"] == test_dept_id
    # cannot make parent a descendant
    r = client.post(
        "/api/sys-org/update",
        json={"id": "1", "pid": "2", "name": "默认单位", "type": 1, "enabled": True},
    )
    assert r.json()["success"] is False

    # role + permissions + limited user
    r = client.get("/api/sys-role/perm-tree-table")
    perm_tree = r.json()["data"]
    assert perm_tree[0]["id"] == "sys"
    r = client.get("/api/sys-role/get", params={"id": "1"})
    assert r.json()["data"]["admin"] is True
    r = client.get("/api/sys-role/own-perms", params={"id": "1"})
    assert r.json()["data"]["article"] == ["article:read", "article:create", "article:update", "article:delete"]

    r = client.post(
        "/api/sys-role/create",
        json={"name": "只读文章", "code": "article_reader", "seq": 10, "enabled": True},
    )
    assert r.json()["success"] is True
    role_id = r.json()["data"]["id"]
    assert r.json()["data"]["admin"] is False
    r = client.post(
        "/api/sys-role/save-perms",
        json={"id": role_id, "perms": ["article:read"], "menus": ["article"]},
    )
    assert r.json()["success"] is True
    role = client.get("/api/sys-role/get", params={"id": role_id}).json()["data"]
    assert role["perms"] == ["article:read"]
    assert "article" in role["menus"] and "sys" in role["menus"]
    own = client.get("/api/sys-role/own-perms", params={"id": role_id}).json()["data"]
    assert own.get("article") == ["article:read"]

    r = client.post(
        "/api/sys-user/create",
        json={
            "account": "reader",
            "name": "只读用户",
            "orgId": "2",
            "enabled": True,
        },
    )
    assert r.json()["success"] is True
    user_password = r.json()["data"]["password"]
    assert user_password.startswith("GEN-")
    users = client.get("/api/sys-user/page", params={"account": "reader"}).json()["data"]
    assert users["totalElements"] == 1
    reader = users["content"][0]
    assert reader["unitId"] == "1" and reader["orgId"] == "2"
    assert reader["unitLabel"] == "默认单位" and reader["orgLabel"] == "默认部门"

    r = client.get("/api/sys-user/get-perm-info", params={"id": reader["id"]})
    assert r.json()["data"]["dataPermType"] == "CHILDREN"
    r = client.post(
        "/api/sys-user/grant-perm",
        json={
            "id": reader["id"],
            "dataPermType": "CUSTOM",
            "orgIds": ["2"],
            "roleIds": [role_id],
        },
    )
    assert r.json()["success"] is True
    r = client.get("/api/sys-user/get-perm-info", params={"id": reader["id"]})
    assert r.json()["data"]["roleIds"] == [role_id]
    assert r.json()["data"]["orgIds"] == ["2"]

    # login as limited user
    client2 = TestClient(app)
    # forced password change first
    r = login(client2, user_password, username="reader")
    assert r.json()["success"] is True
    r = client2.get("/api/public/login-info")
    assert r.json()["data"]["needUpdatePwd"] is True
    assert r.json()["data"]["loginInfo"]["permissions"] == ["article:read"]
    assert client2.post(
        "/api/user-center/update-pwd", json={"newPassword": "Reader@1234"}
    ).json()["success"] is True
    assert login(client2, "Reader@1234", username="reader").json()["success"] is True
    menu = client2.get("/api/menu-info").json()["data"]
    tree = menu["menuTree"]
    assert len(tree) == 1 and tree[0]["key"] == "sys"
    assert [c["key"] for c in tree[0]["children"]] == ["article"]
    assert client2.get("/api/article/page").json()["success"] is True
    r = client2.get("/api/sys-config/items")
    assert r.status_code == 200
    assert r.json()["success"] is False and r.json()["code"] == 403
    r = client2.post("/api/article/create", json={"code": "x", "title": "x"})
    assert r.json()["success"] is False and r.json()["code"] == 403
    # data scope: reader only sees org 2 subtree
    org_tree = client2.get("/api/sys-org/tree", params={"onlyShowEnabled": "true"}).json()["data"]
    assert [n["key"] for n in org_tree] == ["2"]
    # shortcuts
    r = client2.get("/api/user-center/shortcut-options")
    opts = r.json()["data"]
    flat = []
    def walk(nodes):
        for node in nodes:
            flat.append(node)
            walk(node.get("children") or [])
    walk(opts)
    assert any(n["key"] == "article" and n.get("isLeaf") for n in flat)
    r = client2.post("/api/user-center/shortcuts", json={"menuIds": ["article"]})
    assert r.json()["success"] is True
    assert r.json()["data"][0]["id"] == "article"
    assert client2.get("/api/user-center/shortcuts").json()["data"][0]["id"] == "article"
    r = client2.post("/api/user-center/shortcuts", json={"menuIds": ["sys-config"]})
    assert r.json()["success"] is False
    r = client2.get("/api/user-center/perms")
    perm_view = r.json()["data"]
    assert perm_view["dataPermLabel"] == "自定义"
    assert perm_view["menuRows"]

    # sessions / online / logs
    sessions = client.get("/api/user-center/sessions").json()["data"]
    assert any(s["current"] for s in sessions)
    online = client.get("/api/sys-online-user/page").json()["data"]
    assert online["totalElements"] >= 2
    reader_session = next(r for r in online["content"] if r["username"] == "reader")
    r = client.post("/api/sys-online-user/kick", json={"id": reader_session["id"]})
    assert r.json()["success"] is True
    assert client2.get("/api/menu-info").status_code == 401

    logs = client.get("/api/sys-log/page", params={"size": 100}).json()["data"]
    operations = {row["operation"] for row in logs["content"]}
    assert "认证-登录失败" in operations
    assert "系统参数-修改" in operations
    assert "认证-登录" in operations

    # update own profile
    r = client.post(
        "/api/user-center/update-info",
        json={"phone": "13800138000", "email": "admin@example.com", "avatar": "preset:avatar-3"},
    )
    assert r.json()["success"] is True
    info = client.get("/api/user-center/info").json()["data"]
    assert info["phone"] == "13800138000" and info["avatar"] == "preset:avatar-3"
    r = client.post(
        "/api/user-center/update-info",
        json={"phone": "123", "email": "bad", "avatar": ""},
    )
    assert r.json()["success"] is False

    r = client.post(
        "/api/user-center/update-info",
        json={"avatar": "preset:avatar-4"},
    )
    assert r.json()["success"] is True
    info = client.get("/api/user-center/info").json()["data"]
    assert info["phone"] == "13800138000"
    assert info["email"] == "admin@example.com"
    assert info["avatar"] == "preset:avatar-4"

    r = client.post(
        "/api/user-center/update-info",
        json={"phone": "", "email": "", "avatar": "preset:avatar-4"},
    )
    assert r.json()["success"] is True
    info = client.get("/api/user-center/info").json()["data"]
    assert info["phone"] is None and info["email"] is None

    # user reset password / update / delete
    r = client.post(
        "/api/sys-user/reset-pwd",
        json={"id": reader["id"], "password": "123456"},
    )
    assert r.json()["success"] is False
    r = client.post(
        "/api/sys-user/reset-pwd",
        json={"id": reader["id"], "password": "Reset@1234"},
    )
    assert r.json()["success"] is True
    r = login(TestClient(app), "Reset@1234", username="reader")
    assert r.json()["success"] is True
    r = client.post(
        "/api/sys-user/update",
        json={
            "id": reader["id"],
            "account": "reader",
            "name": "只读用户改",
            "orgId": "2",
            "enabled": False,
            "extra1": "e1",
        },
    )
    assert r.json()["success"] is True
    assert client.post("/api/sys-user/delete", json={"id": reader["id"]}).json()["success"] is True
    assert client.post("/api/sys-role/delete", json={"id": role_id}).json()["success"] is True


def test_role_save_perms_rejects_wildcard_and_unknown(client, app):
    setup_admin(client, app)
    role_id = client.post(
        "/api/sys-role/create",
        json={"name": "受限角色", "code": "limited", "enabled": True},
    ).json()["data"]["id"]

    r = client.post(
        "/api/sys-role/save-perms",
        json={"id": role_id, "perms": ["*"], "menus": ["article"]},
    )
    assert r.json()["success"] is False and "*" in r.json()["message"]

    r = client.post(
        "/api/sys-role/save-perms",
        json={"id": role_id, "perms": ["article:unknown"], "menus": ["article"]},
    )
    assert r.json()["success"] is False and "无效权限码" in r.json()["message"]

    r = client.post(
        "/api/sys-role/save-perms",
        json={"id": role_id, "perms": ["article:read"], "menus": ["article"]},
    )
    assert r.json()["success"] is True
    role = client.get("/api/sys-role/get", params={"id": role_id}).json()["data"]
    assert role["perms"] == ["article:read"]

    r = client.post(
        "/api/sys-role/save-perms",
        json={"id": "1", "perms": ["*"], "menus": ["article"]},
    )
    assert r.json()["success"] is True
    admin = client.get("/api/sys-role/get", params={"id": "1"}).json()["data"]
    assert admin["perms"] == ["*"]


def test_builtin_admin_role_protected_and_seed_repairs_code(tmp_path):
    settings = make_settings(tmp_path, "admin-role.db")
    app = create_app(settings)
    client = TestClient(app)
    setup_admin(client, app)

    r = client.post("/api/sys-role/delete", json={"id": "1"})
    assert r.json()["success"] is False and "内置管理员角色" in r.json()["message"]

    r = client.post(
        "/api/sys-role/update",
        json={"id": "1", "name": "管理员", "code": "mgr", "enabled": True},
    )
    assert r.json()["success"] is False and "内置管理员角色" in r.json()["message"]
    assert client.get("/api/sys-role/get", params={"id": "1"}).json()["data"]["code"] == "admin"

    r = client.post(
        "/api/sys-role/update",
        json={"id": "1", "name": "管理员", "code": "admin", "enabled": True},
    )
    assert r.json()["success"] is True

    # 模拟历史脏数据：角色 1 的 code 被改过，重启时 seed 应修复而不是唯一键冲突
    with app.state.session_factory() as db:
        role = db.get(SysRole, "1")
        role.code = "mgr"
        db.commit()

    app2 = create_app(settings)
    with app2.state.session_factory() as db:
        fixed = db.get(SysRole, "1")
        assert fixed is not None and fixed.code == "admin"


def test_user_options_empty_org_scope_returns_empty(client, app):
    setup_admin(client, app)
    r = client.post(
        "/api/sys-user/create",
        json={"account": "noorg", "name": "无机构用户", "enabled": True},
    )
    password = r.json()["data"]["password"]
    other = TestClient(app)
    assert login(other, password, username="noorg").json()["success"] is True
    assert other.post(
        "/api/user-center/update-pwd", json={"newPassword": "NoOrg@1234"}
    ).json()["success"] is True
    assert login(other, "NoOrg@1234", username="noorg").json()["success"] is True
    assert other.get("/api/sys-user/options").json()["data"] == []





def test_dict_integrity_checks(client, app):
    setup_admin(client, app)
    type_id = client.post(
        "/api/dict/type-create",
        json={"typeCode": "orderState", "typeLabel": "订单状态", "enabled": True},
    ).json()["data"]
    item_a = client.post(
        "/api/dict/create",
        json={"typeCode": "orderState", "code": "A", "label": "甲"},
    ).json()["data"]
    item_b = client.post(
        "/api/dict/create",
        json={"typeCode": "orderState", "code": "B", "label": "乙"},
    ).json()["data"]
    assert item_a and item_b

    r = client.post(
        "/api/dict/update",
        json={"id": item_b, "typeCode": "orderState", "code": "A", "label": "乙"},
    )
    assert r.json()["success"] is False and "字典项已存在" in r.json()["message"]

    r = client.post(
        "/api/dict/create",
        json={"typeCode": "missingType", "code": "X", "label": "未知"},
    )
    assert r.json()["success"] is False and "字典类型不存在" in r.json()["message"]

    r = client.post(
        "/api/dict/create",
        json={"typeCode": "orderState", "code": "C", "label": "  "},
    )
    assert r.json()["success"] is False and "文本不能为空" in r.json()["message"]

    r = client.post(
        "/api/dict/type-update",
        json={"id": type_id, "typeCode": "orderState2", "typeLabel": "订单状态2", "enabled": True},
    )
    assert r.json()["success"] is True
    moved = client.get(
        "/api/dict/page", params={"typeCode": "orderState2"}
    ).json()["data"]
    assert {item["code"] for item in moved["content"]} == {"A", "B"}
    assert client.get(
        "/api/dict/page", params={"typeCode": "orderState"}
    ).json()["data"]["content"] == []

    r = client.post(
        "/api/dict/type-update",
        json={"id": type_id, "typeCode": "", "typeLabel": "订单状态2", "enabled": True},
    )
    assert r.json()["success"] is False and "存在字典项" in r.json()["message"]


def test_org_parent_must_exist(client, app):
    setup_admin(client, app)

    r = client.post(
        "/api/sys-org/create",
        json={"pid": "missing-parent", "name": "孤儿机构", "type": 2},
    )
    assert r.json()["success"] is False and "父机构不存在" in r.json()["message"]

    r = client.post(
        "/api/sys-org/update",
        json={"id": "2", "pid": "missing-parent"},
    )
    assert r.json()["success"] is False and "父机构不存在" in r.json()["message"]
    detail = client.get("/api/sys-org/detail", params={"id": "2"}).json()["data"]
    assert detail["pid"] == "1"


def test_user_pages_batch_roles_and_login_info_article_creator(client, app):
    setup_admin(client, app)
    role_id = client.post(
        "/api/sys-role/create",
        json={"name": "批量角色", "code": "batch_role", "enabled": True},
    ).json()["data"]["id"]
    user_ids = []
    for index in range(3):
        r = client.post(
            "/api/sys-user/create",
            json={"account": f"batch{index}", "name": f"批量{index}", "enabled": True},
        )
        assert r.json()["success"] is True
        uid = client.get(
            "/api/sys-user/page", params={"account": f"batch{index}"}
        ).json()["data"]["content"][0]["id"]
        user_ids.append(uid)
        assert client.post(
            "/api/sys-user/grant-perm",
            json={"id": uid, "roleIds": [role_id], "dataPermType": "CHILDREN"},
        ).json()["success"] is True

    page = client.get("/api/sys-user/page", params={"account": "batch"}).json()["data"]
    assert page["totalElements"] == 3
    for row in page["content"]:
        assert "批量角色" in row["roleNames"]

    by_ids = client.get(
        "/api/sys-user/by-ids", params={"ids": ",".join(user_ids)}
    ).json()["data"]
    assert len(by_ids) == 3
    assert all("批量角色" in row["roleNames"] for row in by_ids)

    role_page = client.get(
        "/api/sys-role/user-page", params={"account": "batch"}
    ).json()["data"]
    assert role_page["totalElements"] == 3
    assert all("批量角色" in row["roleNames"] for row in role_page["content"])

    role_by_ids = client.get(
        "/api/sys-role/user-by-ids", params={"ids": ",".join(user_ids)}
    ).json()["data"]
    assert len(role_by_ids) == 3
    assert all("批量角色" in row["roleNames"] for row in role_by_ids)

    info = client.get("/api/public/login-info").json()["data"]
    articles = [
        article
        for group in info["siteArticles"].values()
        for article in group
    ]
    assert articles
    assert all(article["createUserLabel"] == "管理员" for article in articles)


def test_root_path_and_static_assets(tmp_path: Path):
    settings = make_settings(tmp_path, "root.db", debug=False)
    app = create_app(settings)
    client = TestClient(app)
    r = client.get("/api/public/site-info")
    assert r.status_code == 200 and r.json()["success"] is True
    # API is fixed under /api: bare /admin, /file, /avatars paths are not served
    assert client.get("/admin/public/site-info").status_code == 404
    assert client.get("/api/admin/public/site-info").status_code == 404
    assert client.get("/file/public/202612/not-exists.png").status_code == 404
    assert client.get("/avatars/avatar-1.svg").status_code == 404
    r = client.get("/api/avatars/avatar-1.svg")
    assert r.status_code == 200 and "svg" in r.text.lower()
    r = client.get("/api/tinymce/tinymce.min.js")
    assert r.status_code == 200 and len(r.content) > 1000
    r = login(client, app.state.initial_admin_password)
    assert r.json()["success"] is True
    r = client.get("/api/menu-info")
    assert r.json()["success"] is True
    r = client.get("/api/public/avatar-presets")
    assert r.json()["data"]["presets"][0]["url"] == "/api/avatars/avatar-1.svg"
