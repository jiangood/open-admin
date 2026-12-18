from __future__ import annotations

import os
from pathlib import Path

from open_admin import Settings


def _clear(monkeypatch):
    for key in list(os.environ):
        if key.startswith(("SYS_", "SERVER_", "SPRING_", "OPEN_ADMIN_", "DATABASE_URL")):
            monkeypatch.delenv(key, raising=False)


def test_defaults_without_config_file(monkeypatch, tmp_path: Path):
    _clear(monkeypatch)
    monkeypatch.chdir(tmp_path)
    settings = Settings(_env_file=None)
    assert settings.data_dir == tmp_path / "data"
    assert settings.upload_dir == tmp_path / "data" / "upload"
    assert settings.host == "127.0.0.1" and settings.port == 8888
    assert settings.max_upload_mb == 20
    assert settings.max_sessions == 5
    assert settings.session_idle_minutes == 180
    assert settings.remember_me_days == 7
    assert settings.session_cookie_name == "JSESSIONID"
    assert settings.session_cookie_same_site == "lax"
    assert settings.file_store_type == "LOCAL"
    assert settings.database_url is None


def test_application_yml_and_profile(monkeypatch, tmp_path: Path):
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
database:
  url: mysql+pymysql://u:p@db/jt_workbench?charset=utf8mb4
server:
  address: 0.0.0.0
  port: 8906
  multipart:
    max-file-size: 100MB
  session:
    cookie:
      name: MYSESSION
      same-site: lax
      secure: false
""",
        encoding="utf-8",
    )
    (tmp_path / "application-prod.yml").write_text(
        """
server:
  session:
    cookie:
      same-site: none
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
    assert settings.database_url == "mysql+pymysql://u:p@db/jt_workbench?charset=utf8mb4"
    assert settings.port == 8906 and settings.host == "0.0.0.0"
    assert str(settings.upload_dir) == "/data/upload"
    assert settings.max_upload_mb == 100
    assert settings.allowed_origin_list == ["https://jt.soulsoup.cn", "https://tauri.localhost"]
    assert settings.session_idle_minutes == 240
    assert settings.max_sessions == 10
    assert settings.file_store_type == "LOCAL"
    assert settings.s3_bucket == "jt-workbench" and settings.s3_path_style is False
    assert settings.s3_access_key == "ak-from-env"
    assert settings.session_cookie_name == "MYSESSION"
    assert settings.session_cookie_same_site == "lax" and settings.session_cookie_secure is False

    monkeypatch.setenv("OPEN_ADMIN_PROFILE", "prod")
    settings = Settings(_env_file=None)
    assert settings.file_store_type == "S3"
    assert settings.session_cookie_same_site == "none" and settings.cookie_secure is True

    monkeypatch.setenv("SYS_FILE_STORE_TYPE", "LOCAL")
    settings = Settings(_env_file=None)
    assert settings.file_store_type == "LOCAL"


def test_yaml_profile_selection(monkeypatch, tmp_path: Path):
    _clear(monkeypatch)
    (tmp_path / "application.yml").write_text(
        "open-admin:\n  profile: prod\nsys:\n  file:\n    store-type: LOCAL\n",
        encoding="utf-8",
    )
    (tmp_path / "application-prod.yml").write_text(
        "sys:\n  file:\n    store-type: S3\nserver:\n  session:\n    cookie:\n      same-site: none\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    settings = Settings(_env_file=None)
    assert settings.file_store_type == "S3"
    assert settings.session_cookie_same_site == "none" and settings.cookie_secure is True


def test_minimal_override_keeps_defaults(monkeypatch, tmp_path: Path):
    _clear(monkeypatch)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "application.yml").write_text(
        """
sys:
  data-dir: /data
  maximum-sessions: 50
server:
  multipart:
    max-file-size: 100MB
""",
        encoding="utf-8",
    )
    settings = Settings(_env_file=None)
    assert str(settings.data_dir) == "/data"
    assert settings.max_sessions == 50
    assert settings.max_upload_mb == 100
    assert settings.host == "127.0.0.1" and settings.port == 8888
    assert settings.session_idle_minutes == 180
    assert settings.remember_me_days == 7
    assert settings.session_cookie_name == "JSESSIONID"
    assert settings.session_cookie_same_site == "lax"
    assert settings.file_store_type == "LOCAL"
    assert settings.upload_dir == Path("/data/upload")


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


def test_resources_dir_config_preferred(monkeypatch, tmp_path: Path):
    _clear(monkeypatch)
    resources = tmp_path / "resources"
    resources.mkdir()
    (tmp_path / "application.yml").write_text("sys:\n  data-dir: /legacy\n", encoding="utf-8")
    (resources / "application.yml").write_text(
        "sys:\n  data-dir: /resources\n  file:\n    store-type: LOCAL\n",
        encoding="utf-8",
    )
    (resources / "application-prod.yml").write_text(
        "sys:\n  file:\n    store-type: S3\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    settings = Settings(_env_file=None)
    assert str(settings.data_dir) == "/resources"
    assert settings.project_resources_dir == resources

    monkeypatch.setenv("OPEN_ADMIN_PROFILE", "prod")
    settings = Settings(_env_file=None)
    assert settings.file_store_type == "S3"


def test_resources_dir_env_locates_config(monkeypatch, tmp_path: Path):
    _clear(monkeypatch)
    resources = tmp_path / "custom-resources"
    resources.mkdir()
    (resources / "application.yml").write_text("sys:\n  data-dir: /env-resources\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("OPEN_ADMIN_RESOURCES_DIR", str(resources))
    settings = Settings(_env_file=None)
    assert str(settings.data_dir) == "/env-resources"
    assert settings.resources_dir == resources
    assert settings.project_resources_dir == resources


def test_explicit_config_directory_falls_back_to_resources(monkeypatch, tmp_path: Path):
    _clear(monkeypatch)
    resources = tmp_path / "resources"
    resources.mkdir()
    (resources / "application.yml").write_text("sys:\n  data-dir: /dir-resources\n", encoding="utf-8")
    monkeypatch.setenv("OPEN_ADMIN_CONFIG", str(tmp_path))
    settings = Settings(_env_file=None)
    assert str(settings.data_dir) == "/dir-resources"
