from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from open_admin.app import create_app
from open_admin.core.utils import encode_web_password
from helpers import make_settings


def _login(client: TestClient, app) -> None:
    r = client.post(
        "/api/auth/login",
        json={
            "username": "admin",
            "password": encode_web_password(app.state.initial_admin_password),
        },
    )
    assert r.json()["success"] is True


def test_upload_file_and_image_thumbnail_respect_size_limit(tmp_path: Path):
    app = create_app(make_settings(tmp_path, "upload-limit.db", max_upload_mb=1))
    client = TestClient(app)
    _login(client, app)
    big = b"x" * (1024 * 1024 + 1)

    r = client.post(
        "/api/sys-file/upload",
        files={"file": ("big.txt", big, "text/plain")},
        data={"isPublic": "true"},
    )
    assert r.json()["success"] is False and "上传文件过大" in r.json()["message"]

    r = client.post(
        "/api/sys-file/upload-image",
        files={
            "file": ("a.png", b"small-image", "image/png"),
            "thumb": ("thumb.png", big, "image/png"),
        },
        data={"isPublic": "true"},
    )
    assert r.json()["success"] is False and "上传文件过大" in r.json()["message"]

    r = client.post(
        "/api/sys-file/upload-image",
        files={
            "file": ("a.png", b"small-image", "image/png"),
            "thumb": ("thumb.png", b"small-thumb", "image/png"),
        },
        data={"isPublic": "true"},
    )
    assert r.json()["success"] is True
    assert r.json()["data"]["objectName"].endswith(".png")
