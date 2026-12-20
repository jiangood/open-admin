from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ..core.response import ok
from ..core.security import get_current_user
from ..database import DbSession
from ..schemas.shell import SwitchOrgIn
from ..services import shell as shell_service

router = APIRouter(dependencies=[Depends(get_current_user)])


@router.get("/menu-info")
def menu_info(request: Request, db: DbSession):
    data = shell_service.menu_info(
        db, request.app.state.menus, request.state.user
    )
    return ok(data)


@router.get("/my-orgs")
def my_orgs(request: Request, db: DbSession):
    return ok(shell_service.my_orgs(db, request, request.state.user))


@router.post("/switch-org")
def switch_org(request: Request, db: DbSession, payload: SwitchOrgIn):
    shell_service.switch_org(db, request, request.state.user, payload)
    return ok(msg="切换成功，正在刷新页面")


@router.get("/sys-menu/menu-tree")
def sys_menu_tree(request: Request):
    return ok(shell_service.sys_menu_tree(request.app.state.menus))
