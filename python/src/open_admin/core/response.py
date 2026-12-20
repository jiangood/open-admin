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


class ApiError(Exception):
    """业务异常基类：统一携带接口错误码与 HTTP 状态码。"""

    default_message = "请求失败"
    default_code = 500
    default_http_status = 200

    def __init__(
        self,
        message: str | None = None,
        code: int | None = None,
        http_status: int | None = None,
    ):
        self.message = self.default_message if message is None else message
        self.code = self.default_code if code is None else code
        self.http_status = (
            self.default_http_status if http_status is None else http_status
        )
        super().__init__(self.message)


class BusinessException(ApiError):
    pass


class UnauthorizedException(ApiError):
    default_message = "登录已过期，请重新登录"
    default_code = 401
    default_http_status = 401


class ForbiddenException(ApiError):
    default_message = "抱歉，您没有访问权限"
    default_code = 403
    default_http_status = 200
