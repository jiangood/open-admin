from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from ..core.response import ok
from ..core.security import clear_session_cookie, get_current_user, require_perm
from ..core.utils import as_bool, parse_ids
from ..core.web import page_params, q_not_blank, qs
from ..database import DbSession
from ..schemas.user import (
    CenterSaveShortcutsIn,
    CenterUpdateInfoIn,
    CenterUpdatePwdIn,
    SessionKickIn,
    UserCreateIn,
    UserDeleteIn,
    UserGrantPermIn,
    UserResetPwdIn,
    UserUpdateIn,
)
from ..services import user as user_service
from ..services import user_center as center_service

router = APIRouter(prefix="/sys-user", dependencies=[Depends(get_current_user)])
center_router = APIRouter(prefix="/user-center", dependencies=[Depends(get_current_user)])


@router.get("/page")
def page(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-user:read")),
):
    enabled_raw = request.query_params.get("enabled")
    enabled = as_bool(enabled_raw) if enabled_raw not in (None, "") else None
    page_no, size = page_params(request)
    result = user_service.page_users(
        db,
        org_id=q_not_blank(request, "orgId"),
        role_id=q_not_blank(request, "roleId"),
        name=q_not_blank(request, "name"),
        account=q_not_blank(request, "account"),
        phone=q_not_blank(request, "phone"),
        enabled=enabled,
        page=page_no,
        size=size,
        sort=qs(request, "sort"),
    )
    return ok(result)


@router.get("/by-ids")
def by_ids(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-user:read")),
):
    ids: list[str] = []
    for raw in request.query_params.getlist("ids"):
        ids.extend(parse_ids(raw))
    return ok(user_service.users_by_ids(db, ids))


@router.post("/create")
def create(
    request: Request,
    db: DbSession,
    payload: UserCreateIn,
    _user=Depends(require_perm("sys-user:create")),
):
    result = user_service.create_user(db, request, payload)
    return ok(result, msg="添加新用户成功")


@router.post("/update")
def update(
    request: Request,
    db: DbSession,
    payload: UserUpdateIn,
    _user=Depends(require_perm("sys-user:update")),
):
    user_service.update_user(db, request, payload)
    return ok(msg="更新成功")


@router.post("/delete")
def delete_user(
    request: Request,
    db: DbSession,
    payload: UserDeleteIn,
    _user=Depends(require_perm("sys-user:delete")),
):
    user_service.delete_user(db, request, payload)
    return ok(msg="删除用户成功")


@router.get("/pwd-strength")
def pwd_strength(password: str = ""):
    return ok(user_service.pwd_strength(password))


@router.post("/reset-pwd")
def reset_pwd(
    request: Request,
    db: DbSession,
    payload: UserResetPwdIn,
    _user=Depends(require_perm("sys-user:reset-password")),
):
    user_service.reset_pwd(db, request, payload)
    return ok(msg="重置成功")


@router.get("/options")
def options(request: Request, db: DbSession):
    rows = user_service.user_options(
        db, request.state.user, q_not_blank(request, "searchText")
    )
    return ok(rows)


@router.get("/get-perm-info")
def get_perm_info(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-user:grant-permission")),
):
    return ok(user_service.get_perm_info(db, request.query_params.get("id")))


@router.post("/grant-perm")
def grant_perm(
    request: Request,
    db: DbSession,
    payload: UserGrantPermIn,
    _user=Depends(require_perm("sys-user:grant-permission")),
):
    user_service.grant_perm(db, request, payload)
    return ok(msg="授权成功")


@router.get("/tree")
def tree(request: Request, db: DbSession):
    return ok(user_service.user_tree(db, request.state.user))


# ---------------------------------------------------------------- user center


@center_router.get("/info")
def center_info(request: Request, db: DbSession):
    return ok(center_service.center_info(db, request.state.user))


@center_router.get("/perms")
def center_perms(request: Request, db: DbSession):
    return ok(
        center_service.center_perms(db, request.state.user, request.app.state.menus)
    )


@center_router.get("/shortcuts")
def shortcuts(request: Request, db: DbSession):
    return ok(
        center_service.list_shortcuts(
            db, request.state.user, request.app.state.menus
        )
    )


@center_router.get("/shortcut-options")
def shortcut_options(request: Request, db: DbSession):
    return ok(
        center_service.shortcut_options(
            db, request.state.user, request.app.state.menus
        )
    )


@center_router.post("/shortcuts")
def save_shortcuts(
    request: Request,
    db: DbSession,
    payload: CenterSaveShortcutsIn,
):
    result = center_service.save_shortcuts(
        db, request, request.state.user, payload, request.app.state.menus
    )
    return ok(result, msg="保存成功")


@center_router.get("/sessions")
def sessions(request: Request, db: DbSession):
    current_session_id = (
        request.state.session_record.id if request.state.session_record else None
    )
    return ok(center_service.sessions(db, request.state.user, current_session_id))


@center_router.post("/sessions/kick")
def kick_session(
    request: Request,
    db: DbSession,
    payload: SessionKickIn,
):
    center_service.kick_session(db, request, request.state.user, payload)
    return ok(msg="已下线")


@center_router.get("/logs")
def center_logs(request: Request, db: DbSession):
    page_no, size = page_params(request)
    result = center_service.center_logs(
        db, request.state.user, page=page_no, size=size, sort=qs(request, "sort")
    )
    return ok(result)


@center_router.post("/update-info")
def update_info(request: Request, db: DbSession, payload: CenterUpdateInfoIn):
    center_service.update_info(db, request, request.state.user, payload)
    return ok(msg="保存成功")


@center_router.post("/update-pwd")
def update_pwd(request: Request, db: DbSession, payload: CenterUpdatePwdIn):
    center_service.update_pwd(db, request, request.state.user, payload)
    response = JSONResponse(ok(msg="修改密码成功"))
    clear_session_cookie(response, request.app.state.settings)
    return response
