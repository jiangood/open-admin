from __future__ import annotations

from typing import Any

from pydantic import field_validator

from .base import ApiModel


class OnlineKickIn(ApiModel):
    id: str | None = None

    @field_validator("id", mode="before")
    @classmethod
    def _id(cls, value: Any) -> str | None:
        return None if value is None else str(value)


class LogVO(ApiModel):
    id: str
    create_time: str | None = None
    create_user: str | None = None
    update_time: str | None = None
    update_user: str | None = None
    operation: str | None = None
    detail: str | None = None
    params: str | None = None
    result: str | None = None
    success: bool | None = None
    error: str | None = None
    duration: int | None = None
    user_id: str | None = None
    username: str | None = None
    ip: str | None = None
    operation_time: str | None = None


class OnlineSessionVO(ApiModel):
    id: str
    session_id: str
    user_id: str
    username: str | None = None
    name: str | None = None
    unit_id: str | None = None
    unit_name: str | None = None
    org_id: str | None = None
    org_name: str | None = None
    ip: str | None = None
    inner_ip: bool = False
    user_agent: str | None = None
    login_time: str | None = None
    last_active_time: str | None = None
    current: bool = False
    last_operation: str | None = None
    last_operation_time: str | None = None
    last_operation_time_text: str | None = None
