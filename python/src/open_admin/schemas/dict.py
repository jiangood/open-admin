from __future__ import annotations

from typing import Any

from pydantic import field_validator

from ..core.utils import as_int
from .base import ApiModel


def _coerce_str(value: Any) -> str | None:
    return None if value is None else str(value)


class DictTypeCreateIn(ApiModel):
    pid: str | None = None
    type_code: str | None = None
    type_label: str | None = None
    enabled: bool | None = None
    seq: int | None = None

    @field_validator("pid", "type_code", "type_label", mode="before")
    @classmethod
    def _strings(cls, value: Any) -> str | None:
        return _coerce_str(value)

    @field_validator("enabled", mode="before")
    @classmethod
    def _enabled(cls, value: Any) -> bool:
        return bool(value)

    @field_validator("seq", mode="before")
    @classmethod
    def _seq(cls, value: Any) -> int:
        return as_int(value, 0) or 0


class DictTypeIdIn(ApiModel):
    id: str | None = None

    @field_validator("id", mode="before")
    @classmethod
    def _id(cls, value: Any) -> str | None:
        return _coerce_str(value)


class DictTypeUpdateIn(DictTypeIdIn):
    pid: str | None = None
    type_code: str | None = None
    type_label: str | None = None
    enabled: bool | None = None
    seq: int | None = None

    @field_validator("pid", "type_code", "type_label", mode="before")
    @classmethod
    def _strings(cls, value: Any) -> str | None:
        return _coerce_str(value)

    @field_validator("enabled", mode="before")
    @classmethod
    def _enabled(cls, value: Any) -> bool:
        return bool(value)

    @field_validator("seq", mode="before")
    @classmethod
    def _seq(cls, value: Any) -> int:
        return as_int(value, 0) or 0


class DictTypeDeleteIn(DictTypeIdIn):
    pass


class DictItemFields(ApiModel):
    type_code: str | None = None
    code: str | None = None
    label: str | None = None
    color: str | None = None
    seq: int | None = None

    @field_validator("type_code", "code", "label", "color", mode="before")
    @classmethod
    def _strings(cls, value: Any) -> str | None:
        return _coerce_str(value)

    @field_validator("seq", mode="before")
    @classmethod
    def _seq(cls, value: Any) -> int:
        return as_int(value, 0) or 0


class DictItemCreateIn(DictItemFields):
    pass


class DictItemIdIn(ApiModel):
    id: str | None = None

    @field_validator("id", mode="before")
    @classmethod
    def _id(cls, value: Any) -> str | None:
        return _coerce_str(value)


class DictItemUpdateIn(DictItemIdIn, DictItemFields):
    pass


class DictItemDeleteIn(DictItemIdIn):
    pass


class DictTypeVO(ApiModel):
    id: str
    pid: str | None = None
    type_code: str | None = None
    type_label: str | None = None
    enabled: bool
    seq: int | None = None
    is_enum: bool = False
    create_time: str | None = None
    create_user: str | None = None
    update_time: str | None = None
    update_user: str | None = None


class DictTypeOption(ApiModel):
    value: str | None = None
    label: str | None = None
    data: Any = None


class DictItemVO(ApiModel):
    id: str
    code: str
    label: str
    color: str | None = None
    seq: int | None = None
    type_code: str
    uid: str
