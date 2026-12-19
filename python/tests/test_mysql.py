from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.dialects import mysql
from sqlalchemy.schema import CreateIndex, CreateTable

import open_admin.models  # noqa: F401
from open_admin.app import create_app
from open_admin.config import Settings
from open_admin.core.utils import encode_web_password
from open_admin.database import Base, make_engine


def test_mysql_ddl_compiles():
    dialect = mysql.dialect()
    for table in Base.metadata.sorted_tables:
        ddl = str(CreateTable(table).compile(dialect=dialect))
        assert table.name in ddl
        for index in table.indexes:
            str(CreateIndex(index).compile(dialect=dialect))


@pytest.mark.skipif(
    not os.environ.get("TEST_DATABASE_URL"),
    reason="TEST_DATABASE_URL not configured",
)
def test_mysql_core_flow(tmp_path: Path):
    url = os.environ["TEST_DATABASE_URL"]
    engine = make_engine(url)
    Base.metadata.drop_all(engine)
    engine.dispose()

    settings = Settings(
        data_dir=tmp_path,
        database_url=url,
        debug=True,
    )
    app = create_app(settings)
    client = TestClient(app)
    initial = app.state.initial_admin_password
    assert initial
    r = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": encode_web_password(initial)},
    )
    assert r.json()["success"] is True
    r = client.post("/api/user-center/update-pwd", json={"newPassword": "Admin@1234"})
    assert r.json()["success"] is True
    r = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": encode_web_password("Admin@1234")},
    )
    assert r.json()["success"] is True

    # article + file flow
    r = client.post(
        "/api/sys-file/upload-image",
        files={
            "file": ("mysql.png", b"mysql-image", "image/png"),
            "thumb": ("thumb.png", b"mysql-thumb", "image/png"),
        },
        data={"isPublic": "true"},
    )
    assert r.json()["success"] is True
    obj = r.json()["data"]["objectName"]
    r = client.post(
        "/api/article/create",
        json={
            "code": "mysql-1",
            "title": "MySQL 验证",
            "mainImage": obj,
            "content": "<p>mysql</p>",
            "position": "NONE",
            "seq": 1,
            "enabled": True,
        },
    )
    assert r.json()["success"] is True
    article_id = r.json()["data"]
    r = client.get("/api/article/get-by-code", params={"code": "mysql-1"})
    assert r.json()["data"]["title"] == "MySQL 验证"
    assert client.get("/api/sys-file/detail", params={"objectName": obj}).json()["data"]["status"] == "IN_USE"

    # list/config/dict/log endpoints
    assert client.get("/api/article/page", params={"code": "mysql-1"}).json()["data"]["totalElements"] == 1
    assert client.post(
        "/api/sys-config/update", json={"values": [{"key": "sys.title", "value": "MySQL 标题"}]}
    ).json()["success"] is True
    assert client.get("/api/public/site-info").json()["data"]["title"] == "MySQL 标题"
    assert client.get("/api/dict/page", params={"typeCode": "articlePosition"}).json()["data"]["totalElements"] == 4
    assert client.get("/api/sys-log/page").json()["data"]["totalElements"] >= 1
    assert client.post("/api/article/delete", json={"id": article_id}).json()["success"] is True
    client.post("/api/auth/logout")
