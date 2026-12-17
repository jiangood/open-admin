from __future__ import annotations

import os
import time
import uuid

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Integer,
    String,
    Text,
    UniqueConstraint,
)

from .database import Base


def uuid7() -> str:
    ms = int(time.time() * 1000) & ((1 << 48) - 1)
    rand = int.from_bytes(os.urandom(10), "big")
    rand_a = (rand >> 68) & 0x0FFF
    rand_b = rand & ((1 << 62) - 1)
    value = (ms << 80) | (0x7 << 76) | (rand_a << 64) | (0x2 << 62) | rand_b
    return uuid.UUID(int=value).hex


class AuditMixin:
    id = Column(String(36), primary_key=True, default=uuid7)
    create_user = Column(String(36), nullable=True)
    create_time = Column(DateTime, nullable=True)
    update_user = Column(String(36), nullable=True)
    update_time = Column(DateTime, nullable=True)


class SysUser(AuditMixin, Base):
    __tablename__ = "sys_user"

    account = Column(String(50), unique=True, nullable=False)
    password = Column(String(100), nullable=False)
    name = Column(String(100), nullable=True)
    phone = Column(String(20), nullable=True)
    email = Column(String(100), nullable=True)
    avatar = Column(String(255), nullable=True)
    enabled = Column(Boolean, nullable=False, default=True)
    unit_id = Column(String(36), nullable=True)
    org_id = Column(String(36), nullable=True)
    data_perm_type = Column(String(30), nullable=True, default="CHILDREN")
    shortcut_menus = Column(Text, nullable=True)
    extra1 = Column(String(255), nullable=True)
    extra2 = Column(String(255), nullable=True)
    extra3 = Column(String(255), nullable=True)
    last_password_change_time = Column(DateTime, nullable=True)
    last_login_time = Column(DateTime, nullable=True)


class SysRole(AuditMixin, Base):
    __tablename__ = "sys_role"

    name = Column(String(50), unique=True, nullable=False)
    code = Column(String(20), unique=True, nullable=False)
    seq = Column(Integer, nullable=True, default=0)
    remark = Column(String(255), nullable=True)
    enabled = Column(Boolean, nullable=False, default=True)
    perms = Column(Text, nullable=True)
    menus = Column(Text, nullable=True)


class SysUserRole(Base):
    __tablename__ = "sys_user_role"

    user_id = Column(String(36), primary_key=True)
    role_id = Column(String(36), primary_key=True)


class SysUserDataPerm(Base):
    __tablename__ = "sys_user_data_perm"

    user_id = Column(String(36), primary_key=True)
    org_id = Column(String(36), primary_key=True)


class SysOrg(AuditMixin, Base):
    __tablename__ = "sys_org"

    pid = Column(String(36), nullable=True)
    name = Column(String(100), nullable=False)
    seq = Column(Integer, nullable=True, default=0)
    enabled = Column(Boolean, nullable=False, default=True)
    type = Column(Integer, nullable=False, default=1)
    leader_id = Column(String(36), nullable=True)
    extra1 = Column(String(255), nullable=True)
    extra2 = Column(String(255), nullable=True)
    extra3 = Column(String(255), nullable=True)


class SysDictType(AuditMixin, Base):
    __tablename__ = "sys_dict_type"

    pid = Column(String(36), nullable=True)
    type_code = Column(String(50), unique=True, nullable=True)
    type_label = Column(String(100), nullable=True)
    enabled = Column(Boolean, nullable=False, default=True)
    seq = Column(Integer, nullable=True, default=0)
    is_enum = Column(Boolean, nullable=True, default=False)


class SysDictItem(AuditMixin, Base):
    __tablename__ = "sys_dict_item"
    __table_args__ = (
        UniqueConstraint("type_code", "code", name="uk_sys_dict_item"),
    )

    type_code = Column(String(50), nullable=False)
    code = Column(String(50), nullable=False)
    label = Column(String(100), nullable=False)
    enabled = Column(Boolean, nullable=False, default=True)
    color = Column(String(20), nullable=True)
    seq = Column(Integer, nullable=True, default=0)


class SysFile(AuditMixin, Base):
    __tablename__ = "sys_file"

    origin_name = Column(String(255), nullable=True)
    object_name = Column(String(255), nullable=False, index=True)
    suffix = Column(String(20), nullable=True)
    size = Column(BigInteger, nullable=True)
    mime_type = Column(String(100), nullable=True)
    type = Column(String(50), nullable=True)
    status = Column(String(30), nullable=False, default="TEMP")
    title = Column(String(255), nullable=True)
    description = Column(String(500), nullable=True)
    hash = Column(String(64), nullable=True)
    orig_url = Column(String(500), nullable=True)
    join_table = Column(String(100), nullable=True)
    join_id = Column(String(64), nullable=True)
    extra1 = Column(String(255), nullable=True)
    extra2 = Column(String(255), nullable=True)
    extra3 = Column(String(255), nullable=True)


class SysLog(AuditMixin, Base):
    __tablename__ = "sys_log"

    operation = Column(String(100), nullable=False)
    detail = Column(String(500), nullable=True)
    params = Column(Text, nullable=True)
    result = Column(Text, nullable=True)
    success = Column(Boolean, nullable=True)
    error = Column(Text, nullable=True)
    duration = Column(Integer, nullable=True)
    user_id = Column(String(36), nullable=True)
    username = Column(String(50), nullable=True)
    ip = Column(String(64), nullable=True)
    operation_time = Column(DateTime, nullable=True)


class SysConfig(AuditMixin, Base):
    __tablename__ = "sys_config"

    config_key = Column(String(100), unique=True, nullable=False)
    config_value = Column(Text, nullable=True)


class SysArticle(AuditMixin, Base):
    __tablename__ = "sys_article"

    code = Column(String(32), unique=True, nullable=False)
    title = Column(String(200), nullable=False)
    main_image = Column(String(255), nullable=True)
    content = Column(Text, nullable=True)
    position = Column(String(50), nullable=False, default="NONE")
    seq = Column(Integer, nullable=True, default=0)
    enabled = Column(Boolean, nullable=False, default=True)


class SysSession(Base):
    __tablename__ = "sys_session"

    id = Column(String(64), primary_key=True)
    user_id = Column(String(36), nullable=False, index=True)
    username = Column(String(50), nullable=True)
    name = Column(String(100), nullable=True)
    unit_id = Column(String(36), nullable=True)
    unit_name = Column(String(100), nullable=True)
    org_id = Column(String(36), nullable=True)
    org_name = Column(String(100), nullable=True)
    ip = Column(String(64), nullable=True)
    user_agent = Column(String(500), nullable=True)
    login_time = Column(DateTime, nullable=True)
    last_active_time = Column(DateTime, nullable=True)
    expires_at = Column(DateTime, nullable=True)
    remember_me = Column(Boolean, nullable=False, default=False)
    current_org_id = Column(String(36), nullable=True)


class SysJob(AuditMixin, Base):
    __tablename__ = "sys_job"

    name = Column(String(200), unique=True, nullable=False)
    cron = Column(String(200), nullable=True)
    enabled = Column(Boolean, nullable=False, default=True)
    job_class = Column(String(500), nullable=False)
    job_key = Column(String(255), unique=True, nullable=True)
    job_data = Column(Text, nullable=True)
    extra_info = Column(String(500), nullable=True)


class SysJobLog(AuditMixin, Base):
    __tablename__ = "sys_job_log"

    job_id = Column(String(36), nullable=False, index=True)
    begin_time = Column(DateTime, nullable=True)
    end_time = Column(DateTime, nullable=True)
    result = Column(String(255), nullable=True)
    status = Column(String(20), nullable=True, index=True)
    fire_instance_id = Column(String(64), nullable=True)
    job_run_time = Column(BigInteger, nullable=True)


class SysTaskLog(AuditMixin, Base):
    __tablename__ = "sys_task_log"

    type = Column(String(64), nullable=True)
    log_id = Column(String(64), unique=True, nullable=True, index=True)
    title = Column(String(200), nullable=True)
    status = Column(String(20), nullable=True, index=True)
    permission = Column(String(64), nullable=True)
    trigger_user = Column(String(64), nullable=True)
    error = Column(String(1000), nullable=True)
    progress = Column(String(1000), nullable=True)
    end_time = Column(DateTime, nullable=True)
    time_spend = Column(BigInteger, nullable=True)
