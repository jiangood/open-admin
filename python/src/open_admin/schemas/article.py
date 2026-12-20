from __future__ import annotations

from typing import Any

from pydantic import field_validator

from ..core.utils import as_int
from .base import ApiModel


class ArticleFields(ApiModel):
    code: str | None = None
    title: str | None = None
    main_image: str | None = None
    content: str | None = None
    position: str | None = None
    seq: int | None = None
    enabled: bool | None = None

    @field_validator("code", "title", "main_image", "content", "position", mode="before")
    @classmethod
    def _coerce_str(cls, value: Any) -> str | None:
        return None if value is None else str(value)

    @field_validator("seq", mode="before")
    @classmethod
    def _coerce_seq(cls, value: Any) -> int:
        return as_int(value, 0) or 0

    @field_validator("enabled", mode="before")
    @classmethod
    def _coerce_enabled(cls, value: Any) -> bool | None:
        return None if value is None else bool(value)


class ArticleCreateIn(ArticleFields):
    pass


class ArticleIdIn(ApiModel):
    id: str | None = None

    @field_validator("id", mode="before")
    @classmethod
    def _coerce_id(cls, value: Any) -> str | None:
        return None if value is None else str(value)


class ArticleUpdateIn(ArticleIdIn, ArticleFields):
    pass


class ArticleDeleteIn(ArticleIdIn):
    pass


class ArticleVO(ApiModel):
    id: str
    create_time: str | None = None
    create_user: str | None = None
    update_time: str | None = None
    update_user: str | None = None
    code: str
    title: str
    main_image: str | None = None
    content: str | None = None
    position: str
    seq: int | None = None
    enabled: bool
    create_user_label: str | None = None
