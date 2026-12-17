from __future__ import annotations

import os
import re
from pathlib import Path

import yaml
from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

API_PREFIX = "/api"
PACKAGE_DIR = Path(__file__).resolve().parent
PYTHON_ROOT = PACKAGE_DIR.parents[1]


_JAVA_CONFIG_KEYS: dict[str, str] = {
    "sys.data-dir": "data_dir",
    "spring.datasource.url": "database_url",
    "server.address": "host",
    "server.port": "port",
    "sys.file.allow-upload": "allow_upload",
    "spring.servlet.multipart.max-file-size": "max_upload_mb",
    "sys.file.upload-path": "upload_path",
    "sys.file.clean-temp-minutes": "clean_temp_minutes",
    "sys.maximum-sessions": "max_sessions",
    "sys.max-sessions-prevents-login": "max_sessions_prevents_login",
    "sys.concurrent-login-message": "concurrent_login_message",
    "sys.concurrent-login-blocked-message": "concurrent_login_blocked_message",
    "sys.remember-me-days": "remember_me_days",
    "sys.session-idle-time": "session_idle_minutes",
    "sys.login-lock-max-attempts": "login_lock_max_attempts",
    "sys.login-lock-minutes": "login_lock_minutes",
    "sys.copyright": "copyright",
    "server.servlet.session.cookie.name": "session_cookie_name",
    "server.servlet.session.cookie.same-site": "session_cookie_same_site",
    "server.servlet.session.cookie.secure": "session_cookie_secure",
    "sys.allowed-origins": "allowed_origins",
    "sys.job-enable": "job_enable",
    "sys.job-auto-register": "job_auto_register",
    "sys.job-log-retain-days": "job_log_retain_days",
    "sys.job-log-size-warn-mb": "job_log_size_warn_mb",
    "sys.file.store-type": "file_store_type",
    "sys.file.s3.endpoint": "s3_endpoint",
    "sys.file.s3.region": "s3_region",
    "sys.file.s3.access-key": "s3_access_key",
    "sys.file.s3.secret-key": "s3_secret_key",
    "sys.file.s3.bucket-name": "s3_bucket",
    "sys.file.s3.path-style-access": "s3_path_style",
    "open-admin.menu-dir": "menu_dir",
    "open-admin.debug": "debug",
}

_PLACEHOLDER_RE = re.compile(r"\$\{([^}:]+)(?::([^}]*))?\}")


def _deep_merge(base: dict, override: dict) -> dict:
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def _flatten_yaml(data, prefix: str = "") -> dict[str, object]:
    props: dict[str, object] = {}
    if not isinstance(data, dict):
        return props
    for raw_key, value in data.items():
        key = str(raw_key).strip().lower()
        full = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            props.update(_flatten_yaml(value, full))
        else:
            props[full] = value
    return props


def _resolve_placeholders(value, props: dict[str, object], depth: int = 0):
    if depth > 12:
        return value
    if isinstance(value, str):
        def repl(match: re.Match) -> str:
            key = match.group(1).strip()
            default = match.group(2)
            found = props.get(key.lower())
            if found is None:
                found = os.environ.get(key)
            if found is None:
                env_key = key.upper().replace(".", "_").replace("-", "_")
                found = os.environ.get(env_key)
            if found is None:
                return "" if default is None else default
            if isinstance(found, str):
                found = _resolve_placeholders(found, props, depth + 1)
            return str(found)

        return _PLACEHOLDER_RE.sub(repl, value)
    if isinstance(value, list):
        return [_resolve_placeholders(item, props, depth) for item in value]
    if isinstance(value, dict):
        return {
            key: _resolve_placeholders(item, props, depth)
            for key, item in value.items()
        }
    return value


def _parse_duration_minutes(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return int(value)
    text = str(value).strip().lower()
    match = re.fullmatch(r"(\d+)\s*([smhd]?)", text)
    if not match:
        return None
    number = int(match.group(1))
    unit = match.group(2) or "m"
    if unit == "s":
        return max(1, (number + 59) // 60)
    if unit == "h":
        return number * 60
    if unit == "d":
        return number * 24 * 60
    return number


def _find_base_config_file() -> Path | None:
    configured = (os.environ.get("OPEN_ADMIN_CONFIG") or os.environ.get("SPRING_CONFIG_LOCATION") or "").strip()
    if configured:
        raw = configured.split(",", 1)[0].strip()
        if raw.startswith("file:"):
            raw = raw[5:]
        path = Path(raw)
        if path.is_dir():
            for name in ("application.yml", "application.yaml"):
                candidate = path / name
                if candidate.is_file():
                    return candidate
            raise FileNotFoundError(f"配置目录中未找到 application.yml: {path}")
        if not path.is_file():
            raise FileNotFoundError(f"配置文件不存在: {path}")
        return path
    cwd = Path.cwd()
    candidates = []
    for directory in (cwd, cwd / "config"):
        candidates.extend([directory / "application.yml", directory / "application.yaml"])
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _load_yaml_config() -> dict[str, object]:
    base_path = _find_base_config_file()
    if base_path is None:
        return {}
    try:
        base_data = yaml.safe_load(base_path.read_text(encoding="utf-8")) or {}
    except Exception as exc:
        raise ValueError(f"解析配置文件失败 {base_path}: {exc}") from exc
    if not isinstance(base_data, dict):
        base_data = {}
    spring_section = base_data.get("spring")
    profiles_section = spring_section.get("profiles") if isinstance(spring_section, dict) else None
    yaml_active = profiles_section.get("active") if isinstance(profiles_section, dict) else None
    raw_profiles = (
        os.environ.get("SPRING_PROFILES_ACTIVE")
        or os.environ.get("OPEN_ADMIN_PROFILE")
        or yaml_active
    )
    profiles: list[str] = []
    if isinstance(raw_profiles, str):
        profiles = [item.strip() for item in raw_profiles.split(",") if item.strip()]
    elif isinstance(raw_profiles, list):
        profiles = [str(item).strip() for item in raw_profiles if str(item).strip()]
    merged = base_data
    for profile in profiles:
        profile_path = base_path.with_name(f"{base_path.stem}-{profile}{base_path.suffix}")
        if not profile_path.is_file():
            continue
        try:
            profile_data = yaml.safe_load(profile_path.read_text(encoding="utf-8")) or {}
        except Exception as exc:
            raise ValueError(f"解析配置文件失败 {profile_path}: {exc}") from exc
        if isinstance(profile_data, dict):
            merged = _deep_merge(merged, profile_data)
    props = _flatten_yaml(merged)
    resolved_props = {
        key: _resolve_placeholders(value, props)
        for key, value in props.items()
    }
    mapped: dict[str, object] = {}
    for java_key, field_name in _JAVA_CONFIG_KEYS.items():
        if java_key not in resolved_props:
            continue
        value = resolved_props[java_key]
        if field_name == "allowed_origins" and isinstance(value, list):
            value = ",".join(str(item).strip() for item in value if str(item).strip())
        mapped[field_name] = value
    if "server.servlet.session.timeout" in resolved_props and "sys.session-idle-time" not in resolved_props:
        minutes = _parse_duration_minutes(resolved_props["server.servlet.session.timeout"])
        if minutes is not None:
            mapped["session_idle_minutes"] = minutes
    return mapped


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls,
        init_settings,
        env_settings,
        dotenv_settings,
        file_secret_settings,
    ):
        return (
            init_settings,
            env_settings,
            dotenv_settings,
            lambda: _load_yaml_config(),
            file_secret_settings,
        )

    data_dir: Path = Field(
        default=PYTHON_ROOT / "data",
        validation_alias=AliasChoices("SYS_DATA_DIR"),
    )
    database_url: str | None = Field(
        default=None,
        validation_alias=AliasChoices("SPRING_DATASOURCE_URL", "DATABASE_URL"),
    )
    host: str = Field(default="127.0.0.1", validation_alias=AliasChoices("SERVER_ADDRESS"))
    port: int = Field(default=8888, validation_alias=AliasChoices("SERVER_PORT"))
    allow_upload: str = Field(
        default="docx,xlsx,pdf,png,jpg,jpeg,webp,mp3,mp4,wav,txt,csv",
        validation_alias=AliasChoices("SYS_FILE_ALLOW_UPLOAD"),
    )
    max_upload_mb: int = Field(
        default=20,
        validation_alias=AliasChoices(
            "SPRING_SERVLET_MULTIPART_MAX_FILE_SIZE", "OPEN_ADMIN_MAX_UPLOAD_MB"
        ),
    )
    upload_path: Path | None = Field(
        default=None,
        validation_alias=AliasChoices("SYS_FILE_UPLOAD_PATH"),
    )
    clean_temp_minutes: int = Field(
        default=120,
        validation_alias=AliasChoices("SYS_FILE_CLEAN_TEMP_MINUTES"),
    )
    max_sessions: int = Field(
        default=5,
        validation_alias=AliasChoices("SYS_MAXIMUM_SESSIONS"),
    )
    max_sessions_prevents_login: bool = Field(
        default=True,
        validation_alias=AliasChoices("SYS_MAX_SESSIONS_PREVENTS_LOGIN"),
    )
    concurrent_login_message: str = Field(
        default="您的账号已在别处登录，请重新登录",
        validation_alias=AliasChoices("SYS_CONCURRENT_LOGIN_MESSAGE"),
    )
    concurrent_login_blocked_message: str = Field(
        default="该账号已在别处登录，请先退出后再登录",
        validation_alias=AliasChoices("SYS_CONCURRENT_LOGIN_BLOCKED_MESSAGE"),
    )
    remember_me_days: int = Field(
        default=7,
        validation_alias=AliasChoices("SYS_REMEMBER_ME_DAYS"),
    )
    session_idle_minutes: int = Field(
        default=180,
        validation_alias=AliasChoices("SYS_SESSION_IDLE_TIME"),
    )
    login_lock_max_attempts: int = Field(
        default=10,
        validation_alias=AliasChoices("SYS_LOGIN_LOCK_MAX_ATTEMPTS"),
    )
    login_lock_minutes: int = Field(
        default=5,
        validation_alias=AliasChoices("SYS_LOGIN_LOCK_MINUTES"),
    )
    copyright: str = Field(
        default="open-admin",
        validation_alias=AliasChoices("SYS_COPYRIGHT"),
    )
    session_cookie_name: str = Field(
        default="JSESSIONID",
        validation_alias=AliasChoices("SERVER_SERVLET_SESSION_COOKIE_NAME"),
    )
    session_cookie_same_site: str = Field(
        default="lax",
        validation_alias=AliasChoices("SERVER_SERVLET_SESSION_COOKIE_SAME_SITE"),
    )
    session_cookie_secure: bool = Field(
        default=False,
        validation_alias=AliasChoices("SERVER_SERVLET_SESSION_COOKIE_SECURE"),
    )
    allowed_origins: str = Field(
        default="",
        validation_alias=AliasChoices("SYS_ALLOWED_ORIGINS"),
    )
    menu_dir: Path | None = Field(
        default=None,
        validation_alias=AliasChoices("OPEN_ADMIN_MENU_DIR"),
    )
    debug: bool = Field(
        default=False,
        validation_alias=AliasChoices("OPEN_ADMIN_DEBUG"),
    )
    job_enable: bool = Field(
        default=True,
        validation_alias=AliasChoices("SYS_JOB_ENABLE"),
    )
    job_auto_register: bool = Field(
        default=True,
        validation_alias=AliasChoices("SYS_JOB_AUTO_REGISTER"),
    )
    job_log_retain_days: int = Field(
        default=30,
        validation_alias=AliasChoices("SYS_JOB_LOG_RETAIN_DAYS"),
    )
    job_log_size_warn_mb: int = Field(
        default=1024,
        validation_alias=AliasChoices("SYS_JOB_LOG_SIZE_WARN_MB"),
    )
    file_store_type: str = Field(
        default="LOCAL",
        validation_alias=AliasChoices("SYS_FILE_STORE_TYPE"),
    )
    s3_endpoint: str | None = Field(
        default=None,
        validation_alias=AliasChoices("SYS_FILE_S3_ENDPOINT"),
    )
    s3_region: str = Field(
        default="us-east-1",
        validation_alias=AliasChoices("SYS_FILE_S3_REGION"),
    )
    s3_access_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("SYS_FILE_S3_ACCESS_KEY"),
    )
    s3_secret_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("SYS_FILE_S3_SECRET_KEY"),
    )
    s3_bucket: str | None = Field(
        default=None,
        validation_alias=AliasChoices("SYS_FILE_S3_BUCKET_NAME"),
    )
    s3_path_style: bool = Field(
        default=True,
        validation_alias=AliasChoices("SYS_FILE_S3_PATH_STYLE_ACCESS"),
    )

    @field_validator("max_upload_mb", mode="before")
    @classmethod
    def _parse_max_upload_size(cls, value):
        if isinstance(value, str):
            text = value.strip().upper()
            import re

            match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(B|KB|MB|GB|TB)?", text)
            if match:
                number = float(match.group(1))
                unit = match.group(2) or "MB"
                mb = {"B": number / (1024 * 1024), "KB": number / 1024, "MB": number, "GB": number * 1024, "TB": number * 1024 * 1024}[unit]
                return max(1, int(round(mb)))
        return value

    @property
    def db_url(self) -> str:
        if self.database_url:
            return self.database_url
        return f"sqlite:///{self.data_dir / 'open-admin.db'}"

    @property
    def upload_dir(self) -> Path:
        return Path(self.upload_path) if self.upload_path else self.data_dir / "upload"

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
            raise ValueError("SYS_ALLOWED_ORIGINS 不允许配置 *（跨源请求需携带凭证）")
        return origins

    @property
    def cookie_same_site(self) -> str:
        value = (self.session_cookie_same_site or "lax").strip().lower()
        if value not in ("lax", "strict", "none"):
            raise ValueError("SERVER_SERVLET_SESSION_COOKIE_SAME_SITE 仅支持 lax / strict / none")
        return value

    @property
    def cookie_secure(self) -> bool:
        return bool(self.session_cookie_secure) or self.cookie_same_site == "none"


def get_settings(**overrides) -> Settings:
    return Settings(**overrides)
