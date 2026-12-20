from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ..core.response import ok
from ..core.security import get_current_user, require_perm
from ..database import DbSession
from ..schemas.config import ConfigResetIn, ConfigUpdateIn
from ..services import config as config_service

router = APIRouter(prefix="/sys-config", dependencies=[Depends(get_current_user)])


@router.get("/items")
def items(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-config:read")),
):
    groups = config_service.list_items(db, request.app.state.settings)
    return ok({"groups": groups})


@router.get("/system")
def system(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-config:read")),
):
    return ok({"items": config_service.system_items(request.app.state.settings)})


@router.post("/update")
def update(
    request: Request,
    db: DbSession,
    payload: ConfigUpdateIn,
    _user=Depends(require_perm("sys-config:update")),
):
    groups = config_service.update_config(
        db, request, request.app.state.settings, payload
    )
    return ok({"groups": groups}, msg="已保存")


@router.post("/reset")
def reset(
    request: Request,
    db: DbSession,
    payload: ConfigResetIn,
    _user=Depends(require_perm("sys-config:update")),
):
    groups = config_service.reset_config(
        db, request, request.app.state.settings, payload
    )
    return ok({"groups": groups}, msg="已恢复默认")


@router.get("/value")
def value(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-config:read")),
):
    item = config_service.get_value(
        db, request.app.state.settings, request.query_params.get("key")
    )
    return ok(item)
