from __future__ import annotations

import os

from open_admin import Settings


def _clear_env(monkeypatch):
    for key in list(os.environ):
        if key.startswith(("SYS_", "SERVER_", "SPRING_", "OPEN_ADMIN_", "DATABASE_URL")):
            monkeypatch.delenv(key, raising=False)


def test_config_env_names(monkeypatch):
    _clear_env(monkeypatch)
    values = {
        "SYS_DATA_DIR": "/data",
        "DATABASE_URL": "mysql+pymysql://u:p@host/jt_workbench?charset=utf8mb4",
        "SERVER_ADDRESS": "0.0.0.0",
        "SERVER_PORT": "9999",
        "SYS_FILE_ALLOW_UPLOAD": "epub,pdf",
        "SERVER_MULTIPART_MAX_FILE_SIZE": "100MB",
        "SYS_FILE_UPLOAD_PATH": "/data/files",
        "SYS_FILE_CLEAN_TEMP_MINUTES": "45",
        "SYS_MAXIMUM_SESSIONS": "8",
        "SYS_MAX_SESSIONS_PREVENTS_LOGIN": "false",
        "SYS_CONCURRENT_LOGIN_MESSAGE": "顶下线",
        "SYS_CONCURRENT_LOGIN_BLOCKED_MESSAGE": "不能登录",
        "SYS_REMEMBER_ME_DAYS": "10",
        "SYS_SESSION_IDLE_TIME": "60",
        "SYS_LOGIN_LOCK_MAX_ATTEMPTS": "5",
        "SYS_LOGIN_LOCK_MINUTES": "3",
        "SYS_COPYRIGHT": "demo",
        "SERVER_SESSION_COOKIE_NAME": "MYSESSION",
        "SERVER_SESSION_COOKIE_SAME_SITE": "none",
        "SERVER_SESSION_COOKIE_SECURE": "true",
        "SYS_ALLOWED_ORIGINS": "https://tauri.localhost,https://example.com",
        "SYS_JOB_ENABLE": "false",
        "SYS_JOB_AUTO_REGISTER": "false",
        "SYS_JOB_LOG_RETAIN_DAYS": "7",
        "SYS_JOB_LOG_SIZE_WARN_MB": "512",
        "SYS_FILE_STORE_TYPE": "S3",
        "SYS_FILE_S3_ENDPOINT": "https://account.r2.cloudflarestorage.com",
        "SYS_FILE_S3_REGION": "auto",
        "SYS_FILE_S3_ACCESS_KEY": "ak",
        "SYS_FILE_S3_SECRET_KEY": "sk",
        "SYS_FILE_S3_BUCKET_NAME": "jt-workbench",
        "SYS_FILE_S3_PATH_STYLE_ACCESS": "false",
    }
    for key, value in values.items():
        monkeypatch.setenv(key, value)
    settings = Settings(_env_file=None)
    assert str(settings.data_dir) == "/data"
    assert settings.database_url.startswith("mysql+pymysql://")
    assert settings.host == "0.0.0.0" and settings.port == 9999
    assert settings.allow_upload == "epub,pdf"
    assert settings.max_upload_mb == 100
    assert settings.upload_dir == Settings.model_fields["upload_path"].annotation.__args__[0]("/data/files")
    assert settings.clean_temp_minutes == 45
    assert settings.max_sessions == 8 and settings.max_sessions_prevents_login is False
    assert settings.concurrent_login_message == "顶下线"
    assert settings.concurrent_login_blocked_message == "不能登录"
    assert settings.remember_me_days == 10 and settings.session_idle_minutes == 60
    assert settings.login_lock_max_attempts == 5 and settings.login_lock_minutes == 3
    assert settings.copyright == "demo"
    assert settings.session_cookie_name == "MYSESSION"
    assert settings.session_cookie_same_site == "none" and settings.session_cookie_secure is True
    assert settings.allowed_origin_list == ["https://tauri.localhost", "https://example.com"]
    assert settings.job_enable is False and settings.job_auto_register is False
    assert settings.job_log_retain_days == 7 and settings.job_log_size_warn_mb == 512
    assert settings.file_store_type == "S3" and settings.s3_bucket == "jt-workbench"
    assert settings.s3_region == "auto" and settings.s3_path_style is False


def test_python_specific_env_names(monkeypatch, tmp_path):
    _clear_env(monkeypatch)
    monkeypatch.setenv("OPEN_ADMIN_MENU_DIR", str(tmp_path / "menus"))
    monkeypatch.setenv("OPEN_ADMIN_DEBUG", "true")
    settings = Settings(_env_file=None)
    assert settings.menu_dir == tmp_path / "menus"
    assert settings.debug is True


def test_legacy_spring_env_names_are_ignored(monkeypatch, tmp_path):
    _clear_env(monkeypatch)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SPRING_DATASOURCE_URL", "mysql+pymysql://u:p@host/legacy")
    monkeypatch.setenv("SPRING_SERVLET_MULTIPART_MAX_FILE_SIZE", "100MB")
    monkeypatch.setenv("SERVER_SERVLET_SESSION_COOKIE_SAME_SITE", "none")
    monkeypatch.setenv("SPRING_PROFILES_ACTIVE", "prod")
    settings = Settings(_env_file=None)
    assert settings.database_url is None
    assert settings.max_upload_mb == 20
    assert settings.session_cookie_same_site == "lax"
