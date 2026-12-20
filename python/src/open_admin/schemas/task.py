from __future__ import annotations

from .base import ApiModel


class TaskVO(ApiModel):
    id: str
    create_time: str | None = None
    create_user: str | None = None
    update_time: str | None = None
    update_user: str | None = None
    type: str | None = None
    log_id: str | None = None
    title: str | None = None
    status: str | None = None
    permission: str | None = None
    trigger_user: str | None = None
    error: str | None = None
    progress: str | None = None
    end_time: str | None = None
    time_spend: int | None = None
