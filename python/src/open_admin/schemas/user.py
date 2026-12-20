from __future__ import annotations

from typing import Any

from pydantic import field_validator

from .base import ApiModel


def _coerce_str(value: Any) -> str | None:
    return None if value is None else str(value)


def _coerce_optional_ref(value: Any) -> str | None:
    return None if not value else str(value)


class UserFields(ApiModel):
    account: str | None = None
    name: str | None = None
    phone: str | None = None
    email: str | None = None
    avatar: str | None = None
    enabled: bool | None = None
    org_id: str | None = None
    unit_id: str | None = None
    data_perm_type: str | None = None
    extra1: str | None = None
    extra2: str | None = None
    extra3: str | None = None

    @field_validator(
        "account", "name", "phone", "email", "avatar",
        "data_perm_type", "extra1", "extra2", "extra3",
        mode="before",
    )
    @classmethod
    def _strings(cls, value: Any) -> str | None:
        return _coerce_str(value)

    @field_validator("org_id", "unit_id", mode="before")
    @classmethod
    def _refs(cls, value: Any) -> str | None:
        return _coerce_optional_ref(value)

    @field_validator("enabled", mode="before")
    @classmethod
    def _enabled(cls, value: Any) -> bool:
        return bool(value)


class UserIdIn(ApiModel):
    id: str | None = None

    @field_validator("id", mode="before")
    @classmethod
    def _id(cls, value: Any) -> str | None:
        return _coerce_str(value)


class UserCreateIn(UserFields):
    pass


class UserUpdateIn(UserIdIn, UserFields):
    pass


class UserDeleteIn(UserIdIn):
    pass


class UserResetPwdIn(UserIdIn):
    password: str | None = None

    @field_validator("password", mode="before")
    @classmethod
    def _password(cls, value: Any) -> str | None:
        return _coerce_str(value)


class UserGrantPermIn(UserIdIn):
    data_perm_type: str | None = None
    org_ids: Any = None
    grant_org_id_list: Any = None
    role_ids: Any = None

    @field_validator("data_perm_type", mode="before")
    @classmethod
    def _data_perm_type(cls, value: Any) -> str | None:
        return _coerce_str(value)


class CenterUpdateInfoIn(ApiModel):
    phone: str | None = None
    email: str | None = None
    avatar: str | None = None

    @field_validator("phone", "email", "avatar", mode="before")
    @classmethod
    def _strings(cls, value: Any) -> str | None:
        return _coerce_str(value)


class CenterUpdatePwdIn(ApiModel):
    old_password: str | None = None
    new_password: str | None = None

    @field_validator("old_password", "new_password", mode="before")
    @classmethod
    def _passwords(cls, value: Any) -> str | None:
        return _coerce_str(value)


class CenterSaveShortcutsIn(ApiModel):
    menu_ids: Any = None


class SessionKickIn(ApiModel):
    id: str | None = None

    @field_validator("id", mode="before")
    @classmethod
    def _id(cls, value: Any) -> str | None:
        return _coerce_str(value)


class UserBriefVO(ApiModel):
    id: str
    create_time: str | None = None
    create_user: str | None = None
    update_time: str | None = None
    update_user: str | None = None
    account: str
    name: str | None = None
    phone: str | None = None
    email: str | None = None
    avatar: str | None = None
    enabled: bool | None = None
    unit_id: str | None = None
    org_id: str | None = None
    data_perm_type: str | None = None
    extra1: str | None = None
    extra2: str | None = None
    extra3: str | None = None


class UserVO(ApiModel):
    id: str
    create_time: str | None = None
    create_user: str | None = None
    update_time: str | None = None
    update_user: str | None = None
    unit_id: str | None = None
    unit_label: str | None = None
    org_id: str | None = None
    org_label: str | None = None
    account: str
    name: str | None = None
    phone: str | None = None
    email: str | None = None
    avatar: str | None = None
    enabled: bool | None = None
    role_names: list[str | None] = []
    data_perm_type: str | None = None
    extra1: str | None = None
    extra2: str | None = None
    extra3: str | None = None
