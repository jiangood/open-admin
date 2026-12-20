from __future__ import annotations

from typing import Any, Iterable

from fastapi import Request
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from ..core.audit import request_actor, write_log
from ..core.response import BusinessException
from ..core.security import get_org_permissions, hash_password
from ..core.utils import (
    build_tree,
    fmt_dt,
    is_ascii_password,
    is_generated_password,
    is_strength_ok,
    now,
    parse_ids,
    password_strength_level,
    random_password,
    validate_strength,
    validate_user_chosen_password,
)
from ..core.web import apply_sort_value, page_payload, paginate
from ..models import (
    SysOrg,
    SysRole,
    SysUser,
    SysUserDataPerm,
    SysUserRole,
    uuid7,
)
from ..schemas.user import (
    UserBriefVO,
    UserCreateIn,
    UserDeleteIn,
    UserGrantPermIn,
    UserResetPwdIn,
    UserUpdateIn,
    UserVO,
)

USER_SORT_COLUMNS = {
    "name": SysUser.name,
    "account": SysUser.account,
    "phone": SysUser.phone,
    "email": SysUser.email,
    "enabled": SysUser.enabled,
    "createTime": SysUser.create_time,
    "updateTime": SysUser.update_time,
}


def user_names_map(db: Session) -> dict[str, str]:
    rows = db.execute(select(SysUser.id, SysUser.name)).all()
    return {row[0]: row[1] for row in rows}


def get_roles_for_user(db: Session, user_id: str) -> list[SysRole]:
    rows = db.execute(
        select(SysRole)
        .join(SysUserRole, SysUserRole.role_id == SysRole.id)
        .where(SysUserRole.user_id == user_id)
    ).scalars().all()
    return sorted(rows, key=lambda r: (r.seq or 0, r.id or ""))


def get_roles_map_for_users(
    db: Session, user_ids: Iterable[str]
) -> dict[str, list[SysRole]]:
    ids = [str(uid) for uid in dict.fromkeys(user_ids) if uid]
    if not ids:
        return {}
    rows = db.execute(
        select(SysRole, SysUserRole.user_id)
        .join(SysUserRole, SysUserRole.role_id == SysRole.id)
        .where(SysUserRole.user_id.in_(ids))
    ).all()
    mapping: dict[str, list[SysRole]] = {}
    for role, user_id in rows:
        mapping.setdefault(user_id, []).append(role)
    for roles in mapping.values():
        roles.sort(key=lambda r: (r.seq or 0, r.id or ""))
    return mapping


def user_brief(user: SysUser) -> UserBriefVO:
    return UserBriefVO(
        id=user.id,
        create_time=fmt_dt(user.create_time),
        create_user=user.create_user,
        update_time=fmt_dt(user.update_time),
        update_user=user.update_user,
        account=user.account,
        name=user.name,
        phone=user.phone,
        email=user.email,
        avatar=user.avatar,
        enabled=user.enabled,
        unit_id=user.unit_id,
        org_id=user.org_id,
        data_perm_type=user.data_perm_type,
        extra1=user.extra1,
        extra2=user.extra2,
        extra3=user.extra3,
    )


def user_vo(
    db: Session,
    user: SysUser,
    org_names: dict[str, str] | None = None,
    roles: list[SysRole] | None = None,
) -> UserVO:
    if org_names is None:
        from .org import org_names_map

        org_names = org_names_map(db)
    if roles is None:
        roles = get_roles_for_user(db, user.id)
    return UserVO(
        id=user.id,
        create_time=fmt_dt(user.create_time),
        create_user=user.create_user,
        update_time=fmt_dt(user.update_time),
        update_user=user.update_user,
        unit_id=user.unit_id,
        unit_label=org_names.get(user.unit_id),
        org_id=user.org_id,
        org_label=org_names.get(user.org_id),
        account=user.account,
        name=user.name,
        phone=user.phone,
        email=user.email,
        avatar=user.avatar,
        enabled=user.enabled,
        role_names=[r.name for r in roles],
        data_perm_type=user.data_perm_type,
        extra1=user.extra1,
        extra2=user.extra2,
        extra3=user.extra3,
    )


def _find_user(db: Session, user_id: str | None) -> SysUser:
    user = db.get(SysUser, user_id) if user_id else None
    if user is None:
        raise BusinessException("用户不存在")
    return user


def _unit_id_for_org(db: Session, org_id: str | None) -> str | None:
    if not org_id:
        return None
    seen: set[str] = set()
    current = org_id
    while current and current not in seen:
        seen.add(current)
        org = db.get(SysOrg, current)
        if org is None:
            return org_id
        if org.type == 1:
            return org.id
        current = org.pid
    return org_id


def page_users(
    db: Session,
    *,
    org_id: str | None = None,
    role_id: str | None = None,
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
    if role_id:
        sub = select(SysUserRole.user_id).where(SysUserRole.role_id == role_id)
        stmt = stmt.where(SysUser.id.in_(sub))
    for value, column in (
        (name, SysUser.name),
        (account, SysUser.account),
        (phone, SysUser.phone),
    ):
        if value:
            stmt = stmt.where(column.like(f"%{value}%"))
    if enabled is not None:
        stmt = stmt.where(SysUser.enabled.is_(enabled))
    stmt = apply_sort_value(stmt, sort, USER_SORT_COLUMNS, ("updateTime", "desc"))
    rows, total = paginate(db, stmt, page, size)
    from .org import org_names_map

    org_names = org_names_map(db)
    roles_map = get_roles_map_for_users(db, [u.id for u in rows])
    content = [user_vo(db, u, org_names, roles_map.get(u.id, [])) for u in rows]
    return page_payload(content, total, page, size)


def users_by_ids(db: Session, ids: list[str]) -> list[UserVO]:
    if not ids:
        return []
    rows = db.execute(select(SysUser).where(SysUser.id.in_(ids))).scalars().all()
    from .org import org_names_map

    org_names = org_names_map(db)
    roles_map = get_roles_map_for_users(db, [u.id for u in rows])
    return [user_vo(db, u, org_names, roles_map.get(u.id, [])) for u in rows]


def create_user(db: Session, request: Request, payload: UserCreateIn) -> dict[str, str]:
    account = str(payload.account or "").strip()
    if not account:
        raise BusinessException("账号不能为空")
    if db.execute(
        select(SysUser).where(SysUser.account == account)
    ).scalar_one_or_none():
        raise BusinessException("用户名已存在")
    org_id = payload.org_id or None
    unit_id = payload.unit_id or _unit_id_for_org(db, org_id)
    plain = random_password()
    current = now()
    actor_id, _ = request_actor(request)
    user = SysUser(
        id=uuid7(),
        account=account,
        password=hash_password(plain),
        name=payload.name,
        phone=payload.phone,
        email=payload.email,
        avatar=payload.avatar,
        enabled=True if payload.enabled is None else payload.enabled,
        org_id=org_id,
        unit_id=unit_id,
        data_perm_type=payload.data_perm_type or "CHILDREN",
        extra1=payload.extra1,
        extra2=payload.extra2,
        extra3=payload.extra3,
        create_time=current,
        update_time=current,
        create_user=actor_id,
        update_user=actor_id,
    )
    db.add(user)
    db.flush()
    write_log(
        db,
        "用户-创建",
        f"新增用户「{user.name}（{account}）」",
        user_id=actor_id,
        request=request,
        params=payload.model_dump(by_alias=True, exclude_unset=True),
    )
    return {"password": plain}


def update_user(db: Session, request: Request, payload: UserUpdateIn) -> None:
    user = _find_user(db, payload.id)
    fields_set = payload.model_fields_set
    if "account" in fields_set and payload.account is not None:
        account = payload.account.strip()
        exists = db.execute(
            select(SysUser).where(SysUser.account == account, SysUser.id != user.id)
        ).scalar_one_or_none()
        if exists:
            raise BusinessException("用户名已存在")
        user.account = account
    for field in ("name", "phone", "email", "extra1", "extra2", "extra3"):
        if field in fields_set:
            setattr(user, field, getattr(payload, field))
    if "enabled" in fields_set:
        user.enabled = bool(payload.enabled)
    if "org_id" in fields_set:
        org_id = payload.org_id or None
        user.org_id = org_id
        user.unit_id = _unit_id_for_org(db, org_id)
    actor_id, _ = request_actor(request)
    user.update_time = now()
    user.update_user = actor_id
    write_log(
        db,
        "用户-更新",
        f"修改用户「{user.name or user.account}」",
        user_id=actor_id,
        request=request,
        params=payload.model_dump(by_alias=True, exclude_unset=True),
    )


def delete_user(db: Session, request: Request, payload: UserDeleteIn) -> None:
    user = _find_user(db, payload.id)
    detail = f"删除用户「{user.name}（{user.account}）」"
    db.execute(delete(SysUserRole).where(SysUserRole.user_id == user.id))
    db.execute(delete(SysUserDataPerm).where(SysUserDataPerm.user_id == user.id))
    db.delete(user)
    actor_id, _ = request_actor(request)
    write_log(db, "用户-删除", detail, user_id=actor_id, request=request)


def pwd_strength(password: str) -> Any:
    if not password:
        raise BusinessException("请输入密码")
    if not is_ascii_password(password):
        raise BusinessException("密码仅支持英文、数字与常见符号，长度不超过64位")
    if is_generated_password(password):
        raise BusinessException("密码不能以 GEN- 开头（系统生成密码专用前缀）")
    level = password_strength_level(password)
    if not is_strength_ok(password):
        raise BusinessException("密码强度太低")
    return level


def reset_pwd(db: Session, request: Request, payload: UserResetPwdIn) -> None:
    password = payload.password
    if not password:
        raise BusinessException("请输入新密码")
    validate_user_chosen_password(password)
    validate_strength(password)
    user = _find_user(db, payload.id)
    user.password = hash_password(password)
    user.last_password_change_time = None
    actor_id, _ = request_actor(request)
    user.update_time = now()
    user.update_user = actor_id
    write_log(
        db,
        "用户-重置密码",
        f"重置用户「{user.name}（{user.account}）」的密码",
        user_id=actor_id,
        request=request,
    )


def user_options(
    db: Session, user: SysUser, search_text: str | None
) -> list[dict[str, Any]]:
    stmt = select(SysUser)
    if search_text:
        stmt = stmt.where(SysUser.name.like(f"%{search_text}%"))
    org_perms = get_org_permissions(db, user)
    if not org_perms:
        return []
    stmt = stmt.where(or_(SysUser.unit_id.in_(org_perms), SysUser.org_id.in_(org_perms)))
    rows = db.execute(stmt.limit(200)).scalars().all()
    from .org import org_names_map

    org_names = org_names_map(db)
    result = []
    for u in rows:
        org_name = org_names.get(u.org_id) if u.org_id else None
        label = f"{u.name} ({org_name})" if org_name else (u.name or u.account)
        result.append({"label": label, "value": u.id, "data": None})
    return result


def get_perm_info(db: Session, user_id: str | None) -> dict[str, Any]:
    user = _find_user(db, user_id)
    roles = get_roles_for_user(db, user.id)
    org_ids = db.execute(
        select(SysUserDataPerm.org_id).where(SysUserDataPerm.user_id == user.id)
    ).scalars().all()
    return {
        "id": user.id,
        "dataPermType": user.data_perm_type or "CHILDREN",
        "orgIds": list(org_ids),
        "roleIds": [r.id for r in roles],
    }


def grant_perm(db: Session, request: Request, payload: UserGrantPermIn) -> None:
    user = _find_user(db, payload.id)
    actor_id, _ = request_actor(request)
    if payload.data_perm_type:
        user.data_perm_type = payload.data_perm_type
    raw_org_ids = payload.org_ids
    if raw_org_ids is None:
        raw_org_ids = payload.grant_org_id_list
    org_ids = parse_ids(raw_org_ids)
    db.execute(delete(SysUserDataPerm).where(SysUserDataPerm.user_id == user.id))
    for org_id in dict.fromkeys(org_ids):
        if db.get(SysOrg, org_id) is not None:
            db.add(SysUserDataPerm(user_id=user.id, org_id=org_id))
    role_ids = parse_ids(payload.role_ids)
    db.execute(delete(SysUserRole).where(SysUserRole.user_id == user.id))
    for role_id in dict.fromkeys(role_ids):
        if db.get(SysRole, role_id) is not None:
            db.add(SysUserRole(user_id=user.id, role_id=role_id))
    user.update_time = now()
    user.update_user = actor_id
    write_log(
        db,
        "用户-授权数据",
        f"授权用户「{user.name}（{user.account}）」的数据权限",
        user_id=actor_id,
        request=request,
    )


def user_tree(db: Session, user: SysUser) -> list[dict[str, Any]]:
    from .org import org_type_icon

    org_perms = get_org_permissions(db, user)
    if not org_perms:
        return []
    orgs = db.execute(
        select(SysOrg).where(SysOrg.id.in_(org_perms), SysOrg.enabled.is_(True))
    ).scalars().all()
    users = db.execute(
        select(SysUser).where(
            or_(SysUser.unit_id.in_(org_perms), SysUser.org_id.in_(org_perms))
        )
    ).scalars().all()
    items = []
    for o in orgs:
        items.append(
            {
                "key": o.id,
                "value": o.id,
                "title": o.name,
                "parentKey": o.pid,
                "iconName": org_type_icon(o.type),
            }
        )
    for u in users:
        items.append(
            {
                "key": u.id,
                "value": u.id,
                "title": u.name,
                "parentKey": u.org_id or u.unit_id,
            }
        )
    return build_tree(items)
