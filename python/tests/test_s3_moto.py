from __future__ import annotations

import socket
import time
from pathlib import Path

import httpx
import pytest

from open_admin.app import create_app
from open_admin.config import Settings
from open_admin.core.utils import encode_web_password


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _setup_admin(app):
    from fastapi.testclient import TestClient

    client = TestClient(app)
    pw = app.state.initial_admin_password
    assert client.post(
        "/api/auth/login",
        json={"username": "admin", "password": encode_web_password(pw)},
    ).json()["success"] is True
    assert client.post(
        "/api/user-center/update-pwd", json={"newPassword": "Admin@1234"}
    ).json()["success"] is True
    assert client.post(
        "/api/auth/login",
        json={"username": "admin", "password": encode_web_password("Admin@1234")},
    ).json()["success"] is True
    return client


def test_real_s3_with_moto_server(tmp_path: Path):
    pytest.importorskip("moto.server")
    boto3 = pytest.importorskip("boto3")
    from botocore.config import Config
    from moto.server import ThreadedMotoServer

    port = _free_port()
    server = ThreadedMotoServer(ip_address="127.0.0.1", port=port, verbose=False)
    server.start()
    endpoint = f"http://127.0.0.1:{port}"
    try:
        for _ in range(50):
            try:
                if httpx.get(endpoint, timeout=1).status_code < 500:
                    break
            except Exception:
                time.sleep(0.1)
        s3 = boto3.client(
            "s3",
            endpoint_url=endpoint,
            aws_access_key_id="testing",
            aws_secret_access_key="testing",
            region_name="us-east-1",
            config=Config(s3={"addressing_style": "path"}),
        )
        s3.create_bucket(Bucket="test-bucket")

        settings = Settings(
            data_dir=tmp_path,
            database_url=f"sqlite:///{tmp_path / 'moto.db'}",
            debug=True,
            file_store_type="S3",
            s3_endpoint=endpoint,
            s3_region="us-east-1",
            s3_access_key="testing",
            s3_secret_key="testing",
            s3_bucket="test-bucket",
            s3_path_style=True,
        )
        app = create_app(settings)
        client = _setup_admin(app)

        # proxy upload -> real boto3 put_object -> preview/download via get_object
        payload = b"real-s3-proxy-bytes"
        r = client.post(
            "/api/sys-file/upload",
            files={"file": ("a.png", payload, "image/png")},
            data={"isPublic": "true"},
        )
        obj = r.json()["data"]["objectName"]
        assert s3.get_object(Bucket="test-bucket", Key=obj)["Body"].read() == payload
        assert client.get(f"/api/file/{obj}").content == payload
        r = client.get(f"/api/file/{obj}", headers={"Range": "bytes=1-4"})
        assert r.status_code == 206 and r.content == payload[1:5]
        assert r.headers["content-range"] == f"bytes 1-4/{len(payload)}"
        assert client.get(f"/api/sys-file/download/{obj}").content == payload

        # single presigned PUT
        r = client.post(
            "/api/sys-file/direct-upload/prepare",
            json={"originName": "put.jpg", "size": 5, "isPublic": True, "contentType": "image/jpeg"},
        )
        info = r.json()["data"]
        assert info["supported"] is True and info["mode"] == "put"
        put = httpx.put(info["uploadUrl"], content=b"12345", headers=info["headers"])
        assert put.status_code == 200, put.text
        r = client.post("/api/sys-file/direct-upload/complete", json={"objectName": info["objectName"]})
        assert r.json()["success"] is True
        detail = client.get("/api/sys-file/detail", params={"objectName": info["objectName"]}).json()["data"]
        assert detail["size"] == 5
        assert client.get(f"/api/file/{info['objectName']}").content == b"12345"

        # multipart presigned upload
        total = 8 * 1024 * 1024 + 1
        r = client.post(
            "/api/sys-file/direct-upload/prepare",
            json={"originName": "big.mp4", "size": total, "isPublic": False, "contentType": "video/mp4"},
        )
        mp = r.json()["data"]
        assert mp["supported"] is True and mp["mode"] == "multipart"
        parts = []
        chunk_size = int(mp["partSize"])
        data = b"a" * total
        for part_number in (1, 2):
            part_info = client.post(
                "/api/sys-file/direct-upload/multipart/part-url",
                json={"objectName": mp["objectName"], "uploadId": mp["uploadId"], "partNumber": part_number},
            ).json()["data"]
            start = (part_number - 1) * chunk_size
            end = min(start + chunk_size, total)
            put = httpx.put(part_info["uploadUrl"], content=data[start:end], headers=part_info["headers"])
            assert put.status_code == 200, put.text
            parts.append({"partNumber": part_number, "etag": put.headers["ETag"]})
        r = client.post(
            "/api/sys-file/direct-upload/multipart/complete",
            json={"objectName": mp["objectName"], "uploadId": mp["uploadId"], "parts": parts},
        )
        assert r.json()["success"] is True
        detail = client.get("/api/sys-file/detail", params={"objectName": mp["objectName"]}).json()["data"]
        assert detail["size"] == total
        assert len(client.get(f"/api/file/{mp['objectName']}").content) == total

        # abort flow
        r = client.post(
            "/api/sys-file/direct-upload/prepare",
            json={"originName": "abort.mp4", "size": total, "isPublic": True},
        )
        mp2 = r.json()["data"]
        r = client.post(
            "/api/sys-file/direct-upload/multipart/abort",
            json={"objectName": mp2["objectName"], "uploadId": mp2["uploadId"]},
        )
        assert r.json()["success"] is True
        assert client.get("/api/sys-file/detail", params={"objectName": mp2["objectName"]}).json()["data"] is None

        # delete removes object from real S3 mock
        assert client.post("/api/sys-file/delete", json={"value": obj}).json()["success"] is True
        with pytest.raises(Exception):
            s3.head_object(Bucket="test-bucket", Key=obj)
    finally:
        server.stop()
