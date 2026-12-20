from __future__ import annotations

from typing import Any

from pydantic import field_validator

from .base import ApiModel


def _coerce_str(value: Any) -> str | None:
    return None if value is None else str(value)


class RoleFields(ApiModel):
    name: str | None = None
    code: str | None = None
    seq: int | None = None
    remark: str | None = None
    enabled: bool | None = None

    @field_validator("name", "code", "remark", mode="before")
    @classmethod
    def _strings(cls, value: Any) -> str | None:
        return _coerce_str(value)

    @field_validator("enabled", mode="before")
    @classmethod
    def _enabled(cls, value: Any) -> bool:
        return bool(value)


class RoleCreateIn(RoleFields):
    pass


class RoleIdIn(ApiModel):
    id: str | None = None

    @field_validator("id", mode="before")
    @classmethod
    def _id(cls, value: Any) -> str | None:
        return _coerce_str(value)


class RoleUpdateIn(RoleIdIn, RoleFields):
    pass


class RoleDeleteIn(RoleIdIn):
    pass


class RoleSavePermsIn(RoleIdIn):
    perms: list[Any] | None = None
    menus: list[Any] | None = None


class RoleGrantUsersIn(RoleIdIn):
    user_id_list: Any = None


class RoleVO(ApiModel):
    id: str
    create_time: str | None = None
    create_user: str | None = None
    update_time: str | None = None
    update_user: str | None = None
    name: str
    code: str
    seq: int | None = None
    remark: str | None = None
    enabled: bool | None = None
    perms: list[Any] = []
    menus: list[Any] = []
    admin: bool = False


class RoleBizTreeOption(ApiModel):
    title: str
    key: str


class RoleOption(ApiModel):
    value: str
    label: str
    data: Any = None


class PermTreeItem(ApiModel):
    id: str
    pid: str | None = None
    name: str
    perm_codes: list[str] = []
    perm_names: list[str] = []
