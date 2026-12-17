from __future__ import annotations

import os
from pathlib import Path

from open_admin import Settings


def _clear(monkeypatch):
    for key in list(os.environ):
        if key.startswith(("SYS_", "SERVER_", "SPRING_", "OPEN_ADMIN_", "DATABASE_URL")):
            monkeypatch.delenv(key, raising=False)


def test_java_application_yml_and_profile(monkeypatch, tmp_path: Path):
    _clear(monkeypatch)
    (tmp_path / "application.yml").write_text(
        """
sys:
  data-dir: /data
  maximum-sessions: 10
  allowed-origins:
    - https://jt.soulsoup.cn
    - https://tauri.localhost
  session-idle-time: 240
  file:
    store-type: LOCAL
    upload-path: "${sys.data-dir}/upload"
    allow-upload: epub,pdf
    clean-temp-minutes: 30
    s3:
      endpoint: https://r2.example.com
      region: auto
      bucket-name: jt-workbench
      path-style-access: false
      access-key: "${SYS_FILE_S3_ACCESS_KEY:}"
      secret-key: "${SYS_FILE_S3_SECRET_KEY:}"
server:
  address: 0.0.0.0
  port: 8906
  servlet:
    session:
      timeout: 240m
      cookie:
        same-site: lax
        secure: false
spring:
  servlet:
    multipart:
      max-file-size: 100MB
""",
        encoding="utf-8",
    )
    (tmp_path / "application-prod.yml").write_text(
        """
server:
  servlet:
    session:
      cookie:
        same-site: none
        secure: true
sys:
  file:
    store-type: S3
""",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SYS_FILE_S3_ACCESS_KEY", "ak-from-env")
    settings = Settings(_env_file=None)
    assert str(settings.data_dir) == "/data"
    assert settings.port == 8906 and settings.host == "0.0.0.0"
    assert str(settings.upload_dir) == "/data/upload"
    assert settings.max_upload_mb == 100
    assert settings.allowed_origin_list == ["https://jt.soulsoup.cn", "https://tauri.localhost"]
    assert settings.session_idle_minutes == 240
    assert settings.file_store_type == "LOCAL"
    assert settings.s3_bucket == "jt-workbench" and settings.s3_path_style is False
    assert settings.s3_access_key == "ak-from-env"
    assert settings.session_cookie_same_site == "lax" and settings.session_cookie_secure is False

    monkeypatch.setenv("SPRING_PROFILES_ACTIVE", "prod")
    settings = Settings(_env_file=None)
    assert settings.file_store_type == "S3"
    assert settings.session_cookie_same_site == "none" and settings.session_cookie_secure is True

    monkeypatch.setenv("SYS_FILE_STORE_TYPE", "LOCAL")
    settings = Settings(_env_file=None)
    assert settings.file_store_type == "LOCAL"


def test_explicit_config_path(monkeypatch, tmp_path: Path):
    _clear(monkeypatch)
    custom = tmp_path / "my-app.yml"
    custom.write_text("sys:\n  data-dir: /custom-data\n  file:\n    store-type: S3\n", encoding="utf-8")
    monkeypatch.setenv("OPEN_ADMIN_CONFIG", str(custom))
    settings = Settings(_env_file=None)
    assert str(settings.data_dir) == "/custom-data"
    assert settings.file_store_type == "S3"


def test_env_override_applies_to_yaml_placeholders(monkeypatch, tmp_path: Path):
    _clear(monkeypatch)
    (tmp_path / "application.yml").write_text(
        "sys:\n  data-dir: /data\n  file:\n    upload-path: \"${sys.data-dir}/upload\"\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SYS_DATA_DIR", "/override")
    settings = Settings(_env_file=None)
    assert str(settings.data_dir) == "/override"
    assert str(settings.upload_dir) == "/override/upload"
