from __future__ import annotations

from typing import Any

from .base import ApiModel


class ConfigUpdateIn(ApiModel):
    values: list[Any] | None = None


class ConfigResetIn(ApiModel):
    keys: Any = None
