from __future__ import annotations

import io
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select

from open_admin.app import create_app
from open_admin.config import Settings
from open_admin.core import files as files_module
from open_admin.core.utils import encode_web_password
from open_admin.models import SysFile


class FakeS3Client:
    def __init__(self):
        self.objects: dict[str, bytes] = {}
        self.calls: list[tuple] = []
        self.upload_id = "upload-1"

    def put_object(self, Bucket, Key, Body, **kwargs):
        self.calls.append(("put_object", Bucket, Key, kwargs))
        self.objects[Key] = bytes(Body)

    def delete_object(self, Bucket, Key):
        self.calls.append(("delete_object", Bucket, Key))
        self.objects.pop(Key, None)

    def head_object(self, Bucket, Key, **kwargs):
        if Key not in self.objects:
            raise RuntimeError("NotFound")
        return {"ContentLength": len(self.objects[Key]), "ContentType": "image/jpeg"}

    def get_object(self, Bucket, Key, **kwargs):
        if Key not in self.objects:
            raise RuntimeError("NoSuchKey")
        data = self.objects[Key]
        range_header = kwargs.get("Range")
        if range_header:
            spec = str(range_header)[6:]
            start_text, end_text = spec.split("-", 1)
            if start_text == "":
                suffix = int(end_text)
                start = max(0, len(data) - suffix)
                end = len(data) - 1
            else:
                start = int(start_text)
                end = int(end_text) if end_text else len(data) - 1
            end = min(end, len(data) - 1)
            chunk = data[start : end + 1]
            return {
                "Body": io.BytesIO(chunk),
                "ContentLength": len(chunk),
                "ContentRange": f"bytes {start}-{end}/{len(data)}",
            }
        return {"Body": io.BytesIO(data), "ContentLength": len(data)}

    def generate_presigned_url(self, ClientMethod, Params, ExpiresIn):
        self.calls.append(("presign", ClientMethod, Params))
        return f"http://fake-s3/{ClientMethod}/{Params['Key']}?X-Amz-Expires={ExpiresIn}"

    def create_multipart_upload(self, **kwargs):
        self.calls.append(("create_multipart_upload", kwargs))
        return {"UploadId": self.upload_id}

    def complete_multipart_upload(self, Bucket, Key, UploadId, MultipartUpload):
        self.calls.append(("complete_multipart_upload", Bucket, Key, UploadId, MultipartUpload))
        self.objects[Key] = b"assembled-multipart"

    def abort_multipart_upload(self, Bucket, Key, UploadId):
        self.calls.append(("abort_multipart_upload", Bucket, Key, UploadId))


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


def test_s3_storage_proxy_and_direct_upload(tmp_path: Path, monkeypatch):
    fake = FakeS3Client()
    monkeypatch.setattr(files_module, "_s3_client", lambda settings: fake)

    settings = Settings(
        data_dir=tmp_path,
        database_url=f"sqlite:///{tmp_path / 's3.db'}",
        debug=True,
        file_store_type="S3",
        s3_bucket="test-bucket",
        s3_endpoint="http://s3.local",
        s3_access_key="ak",
        s3_secret_key="sk",
    )
    app = create_app(settings)
    client = _setup_admin(app)

    # proxy upload -> S3 put, preview/download read from S3, delete removes object
    payload = b"fake-image-bytes"
    r = client.post(
        "/api/sys-file/upload",
        files={"file": ("a.png", payload, "image/png")},
        data={"isPublic": "true"},
    )
    assert r.json()["success"] is True
    obj = r.json()["data"]["objectName"]
    assert obj in fake.objects and fake.objects[obj] == payload
    assert client.get(f"/api/file/{obj}").content == payload
    r = client.get(f"/api/file/{obj}", headers={"Range": "bytes=2-5"})
    assert r.status_code == 206 and r.content == payload[2:6]
    assert r.headers["content-range"] == f"bytes 2-5/{len(payload)}"
    assert r.headers["content-length"] == "4"
    assert r.headers["accept-ranges"] == "bytes"
    r = client.get(f"/api/file/{obj}", headers={"Range": "bytes=-4"})
    assert r.status_code == 206 and r.content == payload[-4:]
    r = client.get(f"/api/file/{obj}", headers={"Range": "bytes=999-"})
    assert r.status_code == 200 and r.content == payload
    r = client.get(f"/api/sys-file/download/{obj}")
    assert r.status_code == 200 and r.content == payload
    assert "attachment" in r.headers.get("content-disposition", "")
    assert client.post("/api/sys-file/delete", json={"value": obj}).json()["success"] is True
    assert obj not in fake.objects

    # single PUT direct upload
    r = client.post(
        "/api/sys-file/direct-upload/prepare",
        json={"originName": "photo.jpg", "size": 120, "isPublic": True, "contentType": "image/jpeg"},
    )
    info = r.json()["data"]
    assert info["supported"] is True and info["mode"] == "put"
    assert info["objectName"].startswith("public/") and info["objectName"].endswith(".jpg")
    assert info["uploadUrl"].startswith("http://fake-s3/put_object/")
    assert info["headers"] == {"Content-Type": "image/jpeg"}
    assert r.json()["location"] == info["location"] == f"/api/file/{info['objectName']}"
    fake.objects[info["objectName"]] = b"direct-put-bytes"
    r = client.post(
        "/api/sys-file/direct-upload/complete",
        json={"objectName": info["objectName"]},
    )
    assert r.json()["success"] is True
    assert r.json()["data"]["objectName"] == info["objectName"]
    assert r.json()["location"] == f"/api/file/{info['objectName']}"
    detail = client.get("/api/sys-file/detail", params={"objectName": info["objectName"]}).json()["data"]
    assert detail["size"] == len(b"direct-put-bytes")
    assert client.get(f"/api/file/{info['objectName']}").content == b"direct-put-bytes"

    # direct upload ignores forged client contentType and serializes suffix-derived MIME
    r = client.post(
        "/api/sys-file/direct-upload/prepare",
        json={
            "originName": "evil.jpg",
            "size": 13,
            "isPublic": True,
            "contentType": "text/html",
        },
    )
    forged = r.json()["data"]
    assert forged["supported"] is True and forged["mode"] == "put"
    assert forged["headers"] == {"Content-Type": "image/jpeg"}
    fake.objects[forged["objectName"]] = b"<script>x</script>"
    r = client.post(
        "/api/sys-file/direct-upload/complete",
        json={"objectName": forged["objectName"]},
    )
    assert r.json()["success"] is True
    detail = client.get(
        "/api/sys-file/detail", params={"objectName": forged["objectName"]}
    ).json()["data"]
    assert detail["mimeType"] == "image/jpeg"
    resp = client.get(f"/api/file/{forged['objectName']}")
    assert resp.headers["content-type"].startswith("image/jpeg")
    assert resp.headers["x-content-type-options"] == "nosniff"

    # legacy rows with forged stored mime still preview safely using suffix-derived MIME
    with app.state.session_factory() as db:
        row = db.execute(
            select(SysFile).where(SysFile.object_name == forged["objectName"])
        ).scalar_one()
        row.mime_type = "text/html"
        db.commit()
    resp = client.get(f"/api/file/{forged['objectName']}")
    assert resp.headers["content-type"].startswith("image/jpeg")
    assert resp.headers["x-content-type-options"] == "nosniff"

    # multipart direct upload
    r = client.post(
        "/api/sys-file/direct-upload/prepare",
        json={"originName": "video.mp4", "size": 10 * 1024 * 1024, "isPublic": False, "contentType": "video/mp4"},
    )
    mp = r.json()["data"]
    assert mp["supported"] is True and mp["mode"] == "multipart"
    assert mp["uploadId"] == "upload-1" and mp["partSize"] == 5 * 1024 * 1024
    assert mp["objectName"].startswith("private/")
    r = client.post(
        "/api/sys-file/direct-upload/multipart/part-url",
        json={"objectName": mp["objectName"], "uploadId": "upload-1", "partNumber": 1},
    )
    assert r.json()["success"] is True
    assert r.json()["data"]["uploadUrl"].startswith("http://fake-s3/upload_part/")
    r = client.post(
        "/api/sys-file/direct-upload/multipart/complete",
        json={
            "objectName": mp["objectName"],
            "uploadId": "upload-1",
            "parts": [
                {"partNumber": 2, "etag": "e2"},
                {"partNumber": 1, "etag": "e1"},
            ],
        },
    )
    assert r.json()["success"] is True
    complete_calls = [c for c in fake.calls if c[0] == "complete_multipart_upload"]
    assert complete_calls
    parts = complete_calls[-1][4]["Parts"]
    assert [p["PartNumber"] for p in parts] == [1, 2]
    assert client.get(f"/api/file/{mp['objectName']}").content == b"assembled-multipart"

    # abort multipart
    r = client.post(
        "/api/sys-file/direct-upload/prepare",
        json={"originName": "big.mp4", "size": 20 * 1024 * 1024, "isPublic": True},
    )
    aborted = r.json()["data"]["objectName"]
    r = client.post(
        "/api/sys-file/direct-upload/multipart/abort",
        json={"objectName": aborted, "uploadId": "upload-1"},
    )
    assert r.json()["success"] is True
    assert any(c[0] == "abort_multipart_upload" and c[2] == aborted for c in fake.calls)
    assert client.get("/api/sys-file/detail", params={"objectName": aborted}).json()["data"] is None

    # 声明的 size 超限在 prepare 阶段直接拒绝
    r = client.post(
        "/api/sys-file/direct-upload/prepare",
        json={"originName": "big.jpg", "size": 21 * 1024 * 1024, "isPublic": True},
    )
    assert r.json()["success"] is False and "上传文件过大" in r.json()["message"]

    # 实际对象大小超限在 complete 阶段拒绝并清理对象
    original_mb = settings.max_upload_mb
    settings.max_upload_mb = 1
    try:
        r = client.post(
            "/api/sys-file/direct-upload/prepare",
            json={"originName": "actual.jpg", "size": 10, "isPublic": True},
        )
        actual_info = r.json()["data"]
        fake.objects[actual_info["objectName"]] = b"x" * (1024 * 1024 + 1)
        r = client.post(
            "/api/sys-file/direct-upload/complete",
            json={"objectName": actual_info["objectName"]},
        )
        assert r.json()["success"] is False and "上传文件过大" in r.json()["message"]
        assert actual_info["objectName"] not in fake.objects
    finally:
        settings.max_upload_mb = original_mb

    # 非上传者不能 complete / part-url / multipart complete / abort
    r = client.post(
        "/api/sys-user/create",
        json={"account": "uploader2", "name": "上传者2", "enabled": True},
    )
    other_pwd = r.json()["data"]["password"]
    other = TestClient(app)
    assert other.post(
        "/api/auth/login",
        json={"username": "uploader2", "password": encode_web_password(other_pwd)},
    ).json()["success"] is True
    assert other.post(
        "/api/user-center/update-pwd", json={"newPassword": "Uploader2@1234"}
    ).json()["success"] is True
    other = TestClient(app)
    assert other.post(
        "/api/auth/login",
        json={"username": "uploader2", "password": encode_web_password("Uploader2@1234")},
    ).json()["success"] is True

    owned = client.post(
        "/api/sys-file/direct-upload/prepare",
        json={"originName": "owned.jpg", "size": 4, "isPublic": True},
    ).json()["data"]
    fake.objects[owned["objectName"]] = b"data"
    r = other.post(
        "/api/sys-file/direct-upload/complete",
        json={"objectName": owned["objectName"]},
    )
    assert r.json()["success"] is False and "无权操作该文件" in r.json()["message"]
    assert owned["objectName"] in fake.objects
    assert client.post(
        "/api/sys-file/direct-upload/complete",
        json={"objectName": owned["objectName"]},
    ).json()["success"] is True

    owned_mp = client.post(
        "/api/sys-file/direct-upload/prepare",
        json={"originName": "owned.mp4", "size": 10 * 1024 * 1024, "isPublic": True},
    ).json()["data"]
    r = other.post(
        "/api/sys-file/direct-upload/multipart/part-url",
        json={
            "objectName": owned_mp["objectName"],
            "uploadId": owned_mp["uploadId"],
            "partNumber": 1,
        },
    )
    assert r.json()["success"] is False and "无权操作该文件" in r.json()["message"]
    r = other.post(
        "/api/sys-file/direct-upload/multipart/complete",
        json={
            "objectName": owned_mp["objectName"],
            "uploadId": owned_mp["uploadId"],
            "parts": [{"partNumber": 1, "etag": "e1"}],
        },
    )
    assert r.json()["success"] is False and "无权操作该文件" in r.json()["message"]
    r = other.post(
        "/api/sys-file/direct-upload/multipart/abort",
        json={"objectName": owned_mp["objectName"], "uploadId": owned_mp["uploadId"]},
    )
    assert r.json()["success"] is False and "无权操作该文件" in r.json()["message"]
    assert client.get(
        "/api/sys-file/detail", params={"objectName": owned_mp["objectName"]}
    ).json()["data"] is not None
    assert client.post(
        "/api/sys-file/direct-upload/multipart/abort",
        json={"objectName": owned_mp["objectName"], "uploadId": owned_mp["uploadId"]},
    ).json()["success"] is True
