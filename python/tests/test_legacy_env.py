from __future__ import annotations


from open_admin import Settings


def test_legacy_java_s3_env_compatibility(monkeypatch):
    for key in (
        "OPEN_ADMIN_FILE_STORE_TYPE",
        "OPEN_ADMIN_S3_ENDPOINT",
        "OPEN_ADMIN_S3_REGION",
        "OPEN_ADMIN_S3_ACCESS_KEY",
        "OPEN_ADMIN_S3_SECRET_KEY",
        "OPEN_ADMIN_S3_BUCKET",
        "OPEN_ADMIN_S3_PATH_STYLE",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("SYS_FILE_STORE_TYPE", "S3")
    monkeypatch.setenv("SYS_FILE_S3_ENDPOINT", "https://account.r2.cloudflarestorage.com")
    monkeypatch.setenv("SYS_FILE_S3_REGION", "auto")
    monkeypatch.setenv("SYS_FILE_S3_ACCESS_KEY", "legacy-ak")
    monkeypatch.setenv("SYS_FILE_S3_SECRET_KEY", "legacy-sk")
    monkeypatch.setenv("SYS_FILE_S3_BUCKET_NAME", "jt-workbench")
    monkeypatch.setenv("SYS_FILE_S3_PATH_STYLE_ACCESS", "false")
    monkeypatch.setenv("SYS_DATA_DIR", "/data")
    settings = Settings(_env_file=None)
    assert settings.file_store_type == "S3"
    assert settings.s3_endpoint == "https://account.r2.cloudflarestorage.com"
    assert settings.s3_region == "auto"
    assert settings.s3_access_key == "legacy-ak"
    assert settings.s3_secret_key == "legacy-sk"
    assert settings.s3_bucket == "jt-workbench"
    assert settings.s3_path_style is False
    assert str(settings.data_dir) == "/data"


def test_open_admin_env_takes_precedence(monkeypatch):
    monkeypatch.setenv("SYS_FILE_STORE_TYPE", "LOCAL")
    monkeypatch.setenv("SYS_FILE_S3_BUCKET_NAME", "legacy-bucket")
    monkeypatch.setenv("OPEN_ADMIN_FILE_STORE_TYPE", "S3")
    monkeypatch.setenv("OPEN_ADMIN_S3_BUCKET", "new-bucket")
    settings = Settings(_env_file=None)
    assert settings.file_store_type == "S3"
    assert settings.s3_bucket == "new-bucket"
