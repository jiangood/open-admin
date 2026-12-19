from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from ..core.audit import request_actor, write_log
from ..core.menus import own_menus
from ..core.response import BusinessException, ok, err
from ..core.security import (
    clear_session_cookie,
    get_current_user,
    get_org_permissions,
    get_permission_set,
    get_user_roles,
    hash_password,
    require_perm,
    verify_password,
)
from ..core.seed import dict_label
from ..core.serializers import (
    fmt_dt,
    get_roles_for_user,
    get_roles_map_for_users,
    log_dict,
    org_names_map,
    org_type_icon,
    user_vo,
)
from ..core.utils import (
    build_tree,
    is_inner_ip,
    json_dumps,
    json_loads,
    now,
    parse_ids,
    password_strength_level,
    random_password,
    validate_strength,
    validate_user_chosen_password,
)
from ..core.web import (
    apply_sort,
    page_params,
    page_payload,
    paginate,
    q_not_blank,
    read_json,
)
from ..database import DbSession
from ..models import (
    SysLog,
    SysOrg,
    SysRole,
    SysSession,
    SysUser,
    SysUserDataPerm,
    SysUserRole,
    uuid7,
)

router = APIRouter(prefix="/sys-user", dependencies=[Depends(get_current_user)])
center_router = APIRouter(prefix="/user-center", dependencies=[Depends(get_current_user)])

EMAIL_RE = __import__("re").compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = __import__("re").compile(r"^$|^1[3-9]\d{9}$")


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


def _find_user(db: Session, user_id: str | None) -> SysUser:
    user = db.get(SysUser, user_id) if user_id else None
    if user is None:
        raise BusinessException("用户不存在")
    return user


@router.get("/page")
def page(
    request: Request,
    db: DbSession,
    _user: SysUser = Depends(require_perm("sys-user:read")),
):
    stmt = select(SysUser)
    org_id = q_not_blank(request, "orgId")
    if org_id:
        stmt = stmt.where(or_(SysUser.unit_id == org_id, SysUser.org_id == org_id))
    role_id = q_not_blank(request, "roleId")
    if role_id:
        sub = select(SysUserRole.user_id).where(SysUserRole.role_id == role_id)
        stmt = stmt.where(SysUser.id.in_(sub))
    for field, column in [("name", SysUser.name), ("account", SysUser.account), ("phone", SysUser.phone)]:
        val = q_not_blank(request, field)
        if val:
            stmt = stmt.where(column.like(f"%{val}%"))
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
            "phone": SysUser.phone,
            "email": SysUser.email,
            "enabled": SysUser.enabled,
            "createTime": SysUser.create_time,
            "updateTime": SysUser.update_time,
        },
        ("updateTime", "desc"),
    )
    page_no, size = page_params(request)
    rows, total = paginate(db, stmt, page_no, size)
    org_names = org_names_map(db)
    roles_map = get_roles_map_for_users(db, [u.id for u in rows])
    content = [user_vo(db, u, org_names, roles_map.get(u.id, [])) for u in rows]
    return ok(page_payload(content, total, page_no, size))


@router.get("/by-ids")
def by_ids(
    request: Request,
    db: DbSession,
    _user: SysUser = Depends(require_perm("sys-user:read")),
):
    ids: list[str] = []
    for raw in request.query_params.getlist("ids"):
        ids.extend(parse_ids(raw))
    if not ids:
        return ok([])
    rows = db.execute(select(SysUser).where(SysUser.id.in_(ids))).scalars().all()
    org_names = org_names_map(db)
    roles_map = get_roles_map_for_users(db, [u.id for u in rows])
    return ok([user_vo(db, u, org_names, roles_map.get(u.id, [])) for u in rows])


@router.post("/create")
async def create(
    request: Request,
    db: DbSession,
    _user: SysUser = Depends(require_perm("sys-user:create")),
):
    payload = await read_json(request)
    account = str(payload.get("account") or "").strip()
    if not account:
        raise BusinessException("账号不能为空")
    if db.execute(select(SysUser).where(SysUser.account == account)).scalar_one_or_none():
        raise BusinessException("用户名已存在")
    org_id = payload.get("orgId") or None
    unit_id = payload.get("unitId") or _unit_id_for_org(db, org_id)
    plain = random_password()
    current = now()
    actor_id, _ = request_actor(request)
    user = SysUser(
        id=uuid7(),
        account=account,
        password=hash_password(plain),
        name=payload.get("name"),
        phone=payload.get("phone"),
        email=payload.get("email"),
        avatar=payload.get("avatar"),
        enabled=bool(payload.get("enabled", True)),
        org_id=org_id,
        unit_id=unit_id,
        data_perm_type=payload.get("dataPermType") or "CHILDREN",
        extra1=payload.get("extra1"),
        extra2=payload.get("extra2"),
        extra3=payload.get("extra3"),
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
        params=payload,
    )
    return ok({"password": plain}, msg="添加新用户成功")


@router.post("/update")
async def update(
    request: Request,
    db: DbSession,
    _user: SysUser = Depends(require_perm("sys-user:update")),
):
    payload = await read_json(request)
    user = _find_user(db, payload.get("id"))
    account = payload.get("account", user.account)
    if account is not None:
        account = str(account).strip()
        exists = db.execute(
            select(SysUser).where(SysUser.account == account, SysUser.id != user.id)
        ).scalar_one_or_none()
        if exists:
            raise BusinessException("用户名已存在")
        user.account = account
    for field in ("name", "phone", "email", "extra1", "extra2", "extra3"):
        if field in payload:
            setattr(user, field, payload.get(field))
    if "enabled" in payload:
        user.enabled = bool(payload.get("enabled"))
    if "orgId" in payload:
        org_id = payload.get("orgId") or None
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
        params=payload,
    )
    return ok(msg="更新成功")


@router.post("/delete")
async def delete_user(
    request: Request,
    db: DbSession,
    _user: SysUser = Depends(require_perm("sys-user:delete")),
):
    payload = await read_json(request)
    user = _find_user(db, payload.get("id"))
    detail = f"删除用户「{user.name}（{user.account}）」"
    db.execute(delete(SysUserRole).where(SysUserRole.user_id == user.id))
    db.execute(delete(SysUserDataPerm).where(SysUserDataPerm.user_id == user.id))
    db.delete(user)
    actor_id, _ = request_actor(request)
    write_log(db, "用户-删除", detail, user_id=actor_id, request=request)
    return ok(msg="删除用户成功")


@router.get("/pwd-strength")
def pwd_strength(request: Request):
    password = request.query_params.get("password") or ""
    if not password:
        return err("请输入密码")
    from ..core.utils import is_ascii_password, is_generated_password, is_strength_ok

    if not is_ascii_password(password):
        return err("密码仅支持英文、数字与常见符号，长度不超过64位")
    if is_generated_password(password):
        return err("密码不能以 GEN- 开头（系统生成密码专用前缀）")
    level = password_strength_level(password)
    if not is_strength_ok(password):
        return err("密码强度太低")
    return ok(level)


@router.post("/reset-pwd")
async def reset_pwd(
    request: Request,
    db: DbSession,
    _user: SysUser = Depends(require_perm("sys-user:reset-password")),
):
    payload = await read_json(request)
    password = payload.get("password")
    if not password:
        raise BusinessException("请输入新密码")
    validate_user_chosen_password(password)
    validate_strength(password)
    user = _find_user(db, payload.get("id"))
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
    return ok(msg="重置成功")


@router.get("/options")
def options(request: Request, db: DbSession):
    user = request.state.user
    stmt = select(SysUser)
    search_text = q_not_blank(request, "searchText")
    if search_text:
        stmt = stmt.where(SysUser.name.like(f"%{search_text}%"))
    org_perms = get_org_permissions(db, user)
    if not org_perms:
        return ok([])
    stmt = stmt.where(or_(SysUser.unit_id.in_(org_perms), SysUser.org_id.in_(org_perms)))
    rows = db.execute(stmt.limit(200)).scalars().all()
    org_names = org_names_map(db)
    result = []
    for u in rows:
        org_name = org_names.get(u.org_id) if u.org_id else None
        label = f"{u.name} ({org_name})" if org_name else (u.name or u.account)
        result.append({"label": label, "value": u.id})
    return ok(result)


@router.get("/get-perm-info")
def get_perm_info(
    request: Request,
    db: DbSession,
    _user: SysUser = Depends(require_perm("sys-user:grant-permission")),
):
    user = _find_user(db, request.query_params.get("id"))
    roles = get_roles_for_user(db, user.id)
    org_ids = db.execute(
        select(SysUserDataPerm.org_id).where(SysUserDataPerm.user_id == user.id)
    ).scalars().all()
    return ok(
        {
            "id": user.id,
            "dataPermType": user.data_perm_type or "CHILDREN",
            "orgIds": list(org_ids),
            "roleIds": [r.id for r in roles],
        }
    )


@router.post("/grant-perm")
async def grant_perm(
    request: Request,
    db: DbSession,
    _user: SysUser = Depends(require_perm("sys-user:grant-permission")),
):
    payload = await read_json(request)
    user = _find_user(db, payload.get("id"))
    actor_id, _ = request_actor(request)
    if payload.get("dataPermType"):
        user.data_perm_type = str(payload.get("dataPermType"))
    raw_org_ids = payload.get("orgIds")
    if raw_org_ids is None:
        raw_org_ids = payload.get("grantOrgIdList")
    org_ids = parse_ids(raw_org_ids)
    db.execute(delete(SysUserDataPerm).where(SysUserDataPerm.user_id == user.id))
    for org_id in dict.fromkeys(org_ids):
        if db.get(SysOrg, org_id) is not None:
            db.add(SysUserDataPerm(user_id=user.id, org_id=org_id))
    role_ids = parse_ids(payload.get("roleIds"))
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
    return ok(msg="授权成功")


@router.get("/tree")
def tree(request: Request, db: DbSession):
    user = request.state.user
    org_perms = get_org_permissions(db, user)
    if not org_perms:
        return ok([])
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
    return ok(build_tree(items))


# ---------------------------------------------------------------- user center


def _shortcut_page_map(request: Request, db: Session, user: SysUser):
    menus = own_menus(request.app.state.menus, get_user_roles(db, user.id))
    page_menus = [
        m
        for m in menus
        if not m.is_divider and m.path is not None and str(m.path).strip() and m.name and str(m.name).strip()
    ]
    return menus, page_menus, {m.id: m for m in page_menus}


def _shortcut_vo(menu) -> dict[str, Any]:
    return {"id": menu.id, "name": menu.name, "path": menu.path, "icon": menu.icon}


def _list_shortcuts(request: Request, db: Session, user: SysUser) -> list[dict[str, Any]]:
    _, _, page_map = _shortcut_page_map(request, db, user)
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


@center_router.get("/info")
def center_info(request: Request, db: DbSession):
    user = request.state.user
    from ..core.serializers import org_names_map

    org_names = org_names_map(db)
    roles = get_roles_for_user(db, user.id)
    return ok(
        {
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
    )


@center_router.get("/perms")
def center_perms(request: Request, db: DbSession):
    user = request.state.user
    data_perm_label = dict_label("dataPermType", user.data_perm_type or "CHILDREN")
    org_perm_ids = set(get_org_permissions(db, user))
    all_orgs = db.execute(select(SysOrg)).scalars().all()
    all_orgs.sort(key=lambda o: (o.seq or 0, o.id or ""))
    org_options = [
        {"key": o.id, "value": o.id, "title": o.name, "parentKey": o.pid} for o in all_orgs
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

    menus = [m for m in request.app.state.menus if not m.is_divider]
    menu_nodes: dict[str, dict] = {}
    for menu in menus:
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
    for menu in menus:
        node = menu_nodes[menu.id]
        parent = menu_nodes.get(menu.pid) if menu.pid else None
        if parent is not None:
            parent["children"].append(node)
        else:
            root_nodes.append(node)
    perms = get_permission_set(db, user, request.app.state.menus)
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

    return ok(
        {
            "dataPermLabel": data_perm_label,
            "orgRows": to_org_rows(org_tree_rows),
            "menuRows": to_menu_rows(root_nodes),
        }
    )


@center_router.get("/shortcuts")
def shortcuts(request: Request, db: DbSession):
    return ok(_list_shortcuts(request, db, request.state.user))


@center_router.get("/shortcut-options")
def shortcut_options(request: Request, db: DbSession):
    user = request.state.user
    menus, page_menus, _ = _shortcut_page_map(request, db, user)
    menu_map = {m.id: m for m in menus if not m.is_divider}
    page_ids = {m.id for m in page_menus}
    if not page_ids:
        return ok([])
    include_ids: set[str] = set()
    for page_id in page_ids:
        current_id: str | None = page_id
        while current_id is not None and current_id not in include_ids:
            include_ids.add(current_id)
            menu = menu_map.get(current_id)
            current_id = menu.pid if menu else None
    items = []
    for menu in menus:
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
    return ok(build_tree(items))


@center_router.post("/shortcuts")
async def save_shortcuts(request: Request, db: DbSession):
    user = request.state.user
    payload = await read_json(request)
    _, page_menus, page_map = _shortcut_page_map(request, db, user)
    normalized: list[str] = []
    for raw in payload.get("menuIds") or []:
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
    return ok(_list_shortcuts(request, db, user), msg="保存成功")


@center_router.get("/sessions")
def sessions(request: Request, db: DbSession):
    from ..core.security import active_sessions

    user = request.state.user
    current_session_id = request.state.session_record.id if request.state.session_record else None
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
    return ok(result)


@center_router.post("/sessions/kick")
async def kick_session(request: Request, db: DbSession):
    user = request.state.user
    payload = await read_json(request)
    target = db.get(SysSession, payload.get("id")) if payload.get("id") else None
    if target is None:
        raise BusinessException("该登录设备已下线", 10008)
    if target.user_id != user.id:
        raise BusinessException("无权操作该登录设备", 10009)
    current_session_id = request.state.session_record.id if request.state.session_record else None
    if target.id == current_session_id:
        raise BusinessException("不能下线当前登录设备")
    detail = f"下线登录设备「IP {target.ip}」"
    db.delete(target)
    actor_id, _ = request_actor(request)
    write_log(db, "个人中心-下线登录设备", detail, user_id=actor_id, request=request)
    return ok(msg="已下线")


@center_router.get("/logs")
def center_logs(request: Request, db: DbSession):
    user = request.state.user
    stmt = select(SysLog).where(SysLog.user_id == user.id)
    stmt = apply_sort(
        stmt,
        request,
        {"operationTime": SysLog.operation_time, "createTime": SysLog.create_time},
        ("operationTime", "desc"),
    )
    page_no, size = page_params(request)
    rows, total = paginate(db, stmt, page_no, size)
    content = []
    for row in rows:
        entry = log_dict(row)
        content.append(
            {
                "id": entry["id"],
                "operation": entry["operation"],
                "detail": entry["detail"],
                "success": entry["success"],
                "duration": entry["duration"],
                "ip": entry["ip"],
                "operationTime": entry["operationTime"],
            }
        )
    return ok(page_payload(content, total, page_no, size))


@center_router.post("/update-info")
async def update_info(request: Request, db: DbSession):
    user = request.state.user
    payload = await read_json(request)
    phone = payload.get("phone")
    email = payload.get("email")
    avatar = payload.get("avatar")
    if phone is not None:
        phone = str(phone).strip()
        if phone and not PHONE_RE.match(phone):
            raise BusinessException("手机号格式不正确")
        if len(phone) > 11:
            raise BusinessException("手机号长度不能超过11位")
        user.phone = phone or None
    if email is not None:
        email = str(email).strip()
        if email and (len(email) > 30 or not EMAIL_RE.match(email)):
            raise BusinessException("邮箱格式不正确")
        user.email = email or None
    if avatar is None or not str(avatar).strip():
        raise BusinessException("头像不能为空")
    avatar = str(avatar).strip()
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
    return ok(msg="保存成功")


@center_router.post("/update-pwd")
async def update_pwd(request: Request, db: DbSession):
    user = request.state.user
    payload = await read_json(request)
    old_password = payload.get("oldPassword")
    new_password = payload.get("newPassword")
    if not new_password:
        raise BusinessException("请输入新密码")
    if user.last_password_change_time is not None:
        if not old_password or not verify_password(str(old_password), user.password):
            raise BusinessException("旧密码不正确")
    validate_strength(new_password)
    validate_user_chosen_password(new_password)
    user.password = hash_password(str(new_password))
    user.last_password_change_time = now()
    actor_id, _ = request_actor(request)
    user.update_time = now()
    user.update_user = actor_id
    write_log(db, "个人中心-修改密码", "修改登录密码", user_id=actor_id, request=request)
    sess = request.state.session_record
    if sess is not None:
        db.delete(sess)
    response = JSONResponse(ok(msg="修改密码成功"))
    clear_session_cookie(response, request.app.state.settings)
    return response
