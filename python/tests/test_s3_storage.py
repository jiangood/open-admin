from __future__ import annotations

import io
from pathlib import Path

from fastapi.testclient import TestClient

from open_admin.app import create_app
from open_admin.config import Settings
from open_admin.core import files as files_module
from open_admin.core.utils import encode_web_password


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

    def get_object(self, Bucket, Key):
        if Key not in self.objects:
            raise RuntimeError("NoSuchKey")
        return {"Body": io.BytesIO(self.objects[Key])}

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
