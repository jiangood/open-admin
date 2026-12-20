from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ..core.response import ok
from ..core.security import get_current_user, require_perm
from ..core.web import page_params, q_not_blank, qs
from ..database import DbSession
from ..schemas.log import OnlineKickIn
from ..services import log as log_service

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
    page_no, size = page_params(request)
    result = log_service.page_logs(
        db,
        date_range=q_not_blank(request, "dateRange"),
        operation=q_not_blank(request, "operation"),
        detail=q_not_blank(request, "detail"),
        username=q_not_blank(request, "username"),
        user_id=q_not_blank(request, "userId"),
        ip=q_not_blank(request, "ip"),
        page=page_no,
        size=size,
        sort=qs(request, "sort"),
    )
    return ok(result)


@online_router.get("/page")
def online_page(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-online:read")),
):
    page_no, size = page_params(request)
    result = log_service.online_page(
        db,
        keyword=(request.query_params.get("keyword") or "").strip().lower(),
        current_session_id=(
            request.state.session_record.id
            if request.state.session_record
            else None
        ),
        page=page_no,
        size=size,
    )
    return ok(result)


@online_router.post("/kick")
def kick(
    request: Request,
    db: DbSession,
    payload: OnlineKickIn,
    _user=Depends(require_perm("sys-online:kick")),
):
    log_service.kick_online_session(db, request, payload)
    return ok(msg="已强制下线")
