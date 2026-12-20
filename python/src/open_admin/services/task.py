from __future__ import annotations

from typing import Any

from fastapi import Request
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..core.audit import request_actor, write_log
from ..core.response import BusinessException
from ..core.tasklog import find_by_log_id
from ..core.utils import fmt_dt
from ..core.web import apply_sort_value, page_payload, paginate
from ..models import SysTaskLog
from ..schemas.task import TaskVO

SORT_COLUMNS = {
    "createTime": SysTaskLog.create_time,
    "endTime": SysTaskLog.end_time,
    "title": SysTaskLog.title,
    "status": SysTaskLog.status,
}


def task_vo(task: SysTaskLog | None) -> TaskVO | None:
    if task is None:
        return None
    return TaskVO(
        id=task.id,
        create_time=fmt_dt(task.create_time),
        create_user=task.create_user,
        update_time=fmt_dt(task.update_time),
        update_user=task.update_user,
        type=task.type,
        log_id=task.log_id,
        title=task.title,
        status=task.status,
        permission=task.permission,
        trigger_user=task.trigger_user,
        error=task.error,
        progress=task.progress,
        end_time=fmt_dt(task.end_time),
        time_spend=task.time_spend,
    )


def page_tasks(
    db: Session,
    *,
    search_text: str | None = None,
    status: str | None = None,
    task_type: str | None = None,
    page: int = 1,
    size: int = 10,
    sort: str | None = None,
) -> dict[str, Any]:
    stmt = select(SysTaskLog)
    if search_text:
        stmt = stmt.where(
            or_(
                SysTaskLog.title.like(f"%{search_text}%"),
                SysTaskLog.log_id.like(f"%{search_text}%"),
            )
        )
    if status:
        stmt = stmt.where(SysTaskLog.status == status)
    if task_type:
        stmt = stmt.where(SysTaskLog.type == task_type)
    stmt = apply_sort_value(stmt, sort, SORT_COLUMNS, ("createTime", "desc"))
    rows, total = paginate(db, stmt, page, size)
    return page_payload([task_vo(row) for row in rows], total, page, size)


def get_task(db: Session, log_id: str | None) -> TaskVO | None:
    if not log_id:
        raise BusinessException("logId 不能为空")
    return task_vo(find_by_log_id(db, log_id))


def cancel_task(db: Session, request: Request, log_id: str) -> None:
    task = find_by_log_id(db, log_id)
    if task is None:
        raise BusinessException("任务不存在")
    if task.status != "RUNNING":
        raise BusinessException("任务已结束")
    if not request.app.state.task_registry.cancel(log_id):
        raise BusinessException("任务当前阶段不可取消，请稍后再试")
    actor_id, _ = request_actor(request)
    write_log(
        db,
        "后台任务-取消",
        f"请求取消任务「{task.title or task.log_id}」",
        user_id=actor_id,
        request=request,
    )
