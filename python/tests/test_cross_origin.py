from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from open_admin import create_app
from open_admin.core.utils import encode_web_password
from helpers import make_settings

CROSS_ORIGIN = "https://other.example"


def _login(client: TestClient, app, headers: dict | None = None):
    return client.post(
        "/api/auth/login",
        json={
            "username": "admin",
            "password": encode_web_password(app.state.initial_admin_password),
        },
        headers=headers or {},
    )


def test_default_same_origin_cookie_and_no_cors(tmp_path: Path):
    app = create_app(make_settings(tmp_path, "default.db"))
    client = TestClient(app)

    preflight = client.options(
        "/api/auth/login",
        headers={
            "Origin": CROSS_ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert "access-control-allow-origin" not in preflight.headers

    denied = _login(client, app, headers={"Origin": CROSS_ORIGIN})
    assert denied.json()["success"] is False and denied.json()["code"] == 403
    assert "access-control-allow-origin" not in denied.headers

    resp = _login(client, app)
    assert resp.json()["success"] is True
    assert "access-control-allow-origin" not in resp.headers
    cookie = resp.headers.get("set-cookie", "").lower()
    assert "samesite=lax" in cookie
    assert "; secure" not in cookie


def test_csrf_rejects_cross_origin_writes_and_allows_same_origin(tmp_path: Path):
    app = create_app(make_settings(tmp_path, "csrf.db"))
    client = TestClient(app)
    password = app.state.initial_admin_password
    payload = {"username": "admin", "password": encode_web_password(password)}

    r = client.post(
        "/api/auth/login",
        json=payload,
        headers={"Origin": "https://evil.example"},
    )
    assert r.status_code == 200
    assert r.json()["success"] is False and r.json()["code"] == 403

    r = client.post(
        "/api/auth/login",
        json=payload,
        headers={"Origin": "http://testserver"},
    )
    assert r.json()["success"] is True

    r = client.post(
        "/api/auth/login",
        json=payload,
        headers={"Sec-Fetch-Site": "cross-site"},
    )
    assert r.json()["success"] is False and r.json()["code"] == 403

    r = client.post(
        "/api/auth/login",
        json=payload,
        headers={"Referer": "https://evil.example/attack.html"},
    )
    assert r.json()["success"] is False and r.json()["code"] == 403

    # 非写方法不受影响
    r = client.get(
        "/api/public/site-info",
        headers={"Origin": "https://evil.example"},
    )
    assert r.json()["success"] is True


def test_invalid_cookie_settings(tmp_path: Path):
    with pytest.raises(ValueError):
        create_app(
            make_settings(
                tmp_path,
                "bad-samesite.db",
                session_cookie_same_site="invalid",
            )
        )
