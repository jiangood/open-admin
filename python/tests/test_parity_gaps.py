from __future__ import annotations

import time
from datetime import timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from open_admin.app import create_app
from open_admin.core.logs import build_log_file
from open_admin.core.utils import encode_web_password, now
from open_admin.models import SysJobLog
from helpers import make_settings


def _login(client, password: str, username: str = "admin"):
    return client.post(
        "/api/auth/login",
        json={"username": username, "password": encode_web_password(password)},
    )


def _setup_admin(app) -> TestClient:
    client = TestClient(app)
    assert _login(client, app.state.initial_admin_password).json()["success"] is True
    assert client.post(
        "/api/user-center/update-pwd", json={"newPassword": "Admin@1234"}
    ).json()["success"] is True
    assert _login(client, "Admin@1234").json()["success"] is True
    return client


def test_login_rate_limit(tmp_path: Path):
    app = create_app(make_settings(tmp_path, "rate.db"))
    client = TestClient(app)
    for index in range(10):
        r = _login(client, "Wrong@1234", username=f"nobody{index}")
        assert r.json()["success"] is False and r.json()["code"] == 10001
    r = _login(client, "Wrong@1234")
    assert r.json()["success"] is False
    assert r.json()["message"] == "请求过于频繁，请稍后再试"


def test_public_file_preview_and_audit_username(tmp_path: Path):
    app = create_app(make_settings(tmp_path, "files.db"))
    client = _setup_admin(app)

    pub_payload = b"\xff\xd8\xff\xe0fake-jpeg"
    r = client.post(
        "/api/sys-file/upload",
        files={"file": ("pub.jpg", pub_payload, "image/jpeg")},
        data={"isPublic": "true"},
    )
    pub_obj = r.json()["data"]["objectName"]
    assert pub_obj.startswith("public/")

    r = client.post(
        "/api/sys-file/upload",
        files={"file": ("secret.txt", b"private-data", "text/plain")},
        data={"isPublic": "false"},
    )
    private_obj = r.json()["data"]["objectName"]
    assert private_obj.startswith("private/")

    anonymous = TestClient(app)
    r = anonymous.get(f"/api/file/{pub_obj}")
    assert r.status_code == 200 and r.content == pub_payload
    assert anonymous.get(f"/api/file/{private_obj}").status_code == 401
    assert anonymous.get(
        "/api/sys-file/detail", params={"objectName": private_obj}
    ).status_code == 401

    # local preview supports HTTP Range for video/audio seeking
    r = client.get(f"/api/file/{pub_obj}", headers={"Range": "bytes=0-3"})
    assert r.status_code == 206
    assert r.content == pub_payload[:4]

    r = client.post(
        "/api/sys-config/update",
        json={"values": [{"key": "sys.title", "value": "审计标题"}]},
    )
    assert r.json()["success"] is True
    logs = client.get(
        "/api/sys-log/page", params={"operation": "系统参数-修改"}
    ).json()["data"]["content"]
    assert logs and logs[0]["username"] == "admin"
    assert logs[0]["duration"] is not None


def test_memory_monitor_job_housekeeping_and_s3_system_param(tmp_path: Path):
    settings = make_settings(tmp_path, "jobs.db")
    app = create_app(settings)
    client = _setup_admin(app)

    page = client.get("/api/job/page").json()["data"]["content"]
    memory_job = next(j for j in page if j["name"] == "内存监控")
    assert memory_job["enabled"] is False
    assert memory_job["jobClass"].endswith("MemoryMonitorJob")

    options = client.get("/api/job/job-class-options").json()["data"]
    memory_option = next(
        o for o in options if o["value"].endswith("MemoryMonitorJob")
    )
    assert "内存监控" in memory_option["label"]
    assert client.get("/api/job/unregistered").json()["data"] == []

    fields = client.post(
        "/api/job/get-job-param-fields",
        params={"className": memory_option["value"]},
        json={},
    ).json()["data"]
    assert [f["name"] for f in fields] == ["total", "intervalSeconds"]
    assert fields[0]["valueType"] == "number" and fields[0]["defaultValue"] == "100"

    r = client.post(
        "/api/job/update",
        json={
            "id": memory_job["id"],
            "name": "内存监控",
            "jobClass": memory_job["jobClass"],
            "cron": "*/5 * * * * ?",
            "enabled": False,
            "jobData": {"total": 2, "intervalSeconds": 1},
        },
    )
    assert r.json()["success"] is True
    assert client.post(
        "/api/job/trigger-job", json={"id": memory_job["id"]}
    ).json()["success"] is True
    deadline = time.time() + 10
    record = None
    while time.time() < deadline:
        records = client.get(
            "/api/job/execute-record", params={"jobId": memory_job["id"]}
        ).json()["data"]["content"]
        if records and records[0]["status"] != "RUNNING":
            record = records[0]
            break
        time.sleep(0.1)
    assert record is not None and record["status"] == "SUCCESS"
    assert "已打印 2 次内存使用率" in record["result"]
    raw = client.get(f"/api/sys/log/raw/job/{record['id']}").text
    assert "内存使用率" in raw

    old_time = now() - timedelta(days=40)
    with app.state.session_factory() as db:
        db.add(
            SysJobLog(
                id="stale-log",
                job_id=memory_job["id"],
                status="RUNNING",
                begin_time=now(),
                create_time=now(),
                update_time=now(),
            )
        )
        db.add(
            SysJobLog(
                id="old-log",
                job_id=memory_job["id"],
                status="SUCCESS",
                begin_time=old_time,
                end_time=old_time,
                result="old",
                create_time=old_time,
                update_time=old_time,
            )
        )
        db.commit()
    old_log_path = build_log_file(settings, "job/old-log")
    old_log_path.write_text("old log", encoding="utf-8")

    app2 = create_app(settings)
    with app2.state.session_factory() as db:
        stale = db.get(SysJobLog, "stale-log")
        assert stale is not None and stale.status == "EXCEPTION"
        assert "执行中断" in stale.result
        assert db.get(SysJobLog, "old-log") is None
    assert not old_log_path.exists()

    s3_settings = make_settings(tmp_path, "s3sys.db", file_store_type="S3")
    s3_app = create_app(s3_settings)
    s3_client = _setup_admin(s3_app)
    items = s3_client.get("/api/sys-config/system").json()["data"]["items"]
    store_type = next(i for i in items if i["key"] == "sys.file.store-type")
    assert store_type["value"] == "S3 对象存储"
