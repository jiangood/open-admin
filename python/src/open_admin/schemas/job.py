from __future__ import annotations

from typing import Any

from pydantic import field_validator

from .base import ApiModel


class JobImportIn(ApiModel):
    keys: Any = None


class JobFields(ApiModel):
    name: str | None = None
    job_class: str | None = None
    cron: str | None = None
    enabled: bool | None = None
    job_data: Any = None
    extra_info: str | None = None

    @field_validator("name", "job_class", "cron", "extra_info", mode="before")
    @classmethod
    def _strings(cls, value: Any) -> str | None:
        return None if value is None else str(value)

    @field_validator("enabled", mode="before")
    @classmethod
    def _enabled(cls, value: Any) -> bool:
        return bool(value)


class JobCreateIn(JobFields):
    pass


class JobIdIn(ApiModel):
    id: str | None = None

    @field_validator("id", mode="before")
    @classmethod
    def _id(cls, value: Any) -> str | None:
        return None if value is None else str(value)


class JobUpdateIn(JobIdIn, JobFields):
    pass


class JobActionIn(JobIdIn):
    pass
