from __future__ import annotations

from typing import Any

from pydantic import RootModel, field_validator

from .base import ApiModel


def _coerce_str(value: Any) -> str | None:
    return None if value is None else str(value)


class FileVO(ApiModel):
    id: str
    create_time: str | None = None
    create_user: str | None = None
    update_time: str | None = None
    update_user: str | None = None
    origin_name: str | None = None
    object_name: str
    suffix: str | None = None
    size: int | None = None
    mime_type: str | None = None
    type: str | None = None
    status: str | None = None
    title: str | None = None
    description: str | None = None
    hash: str | None = None
    orig_url: str | None = None
    join_table: str | None = None
    join_id: str | None = None
    extra1: str | None = None
    extra2: str | None = None
    extra3: str | None = None
    name: str | None = None
    size_info: str | None = None
    content_type: str | None = None
    create_user_label: str | None = None


class FileDeleteIn(ApiModel):
    value: str | None = None

    @field_validator("value", mode="before")
    @classmethod
    def _value(cls, value: Any) -> str | None:
        return _coerce_str(value)


class FileIdsIn(RootModel[list[Any]]):
    pass


class DirectUploadPrepareIn(ApiModel):
    origin_name: str | None = None
    size: int | None = None
    is_public: Any = None
    content_type: str | None = None

    @field_validator("origin_name", "content_type", mode="before")
    @classmethod
    def _strings(cls, value: Any) -> str | None:
        return _coerce_str(value)

    @field_validator("size", mode="before")
    @classmethod
    def _size(cls, value: Any) -> int | None:
        return None if value is None else int(value)


class DirectUploadCompleteIn(ApiModel):
    object_name: str | None = None

    @field_validator("object_name", mode="before")
    @classmethod
    def _object_name(cls, value: Any) -> str | None:
        return _coerce_str(value)


class DirectUploadPartUrlIn(ApiModel):
    object_name: str | None = None
    upload_id: str | None = None
    part_number: int = 0

    @field_validator("object_name", "upload_id", mode="before")
    @classmethod
    def _strings(cls, value: Any) -> str | None:
        return _coerce_str(value)

    @field_validator("part_number", mode="before")
    @classmethod
    def _part_number(cls, value: Any) -> int:
        return int(value or 0)


class DirectUploadMultipartCompleteIn(ApiModel):
    object_name: str | None = None
    upload_id: str | None = None
    parts: Any = None

    @field_validator("object_name", "upload_id", mode="before")
    @classmethod
    def _strings(cls, value: Any) -> str | None:
        return _coerce_str(value)


class DirectUploadMultipartAbortIn(ApiModel):
    object_name: str | None = None
    upload_id: str | None = None

    @field_validator("object_name", "upload_id", mode="before")
    @classmethod
    def _strings(cls, value: Any) -> str | None:
        return _coerce_str(value)
