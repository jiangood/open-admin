from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response

from ..core.logs import read_log_chunk, read_log_text
from ..core.response import ForbiddenException, err, ok
from ..core.security import get_current_user, has_permission
from ..core.tasklog import find_by_log_id
from ..database import DbSession

router = APIRouter(prefix="/sys/log", dependencies=[Depends(get_current_user)])


def _normalize_key(key: str | None) -> str:
    normalized = (key or "").strip()
    while normalized.startswith("/"):
        normalized = normalized[1:]
    if not normalized or "\\" in normalized or "\x00" in normalized:
        raise ForbiddenException()
    for segment in normalized.split("/"):
        if not segment or segment in (".", ".."):
            raise ForbiddenException()
    return normalized


def _check_permission(request: Request, db: DbSession, key: str | None) -> str:
    normalized = _normalize_key(key)
    user = request.state.user
    menus = request.app.state.menus
    if normalized == "job" or normalized.startswith("job/"):
        if not has_permission(db, user, menus, "job:read"):
            raise ForbiddenException()
        return normalized
    if normalized.startswith("task/"):
        log_id = normalized[len("task/"):]
        if not log_id or "/" in log_id:
            raise ForbiddenException()
        task = find_by_log_id(db, log_id)
        if task is None:
            raise ForbiddenException()
        if task.permission and not has_permission(db, user, menus, task.permission):
            raise ForbiddenException()
        return normalized
    raise ForbiddenException()


@router.get("/raw")
@router.get("/raw/")
def raw_missing_key():
    return err("缺少日志文件 key", code=400)


@router.get("/raw/{key:path}")
def raw(
    request: Request,
    key: str,
    db: DbSession,
):
    normalized = _check_permission(request, db, key)
    content = read_log_text(request.app.state.settings, normalized)
    return Response(content=content, media_type="text/plain; charset=utf-8")


@router.get("/{key:path}")
def chunk(
    request: Request,
    key: str,
    db: DbSession,
    offset: int = 0,
    length: int = 0,
):
    normalized = _check_permission(request, db, key)
    return ok(read_log_chunk(request.app.state.settings, normalized, offset, length))
