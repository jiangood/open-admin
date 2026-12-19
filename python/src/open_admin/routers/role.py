from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from ..core.audit import request_actor, write_log
from ..core.menus import all_perm_codes
from ..core.response import BusinessException, err, ok
from ..core.security import get_current_user, require_perm
from ..core.serializers import (
    get_roles_map_for_users,
    org_names_map,
    role_dict,
    user_vo,
)
from ..core.utils import build_tree, json_dumps, json_loads, now, parse_ids
from ..core.web import (
    apply_sort,
    page_params,
    page_payload,
    paginate,
    q_not_blank,
    read_json,
)
from ..database import DbSession
from ..models import SysRole, SysUser, SysUserRole, uuid7

router = APIRouter(prefix="/sys-role", dependencies=[Depends(get_current_user)])


def _find_role(db: Session, role_id: str | None) -> SysRole:
    role = db.get(SysRole, role_id) if role_id else None
    if role is None:
        raise BusinessException("角色不存在")
    return role


def _is_builtin_admin(role: SysRole) -> bool:
    return role.code == "admin" or role.id == "1"


def _menu_parent_map(request: Request) -> dict[str, str | None]:
    return {m.id: m.pid for m in request.app.state.menus}


@router.get("/page")
def page(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-role:read")),
):
    stmt = select(SysRole)
    keyword = q_not_blank(request, "keyword")
    if keyword:
        stmt = stmt.where(or_(SysRole.name.like(f"%{keyword}%"), SysRole.code.like(f"%{keyword}%")))
    stmt = apply_sort(
        stmt,
        request,
        {
            "name": SysRole.name,
            "code": SysRole.code,
            "seq": SysRole.seq,
            "createTime": SysRole.create_time,
            "updateTime": SysRole.update_time,
        },
        ("updateTime", "desc"),
    )
    page_no, size = page_params(request)
    rows, total = paginate(db, stmt, page_no, size)
    return ok(page_payload([role_dict(r) for r in rows], total, page_no, size))


@router.post("/delete")
async def delete_role(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-role:delete")),
):
    payload = await read_json(request)
    role = _find_role(db, payload.get("id"))
    if _is_builtin_admin(role):
        raise BusinessException("内置管理员角色不允许删除")
    db.execute(delete(SysUserRole).where(SysUserRole.role_id == role.id))
    db.delete(role)
    actor_id, _ = request_actor(request)
    write_log(db, "角色-删除", f"删除角色「{role.name}」", user_id=actor_id, request=request)
    return ok(msg="删除成功")


@router.post("/create")
async def create_role(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-role:create")),
):
    payload = await read_json(request)
    name = str(payload.get("name") or "").strip()
    code = str(payload.get("code") or "").strip()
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
        seq=payload.get("seq"),
        remark=payload.get("remark"),
        enabled=bool(payload.get("enabled", True)),
        perms=json_dumps([]),
        menus=json_dumps([]),
        create_time=current,
        update_time=current,
        create_user=actor_id,
        update_user=actor_id,
    )
    db.add(role)
    db.flush()
    write_log(
        db,
        "角色-创建",
        f"创建角色「{role.name}」",
        user_id=actor_id,
        request=request,
        params={k: v for k, v in payload.items() if k not in ("perms", "menus")},
    )
    return ok(role_dict(role), msg="创建角色成功")


@router.post("/update")
async def update_role(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-role:update")),
):
    payload = await read_json(request)
    role = _find_role(db, payload.get("id"))
    name = payload.get("name", role.name)
    code = payload.get("code", role.code)
    if name is not None:
        name = str(name).strip()
        exists = db.execute(
            select(SysRole).where(SysRole.name == name, SysRole.id != role.id)
        ).scalar_one_or_none()
        if exists:
            raise BusinessException("角色名称已存在")
        role.name = name
    if code is not None:
        code = str(code).strip()
        if _is_builtin_admin(role) and "code" in payload and code != "admin":
            raise BusinessException("内置管理员角色不允许修改编码")
        exists = db.execute(
            select(SysRole).where(SysRole.code == code, SysRole.id != role.id)
        ).scalar_one_or_none()
        if exists:
            raise BusinessException("角色编码已存在")
        role.code = code
    if "seq" in payload:
        role.seq = payload.get("seq")
    if "remark" in payload:
        role.remark = payload.get("remark")
    if "enabled" in payload:
        role.enabled = bool(payload.get("enabled"))
    actor_id, _ = request_actor(request)
    role.update_time = now()
    role.update_user = actor_id
    write_log(
        db,
        "角色-更新",
        f"修改角色「{role.name}」",
        user_id=actor_id,
        request=request,
        params={k: v for k, v in payload.items() if k not in ("perms", "menus")},
    )
    return ok(role_dict(role), msg="更新角色成功")


@router.get("/biz-tree")
def biz_tree(request: Request, db: DbSession):
    roles = db.execute(select(SysRole).where(SysRole.enabled.is_(True))).scalars().all()
    roles = sorted(roles, key=lambda r: (r.seq or 0, r.id or ""))
    return ok([{"title": r.name, "key": r.id} for r in roles])


@router.get("/own-perms")
def own_perms(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-role:read")),
):
    role = db.get(SysRole, request.query_params.get("id"))
    if role is None:
        return err("角色不存在")
    role_perms = json_loads(role.perms, []) or []
    wildcard = "*" in role_perms
    all_menus = request.app.state.menus
    if role.code == "admin":
        menus = list(all_menus)
    else:
        owned_ids = set(str(x) for x in (json_loads(role.menus, []) or []))
        menus = [m for m in all_menus if m.id in owned_ids]
    result: dict[str, list[str]] = {}
    for menu in menus:
        if menu.is_divider:
            continue
        codes = menu.perm_codes
        if not codes:
            continue
        if wildcard:
            result[menu.id] = list(codes)
        else:
            result[menu.id] = [c for c in codes if c in role_perms]
    return ok(result)


@router.get("/perm-tree-table")
def perm_tree_table(
    request: Request,
    _user=Depends(require_perm("sys-role:grant-permission")),
):
    items = []
    for menu in request.app.state.menus:
        if menu.is_divider:
            continue
        items.append(
            {
                "id": menu.id,
                "pid": menu.pid,
                "name": menu.name,
                "permCodes": menu.perm_codes,
                "permNames": menu.perm_names,
            }
        )
    return ok(build_tree(items, key="id", parent="pid"))


@router.post("/save-perms")
async def save_perms(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-role:grant-permission")),
):
    payload = await read_json(request)
    role = _find_role(db, payload.get("id"))
    perms = [str(p) for p in (payload.get("perms") or [])]
    menus = [str(m) for m in (payload.get("menus") or [])]
    parents = _menu_parent_map(request)
    final_menus: list[str] = []
    for menu_id in menus:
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
        allowed = all_perm_codes(request.app.state.menus)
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
        params={"id": role.id, "perms": perms, "menus": menus},
    )
    return ok(msg="保存角色权限成功")


@router.get("/user-list")
def user_list(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-role:read")),
):
    role = _find_role(db, request.query_params.get("id"))
    ids = db.execute(
        select(SysUserRole.user_id).where(SysUserRole.role_id == role.id)
    ).scalars().all()
    return ok({"selectedKeys": list(ids)})


@router.get("/user-page")
def user_page(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-role:read")),
):
    stmt = select(SysUser)
    org_id = q_not_blank(request, "orgId")
    if org_id:
        from sqlalchemy import or_

        stmt = stmt.where(or_(SysUser.unit_id == org_id, SysUser.org_id == org_id))
    for field, column in [("name", SysUser.name), ("account", SysUser.account), ("phone", SysUser.phone)]:
        value = q_not_blank(request, field)
        if value:
            stmt = stmt.where(column.like(f"%{value}%"))
    enabled_raw = request.query_params.get("enabled")
    if enabled_raw not in (None, ""):
        from ..core.utils import as_bool

        stmt = stmt.where(SysUser.enabled.is_(as_bool(enabled_raw)))
    stmt = apply_sort(
        stmt,
        request,
        {
            "name": SysUser.name,
            "account": SysUser.account,
            "createTime": SysUser.create_time,
            "updateTime": SysUser.update_time,
        },
        ("updateTime", "desc"),
    )
    page_no, size = page_params(request)
    rows, total = paginate(db, stmt, page_no, size)
    names = org_names_map(db)
    roles_map = get_roles_map_for_users(db, [u.id for u in rows])
    return ok(
        page_payload(
            [user_vo(db, u, names, roles_map.get(u.id, [])) for u in rows],
            total,
            page_no,
            size,
        )
    )


@router.get("/user-by-ids")
def user_by_ids(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-role:read")),
):
    ids: list[str] = []
    for raw in request.query_params.getlist("ids"):
        ids.extend(parse_ids(raw))
    if not ids:
        return ok([])
    rows = db.execute(select(SysUser).where(SysUser.id.in_(ids))).scalars().all()
    names = org_names_map(db)
    roles_map = get_roles_map_for_users(db, [u.id for u in rows])
    return ok([user_vo(db, u, names, roles_map.get(u.id, [])) for u in rows])


@router.get("/get")
def get_role(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-role:read")),
):
    role = db.get(SysRole, request.query_params.get("id"))
    return ok(role_dict(role) if role else None)


@router.post("/grant-users")
async def grant_users(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-role:grant-permission")),
):
    payload = await read_json(request)
    role = _find_role(db, payload.get("id"))
    user_ids = parse_ids(payload.get("userIdList"))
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
    return ok(msg="授权用户成功")


@router.get("/options")
def options(request: Request, db: DbSession):
    search_text = q_not_blank(request, "searchText")
    roles = db.execute(select(SysRole).where(SysRole.enabled.is_(True))).scalars().all()
    roles = sorted(roles, key=lambda r: (r.seq or 0, r.id or ""))
    if search_text:
        roles = [r for r in roles if r.name and search_text in r.name]
    return ok([{"value": r.id, "label": r.name} for r in roles])
