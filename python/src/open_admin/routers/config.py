from __future__ import annotations

import platform
import socket
from datetime import datetime

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from .. import __version__
from ..core.audit import request_actor, write_log
from ..core.config_specs import ConfigService
from ..core.response import BusinessException, ok
from ..core.security import get_current_user, require_perm
from ..core.utils import now
from ..database import DbSession

router = APIRouter(prefix="/sys-config", dependencies=[Depends(get_current_user)])


def _format_uptime(started_at: datetime) -> str:
    seconds = int(max(0, (now() - started_at).total_seconds()))
    days, seconds = divmod(seconds, 86400)
    hours, seconds = divmod(seconds, 3600)
    minutes, seconds = divmod(seconds, 60)
    parts = []
    if days:
        parts.append(f"{days}天")
    if hours:
        parts.append(f"{hours}小时")
    if minutes:
        parts.append(f"{minutes}分钟")
    if seconds or not parts:
        parts.append(f"{seconds}秒")
    return "".join(parts)


def _system_items(request: Request, db: Session) -> list[dict]:
    settings = request.app.state.settings
    started_at = getattr(request.app.state, "started_at", now())
    try:
        local_ip = socket.gethostbyname(socket.gethostname())
    except OSError:
        local_ip = "-"
    from sqlalchemy.engine import make_url

    try:
        url = make_url(settings.db_url)
        db_display = f"{url.drivername}://{url.host or ''}{':' + str(url.port) if url.port else ''}/{url.database or ''}"
        if url.password:
            db_display = db_display.replace(str(url.password), "***")
    except Exception:
        db_display = "-"
    return [
        {"key": "sys.start-time", "label": "运行时长", "value": _format_uptime(started_at), "group": "runtime"},
        {"key": "sys.network.ipv4", "label": "内网IP", "value": local_ip or "-", "group": "runtime"},
        {"key": "spring.datasource.url", "label": "数据库连接", "value": db_display, "group": "startup"},
        {
            "key": "sys.maximum-sessions",
            "label": "最大并发会话数",
            "value": str(settings.max_sessions),
            "group": "startup",
        },
        {
            "key": "sys.max-sessions-prevents-login",
            "label": "并发超限策略",
            "value": "阻止新登录（旧会话继续有效）" if settings.max_sessions_prevents_login else "踢出旧会话",
            "group": "startup",
        },
        {
            "key": "sys.session-idle-time",
            "label": "会话空闲超时",
            "value": f"{settings.session_idle_minutes} 分钟",
            "group": "startup",
        },
        {
            "key": "sys.login-lock-max-attempts",
            "label": "登录失败上限",
            "value": f"{settings.login_lock_max_attempts} 次",
            "group": "startup",
        },
        {
            "key": "sys.login-lock-minutes",
            "label": "登录锁定时长",
            "value": f"{settings.login_lock_minutes} 分钟",
            "group": "startup",
        },
        {
            "key": "sys.file.store-type",
            "label": "文件存储方式",
            "value": "S3 对象存储"
            if str(settings.file_store_type).strip().upper() == "S3"
            else "本地存储",
            "group": "startup",
        },
        {
            "key": "sys.file.upload-path",
            "label": "上传目录",
            "value": str(settings.upload_dir),
            "group": "startup",
        },
        {
            "key": "sys.file.clean-temp-minutes",
            "label": "临时文件清理",
            "value": f"{settings.clean_temp_minutes} 分钟",
            "group": "startup",
        },
        {"key": "sys.data-dir", "label": "数据目录", "value": str(settings.data_dir), "group": "startup"},
        {"key": "logging.file.path", "label": "日志目录", "value": str(settings.logs_dir), "group": "startup"},
        {"key": "sys.app-version", "label": "系统版本", "value": __version__, "group": "version"},
        {
            "key": "sys.framework-version",
            "label": "框架版本",
            "value": f"open-admin {__version__} (Python {platform.python_version()})",
            "group": "version",
        },
    ]


@router.get("/items")
def items(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-config:read")),
):
    service = ConfigService(db, request.app.state.settings)
    return ok({"groups": service.groups()})


@router.get("/system")
def system(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-config:read")),
):
    return ok({"items": _system_items(request, db)})


@router.post("/update")
async def update(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-config:update")),
):
    from ..core.web import read_json

    payload = await read_json(request)
    values = payload.get("values") or []
    pairs: list[tuple[str, object]] = []
    for item in values:
        if isinstance(item, dict) and item.get("key") is not None:
            pairs.append((str(item["key"]), item.get("value")))
    service = ConfigService(db, request.app.state.settings)
    changed = service.update(pairs)
    actor_id, _ = request_actor(request)
    if changed:
        write_log(
            db,
            "系统参数-修改",
            f"修改系统参数({len(changed)} 项)",
            user_id=actor_id,
            request=request,
            params={"keys": changed},
        )
    return ok({"groups": service.groups()}, msg="已保存")


@router.post("/reset")
async def reset(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-config:update")),
):
    from ..core.web import read_json

    payload = await read_json(request)
    keys = payload.get("keys")
    service = ConfigService(db, request.app.state.settings)
    service.reset([str(k) for k in keys] if keys else None)
    actor_id, _ = request_actor(request)
    write_log(
        db,
        "系统参数-重置",
        "恢复系统参数默认值",
        user_id=actor_id,
        request=request,
        params={"keys": keys or []},
    )
    return ok({"groups": service.groups()}, msg="已恢复默认")


@router.get("/value")
def value(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-config:read")),
):
    key = request.query_params.get("key")
    if not key:
        raise BusinessException("缺少请求的参数key")
    service = ConfigService(db, request.app.state.settings)
    return ok(service.item_view(key))
