from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ..core.response import BusinessException, ok
from ..core.security import get_current_user, require_perm
from ..core.web import page_params, qs
from ..database import DbSession
from ..services import task as task_service

router = APIRouter(prefix="/sys/task", dependencies=[Depends(get_current_user)])


@router.api_route("/page", methods=["GET", "POST"])
def page(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("task:view")),
):
    page_no, size = page_params(request)
    result = task_service.page_tasks(
        db,
        search_text=(qs(request, "searchText") or "").strip(),
        status=(qs(request, "status") or "").strip(),
        task_type=(qs(request, "type") or "").strip(),
        page=page_no,
        size=size,
        sort=qs(request, "sort"),
    )
    return ok(result)


@router.api_route("/get", methods=["GET", "POST"])
def get_task(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("task:view")),
):
    return ok(task_service.get_task(db, request.query_params.get("logId")))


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
    task_service.cancel_task(db, request, str(log_id))
    return ok(msg="已请求取消")
