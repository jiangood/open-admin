from __future__ import annotations

import sys

from sqlalchemy import select

from ..models import (
    SysArticle,
    SysDictItem,
    SysDictType,
    SysOrg,
    SysRole,
    SysUser,
    SysUserRole,
    uuid7,
)
from .security import hash_password
from .utils import json_dumps, now, random_password

ROOT_DICT_TYPE_ID = "1"

BUILTIN_DICTS: list[tuple[str, str, list[tuple[str, str, str | None]]]] = [
    (
        "dataPermType",
        "数据权限",
        [
            ("ALL", "所有", None),
            ("LEVEL", "本级", None),
            ("CHILDREN", "本级和子级", None),
            ("CUSTOM", "自定义", None),
        ],
    ),
    (
        "articlePosition",
        "文章显示位置",
        [
            ("HEADER_AVATAR_DROPDOWN", "顶部导航-头像-下拉菜单", None),
            ("HEADER_LEFT", "顶部导航-左侧", None),
            ("HEADER_RIGHT", "顶部导航-右侧", None),
            ("NONE", "不显示", None),
        ],
    ),
    (
        "approveStatus",
        "审核状态",
        [
            ("DRAFT", "待提交", "DEFAULT"),
            ("PENDING", "审核中", "WARNING"),
            ("APPROVED", "审核通过", "SUCCESS"),
            ("REJECTED", "审核未通过", "ERROR"),
        ],
    ),
    (
        "yesNo",
        "是否",
        [("Y", "是", "SUCCESS"), ("N", "否", "ERROR")],
    ),
    (
        "sex",
        "性别",
        [
            ("MALE", "男", None),
            ("FEMALE", "女", None),
            ("UNKNOWN", "未知", None),
            ("OTHER", "其他", None),
        ],
    ),
    (
        "fileStatus",
        "文件状态",
        [
            ("TEMP", "临时", "DEFAULT"),
            ("IN_USE", "使用中", "SUCCESS"),
            ("PENDING_DELETE", "待删除", "ERROR"),
        ],
    ),
]

DICT_LABELS: dict[str, dict[str, str]] = {
    type_code: {code: label for code, label, _ in items}
    for type_code, _, items in BUILTIN_DICTS
}


def dict_label(type_code: str, code: str | None) -> str | None:
    if code is None:
        return None
    return DICT_LABELS.get(type_code, {}).get(str(code), code)


def sync_builtin_dicts(db) -> None:
    root = db.get(SysDictType, ROOT_DICT_TYPE_ID)
    if root is None:
        root = SysDictType(
            id=ROOT_DICT_TYPE_ID,
            pid=None,
            type_code=None,
            type_label="内置枚举",
            enabled=True,
            seq=0,
            is_enum=False,
            create_time=now(),
            update_time=now(),
        )
        db.add(root)
    current = now()
    for type_index, (type_code, type_label, items) in enumerate(BUILTIN_DICTS, start=1):
        dict_type = db.execute(
            select(SysDictType).where(SysDictType.type_code == type_code)
        ).scalar_one_or_none()
        if dict_type is None:
            dict_type = SysDictType(
                id=f"enum-{type_code}",
                pid=ROOT_DICT_TYPE_ID,
                type_code=type_code,
                type_label=type_label,
                enabled=True,
                seq=type_index,
                is_enum=True,
                create_time=current,
                update_time=current,
            )
            db.add(dict_type)
            db.flush()
        else:
            dict_type.pid = dict_type.pid or ROOT_DICT_TYPE_ID
            dict_type.type_label = type_label
            dict_type.enabled = True
            dict_type.is_enum = True
            dict_type.seq = type_index
        for seq, (code, label, color) in enumerate(items):
            item = db.execute(
                select(SysDictItem).where(
                    SysDictItem.type_code == type_code,
                    SysDictItem.code == code,
                )
            ).scalar_one_or_none()
            if item is None:
                item = SysDictItem(
                    id=uuid7(),
                    type_code=type_code,
                    code=code,
                    label=label,
                    color=color,
                    enabled=True,
                    seq=seq,
                    create_time=current,
                    update_time=current,
                )
                db.add(item)
            else:
                item.label = label
                item.color = color
                item.enabled = True
                item.seq = seq
                item.update_time = current


def seed_database(db, settings) -> str | None:
    current = now()
    sync_builtin_dicts(db)

    # default orgs
    if db.get(SysOrg, "1") is None:
        db.add(
            SysOrg(
                id="1",
                pid=None,
                name="默认单位",
                seq=0,
                enabled=True,
                type=1,
                create_time=current,
                update_time=current,
            )
        )
    if db.get(SysOrg, "2") is None:
        db.add(
            SysOrg(
                id="2",
                pid="1",
                name="默认部门",
                seq=0,
                enabled=True,
                type=2,
                create_time=current,
                update_time=current,
            )
        )
    db.flush()

    admin_role = db.execute(
        select(SysRole).where(SysRole.code == "admin")
    ).scalar_one_or_none()
    if admin_role is None:
        admin_role = db.get(SysRole, "1")
        if admin_role is not None:
            admin_role.code = "admin"
            admin_role.enabled = True
            admin_role.perms = json_dumps(["*"])
            admin_role.update_time = current
    if admin_role is None:
        admin_name = "管理员"
        if db.execute(select(SysRole).where(SysRole.name == admin_name)).scalar_one_or_none() is not None:
            admin_name = "管理员(admin)"
        admin_role = SysRole(
            id="1",
            name=admin_name,
            code="admin",
            seq=0,
            remark="系统生成",
            enabled=True,
            perms=json_dumps(["*"]),
            menus=json_dumps([]),
            create_time=current,
            update_time=current,
        )
        db.add(admin_role)
        db.flush()

    initial_password: str | None = None
    admin_user = db.get(SysUser, "1")
    if admin_user is None:
        plain = random_password()
        admin_user = SysUser(
            id="1",
            account="admin",
            password=hash_password(plain),
            name="管理员",
            unit_id="1",
            org_id="2",
            data_perm_type="ALL",
            enabled=True,
            last_password_change_time=None,
            create_time=current,
            update_time=current,
        )
        db.add(admin_user)
        db.flush()
        db.add(SysUserRole(user_id=admin_user.id, role_id=admin_role.id))
        initial_password = plain
        banner = (
            "\n============================================================\n"
            "[INITIAL-ADMIN-PASSWORD] ADMIN ACCOUNT CREATED\n"
            f"account : {admin_user.account}\n"
            f"password: {plain}\n"
            "The password must be changed on the first login.\n"
            "============================================================\n"
        )
        print(banner, file=sys.stdout, flush=True)
    else:
        # ensure admin role binding exists
        link = db.get(SysUserRole, {"user_id": admin_user.id, "role_id": admin_role.id})
        if link is None:
            db.add(SysUserRole(user_id=admin_user.id, role_id=admin_role.id))
        if admin_user.last_password_change_time is None:
            print(
                "[ADMIN-PASSWORD-CHECK] ADMIN PASSWORD HAS NOT BEEN CHANGED",
                file=sys.stdout,
                flush=True,
            )

    for article_id, code, title, content, seq in [
        ("article_about", "about", "关于系统", "<p>欢迎使用本系统。</p>", 10),
        ("article_help", "help", "系统帮助", "<p>系统使用帮助。</p>", 20),
    ]:
        if db.get(SysArticle, article_id) is None:
            db.add(
                SysArticle(
                    id=article_id,
                    code=code,
                    title=title,
                    content=content,
                    position="HEADER_AVATAR_DROPDOWN",
                    seq=seq,
                    enabled=True,
                    create_time=current,
                    update_time=current,
                    create_user="1",
                    update_user="1",
                )
            )
    db.flush()
    return initial_password


def reset_admin_password(db, settings) -> str | None:
    admin = db.execute(
        select(SysUser).where(SysUser.account == "admin")
    ).scalar_one_or_none()
    if admin is None:
        return None
    plain = random_password()
    admin.password = hash_password(plain)
    admin.last_password_change_time = None
    admin.update_time = now()
    db.flush()
    banner = (
        "\n============================================================\n"
        "[ADMIN-PASSWORD-RESET] SUCCESS\n"
        f"account : {admin.account}\n"
        f"password: {plain}\n"
        "The password must be changed on the next login.\n"
        "============================================================\n"
    )
    print(banner, file=sys.stdout, flush=True)
    return plain
