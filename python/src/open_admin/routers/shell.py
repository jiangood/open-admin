from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select

from ..core.menus import menu_info_payload, own_menus
from ..core.response import BusinessException, ok
from ..core.security import (
    get_current_user,
    get_org_permissions,
    get_user_roles,
)
from ..core.serializers import org_tree
from ..core.utils import build_tree
from ..database import DbSession
from ..models import SysOrg
from ..core.web import read_json

router = APIRouter(dependencies=[Depends(get_current_user)])


@router.get("/menu-info")
def menu_info(request: Request, db: DbSession):
    user = request.state.user
    roles = get_user_roles(db, user.id)
    menus = own_menus(request.app.state.menus, roles)
    return ok(menu_info_payload(menus))


@router.get("/my-orgs")
def my_orgs(request: Request, db: DbSession):
    user = request.state.user
    org_ids = get_org_permissions(db, user)
    units: list[SysOrg] = []
    if org_ids:
        units = db.execute(
            select(SysOrg)
            .where(SysOrg.id.in_(org_ids), SysOrg.type == 1, SysOrg.enabled.is_(True))
        ).scalars().all()
    units.sort(key=lambda o: (o.seq or 0, o.id or ""))
    tree = org_tree(db, units)
    sess = request.state.session_record
    current = sess.current_org_id if sess else None
    if current is None and len(units) == 1:
        current = units[0].id
        if sess is not None:
            sess.current_org_id = current
    return ok({"tree": tree, "currentOrgId": current})


@router.post("/switch-org")
async def switch_org(request: Request, db: DbSession):
    payload = await read_json(request)
    org_id = payload.get("orgId")
    user = request.state.user
    org_ids = get_org_permissions(db, user)
    units = []
    if org_ids:
        units = db.execute(
            select(SysOrg).where(
                SysOrg.id.in_(org_ids), SysOrg.type == 1, SysOrg.enabled.is_(True)
            )
        ).scalars().all()
    if not any(u.id == org_id for u in units):
        raise BusinessException("无权访问该组织机构")
    sess = request.state.session_record
    if sess is not None:
        sess.current_org_id = org_id
    return ok(msg="切换成功，正在刷新页面")


@router.get("/sys-menu/menu-tree")
def sys_menu_tree(request: Request):
    items = []
    for menu in request.app.state.menus:
        if menu.is_divider:
            continue
        items.append(
            {
                "key": menu.id,
                "value": menu.id,
                "title": menu.name,
                "parentKey": menu.pid,
            }
        )
    return ok(build_tree(items))
