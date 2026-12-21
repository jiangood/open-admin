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

    # file flow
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
    assert client.get("/api/sys-file/detail", params={"objectName": obj}).json()["data"]["status"] == "TEMP"

    # list/config/log endpoints
    assert client.post(
        "/api/sys-config/update", json={"values": [{"key": "sys.title", "value": "MySQL 标题"}]}
    ).json()["success"] is True
    assert client.get("/api/public/site-info").json()["data"]["title"] == "MySQL 标题"
    dict_info = client.get("/api/public/login-info").json()["data"]["dictInfo"]
    assert any(d["typeCode"] == "sex" and d["code"] == "MALE" for d in dict_info)
    assert client.get("/api/sys-log/page").json()["data"]["totalElements"] >= 1
    client.post("/api/auth/logout")
