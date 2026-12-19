from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from open_admin import create_app
from open_admin.core.utils import encode_web_password
from helpers import make_settings

ALLOWED_ORIGIN = "https://tauri.localhost"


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
            "Origin": ALLOWED_ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert "access-control-allow-origin" not in preflight.headers

    denied = _login(client, app, headers={"Origin": ALLOWED_ORIGIN})
    assert denied.json()["success"] is False and denied.json()["code"] == 403
    assert "access-control-allow-origin" not in denied.headers

    resp = _login(client, app)
    assert resp.json()["success"] is True
    assert "access-control-allow-origin" not in resp.headers
    cookie = resp.headers.get("set-cookie", "").lower()
    assert "samesite=lax" in cookie
    assert "; secure" not in cookie


def test_cross_origin_cors_and_cookie(tmp_path: Path):
    app = create_app(
        make_settings(
            tmp_path,
            "cross-origin.db",
            allowed_origins="https://tauri.localhost, https://example.com/",
            session_cookie_same_site="none",
        )
    )
    client = TestClient(app)

    preflight = client.options(
        "/api/auth/login",
        headers={
            "Origin": ALLOWED_ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
    assert preflight.headers["access-control-allow-credentials"] == "true"
    assert preflight.headers["access-control-allow-methods"]

    denied = client.options(
        "/api/auth/login",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert denied.headers.get("access-control-allow-origin") is None

    site = client.get("/api/public/site-info", headers={"Origin": "https://example.com"})
    assert site.status_code == 200
    assert site.headers["access-control-allow-origin"] == "https://example.com"
    assert site.headers["access-control-allow-credentials"] == "true"
    exposed = site.headers.get("access-control-expose-headers", "").lower()
    for header in ("content-disposition", "content-range", "accept-ranges", "content-length"):
        assert header in exposed

    resp = _login(client, app, headers={"Origin": ALLOWED_ORIGIN})
    assert resp.json()["success"] is True
    assert resp.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
    cookie = resp.headers.get("set-cookie", "").lower()
    assert "samesite=none" in cookie
    assert "; secure" in cookie

    logout = client.post("/api/auth/logout", headers={"Origin": ALLOWED_ORIGIN})
    assert logout.json()["success"] is True
    cleared = logout.headers.get("set-cookie", "").lower()
    assert "samesite=none" in cleared
    assert "; secure" in cleared


def test_csrf_rejects_cross_origin_writes_and_allows_same_origin_or_whitelist(tmp_path: Path):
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

    # 配置的跨源白名单继续放行
    app2 = create_app(
        make_settings(tmp_path, "csrf-allow.db", allowed_origins="https://tauri.localhost")
    )
    client2 = TestClient(app2)
    payload2 = {"username": "admin", "password": encode_web_password(app2.state.initial_admin_password)}
    r = client2.post(
        "/api/auth/login",
        json=payload2,
        headers={"Origin": "https://tauri.localhost", "Sec-Fetch-Site": "cross-site"},
    )
    assert r.json()["success"] is True


def test_invalid_cross_origin_settings(tmp_path: Path):
    with pytest.raises(ValueError):
        create_app(make_settings(tmp_path, "star.db", allowed_origins="*"))
    with pytest.raises(ValueError):
        create_app(
            make_settings(
                tmp_path,
                "bad-samesite.db",
                session_cookie_same_site="invalid",
            )
        )
