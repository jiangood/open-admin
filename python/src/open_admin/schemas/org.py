from __future__ import annotations

from typing import Any

from pydantic import field_validator

from ..core.utils import as_int
from .base import ApiModel
from .user import UserBriefVO


def _coerce_str(value: Any) -> str | None:
    return None if value is None else str(value)


def _coerce_leader_id(value: Any) -> str | None:
    return None if not value else str(value)


class OrgFields(ApiModel):
    pid: str | None = None
    name: str | None = None
    seq: int | None = None
    enabled: bool | None = None
    type: int | None = None
    leader: Any = None
    leader_id: str | None = None
    extra1: str | None = None
    extra2: str | None = None
    extra3: str | None = None

    @field_validator("pid", "name", "extra1", "extra2", "extra3", mode="before")
    @classmethod
    def _strings(cls, value: Any) -> str | None:
        return _coerce_str(value)

    @field_validator("seq", mode="before")
    @classmethod
    def _seq(cls, value: Any) -> int:
        return as_int(value, 0) or 0

    @field_validator("enabled", mode="before")
    @classmethod
    def _enabled(cls, value: Any) -> bool:
        return bool(value)

    @field_validator("type", mode="before")
    @classmethod
    def _type(cls, value: Any) -> int | None:
        return as_int(value)

    @field_validator("leader_id", mode="before")
    @classmethod
    def _leader_id(cls, value: Any) -> str | None:
        return _coerce_leader_id(value)

    def resolved_leader_id(self) -> str | None:
        leader = self.leader
        if isinstance(leader, dict):
            lid = leader.get("id")
            return str(lid) if lid else None
        if isinstance(leader, str):
            return leader or None
        return self.leader_id


class OrgCreateIn(OrgFields):
    pass


class OrgIdIn(ApiModel):
    id: str | None = None

    @field_validator("id", mode="before")
    @classmethod
    def _id(cls, value: Any) -> str | None:
        return _coerce_str(value)


class OrgUpdateIn(OrgIdIn, OrgFields):
    pass


class OrgDeleteIn(OrgIdIn):
    pass


class OrgSortIn(ApiModel):
    drag_key: str | None = None
    drop_key: str | None = None
    drop_position: int | None = None
    drop_to_gap: bool | None = None

    @field_validator("drag_key", "drop_key", mode="before")
    @classmethod
    def _keys(cls, value: Any) -> str | None:
        return _coerce_str(value)

    @field_validator("drop_position", mode="before")
    @classmethod
    def _position(cls, value: Any) -> int:
        return as_int(value, 0) or 0

    @field_validator("drop_to_gap", mode="before")
    @classmethod
    def _to_gap(cls, value: Any) -> bool:
        return bool(value)


class OrgTreeOptionVO(ApiModel):
    key: str
    value: str
    title: str
    parent_key: str | None = None
    icon_name: str = ""


class OrgVO(ApiModel):
    id: str
    pid: str | None = None
    name: str
    seq: int | None = None
    enabled: bool | None = None
    type: int | None = None
    type_label: str | None = None
    parent_name: str | None = None
    leader: UserBriefVO | None = None
    extra1: str | None = None
    extra2: str | None = None
    extra3: str | None = None
