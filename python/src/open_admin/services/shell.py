from __future__ import annotations

from typing import Any

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.menus import menu_info_payload, own_menus
from ..core.response import BusinessException
from ..core.security import get_org_permissions, get_user_roles
from ..core.utils import build_tree
from ..models import SysOrg, SysUser
from ..schemas.shell import SwitchOrgIn
from .org import org_tree


def menu_info(db: Session, menus, user: SysUser) -> dict[str, Any]:
    roles = get_user_roles(db, user.id)
    owned = own_menus(menus, roles)
    return menu_info_payload(owned)


def my_orgs(db: Session, request: Request, user: SysUser) -> dict[str, Any]:
    org_ids = get_org_permissions(db, user)
    units: list[SysOrg] = []
    if org_ids:
        units = db.execute(
            select(SysOrg).where(
                SysOrg.id.in_(org_ids), SysOrg.type == 1, SysOrg.enabled.is_(True)
            )
        ).scalars().all()
    units.sort(key=lambda o: (o.seq or 0, o.id or ""))
    tree = org_tree(db, units)
    sess = request.state.session_record
    current = sess.current_org_id if sess else None
    if current is None and len(units) == 1:
        current = units[0].id
        if sess is not None:
            sess.current_org_id = current
    return {"tree": tree, "currentOrgId": current}


def switch_org(
    db: Session, request: Request, user: SysUser, payload: SwitchOrgIn
) -> None:
    org_id = payload.org_id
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


def sys_menu_tree(menus) -> list[dict[str, Any]]:
    items = []
    for menu in menus:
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
    return build_tree(items)
