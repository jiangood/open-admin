from __future__ import annotations

from typing import Any, Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import (
    SysArticle,
    SysDictItem,
    SysDictType,
    SysFile,
    SysLog,
    SysOrg,
    SysRole,
    SysUser,
    SysUserRole,
)
from .utils import (
    build_tree,
    fmt_dt,
    format_size,
    json_loads,
    now,
)

ORG_TYPE_LABELS = {1: "单位", 2: "部门"}
ORG_TYPE_ICONS = {1: "ApartmentOutlined", 2: "HomeOutlined"}


def org_type_label(org_type: int | None) -> str | None:
    if org_type is None:
        return None
    return ORG_TYPE_LABELS.get(int(org_type), "未知")


def org_type_icon(org_type: int | None) -> str:
    if org_type is None:
        return ""
    return ORG_TYPE_ICONS.get(int(org_type), "")


def org_names_map(db: Session) -> dict[str, str]:
    rows = db.execute(select(SysOrg.id, SysOrg.name)).all()
    return {row[0]: row[1] for row in rows}


def user_names_map(db: Session) -> dict[str, str]:
    rows = db.execute(select(SysUser.id, SysUser.name)).all()
    return {row[0]: row[1] for row in rows}


def role_dict(role: SysRole) -> dict[str, Any]:
    return {
        "id": role.id,
        "createTime": fmt_dt(role.create_time),
        "createUser": role.create_user,
        "updateTime": fmt_dt(role.update_time),
        "updateUser": role.update_user,
        "name": role.name,
        "code": role.code,
        "seq": role.seq,
        "remark": role.remark,
        "enabled": role.enabled,
        "perms": json_loads(role.perms, []) or [],
        "menus": json_loads(role.menus, []) or [],
        "admin": role.code == "admin",
    }


def get_roles_for_user(db: Session, user_id: str) -> list[SysRole]:
    rows = db.execute(
        select(SysRole)
        .join(SysUserRole, SysUserRole.role_id == SysRole.id)
        .where(SysUserRole.user_id == user_id)
    ).scalars().all()
    return sorted(rows, key=lambda r: (r.seq or 0, r.id or ""))


def get_roles_map_for_users(db: Session, user_ids: Iterable[str]) -> dict[str, list[SysRole]]:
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


def user_vo(
    db: Session,
    user: SysUser,
    org_names: dict[str, str] | None = None,
    roles: list[SysRole] | None = None,
) -> dict[str, Any]:
    if org_names is None:
        org_names = org_names_map(db)
    if roles is None:
        roles = get_roles_for_user(db, user.id)
    return {
        "id": user.id,
        "createTime": fmt_dt(user.create_time),
        "createUser": user.create_user,
        "updateTime": fmt_dt(user.update_time),
        "updateUser": user.update_user,
        "unitId": user.unit_id,
        "unitLabel": org_names.get(user.unit_id),
        "orgId": user.org_id,
        "orgLabel": org_names.get(user.org_id),
        "account": user.account,
        "name": user.name,
        "phone": user.phone,
        "email": user.email,
        "avatar": user.avatar,
        "enabled": user.enabled,
        "roleNames": [r.name for r in roles],
        "dataPermType": user.data_perm_type,
        "extra1": user.extra1,
        "extra2": user.extra2,
        "extra3": user.extra3,
    }


def user_brief(user: SysUser) -> dict[str, Any]:
    return {
        "id": user.id,
        "createTime": fmt_dt(user.create_time),
        "createUser": user.create_user,
        "updateTime": fmt_dt(user.update_time),
        "updateUser": user.update_user,
        "account": user.account,
        "name": user.name,
        "phone": user.phone,
        "email": user.email,
        "avatar": user.avatar,
        "enabled": user.enabled,
        "unitId": user.unit_id,
        "orgId": user.org_id,
        "dataPermType": user.data_perm_type,
        "extra1": user.extra1,
        "extra2": user.extra2,
        "extra3": user.extra3,
    }


def org_tree_option(org: SysOrg) -> dict[str, Any]:
    title = org.name or ""
    if not bool(org.enabled):
        title = title + " [禁用]"
    return {
        "key": org.id,
        "value": org.id,
        "title": title,
        "parentKey": org.pid,
        "iconName": org_type_icon(org.type),
    }


def org_tree(db: Session, orgs: list[SysOrg]) -> list[dict[str, Any]]:
    return build_tree(org_tree_option(o) for o in orgs)


def org_vo(db: Session, org: SysOrg, org_names: dict[str, str] | None = None) -> dict[str, Any]:
    if org_names is None:
        org_names = org_names_map(db)
    leader = None
    if org.leader_id:
        leader_row = db.get(SysUser, org.leader_id)
        if leader_row is not None:
            leader = user_brief(leader_row)
    return {
        "id": org.id,
        "pid": org.pid,
        "name": org.name,
        "seq": org.seq,
        "enabled": org.enabled,
        "type": org.type,
        "typeLabel": org_type_label(org.type),
        "parentName": org_names.get(org.pid) if org.pid else None,
        "leader": leader,
        "extra1": org.extra1,
        "extra2": org.extra2,
        "extra3": org.extra3,
    }


def dict_type_tree(db: Session) -> list[dict[str, Any]]:
    rows = db.execute(select(SysDictType)).scalars().all()
    rows.sort(key=lambda r: (r.seq or 0, r.id or ""))
    items: list[dict[str, Any]] = []
    for row in rows:
        items.append(
            {
                "id": row.id,
                "pid": row.pid,
                "typeCode": row.type_code,
                "typeLabel": row.type_label,
                "enabled": row.enabled,
                "seq": row.seq,
                "isEnum": bool(row.is_enum),
                "createTime": fmt_dt(row.create_time),
                "updateTime": fmt_dt(row.update_time),
            }
        )
    return build_tree(items, key="id", parent="pid")


def dict_item_vo(item: SysDictItem) -> dict[str, Any]:
    return {
        "id": item.id,
        "code": item.code,
        "label": item.label,
        "color": item.color,
        "seq": item.seq,
        "typeCode": item.type_code,
        "uid": f"{item.type_code}-{item.code}",
    }


def all_dict_items(db: Session) -> list[dict[str, Any]]:
    rows = db.execute(select(SysDictItem)).scalars().all()
    rows.sort(key=lambda r: (r.type_code or "", r.seq or 0, r.id or ""))
    return [dict_item_vo(r) for r in rows]


def file_dict(db: Session, file: SysFile, user_names: dict[str, str] | None = None) -> dict[str, Any]:
    if user_names is None:
        user_names = user_names_map(db)
    return {
        "id": file.id,
        "createTime": fmt_dt(file.create_time),
        "createUser": file.create_user,
        "updateTime": fmt_dt(file.update_time),
        "updateUser": file.update_user,
        "originName": file.origin_name,
        "objectName": file.object_name,
        "suffix": file.suffix,
        "size": file.size,
        "mimeType": file.mime_type,
        "type": file.type,
        "status": file.status,
        "title": file.title,
        "description": file.description,
        "hash": file.hash,
        "origUrl": file.orig_url,
        "joinTable": file.join_table,
        "joinId": file.join_id,
        "extra1": file.extra1,
        "extra2": file.extra2,
        "extra3": file.extra3,
        "name": file.origin_name,
        "sizeInfo": format_size(file.size),
        "contentType": file.mime_type,
        "createUserLabel": user_names.get(file.create_user) if file.create_user else None,
    }


def article_dict(
    db: Session,
    article: SysArticle,
    user_names: dict[str, str] | None = None,
) -> dict[str, Any]:
    if user_names is None and article.create_user:
        user = db.get(SysUser, article.create_user)
        label = user.name if user else None
    elif user_names is not None:
        label = user_names.get(article.create_user) if article.create_user else None
    else:
        label = None
    return {
        "id": article.id,
        "createTime": fmt_dt(article.create_time),
        "createUser": article.create_user,
        "updateTime": fmt_dt(article.update_time),
        "updateUser": article.update_user,
        "code": article.code,
        "title": article.title,
        "mainImage": article.main_image,
        "content": article.content,
        "position": article.position,
        "seq": article.seq,
        "enabled": article.enabled,
        "createUserLabel": label,
    }


def log_dict(log: SysLog) -> dict[str, Any]:
    return {
        "id": log.id,
        "createTime": fmt_dt(log.create_time),
        "createUser": log.create_user,
        "updateTime": fmt_dt(log.update_time),
        "updateUser": log.update_user,
        "operation": log.operation,
        "detail": log.detail,
        "params": log.params,
        "result": log.result,
        "success": log.success,
        "error": log.error,
        "duration": log.duration,
        "userId": log.user_id,
        "username": log.username,
        "ip": log.ip,
        "operationTime": fmt_dt(log.operation_time),
    }


def online_session_dict(
    sess,
    current_session_id: str | None,
    last_operation: SysLog | None = None,
) -> dict[str, Any]:
    from .utils import friendly_past_time

    return {
        "id": sess.id,
        "sessionId": sess.id,
        "userId": sess.user_id,
        "username": sess.username,
        "name": sess.name,
        "unitId": sess.unit_id,
        "unitName": sess.unit_name,
        "orgId": sess.org_id,
        "orgName": sess.org_name,
        "ip": sess.ip,
        "innerIp": is_inner_ip_safe(sess.ip),
        "userAgent": sess.user_agent,
        "loginTime": fmt_dt(sess.login_time),
        "lastActiveTime": fmt_dt(sess.last_active_time or sess.login_time),
        "current": sess.id == current_session_id,
        "lastOperation": last_operation.operation if last_operation else None,
        "lastOperationTime": fmt_dt(last_operation.operation_time) if last_operation else None,
        "lastOperationTimeText": friendly_past_time(last_operation.operation_time) if last_operation else None,
    }


def is_inner_ip_safe(ip: str | None) -> bool:
    from .utils import is_inner_ip

    return is_inner_ip(ip)


def audit_fields(obj, actor_id: str | None, is_new: bool):
    current = now()
    if is_new:
        obj.create_time = obj.create_time or current
        obj.create_user = obj.create_user or actor_id
    obj.update_time = current
    obj.update_user = actor_id
    return obj
