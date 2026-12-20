from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ..core.response import ok
from ..core.security import get_current_user, require_perm
from ..core.utils import as_bool, parse_ids
from ..core.web import page_params, q_not_blank, qs
from ..database import DbSession
from ..schemas.role import (
    RoleCreateIn,
    RoleDeleteIn,
    RoleGrantUsersIn,
    RoleSavePermsIn,
    RoleUpdateIn,
)
from ..services import role as role_service

router = APIRouter(prefix="/sys-role", dependencies=[Depends(get_current_user)])


@router.get("/page")
def page(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-role:read")),
):
    page_no, size = page_params(request)
    result = role_service.page_roles(
        db,
        keyword=q_not_blank(request, "keyword"),
        page=page_no,
        size=size,
        sort=qs(request, "sort"),
    )
    return ok(result)


@router.post("/delete")
def delete_role(
    request: Request,
    db: DbSession,
    payload: RoleDeleteIn,
    _user=Depends(require_perm("sys-role:delete")),
):
    role_service.delete_role(db, request, payload)
    return ok(msg="删除成功")


@router.post("/create")
def create_role(
    request: Request,
    db: DbSession,
    payload: RoleCreateIn,
    _user=Depends(require_perm("sys-role:create")),
):
    role = role_service.create_role(db, request, payload)
    return ok(role, msg="创建角色成功")


@router.post("/update")
def update_role(
    request: Request,
    db: DbSession,
    payload: RoleUpdateIn,
    _user=Depends(require_perm("sys-role:update")),
):
    role = role_service.update_role(db, request, payload)
    return ok(role, msg="更新角色成功")


@router.get("/biz-tree")
def biz_tree(request: Request, db: DbSession):
    return ok(role_service.biz_tree(db))


@router.get("/own-perms")
def own_perms(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-role:read")),
):
    result = role_service.own_perms(
        db, request.query_params.get("id"), request.app.state.menus
    )
    return ok(result)


@router.get("/perm-tree-table")
def perm_tree_table(
    request: Request,
    _user=Depends(require_perm("sys-role:grant-permission")),
):
    return ok(role_service.perm_tree_table(request.app.state.menus))


@router.post("/save-perms")
def save_perms(
    request: Request,
    db: DbSession,
    payload: RoleSavePermsIn,
    _user=Depends(require_perm("sys-role:grant-permission")),
):
    role_service.save_perms(db, request, payload, request.app.state.menus)
    return ok(msg="保存角色权限成功")


@router.get("/user-list")
def user_list(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-role:read")),
):
    keys = role_service.role_user_ids(db, request.query_params.get("id"))
    return ok({"selectedKeys": keys})


@router.get("/user-page")
def user_page(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-role:read")),
):
    enabled_raw = request.query_params.get("enabled")
    enabled = as_bool(enabled_raw) if enabled_raw not in (None, "") else None
    page_no, size = page_params(request)
    result = role_service.user_page(
        db,
        org_id=q_not_blank(request, "orgId"),
        name=q_not_blank(request, "name"),
        account=q_not_blank(request, "account"),
        phone=q_not_blank(request, "phone"),
        enabled=enabled,
        page=page_no,
        size=size,
        sort=qs(request, "sort"),
    )
    return ok(result)


@router.get("/user-by-ids")
def user_by_ids(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-role:read")),
):
    ids: list[str] = []
    for raw in request.query_params.getlist("ids"):
        ids.extend(parse_ids(raw))
    return ok(role_service.user_by_ids(db, ids))


@router.get("/get")
def get_role(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-role:read")),
):
    return ok(role_service.get_role(db, request.query_params.get("id")))


@router.post("/grant-users")
def grant_users(
    request: Request,
    db: DbSession,
    payload: RoleGrantUsersIn,
    _user=Depends(require_perm("sys-role:grant-permission")),
):
    role_service.grant_users(db, request, payload)
    return ok(msg="授权用户成功")


@router.get("/options")
def options(request: Request, db: DbSession):
    rows = role_service.role_options(db, q_not_blank(request, "searchText"))
    return ok(rows)
