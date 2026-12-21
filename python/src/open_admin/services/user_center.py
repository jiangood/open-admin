from __future__ import annotations

import re
from typing import Any

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.audit import request_actor, write_log
from ..core.menus import MenuDef, own_menus
from ..core.response import BusinessException
from ..core.security import (
    active_sessions,
    get_org_permissions,
    get_permission_set,
    hash_password,
    verify_password,
)
from ..core.dict import dict_label
from ..core.utils import (
    build_tree,
    fmt_dt,
    is_inner_ip,
    json_dumps,
    json_loads,
    now,
    validate_strength,
    validate_user_chosen_password,
)
from ..core.web import apply_sort_value, page_payload, paginate
from ..models import SysLog, SysOrg, SysSession, SysUser
from ..schemas.user import (
    CenterSaveShortcutsIn,
    CenterUpdateInfoIn,
    CenterUpdatePwdIn,
    SessionKickIn,
)
from .log import log_vo
from .org import org_names_map
from .user import get_roles_for_user

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^$|^1[3-9]\d{9}$")


def center_info(db: Session, user: SysUser) -> dict[str, Any]:
    org_names = org_names_map(db)
    roles = get_roles_for_user(db, user.id)
    return {
        "name": user.name,
        "phone": user.phone,
        "org": org_names.get(user.org_id),
        "unit": org_names.get(user.unit_id),
        "roles": [r.name for r in roles],
        "email": user.email,
        "avatar": user.avatar,
        "account": user.account,
        "createTime": fmt_dt(user.create_time),
        "lastLoginTime": fmt_dt(user.last_login_time),
    }


def center_perms(
    db: Session, user: SysUser, menus: list[MenuDef]
) -> dict[str, Any]:
    data_perm_label = dict_label("dataPermType", user.data_perm_type or "CHILDREN")
    org_perm_ids = set(get_org_permissions(db, user))
    all_orgs = db.execute(select(SysOrg)).scalars().all()
    all_orgs.sort(key=lambda o: (o.seq or 0, o.id or ""))
    org_options = [
        {"key": o.id, "value": o.id, "title": o.name, "parentKey": o.pid}
        for o in all_orgs
    ]
    org_tree_rows = build_tree(org_options)

    def to_org_rows(nodes):
        rows = []
        for node in nodes:
            row = {"key": node["key"], "title": node.get("title")}
            if node["key"] in (user.unit_id, user.org_id):
                row["status"] = "mine"
            elif node["key"] in org_perm_ids:
                row["status"] = "owned"
            if node.get("children"):
                row["children"] = to_org_rows(node["children"])
            rows.append(row)
        return rows

    visible_menus = [m for m in menus if not m.is_divider]
    menu_nodes: dict[str, dict] = {}
    for menu in visible_menus:
        leaves = [
            {
                "key": code,
                "title": name,
                "isLeaf": True,
                "parentKey": menu.id,
            }
            for name, code in zip(menu.perm_names, menu.perm_codes)
        ]
        menu_nodes[menu.id] = {
            "key": menu.id,
            "title": menu.name,
            "parentKey": menu.pid,
            "children": leaves,
        }
    root_nodes = []
    for menu in visible_menus:
        node = menu_nodes[menu.id]
        parent = menu_nodes.get(menu.pid) if menu.pid else None
        if parent is not None:
            parent["children"].append(node)
        else:
            root_nodes.append(node)
    perms = get_permission_set(db, user, menus)
    owned = {p for p in perms if not p.startswith("ROLE_") and not p.startswith("ORG_")}

    def to_menu_rows(nodes):
        rows = []
        for node in nodes:
            children = node.get("children") or []
            leaves = [c for c in children if c.get("isLeaf")]
            submenus = [c for c in children if not c.get("isLeaf")]
            row = {
                "key": node["key"],
                "title": node.get("title"),
                "perms": [leaf.get("title") for leaf in leaves],
            }
            owned_count = sum(1 for leaf in leaves if leaf["key"] in owned)
            if leaves:
                if owned_count == len(leaves):
                    row["status"] = "all"
                elif owned_count > 0:
                    row["status"] = "partial"
            if submenus:
                row["children"] = to_menu_rows(submenus)
            rows.append(row)
        return rows

    return {
        "dataPermLabel": data_perm_label,
        "orgRows": to_org_rows(org_tree_rows),
        "menuRows": to_menu_rows(root_nodes),
    }


def _shortcut_page_map(
    db: Session, user: SysUser, menus: list[MenuDef]
) -> tuple[list[MenuDef], list[MenuDef], dict[str, MenuDef]]:
    owned = own_menus(menus, get_roles_for_user(db, user.id))
    page_menus = [
        m
        for m in owned
        if not m.is_divider
        and m.path is not None
        and str(m.path).strip()
        and m.name
        and str(m.name).strip()
    ]
    return owned, page_menus, {m.id: m for m in page_menus}


def _shortcut_vo(menu: MenuDef) -> dict[str, Any]:
    return {"id": menu.id, "name": menu.name, "path": menu.path, "icon": menu.icon}


def list_shortcuts(
    db: Session, user: SysUser, menus: list[MenuDef]
) -> list[dict[str, Any]]:
    _, _, page_map = _shortcut_page_map(db, user, menus)
    ids = json_loads(user.shortcut_menus, []) or []
    result = []
    seen = set()
    for mid in ids:
        mid = str(mid)
        if mid in seen:
            continue
        menu = page_map.get(mid)
        if menu is not None:
            seen.add(mid)
            result.append(_shortcut_vo(menu))
    return result


def shortcut_options(
    db: Session, user: SysUser, menus: list[MenuDef]
) -> list[dict[str, Any]]:
    all_menus, page_menus, _ = _shortcut_page_map(db, user, menus)
    menu_map = {m.id: m for m in all_menus if not m.is_divider}
    page_ids = {m.id for m in page_menus}
    if not page_ids:
        return []
    include_ids: set[str] = set()
    for page_id in page_ids:
        current_id: str | None = page_id
        while current_id is not None and current_id not in include_ids:
            include_ids.add(current_id)
            menu = menu_map.get(current_id)
            current_id = menu.pid if menu else None
    items = []
    for menu in all_menus:
        if menu.is_divider or menu.id not in include_ids:
            continue
        is_page = menu.id in page_ids
        items.append(
            {
                "key": menu.id,
                "value": menu.id,
                "title": menu.name,
                "parentKey": menu.pid,
                "icon": menu.icon,
                "isLeaf": is_page,
                "disableCheckbox": not is_page,
                "selectable": is_page,
            }
        )
    return build_tree(items)


def save_shortcuts(
    db: Session,
    request: Request,
    user: SysUser,
    payload: CenterSaveShortcutsIn,
    menus: list[MenuDef],
) -> list[dict[str, Any]]:
    _, _, page_map = _shortcut_page_map(db, user, menus)
    normalized: list[str] = []
    for raw in payload.menu_ids or []:
        if raw is None:
            continue
        mid = str(raw).strip()
        if mid and mid not in normalized:
            normalized.append(mid)
    if len(normalized) > 10:
        raise BusinessException("快捷菜单最多选择 10 个")
    if any(mid not in page_map for mid in normalized):
        raise BusinessException("快捷菜单包含无权访问或不可跳转的菜单")
    user.shortcut_menus = json_dumps(normalized)
    user.update_time = now()
    actor_id, _ = request_actor(request)
    user.update_user = actor_id
    write_log(
        db,
        "个人中心-配置快捷菜单",
        f"配置快捷菜单（{len(normalized)} 项）",
        user_id=actor_id,
        request=request,
    )
    return list_shortcuts(db, user, menus)


def sessions(
    db: Session, user: SysUser, current_session_id: str | None
) -> list[dict[str, Any]]:
    rows = active_sessions(db, user.id)
    result = []
    for sess in rows:
        result.append(
            {
                "id": sess.id,
                "ip": sess.ip,
                "innerIp": is_inner_ip(sess.ip),
                "userAgent": sess.user_agent,
                "loginTime": fmt_dt(sess.login_time),
                "lastActiveTime": fmt_dt(sess.last_active_time or sess.login_time),
                "current": sess.id == current_session_id,
            }
        )
    return result


def kick_session(
    db: Session, request: Request, user: SysUser, payload: SessionKickIn
) -> None:
    target = db.get(SysSession, payload.id) if payload.id else None
    if target is None:
        raise BusinessException("该登录设备已下线", 10008)
    if target.user_id != user.id:
        raise BusinessException("无权操作该登录设备", 10009)
    current_session_id = (
        request.state.session_record.id if request.state.session_record else None
    )
    if target.id == current_session_id:
        raise BusinessException("不能下线当前登录设备")
    detail = f"下线登录设备「IP {target.ip}」"
    db.delete(target)
    actor_id, _ = request_actor(request)
    write_log(db, "个人中心-下线登录设备", detail, user_id=actor_id, request=request)


def center_logs(
    db: Session,
    user: SysUser,
    *,
    page: int = 1,
    size: int = 10,
    sort: str | None = None,
) -> dict[str, Any]:
    stmt = select(SysLog).where(SysLog.user_id == user.id)
    stmt = apply_sort_value(
        stmt,
        sort,
        {"operationTime": SysLog.operation_time, "createTime": SysLog.create_time},
        ("operationTime", "desc"),
    )
    rows, total = paginate(db, stmt, page, size)
    content = []
    for row in rows:
        entry = log_vo(row)
        content.append(
            {
                "id": entry.id,
                "operation": entry.operation,
                "detail": entry.detail,
                "success": entry.success,
                "duration": entry.duration,
                "ip": entry.ip,
                "operationTime": entry.operation_time,
            }
        )
    return page_payload(content, total, page, size)


def update_info(
    db: Session, request: Request, user: SysUser, payload: CenterUpdateInfoIn
) -> None:
    if payload.phone is not None:
        phone = payload.phone.strip()
        if phone and not PHONE_RE.match(phone):
            raise BusinessException("手机号格式不正确")
        if len(phone) > 11:
            raise BusinessException("手机号长度不能超过11位")
        user.phone = phone or None
    if payload.email is not None:
        email = payload.email.strip()
        if email and (len(email) > 30 or not EMAIL_RE.match(email)):
            raise BusinessException("邮箱格式不正确")
        user.email = email or None
    if payload.avatar is None or not payload.avatar.strip():
        raise BusinessException("头像不能为空")
    avatar = payload.avatar.strip()
    if len(avatar) > 255:
        raise BusinessException("头像地址过长")
    user.avatar = avatar
    actor_id, _ = request_actor(request)
    user.update_time = now()
    user.update_user = actor_id
    write_log(
        db,
        "个人中心-修改资料",
        f"修改个人资料（手机号：{user.phone or ''}，邮箱：{user.email or ''}）",
        user_id=actor_id,
        request=request,
    )


def update_pwd(
    db: Session, request: Request, user: SysUser, payload: CenterUpdatePwdIn
) -> None:
    if not payload.new_password:
        raise BusinessException("请输入新密码")
    if user.last_password_change_time is not None:
        if not payload.old_password or not verify_password(
            payload.old_password, user.password
        ):
            raise BusinessException("旧密码不正确")
    validate_strength(payload.new_password)
    validate_user_chosen_password(payload.new_password)
    user.password = hash_password(payload.new_password)
    user.last_password_change_time = now()
    actor_id, _ = request_actor(request)
    user.update_time = now()
    user.update_user = actor_id
    write_log(db, "个人中心-修改密码", "修改登录密码", user_id=actor_id, request=request)
    sess = request.state.session_record
    if sess is not None:
        db.delete(sess)
