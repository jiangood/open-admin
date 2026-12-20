from __future__ import annotations

from typing import Any

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.audit import request_actor, write_log
from ..core.response import BusinessException
from ..core.security import get_org_permissions
from ..core.utils import build_tree, now
from ..models import SysOrg, SysUser, uuid7
from ..schemas.org import (
    OrgCreateIn,
    OrgDeleteIn,
    OrgSortIn,
    OrgTreeOptionVO,
    OrgUpdateIn,
    OrgVO,
)
from .user import user_brief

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


def org_tree(db: Session, orgs: list[SysOrg]) -> list[dict[str, Any]]:
    options = []
    for org in orgs:
        title = org.name or ""
        if not bool(org.enabled):
            title = title + " [禁用]"
        options.append(
            OrgTreeOptionVO(
                key=org.id,
                value=org.id,
                title=title,
                parent_key=org.pid,
                icon_name=org_type_icon(org.type),
            ).model_dump(by_alias=True)
        )
    return build_tree(options)


def org_vo(
    db: Session,
    org: SysOrg,
    org_names: dict[str, str] | None = None,
) -> OrgVO:
    if org_names is None:
        org_names = org_names_map(db)
    leader = None
    if org.leader_id:
        leader_row = db.get(SysUser, org.leader_id)
        if leader_row is not None:
            leader = user_brief(leader_row)
    return OrgVO(
        id=org.id,
        pid=org.pid,
        name=org.name,
        seq=org.seq,
        enabled=org.enabled,
        type=org.type,
        type_label=org_type_label(org.type),
        parent_name=org_names.get(org.pid) if org.pid else None,
        leader=leader,
        extra1=org.extra1,
        extra2=org.extra2,
        extra3=org.extra3,
    )


def _nullable_str(value: str | None) -> str | None:
    return None if value in (None, "") else str(value)


def _find_org(db: Session, org_id: str | None) -> SysOrg:
    org = db.get(SysOrg, org_id) if org_id else None
    if org is None:
        raise BusinessException("机构不存在")
    return org


def _descendant_ids(db: Session, org_id: str) -> set[str]:
    rows = db.execute(select(SysOrg.id, SysOrg.pid)).all()
    children: dict[str | None, list[str]] = {}
    for child_id, pid in rows:
        children.setdefault(pid, []).append(child_id)
    result: set[str] = set()
    stack = [org_id]
    while stack:
        current = stack.pop()
        for child in children.get(current, []):
            if child not in result:
                result.add(child)
                stack.append(child)
    return result


def accessible_orgs(
    db: Session,
    user: SysUser,
    *,
    enabled: bool | None = None,
    org_type: int | None = None,
) -> list[SysOrg]:
    org_perms = get_org_permissions(db, user)
    if not org_perms:
        return []
    stmt = select(SysOrg).where(SysOrg.id.in_(org_perms))
    if enabled is not None:
        stmt = stmt.where(SysOrg.enabled.is_(enabled))
    if org_type is not None:
        stmt = stmt.where(SysOrg.type == org_type)
    rows = db.execute(stmt).scalars().all()
    rows.sort(key=lambda o: (o.seq or 0, o.id or ""))
    return list(rows)


def tree(
    db: Session,
    user: SysUser,
    *,
    only_show_enabled: bool = False,
    only_show_unit: bool = False,
    type_filter: int | None = None,
    search_text: str | None = None,
) -> list[dict[str, Any]]:
    org_perms = get_org_permissions(db, user)
    if not org_perms:
        return []
    stmt = select(SysOrg).where(SysOrg.id.in_(org_perms))
    if only_show_enabled:
        stmt = stmt.where(SysOrg.enabled.is_(True))
    if only_show_unit:
        stmt = stmt.where(SysOrg.type == 1)
    if type_filter is not None:
        stmt = stmt.where(SysOrg.type == type_filter)
    if search_text:
        stmt = stmt.where(SysOrg.name.like(f"%{search_text}%"))
    rows = db.execute(stmt).scalars().all()
    rows.sort(key=lambda o: (o.seq or 0, o.id or ""))
    return org_tree(db, list(rows))


def get_detail(db: Session, org_id: str | None) -> OrgVO | None:
    org = db.get(SysOrg, org_id) if org_id else None
    if org is None:
        return None
    return org_vo(db, org, org_names_map(db))


def create_org(db: Session, request: Request, payload: OrgCreateIn) -> None:
    name = payload.name
    if not name or not name.strip():
        raise BusinessException("机构名称不能为空")
    org_type = payload.type
    if org_type is None:
        raise BusinessException("机构类型不能为空")
    pid = _nullable_str(payload.pid)
    if pid and db.get(SysOrg, pid) is None:
        raise BusinessException("父机构不存在")
    actor_id, _ = request_actor(request)
    current = now()
    org = SysOrg(
        id=uuid7(),
        pid=pid,
        name=name.strip(),
        seq=payload.seq if payload.seq is not None else 0,
        enabled=True if payload.enabled is None else payload.enabled,
        type=org_type,
        leader_id=payload.resolved_leader_id(),
        extra1=payload.extra1,
        extra2=payload.extra2,
        extra3=payload.extra3,
        create_time=current,
        update_time=current,
        create_user=actor_id,
        update_user=actor_id,
    )
    db.add(org)
    db.flush()
    write_log(
        db,
        "机构-创建",
        f"创建机构「{org.name}」",
        user_id=actor_id,
        request=request,
        params=payload.model_dump(by_alias=True, exclude_unset=True),
    )


def update_org(db: Session, request: Request, payload: OrgUpdateIn) -> None:
    org = _find_org(db, payload.id)
    fields_set = payload.model_fields_set
    if "pid" in fields_set:
        pid = _nullable_str(payload.pid)
        if pid == org.id:
            raise BusinessException("父节点不能和本节点一致，请重新选择父节点")
        if pid:
            if db.get(SysOrg, pid) is None:
                raise BusinessException("父机构不存在")
            child_ids = _descendant_ids(db, org.id)
            if pid in child_ids:
                raise BusinessException("父节点不能为本节点的子节点，请重新选择父节点")
        org.pid = pid
    if "name" in fields_set:
        if not payload.name or not payload.name.strip():
            raise BusinessException("机构名称不能为空")
        org.name = payload.name.strip()
    if "seq" in fields_set:
        org.seq = payload.seq if payload.seq is not None else 0
    if "enabled" in fields_set:
        org.enabled = bool(payload.enabled)
    if "type" in fields_set:
        if payload.type is None:
            raise BusinessException("机构类型不能为空")
        org.type = payload.type
    if "leader" in fields_set or "leader_id" in fields_set:
        org.leader_id = payload.resolved_leader_id()
    for field in ("extra1", "extra2", "extra3"):
        if field in fields_set:
            setattr(org, field, getattr(payload, field))
    actor_id, _ = request_actor(request)
    org.update_time = now()
    org.update_user = actor_id
    write_log(
        db,
        "机构-更新",
        f"修改机构「{org.name}」",
        user_id=actor_id,
        request=request,
        params=payload.model_dump(by_alias=True, exclude_unset=True),
    )


def delete_org(db: Session, request: Request, payload: OrgDeleteIn) -> None:
    org = _find_org(db, payload.id)
    child_count = db.scalar(
        select(func.count()).select_from(SysOrg).where(SysOrg.pid == org.id)
    ) or 0
    if child_count > 0:
        raise BusinessException("请先删除子节点")
    detail = f"删除机构「{org.name}」"
    db.delete(org)
    actor_id, _ = request_actor(request)
    write_log(db, "机构-删除", detail, user_id=actor_id, request=request)


def sort_org(db: Session, request: Request, payload: OrgSortIn) -> None:
    drop_position = payload.drop_position if payload.drop_position is not None else 0
    drop_to_gap = bool(payload.drop_to_gap)
    drag = db.get(SysOrg, payload.drag_key) if payload.drag_key else None
    target = db.get(SysOrg, payload.drop_key) if payload.drop_key else None
    if drag is None or target is None:
        raise BusinessException("机构不存在")
    if drag.id == target.id:
        return
    if drop_to_gap:
        new_pid = target.pid
        insert_after = drop_position > 0
    elif drop_position == 0:
        if target.id == drag.id or target.id in _descendant_ids(db, drag.id):
            raise BusinessException("父节点不能为本节点的子节点，请重新选择父节点")
        new_pid = target.id
        insert_after = True
    else:
        new_pid = target.pid
        insert_after = drop_position > 0
    if new_pid == drag.id or (new_pid and new_pid in _descendant_ids(db, drag.id)):
        raise BusinessException("父节点不能为本节点的子节点，请重新选择父节点")
    if new_pid:
        siblings = db.execute(select(SysOrg).where(SysOrg.pid == new_pid)).scalars().all()
    else:
        siblings = db.execute(select(SysOrg).where(SysOrg.pid.is_(None))).scalars().all()
    siblings = [s for s in siblings if s.id != drag.id]
    siblings.sort(key=lambda o: (o.seq or 0, o.id or ""))
    if drop_position == 0 and not drop_to_gap:
        ordered = siblings + [drag]
    else:
        idx = next((i for i, s in enumerate(siblings) if s.id == target.id), len(siblings))
        if insert_after:
            idx += 1
        ordered = siblings[:idx] + [drag] + siblings[idx:]
    drag.pid = new_pid
    for index, item in enumerate(ordered):
        item.seq = index
    actor_id, _ = request_actor(request)
    drag.update_time = now()
    drag.update_user = actor_id
    write_log(
        db,
        "机构-排序",
        "调整组织机构排序",
        user_id=actor_id,
        request=request,
        params=payload.model_dump(by_alias=True, exclude_unset=True),
    )
