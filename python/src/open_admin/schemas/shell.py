from __future__ import annotations

from typing import Any

from pydantic import field_validator

from .base import ApiModel


class SwitchOrgIn(ApiModel):
    org_id: str | None = None

    @field_validator("org_id", mode="before")
    @classmethod
    def _org_id(cls, value: Any) -> str | None:
        return None if value is None else str(value)
