from __future__ import annotations

from typing import Any

from fastapi import Request
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from ..core.audit import request_actor, write_log
from ..core.menus import MenuDef, all_perm_codes
from ..core.response import BusinessException
from ..core.utils import (
    build_tree,
    fmt_dt,
    json_dumps,
    json_loads,
    now,
    parse_ids,
)
from ..core.web import apply_sort_value, page_payload, paginate
from ..models import SysRole, SysUser, SysUserRole, uuid7
from ..schemas.role import (
    PermTreeItem,
    RoleBizTreeOption,
    RoleCreateIn,
    RoleDeleteIn,
    RoleGrantUsersIn,
    RoleOption,
    RoleSavePermsIn,
    RoleUpdateIn,
    RoleVO,
)
from .org import org_names_map
from .user import get_roles_map_for_users, user_vo

ROLE_SORT_COLUMNS = {
    "name": SysRole.name,
    "code": SysRole.code,
    "seq": SysRole.seq,
    "createTime": SysRole.create_time,
    "updateTime": SysRole.update_time,
}
ROLE_USER_SORT_COLUMNS = {
    "name": SysUser.name,
    "account": SysUser.account,
    "createTime": SysUser.create_time,
    "updateTime": SysUser.update_time,
}


def role_vo(role: SysRole) -> RoleVO:
    return RoleVO(
        id=role.id,
        create_time=fmt_dt(role.create_time),
        create_user=role.create_user,
        update_time=fmt_dt(role.update_time),
        update_user=role.update_user,
        name=role.name,
        code=role.code,
        seq=role.seq,
        remark=role.remark,
        enabled=role.enabled,
        perms=json_loads(role.perms, []) or [],
        menus=json_loads(role.menus, []) or [],
        admin=role.code == "admin",
    )


def _find_role(db: Session, role_id: str | None) -> SysRole:
    role = db.get(SysRole, role_id) if role_id else None
    if role is None:
        raise BusinessException("角色不存在")
    return role


def _is_builtin_admin(role: SysRole) -> bool:
    return role.code == "admin" or role.id == "1"


def page_roles(
    db: Session,
    *,
    keyword: str | None = None,
    page: int = 1,
    size: int = 10,
    sort: str | None = None,
) -> dict[str, Any]:
    stmt = select(SysRole)
    if keyword:
        stmt = stmt.where(
            or_(SysRole.name.like(f"%{keyword}%"), SysRole.code.like(f"%{keyword}%"))
        )
    stmt = apply_sort_value(
        stmt, sort, ROLE_SORT_COLUMNS, ("updateTime", "desc")
    )
    rows, total = paginate(db, stmt, page, size)
    return page_payload([role_vo(row) for row in rows], total, page, size)


def delete_role(db: Session, request: Request, payload: RoleDeleteIn) -> None:
    role = _find_role(db, payload.id)
    if _is_builtin_admin(role):
        raise BusinessException("内置管理员角色不允许删除")
    db.execute(delete(SysUserRole).where(SysUserRole.role_id == role.id))
    db.delete(role)
    actor_id, _ = request_actor(request)
    write_log(db, "角色-删除", f"删除角色「{role.name}」", user_id=actor_id, request=request)


def create_role(db: Session, request: Request, payload: RoleCreateIn) -> RoleVO:
    name = str(payload.name or "").strip()
    code = str(payload.code or "").strip()
    if not name:
        raise BusinessException("角色名称不能为空")
    if not code:
        raise BusinessException("角色编码不能为空")
    if db.execute(select(SysRole).where(SysRole.name == name)).scalar_one_or_none():
        raise BusinessException("角色名称已存在")
    if db.execute(select(SysRole).where(SysRole.code == code)).scalar_one_or_none():
        raise BusinessException("角色编码已存在")
    actor_id, _ = request_actor(request)
    current = now()
    role = SysRole(
        id=uuid7(),
        name=name,
        code=code,
        seq=payload.seq,
        remark=payload.remark,
        enabled=True if payload.enabled is None else payload.enabled,
        perms=json_dumps([]),
        menus=json_dumps([]),
        create_time=current,
        update_time=current,
        create_user=actor_id,
        update_user=actor_id,
    )
    db.add(role)
    db.flush()
    params = payload.model_dump(by_alias=True, exclude_unset=True)
    params.pop("perms", None)
    params.pop("menus", None)
    write_log(
        db,
        "角色-创建",
        f"创建角色「{role.name}」",
        user_id=actor_id,
        request=request,
        params=params,
    )
    return role_vo(role)


def update_role(db: Session, request: Request, payload: RoleUpdateIn) -> RoleVO:
    role = _find_role(db, payload.id)
    fields_set = payload.model_fields_set
    if "name" in fields_set and payload.name is not None:
        name = payload.name.strip()
        exists = db.execute(
            select(SysRole).where(SysRole.name == name, SysRole.id != role.id)
        ).scalar_one_or_none()
        if exists:
            raise BusinessException("角色名称已存在")
        role.name = name
    if "code" in fields_set and payload.code is not None:
        code = payload.code.strip()
        if _is_builtin_admin(role) and code != "admin":
            raise BusinessException("内置管理员角色不允许修改编码")
        exists = db.execute(
            select(SysRole).where(SysRole.code == code, SysRole.id != role.id)
        ).scalar_one_or_none()
        if exists:
            raise BusinessException("角色编码已存在")
        role.code = code
    if "seq" in fields_set:
        role.seq = payload.seq
    if "remark" in fields_set:
        role.remark = payload.remark
    if "enabled" in fields_set:
        role.enabled = bool(payload.enabled)
    actor_id, _ = request_actor(request)
    role.update_time = now()
    role.update_user = actor_id
    params = payload.model_dump(by_alias=True, exclude_unset=True)
    params.pop("perms", None)
    params.pop("menus", None)
    write_log(
        db,
        "角色-更新",
        f"修改角色「{role.name}」",
        user_id=actor_id,
        request=request,
        params=params,
    )
    return role_vo(role)


def biz_tree(db: Session) -> list[RoleBizTreeOption]:
    roles = db.execute(select(SysRole).where(SysRole.enabled.is_(True))).scalars().all()
    roles = sorted(roles, key=lambda r: (r.seq or 0, r.id or ""))
    return [RoleBizTreeOption(title=r.name, key=r.id) for r in roles]


def own_perms(
    db: Session, role_id: str | None, menus: list[MenuDef]
) -> dict[str, list[str]]:
    role = _find_role(db, role_id)
    role_perms = json_loads(role.perms, []) or []
    wildcard = "*" in role_perms
    if role.code == "admin":
        selected_menus = list(menus)
    else:
        owned_ids = set(str(x) for x in (json_loads(role.menus, []) or []))
        selected_menus = [m for m in menus if m.id in owned_ids]
    result: dict[str, list[str]] = {}
    for menu in selected_menus:
        if menu.is_divider:
            continue
        codes = menu.perm_codes
        if not codes:
            continue
        if wildcard:
            result[menu.id] = list(codes)
        else:
            result[menu.id] = [c for c in codes if c in role_perms]
    return result


def perm_tree_table(menus: list[MenuDef]) -> list[dict[str, Any]]:
    items = []
    for menu in menus:
        if menu.is_divider:
            continue
        items.append(
            PermTreeItem(
                id=menu.id,
                pid=menu.pid,
                name=menu.name,
                perm_codes=menu.perm_codes,
                perm_names=menu.perm_names,
            ).model_dump(by_alias=True)
        )
    return build_tree(items, key="id", parent="pid")


def save_perms(
    db: Session,
    request: Request,
    payload: RoleSavePermsIn,
    menus: list[MenuDef],
) -> None:
    role = _find_role(db, payload.id)
    perms = [str(p) for p in (payload.perms or [])]
    menu_ids = [str(m) for m in (payload.menus or [])]
    parents = {m.id: m.pid for m in menus}
    final_menus: list[str] = []
    for menu_id in menu_ids:
        current: str | None = menu_id
        seen: set[str] = set()
        while current is not None and current not in seen:
            seen.add(current)
            if current not in final_menus:
                final_menus.append(current)
            current = parents.get(current)
    if role.code == "admin":
        role.perms = json_dumps(["*"])
    else:
        normalized = list(dict.fromkeys(perms))
        if "*" in normalized:
            raise BusinessException("非管理员角色不能包含通配符权限 *")
        allowed = all_perm_codes(menus)
        invalid = [p for p in normalized if p not in allowed]
        if invalid:
            raise BusinessException("包含无效权限码: " + ", ".join(invalid))
        role.perms = json_dumps(normalized)
    role.menus = json_dumps(final_menus)
    actor_id, _ = request_actor(request)
    role.update_time = now()
    role.update_user = actor_id
    write_log(
        db,
        "角色-授权",
        f"保存角色「{role.name}」权限",
        user_id=actor_id,
        request=request,
        params={"id": role.id, "perms": perms, "menus": menu_ids},
    )


def role_user_ids(db: Session, role_id: str | None) -> list[str]:
    role = _find_role(db, role_id)
    ids = db.execute(
        select(SysUserRole.user_id).where(SysUserRole.role_id == role.id)
    ).scalars().all()
    return list(ids)


def user_page(
    db: Session,
    *,
    org_id: str | None = None,
    name: str | None = None,
    account: str | None = None,
    phone: str | None = None,
    enabled: bool | None = None,
    page: int = 1,
    size: int = 10,
    sort: str | None = None,
) -> dict[str, Any]:
    stmt = select(SysUser)
    if org_id:
        stmt = stmt.where(or_(SysUser.unit_id == org_id, SysUser.org_id == org_id))
    for value, column in (
        (name, SysUser.name),
        (account, SysUser.account),
        (phone, SysUser.phone),
    ):
        if value:
            stmt = stmt.where(column.like(f"%{value}%"))
    if enabled is not None:
        stmt = stmt.where(SysUser.enabled.is_(enabled))
    stmt = apply_sort_value(
        stmt, sort, ROLE_USER_SORT_COLUMNS, ("updateTime", "desc")
    )
    rows, total = paginate(db, stmt, page, size)
    names = org_names_map(db)
    roles_map = get_roles_map_for_users(db, [u.id for u in rows])
    content = [user_vo(db, u, names, roles_map.get(u.id, [])) for u in rows]
    return page_payload(content, total, page, size)


def user_by_ids(db: Session, ids: list[str]) -> list[Any]:
    if not ids:
        return []
    rows = db.execute(select(SysUser).where(SysUser.id.in_(ids))).scalars().all()
    names = org_names_map(db)
    roles_map = get_roles_map_for_users(db, [u.id for u in rows])
    return [user_vo(db, u, names, roles_map.get(u.id, [])) for u in rows]


def get_role(db: Session, role_id: str | None) -> RoleVO | None:
    role = db.get(SysRole, role_id) if role_id else None
    return role_vo(role) if role else None


def grant_users(db: Session, request: Request, payload: RoleGrantUsersIn) -> None:
    role = _find_role(db, payload.id)
    user_ids = parse_ids(payload.user_id_list)
    db.execute(delete(SysUserRole).where(SysUserRole.role_id == role.id))
    for uid in dict.fromkeys(user_ids):
        if db.get(SysUser, uid) is not None:
            db.add(SysUserRole(user_id=uid, role_id=role.id))
    actor_id, _ = request_actor(request)
    write_log(
        db,
        "角色-授权用户",
        f"为角色「{role.name}」分配用户",
        user_id=actor_id,
        request=request,
        params={"id": role.id, "userIdList": user_ids},
    )


def role_options(db: Session, search_text: str | None = None) -> list[RoleOption]:
    roles = db.execute(select(SysRole).where(SysRole.enabled.is_(True))).scalars().all()
    roles = sorted(roles, key=lambda r: (r.seq or 0, r.id or ""))
    if search_text:
        roles = [r for r in roles if r.name and search_text in r.name]
    return [RoleOption(value=r.id, label=r.name) for r in roles]
