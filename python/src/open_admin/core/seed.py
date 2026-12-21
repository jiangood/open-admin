from __future__ import annotations

import sys

from sqlalchemy import select

from ..models import (
    SysOrg,
    SysRole,
    SysUser,
    SysUserRole,
)
from .security import hash_password
from .utils import json_dumps, now, random_password


def seed_database(db, settings) -> str | None:
    current = now()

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
