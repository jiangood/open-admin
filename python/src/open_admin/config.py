from __future__ import annotations

from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

API_PREFIX = "/api"
PACKAGE_DIR = Path(__file__).resolve().parent
PYTHON_ROOT = PACKAGE_DIR.parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="OPEN_ADMIN_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    data_dir: Path = Field(
        default=PYTHON_ROOT / "data",
        validation_alias=AliasChoices("OPEN_ADMIN_DATA_DIR", "DATA_DIR", "SYS_DATA_DIR"),
    )
    database_url: str | None = Field(
        default=None,
        validation_alias=AliasChoices("OPEN_ADMIN_DATABASE_URL", "DATABASE_URL"),
    )
    host: str = "127.0.0.1"
    port: int = 8888
    allow_upload: str = "docx,xlsx,pdf,png,jpg,jpeg,webp,mp3,mp4,wav,txt,csv"
    max_upload_mb: int = 20
    clean_temp_minutes: int = 120
    max_sessions: int = 5
    max_sessions_prevents_login: bool = True
    concurrent_login_message: str = "您的账号已在别处登录，请重新登录"
    concurrent_login_blocked_message: str = "该账号已在别处登录，请先退出后再登录"
    remember_me_days: int = 7
    session_idle_minutes: int = 180
    login_lock_max_attempts: int = 10
    login_lock_minutes: int = 5
    copyright: str = "open-admin"
    session_cookie_name: str = "JSESSIONID"
    session_cookie_same_site: str = "lax"
    session_cookie_secure: bool = False
    allowed_origins: str = ""
    menu_dir: Path | None = None
    debug: bool = False
    job_enable: bool = True
    job_auto_register: bool = True
    job_log_retain_days: int = 30
    job_log_size_warn_mb: int = 1024
    file_store_type: str = Field(
        default="LOCAL",
        validation_alias=AliasChoices("OPEN_ADMIN_FILE_STORE_TYPE", "SYS_FILE_STORE_TYPE"),
    )
    s3_endpoint: str | None = Field(
        default=None,
        validation_alias=AliasChoices("OPEN_ADMIN_S3_ENDPOINT", "SYS_FILE_S3_ENDPOINT"),
    )
    s3_region: str = Field(
        default="us-east-1",
        validation_alias=AliasChoices("OPEN_ADMIN_S3_REGION", "SYS_FILE_S3_REGION"),
    )
    s3_access_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("OPEN_ADMIN_S3_ACCESS_KEY", "SYS_FILE_S3_ACCESS_KEY"),
    )
    s3_secret_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("OPEN_ADMIN_S3_SECRET_KEY", "SYS_FILE_S3_SECRET_KEY"),
    )
    s3_bucket: str | None = Field(
        default=None,
        validation_alias=AliasChoices("OPEN_ADMIN_S3_BUCKET", "SYS_FILE_S3_BUCKET_NAME"),
    )
    s3_path_style: bool = Field(
        default=True,
        validation_alias=AliasChoices("OPEN_ADMIN_S3_PATH_STYLE", "SYS_FILE_S3_PATH_STYLE_ACCESS"),
    )

    @property
    def db_url(self) -> str:
        if self.database_url:
            return self.database_url
        return f"sqlite:///{self.data_dir / 'open-admin.db'}"

    @property
    def upload_dir(self) -> Path:
        return self.data_dir / "upload"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    @property
    def static_dir(self) -> Path:
        return PACKAGE_DIR / "static"

    @property
    def resources_dir(self) -> Path:
        return PACKAGE_DIR / "resources"

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)

    @property
    def allowed_upload_exts(self) -> set[str]:
        return {
            s.strip().lower()
            for s in self.allow_upload.split(",")
            if s.strip()
        }

    @property
    def allowed_origin_list(self) -> list[str]:
        origins = [
            raw.strip().rstrip("/")
            for raw in self.allowed_origins.split(",")
            if raw.strip()
        ]
        if "*" in origins:
            raise ValueError("OPEN_ADMIN_ALLOWED_ORIGINS 不允许配置 *（跨源请求需携带凭证）")
        return origins

    @property
    def cookie_same_site(self) -> str:
        value = (self.session_cookie_same_site or "lax").strip().lower()
        if value not in ("lax", "strict", "none"):
            raise ValueError("OPEN_ADMIN_SESSION_COOKIE_SAME_SITE 仅支持 lax / strict / none")
        return value

    @property
    def cookie_secure(self) -> bool:
        return bool(self.session_cookie_secure) or self.cookie_same_site == "none"


def get_settings(**overrides) -> Settings:
    return Settings(**overrides)
