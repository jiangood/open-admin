from __future__ import annotations

from types import SimpleNamespace

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select

from ..core.audit import request_actor, write_log
from ..core.response import BusinessException, ok
from ..core.security import active_sessions, get_current_user, require_perm
from ..core.serializers import log_dict, online_session_dict
from ..core.utils import parse_range
from ..core.web import (
    apply_sort,
    page_params,
    page_payload,
    paginate,
    q_not_blank,
    read_json,
)
from ..database import DbSession
from ..models import SysLog, SysSession

router = APIRouter(prefix="/sys-log", dependencies=[Depends(get_current_user)])
online_router = APIRouter(
    prefix="/sys-online-user", dependencies=[Depends(get_current_user)]
)


@router.get("/page")
def page(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-log:read")),
):
    stmt = select(SysLog)
    date_range = q_not_blank(request, "dateRange")
    if date_range:
        start, end = parse_range(date_range)
        if start is not None:
            stmt = stmt.where(SysLog.operation_time >= start)
        if end is not None:
            stmt = stmt.where(SysLog.operation_time <= end)
    operation = q_not_blank(request, "operation")
    if operation:
        stmt = stmt.where(SysLog.operation.like(f"%{operation}%"))
    detail = q_not_blank(request, "detail")
    if detail:
        stmt = stmt.where(SysLog.detail.like(f"%{detail}%"))
    username = q_not_blank(request, "username")
    if username:
        stmt = stmt.where(SysLog.username.like(f"%{username}%"))
    user_id = q_not_blank(request, "userId")
    if user_id:
        stmt = stmt.where(SysLog.user_id == user_id)
    ip = q_not_blank(request, "ip")
    if ip:
        stmt = stmt.where(SysLog.ip == ip)
    stmt = apply_sort(
        stmt,
        request,
        {"operationTime": SysLog.operation_time, "createTime": SysLog.create_time},
        ("operationTime", "desc"),
    )
    page_no, size = page_params(request)
    rows, total = paginate(db, stmt, page_no, size)
    return ok(page_payload([log_dict(r) for r in rows], total, page_no, size))


@online_router.get("/page")
def online_page(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-online:read")),
):
    keyword = (request.query_params.get("keyword") or "").strip().lower()
    current_session_id = request.state.session_record.id if request.state.session_record else None
    sessions = active_sessions(db)
    user_ids = {s.user_id for s in sessions if s.user_id}
    latest_by_user_ip: dict[tuple[str, str | None], SimpleNamespace] = {}
    if user_ids:
        row_number = func.row_number().over(
            partition_by=(SysLog.user_id, SysLog.ip),
            order_by=(SysLog.operation_time.desc(), SysLog.id.desc()),
        ).label("rn")
        latest_subquery = (
            select(
                SysLog.user_id.label("user_id"),
                SysLog.ip.label("ip"),
                SysLog.operation.label("operation"),
                SysLog.operation_time.label("operation_time"),
                row_number,
            )
            .where(SysLog.user_id.in_(user_ids))
            .subquery()
        )
        logs = db.execute(
            select(
                latest_subquery.c.user_id,
                latest_subquery.c.ip,
                latest_subquery.c.operation,
                latest_subquery.c.operation_time,
            ).where(latest_subquery.c.rn == 1)
        ).all()
        for row in logs:
            latest_by_user_ip[(row.user_id, row.ip)] = SimpleNamespace(
                operation=row.operation,
                operation_time=row.operation_time,
            )
    rows = []
    for sess in sessions:
        if keyword:
            haystack = " ".join(
                str(x or "") for x in (sess.username, sess.name, sess.ip, sess.unit_name, sess.org_name)
            ).lower()
            if keyword not in haystack:
                continue
        latest = latest_by_user_ip.get((sess.user_id, sess.ip))
        rows.append(online_session_dict(sess, current_session_id, latest))
    page_no, size = page_params(request)
    total = len(rows)
    start = (page_no - 1) * size
    content = rows[start:start + size]
    return ok(page_payload(content, total, page_no, size))


@online_router.post("/kick")
async def kick(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-online:kick")),
):
    payload = await read_json(request)
    target = db.get(SysSession, payload.get("id")) if payload.get("id") else None
    if target is None:
        raise BusinessException("该用户已下线")
    current_session_id = request.state.session_record.id if request.state.session_record else None
    if target.id == current_session_id:
        raise BusinessException("不能强制下线当前登录会话")
    name = target.name if target.name else target.username
    detail = f"强制下线「{name}（{target.username}，IP {target.ip}）」"
    db.delete(target)
    actor_id, _ = request_actor(request)
    write_log(db, "在线用户-强制下线", detail, user_id=actor_id, request=request)
    return ok(msg="已强制下线")
