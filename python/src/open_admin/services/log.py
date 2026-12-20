from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.audit import request_actor, write_log
from ..core.response import BusinessException
from ..core.security import active_sessions
from ..core.utils import (
    fmt_dt,
    friendly_past_time,
    is_inner_ip,
    parse_range,
)
from ..core.web import apply_sort_value, page_payload, paginate
from ..models import SysLog, SysSession
from ..schemas.log import LogVO, OnlineKickIn, OnlineSessionVO

LOG_SORT_COLUMNS = {
    "operationTime": SysLog.operation_time,
    "createTime": SysLog.create_time,
}


def log_vo(log: SysLog) -> LogVO:
    return LogVO(
        id=log.id,
        create_time=fmt_dt(log.create_time),
        create_user=log.create_user,
        update_time=fmt_dt(log.update_time),
        update_user=log.update_user,
        operation=log.operation,
        detail=log.detail,
        params=log.params,
        result=log.result,
        success=log.success,
        error=log.error,
        duration=log.duration,
        user_id=log.user_id,
        username=log.username,
        ip=log.ip,
        operation_time=fmt_dt(log.operation_time),
    )


def online_session_vo(
    sess: SysSession,
    current_session_id: str | None,
    last_operation: Any | None = None,
) -> OnlineSessionVO:
    return OnlineSessionVO(
        id=sess.id,
        session_id=sess.id,
        user_id=sess.user_id,
        username=sess.username,
        name=sess.name,
        unit_id=sess.unit_id,
        unit_name=sess.unit_name,
        org_id=sess.org_id,
        org_name=sess.org_name,
        ip=sess.ip,
        inner_ip=is_inner_ip(sess.ip),
        user_agent=sess.user_agent,
        login_time=fmt_dt(sess.login_time),
        last_active_time=fmt_dt(sess.last_active_time or sess.login_time),
        current=sess.id == current_session_id,
        last_operation=last_operation.operation if last_operation else None,
        last_operation_time=(
            fmt_dt(last_operation.operation_time) if last_operation else None
        ),
        last_operation_time_text=(
            friendly_past_time(last_operation.operation_time)
            if last_operation
            else None
        ),
    )


def page_logs(
    db: Session,
    *,
    date_range: str | None = None,
    operation: str | None = None,
    detail: str | None = None,
    username: str | None = None,
    user_id: str | None = None,
    ip: str | None = None,
    page: int = 1,
    size: int = 10,
    sort: str | None = None,
) -> dict[str, Any]:
    stmt = select(SysLog)
    if date_range:
        start, end = parse_range(date_range)
        if start is not None:
            stmt = stmt.where(SysLog.operation_time >= start)
        if end is not None:
            stmt = stmt.where(SysLog.operation_time <= end)
    if operation:
        stmt = stmt.where(SysLog.operation.like(f"%{operation}%"))
    if detail:
        stmt = stmt.where(SysLog.detail.like(f"%{detail}%"))
    if username:
        stmt = stmt.where(SysLog.username.like(f"%{username}%"))
    if user_id:
        stmt = stmt.where(SysLog.user_id == user_id)
    if ip:
        stmt = stmt.where(SysLog.ip == ip)
    stmt = apply_sort_value(stmt, sort, LOG_SORT_COLUMNS, ("operationTime", "desc"))
    rows, total = paginate(db, stmt, page, size)
    return page_payload([log_vo(row) for row in rows], total, page, size)


def online_page(
    db: Session,
    *,
    keyword: str | None = None,
    current_session_id: str | None = None,
    page: int = 1,
    size: int = 10,
) -> dict[str, Any]:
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
                str(x or "")
                for x in (
                    sess.username,
                    sess.name,
                    sess.ip,
                    sess.unit_name,
                    sess.org_name,
                )
            ).lower()
            if keyword not in haystack:
                continue
        latest = latest_by_user_ip.get((sess.user_id, sess.ip))
        rows.append(online_session_vo(sess, current_session_id, latest))
    total = len(rows)
    start = (page - 1) * size
    content = rows[start:start + size]
    return page_payload(content, total, page, size)


def kick_online_session(
    db: Session, request: Request, payload: OnlineKickIn
) -> None:
    target = db.get(SysSession, payload.id) if payload.id else None
    if target is None:
        raise BusinessException("该用户已下线")
    current_session_id = (
        request.state.session_record.id if request.state.session_record else None
    )
    if target.id == current_session_id:
        raise BusinessException("不能强制下线当前登录会话")
    name = target.name if target.name else target.username
    detail = f"强制下线「{name}（{target.username}，IP {target.ip}）」"
    db.delete(target)
    actor_id, _ = request_actor(request)
    write_log(db, "在线用户-强制下线", detail, user_id=actor_id, request=request)
