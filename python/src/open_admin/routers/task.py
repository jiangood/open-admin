from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import or_, select

from ..core.audit import request_actor, write_log
from ..core.response import BusinessException, ok
from ..core.security import get_current_user, require_perm
from ..core.tasklog import find_by_log_id, task_to_dict
from ..core.web import apply_sort, page_params, page_payload, paginate, qs
from ..database import DbSession
from ..models import SysTaskLog

router = APIRouter(prefix="/sys/task", dependencies=[Depends(get_current_user)])


@router.api_route("/page", methods=["GET", "POST"])
def page(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("task:view")),
):
    stmt = select(SysTaskLog)
    search_text = (qs(request, "searchText") or "").strip()
    if search_text:
        stmt = stmt.where(
            or_(
                SysTaskLog.title.like(f"%{search_text}%"),
                SysTaskLog.log_id.like(f"%{search_text}%"),
            )
        )
    status = (qs(request, "status") or "").strip()
    if status:
        stmt = stmt.where(SysTaskLog.status == status)
    task_type = (qs(request, "type") or "").strip()
    if task_type:
        stmt = stmt.where(SysTaskLog.type == task_type)
    stmt = apply_sort(
        stmt,
        request,
        {
            "createTime": SysTaskLog.create_time,
            "endTime": SysTaskLog.end_time,
            "title": SysTaskLog.title,
            "status": SysTaskLog.status,
        },
        ("createTime", "desc"),
    )
    page_no, size = page_params(request)
    rows, total = paginate(db, stmt, page_no, size)
    return ok(page_payload([task_to_dict(row) for row in rows], total, page_no, size))


@router.api_route("/get", methods=["GET", "POST"])
def get_task(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("task:view")),
):
    log_id = request.query_params.get("logId")
    if not log_id:
        raise BusinessException("logId 不能为空")
    return ok(task_to_dict(find_by_log_id(db, log_id)))


@router.post("/cancel")
async def cancel_task(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("task:cancel")),
):
    log_id = request.query_params.get("logId")
    if not log_id:
        content_type = request.headers.get("content-type", "")
        if "form" in content_type:
            form = await request.form()
            log_id = form.get("logId")
        else:
            try:
                from ..core.web import read_json

                payload = await read_json(request)
                log_id = payload.get("logId")
            except Exception:
                log_id = None
    if not log_id:
        raise BusinessException("logId 不能为空")
    log_id = str(log_id)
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
    return ok(msg="已请求取消")
