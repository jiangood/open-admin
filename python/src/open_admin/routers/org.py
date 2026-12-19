from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.audit import request_actor, write_log
from ..core.response import BusinessException, ok
from ..core.security import (
    get_current_user,
    get_org_permissions,
    require_perm,
)
from ..core.serializers import (
    org_names_map,
    org_tree,
    org_vo,
)
from ..core.utils import as_int, now
from ..core.web import q_not_blank, qbool, qint, read_json
from ..database import DbSession
from ..models import SysOrg, SysUser, uuid7

router = APIRouter(prefix="/sys-org", dependencies=[Depends(get_current_user)])


def _find_org(db: Session, org_id: str | None) -> SysOrg:
    org = db.get(SysOrg, org_id) if org_id else None
    if org is None:
        raise BusinessException("机构不存在")
    return org


def _leader_id_from_payload(payload: dict) -> str | None:
    leader = payload.get("leader")
    if isinstance(leader, dict):
        lid = leader.get("id")
        return str(lid) if lid else None
    if isinstance(leader, str):
        return leader or None
    leader_id = payload.get("leaderId")
    return str(leader_id) if leader_id else None


def _accessible_orgs(db: Session, user: SysUser, *, enabled: bool | None = None, org_type: int | None = None):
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


@router.get("/tree")
def tree(request: Request, db: DbSession):
    user = request.state.user
    org_perms = get_org_permissions(db, user)
    if not org_perms:
        return ok([])
    stmt = select(SysOrg).where(SysOrg.id.in_(org_perms))
    if qbool(request, "onlyShowEnabled"):
        stmt = stmt.where(SysOrg.enabled.is_(True))
    if qbool(request, "onlyShowUnit"):
        stmt = stmt.where(SysOrg.type == 1)
    type_filter = qint(request, "type")
    if type_filter is not None:
        stmt = stmt.where(SysOrg.type == type_filter)
    search_text = q_not_blank(request, "searchText")
    if search_text:
        stmt = stmt.where(SysOrg.name.like(f"%{search_text}%"))
    rows = db.execute(stmt).scalars().all()
    rows.sort(key=lambda o: (o.seq or 0, o.id or ""))
    return ok(org_tree(db, list(rows)))


@router.post("/create")
async def create(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-org:create")),
):
    payload = await read_json(request)
    name = payload.get("name")
    if not name or not str(name).strip():
        raise BusinessException("机构名称不能为空")
    org_type = as_int(payload.get("type"))
    if org_type is None:
        raise BusinessException("机构类型不能为空")
    pid = payload.get("pid")
    pid = str(pid) if pid not in (None, "") else None
    if pid and db.get(SysOrg, pid) is None:
        raise BusinessException("父机构不存在")
    actor_id, _ = request_actor(request)
    current = now()
    org = SysOrg(
        id=uuid7(),
        pid=pid,
        name=str(name).strip(),
        seq=as_int(payload.get("seq"), 0),
        enabled=bool(payload.get("enabled", True)),
        type=org_type,
        leader_id=_leader_id_from_payload(payload),
        extra1=payload.get("extra1"),
        extra2=payload.get("extra2"),
        extra3=payload.get("extra3"),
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
        params=payload,
    )
    return ok(msg="创建机构成功")


@router.post("/update")
async def update(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-org:update")),
):
    payload = await read_json(request)
    org = _find_org(db, payload.get("id"))
    if "pid" in payload:
        pid = payload.get("pid")
        pid = str(pid) if pid not in (None, "") else None
        if pid == org.id:
            raise BusinessException("父节点不能和本节点一致，请重新选择父节点")
        if pid:
            if db.get(SysOrg, pid) is None:
                raise BusinessException("父机构不存在")
            child_ids = _descendant_ids(db, org.id)
            if pid in child_ids:
                raise BusinessException("父节点不能为本节点的子节点，请重新选择父节点")
        org.pid = pid
    if "name" in payload:
        if not payload.get("name") or not str(payload.get("name")).strip():
            raise BusinessException("机构名称不能为空")
        org.name = str(payload.get("name")).strip()
    if "seq" in payload:
        org.seq = as_int(payload.get("seq"), 0)
    if "enabled" in payload:
        org.enabled = bool(payload.get("enabled"))
    if "type" in payload:
        org_type = as_int(payload.get("type"))
        if org_type is None:
            raise BusinessException("机构类型不能为空")
        org.type = org_type
    if "leader" in payload or "leaderId" in payload:
        org.leader_id = _leader_id_from_payload(payload)
    for field in ("extra1", "extra2", "extra3"):
        if field in payload:
            setattr(org, field, payload.get(field))
    actor_id, _ = request_actor(request)
    org.update_time = now()
    org.update_user = actor_id
    write_log(
        db,
        "机构-更新",
        f"修改机构「{org.name}」",
        user_id=actor_id,
        request=request,
        params=payload,
    )
    return ok(msg="更新机构成功")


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


@router.post("/delete")
async def delete(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-org:delete")),
):
    payload = await read_json(request)
    org = _find_org(db, payload.get("id"))
    child_count = db.scalar(
        select(func.count()).select_from(SysOrg).where(SysOrg.pid == org.id)
    ) or 0
    if child_count > 0:
        raise BusinessException("请先删除子节点")
    detail = f"删除机构「{org.name}」"
    db.delete(org)
    actor_id, _ = request_actor(request)
    write_log(db, "机构-删除", detail, user_id=actor_id, request=request)
    return ok(msg="删除机构成功")


@router.get("/detail")
def detail(request: Request, db: DbSession):
    org = db.get(SysOrg, request.query_params.get("id"))
    if org is None:
        return ok(None)
    return ok(org_vo(db, org, org_names_map(db)))


@router.get("/type-options")
def type_options():
    return ok(
        [
            {"value": 1, "label": "单位"},
            {"value": 2, "label": "部门"},
        ]
    )


@router.post("/sort")
async def sort_org(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-org:update")),
):
    payload = await read_json(request)
    drag_key = payload.get("dragKey")
    drop_key = payload.get("dropKey")
    drop_position = as_int(payload.get("dropPosition"), 0)
    drop_to_gap = bool(payload.get("dropToGap"))
    drag = db.get(SysOrg, drag_key) if drag_key else None
    target = db.get(SysOrg, drop_key) if drop_key else None
    if drag is None or target is None:
        raise BusinessException("机构不存在")
    if drag.id == target.id:
        return ok(msg="排序成功")
    if drop_to_gap:
        new_pid = target.pid
        if drop_position <= 0:
            insert_after = False
        else:
            insert_after = True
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
    siblings = db.execute(select(SysOrg).where(SysOrg.pid == new_pid)).scalars().all() if new_pid else db.execute(select(SysOrg).where(SysOrg.pid.is_(None))).scalars().all()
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
        params=payload,
    )
    return ok(msg="排序成功")


@router.get("/all-tree")
def all_tree(request: Request, db: DbSession):
    user = request.state.user
    return ok(org_tree(db, _accessible_orgs(db, user)))


@router.get("/unit-tree")
def unit_tree(request: Request, db: DbSession):
    user = request.state.user
    return ok(org_tree(db, _accessible_orgs(db, user, enabled=True, org_type=1)))


@router.get("/dept-tree")
def dept_tree(request: Request, db: DbSession):
    user = request.state.user
    return ok(org_tree(db, _accessible_orgs(db, user, enabled=True)))
