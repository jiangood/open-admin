from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from open_admin.app import create_app
from open_admin.core.config_specs import ConfigService
from open_admin.core.logs import append_log_line
from open_admin.core.mail import (
    MailAttachment,
    MailMessage,
    MailService,
    MailTemplate,
)
from open_admin.core.tasklog import (
    STATUS_FAILED,
    STATUS_RUNNING,
    STATUS_SUCCESS,
    find_by_log_id,
    finish_task,
    mark_interrupted,
    start_task,
)
from open_admin.core.utils import encode_web_password, now
from helpers import make_settings


def _setup_admin(app):
    client = TestClient(app)
    pw = app.state.initial_admin_password
    r = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": encode_web_password(pw)},
    )
    assert r.json()["success"] is True
    assert client.post(
        "/api/user-center/update-pwd", json={"newPassword": "Admin@1234"}
    ).json()["success"] is True
    assert client.post(
        "/api/auth/login",
        json={"username": "admin", "password": encode_web_password("Admin@1234")},
    ).json()["success"] is True
    return client


def _wait_job_record(client, job_id: str, timeout: float = 10.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        r = client.get("/api/job/execute-record", params={"jobId": job_id})
        data = r.json()["data"]
        if data["totalElements"] > 0:
            first = data["content"][0]
            if first["status"] != "RUNNING":
                return first
        time.sleep(0.1)
    raise AssertionError("job did not finish in time")


def test_job_and_logviewer_flow(tmp_path: Path):
    app = create_app(make_settings(tmp_path, "jobs.db"))
    client = _setup_admin(app)

    # menu and permissions include job/task
    menu = client.get("/api/menu-info").json()["data"]
    assert menu["pathMenuMap"]["/system/job"]["id"] == "job"
    assert menu["pathMenuMap"]["/system/task"]["id"] == "task"
    info = client.get("/api/public/login-info").json()["data"]["loginInfo"]
    assert "job:trigger" in info["permissions"] and "task:cancel" in info["permissions"]

    page = client.get("/api/job/page").json()["data"]
    assert page["totalElements"] >= 1
    job = next(j for j in page["content"] if j["name"] == "清理临时上传文件")
    job_id = job["id"]
    assert job["enabled"] is True and job["jobClass"].endswith("CleanTempFileJob") or job["jobClassName"] == "CleanTempFileJob"
    assert job["jobData"] is None or isinstance(job["jobData"], dict)

    options = client.get("/api/job/job-class-options").json()["data"]
    assert any(o["value"].endswith("CleanTempFileJob") and "清理临时上传文件" in o["label"] for o in options)
    param_fields = client.post(
        "/api/job/get-job-param-fields", params={"className": options[0]["value"]}, json={}
    ).json()["data"]
    assert param_fields == []
    assert client.get("/api/job/unregistered").json()["data"] == []

    detail = client.get(f"/api/job/{job_id}").json()["data"]
    assert detail["name"] == "清理临时上传文件"

    # create an expired TEMP upload file, trigger cleanup job, wait for completion
    r = client.post(
        "/api/sys-file/upload",
        files={"file": ("expired.txt", b"old-temp", "text/plain")},
        data={"isPublic": "true"},
    )
    expired = r.json()["data"]
    from open_admin.models import SysFile

    with app.state.session_factory() as db:
        row = db.execute(
            __import__("sqlalchemy").select(SysFile).where(SysFile.object_name == expired["objectName"])
        ).scalar_one()
        row.create_time = now() - __import__("datetime").timedelta(hours=3)
        db.commit()

    r = client.post("/api/job/trigger-job", json={"id": job_id})
    assert r.json()["success"] is True and r.json()["message"] == "执行一次命令已发送"
    record = _wait_job_record(client, job_id)
    assert record["status"] == "SUCCESS"
    assert "清理完成" in record["result"]
    log_id = record["id"]

    # file cleaned
    r = client.get("/api/sys-file/detail", params={"objectName": expired["objectName"]})
    assert r.json()["data"] is None

    # log size / stat / scheduler info
    total_size = client.get("/api/job/log-size").json()["data"]
    assert total_size["bytes"] > 0 and total_size["files"] >= 1
    assert total_size["warnMb"] == 1024 and total_size["warn"] is False
    job_size = client.get(f"/api/job/{job_id}/log-size").json()["data"]
    assert job_size["bytes"] > 0 and job_size["files"] >= 1
    job_stat = client.get(f"/api/job/{job_id}/stat").json()["data"]
    assert job_stat["recordCount"] >= 1 and job_stat["successCount"] >= 1
    assert job_stat["lastStatus"] == "SUCCESS" and job_stat["lastRunTime"] is not None
    stat = client.get("/api/job/stat").json()["data"]
    assert stat["jobCount"] >= 1 and stat["enabledCount"] >= 1
    assert stat["todayExecuteCount"] >= 1
    scheduler = stat["scheduler"]
    assert scheduler["schedulerName"] == "open-admin"
    assert scheduler["error"] is None or "关闭" in scheduler["error"]

    # logviewer raw + chunk + error cases
    raw = client.get(f"/api/sys/log/raw/job/{log_id}")
    assert raw.status_code == 200
    assert "开始执行操作" in raw.text and "执行结束" in raw.text
    chunk = client.get(f"/api/sys/log/job/{log_id}", params={"offset": 0, "length": 20}).json()["data"]
    assert chunk["content"] and chunk["nextOffset"] > 0 and chunk["eof"] in (True, False)
    chunk_tail = client.get(
        f"/api/sys/log/job/{log_id}", params={"offset": chunk["nextOffset"], "length": 20}
    ).json()["data"]
    assert "content" in chunk_tail
    assert client.get("/api/sys/log/raw").json()["code"] == 400
    assert client.get("/api/sys/log/raw/unknown/key").json()["code"] == 403
    assert client.get("/api/sys/log/raw/task/missing").json()["code"] == 403

    # CRUD: invalid cron, duplicate name, create/update/trigger/delete
    r = client.post(
        "/api/job/create",
        json={
            "name": "测试任务",
            "jobClass": options[0]["value"],
            "cron": "bad cron",
            "enabled": True,
            "jobData": {"a": 1},
        },
    )
    assert r.json()["success"] is False and "cron" in r.json()["message"]
    r = client.post(
        "/api/job/create",
        json={
            "name": "测试任务",
            "jobClass": options[0]["value"],
            "cron": "*/5 * * * * ?",
            "enabled": False,
            "jobData": {"a": 1},
        },
    )
    assert r.json()["success"] is True
    created_page = client.get("/api/job/page", params={"searchText": "测试任务"}).json()["data"]
    assert created_page["totalElements"] == 1
    created = created_page["content"][0]
    assert created["jobData"] == {"a": 1} and created["enabled"] is False
    r = client.post(
        "/api/job/create",
        json={"name": "测试任务", "jobClass": options[0]["value"], "cron": "*/5 * * * * ?", "enabled": False},
    )
    assert r.json()["success"] is False and "已存在" in r.json()["message"]
    r = client.post(
        "/api/job/update",
        json={
            "id": created["id"],
            "name": "测试任务2",
            "jobClass": options[0]["value"],
            "cron": "*/5 * * * * ?",
            "enabled": True,
            "jobData": {"b": 2},
        },
    )
    assert r.json()["success"] is True
    updated = client.get(f"/api/job/{created['id']}").json()["data"]
    assert updated["name"] == "测试任务2" and updated["enabled"] is True and updated["jobData"] == {"b": 2}
    r = client.post("/api/job/trigger-job", json={"id": created["id"]})
    assert r.json()["success"] is True
    _wait_job_record(client, created["id"])
    # interrupt when nothing running
    r = client.post("/api/job/interrupt", json={"id": created["id"]})
    assert r.json()["success"] is False and "没有正在执行" in r.json()["message"]
    r = client.post("/api/job/delete", json={"id": created["id"]})
    assert r.json()["success"] is True
    assert client.get(f"/api/job/{created['id']}").json()["success"] is False


def test_task_log_flow_and_mail(tmp_path: Path):
    app = create_app(make_settings(tmp_path, "tasks.db"))
    client = _setup_admin(app)

    settings = app.state.settings
    with app.state.session_factory() as db:
        start_task(db, "task_test_1", "build", "构建测试", permission=None, trigger_user="SYSTEM")
        db.commit()
    append_log_line(settings, "task/task_test_1", "hello task log")

    page = client.get("/api/sys/task/page", params={"searchText": "构建"}).json()["data"]
    assert page["totalElements"] == 1
    row = page["content"][0]
    assert row["logId"] == "task_test_1" and row["status"] == STATUS_RUNNING
    assert row["triggerUser"] == "SYSTEM" and row["type"] == "build"
    got = client.get("/api/sys/task/get", params={"logId": "task_test_1"}).json()["data"]
    assert got["title"] == "构建测试"
    raw = client.get("/api/sys/log/raw/task/task_test_1")
    assert raw.status_code == 200 and "hello task log" in raw.text

    r = client.post("/api/sys/task/cancel", params={"logId": "task_test_1"})
    assert r.json()["success"] is False and "不可取消" in r.json()["message"]

    class Closable:
        closed = False

        def close(self):
            self.closed = True

    closable = Closable()
    app.state.task_registry.register("task_test_1", closable)
    r = client.post("/api/sys/task/cancel", params={"logId": "task_test_1"})
    assert r.json()["success"] is True and r.json()["message"] == "已请求取消"
    assert closable.closed is True

    with app.state.session_factory() as db:
        finish_task(db, "task_test_1", True)
        db.commit()
    got = client.get("/api/sys/task/get", params={"logId": "task_test_1"}).json()["data"]
    assert got["status"] == STATUS_SUCCESS and got["endTime"] and got["timeSpend"] is not None
    r = client.post("/api/sys/task/cancel", params={"logId": "task_test_1"})
    assert r.json()["success"] is False and "已结束" in r.json()["message"]

    with app.state.session_factory() as db:
        start_task(db, "task_test_2", "deploy", "部署任务", permission="sys-dict:read", trigger_user="admin")
        db.commit()
        count = mark_interrupted(db)
        db.commit()
        assert count >= 1
        task2 = find_by_log_id(db, "task_test_2")
        assert task2.status == STATUS_FAILED and task2.error == "平台重启，任务中断"

    # mail config group + secret handling + service
    items = client.get("/api/sys-config/items").json()["data"]["groups"]
    mail_group = next(g for g in items if g["code"] == "mail")
    mail_items = {i["key"]: i for i in mail_group["items"]}
    assert mail_items["email.provider"]["type"] == "select"
    assert len(mail_items["email.provider"]["options"]) == 7
    assert mail_items["email.password"]["secret"] is True
    assert mail_items["email.password"]["value"] is None
    assert mail_items["email.password"]["hasValue"] is False

    r = client.post(
        "/api/sys-config/update",
        json={
            "values": [
                {"key": "email.provider", "value": "qq"},
                {"key": "email.username", "value": "sender@qq.com"},
                {"key": "email.password", "value": "auth-code"},
                {"key": "email.from-name", "value": "通知助手"},
                {"key": "email.default-to", "value": ["dest@example.com"]},
                {"key": "email.proxy", "value": ""},
            ]
        },
    )
    assert r.json()["success"] is True
    mail_group = next(g for g in r.json()["data"]["groups"] if g["code"] == "mail")
    mail_items = {i["key"]: i for i in mail_group["items"]}
    assert mail_items["email.password"]["value"] is None
    assert mail_items["email.password"]["hasValue"] is True
    assert mail_items["email.username"]["value"] == "sender@qq.com"
    assert mail_items["email.default-to"]["value"] == ["dest@example.com"]
    # blank secret keeps old value
    client.post(
        "/api/sys-config/update",
        json={"values": [{"key": "email.password", "value": ""}]},
    )

    with app.state.session_factory() as db:
        config_service = ConfigService(db, settings)
        svc = MailService(config_service)
        assert svc.is_configured() is True
        assert config_service.get_string("email.password") == "auth-code"
        assert svc.default_recipients() == ["dest@example.com"]

        sent: list = []

        class FakeSMTP:
            def login(self, username, password):
                self.login_args = (username, password)

            def send_message(self, msg, to_addrs=None):
                sent.append((msg, to_addrs))

            def quit(self):
                pass

        def fake_connect(provider, username, password, proxy_url=None):
            assert provider.code == "qq"
            assert username == "sender@qq.com" and password == "auth-code"
            return FakeSMTP()

        import open_admin.core.mail as mail_module

        original = mail_module._smtp_connection
        mail_module._smtp_connection = fake_connect
        try:
            msg = MailMessage(
                to=[],
                subject="测试邮件",
                html="<p>hello</p>",
                attachments=[MailAttachment(name="a.txt", bytes=b"hi")],
            )
            svc.send(msg)
            assert len(sent) == 1
            email_msg, to_addrs = sent[0]
            assert email_msg["Subject"] == "测试邮件"
            assert to_addrs == ["dest@example.com"]
            assert any(part.get_filename() == "a.txt" for part in email_msg.iter_attachments())
            result = svc.try_send({"to": "x@example.com", "subject": "s", "html": "<p>x</p>"})
            assert result["success"] is True
        finally:
            mail_module._smtp_connection = original

        # reset secret and verify not configured
        client.post("/api/sys-config/reset", json={"keys": ["email.provider"]})
        db.rollback()
        config_service = ConfigService(db, settings)
        svc2 = MailService(config_service)
        assert svc2.is_configured() is False
        failed = svc2.try_send({"to": "x@example.com", "subject": "s", "html": "<p>x</p>"})
        assert failed["success"] is False and "邮箱类型" in failed["error"]

    html = MailTemplate.notification("标题", subtitle="副标题", rows=[("项", "值")], paragraphs=["段落"])
    assert "标题" in html and "副标题" in html and "段落" in html
