from __future__ import annotations

import contextvars
from typing import Any

from fastapi.responses import JSONResponse

_trace_id: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "open_admin_trace_id", default=None
)

_UNSET = object()


def set_trace_id(value: str | None):
    return _trace_id.set(value)


def reset_trace_id(token):
    _trace_id.reset(token)


def current_trace_id() -> str | None:
    return _trace_id.get()


def _base(success: bool, code: int, data: Any, message: str | None, extras: dict[str, Any]):
    body: dict[str, Any] = {
        "success": success,
        "code": code,
        "data": None if data is _UNSET else data,
        "message": message,
        "traceId": current_trace_id(),
    }
    body.update(extras)
    return body


def ok(data: Any = _UNSET, msg: str | None = None, **extras: Any) -> dict[str, Any]:
    return _base(True, 200, data, msg, extras)


def err(msg: str | None = None, code: int = 500, data: Any = _UNSET, **extras: Any) -> dict[str, Any]:
    return _base(False, code, data, msg, extras)


def ok_response(data: Any = _UNSET, msg: str | None = None, **extras: Any) -> JSONResponse:
    return JSONResponse(ok(data, msg, **extras))


class BusinessException(Exception):
    def __init__(self, message: str, code: int = 500):
        super().__init__(message)
        self.message = message
        self.code = code


class UnauthorizedException(Exception):
    pass


class ForbiddenException(Exception):
    pass
