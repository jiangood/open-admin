from __future__ import annotations

from typing import Any

from fastapi import Request

from ..models import SysLog, uuid7
from .utils import get_client_ip, json_dumps, now


def _clean_params(payload: Any) -> str | None:
    if payload is None:
        return None
    try:
        if isinstance(payload, (bytes, bytearray)):
            payload = payload.decode("utf-8", errors="replace")
        if isinstance(payload, str):
            try:
                parsed = json.loads(payload)
            except ValueError:
                return payload[:4000]
            payload = parsed
        if isinstance(payload, dict):
            def scrub(obj):
                if isinstance(obj, dict):
                    return {
                        k: ("***" if any(s in str(k).lower() for s in ("password", "pwd", "token", "secret")) else scrub(v))
                        for k, v in obj.items()
                    }
                if isinstance(obj, list):
                    return [scrub(v) for v in obj]
                return obj
            payload = scrub(payload)
        return json_dumps(payload)[:4000]
    except Exception:
        return None


def write_log(
    db,
    operation: str,
    detail: str | None = None,
    *,
    success: bool = True,
    duration: int | None = None,
    error: str | None = None,
    user_id: str | None = None,
    username: str | None = None,
    ip: str | None = None,
    params: Any = None,
    result: Any = None,
    request: Request | None = None,
) -> SysLog:
    if request is not None:
        if ip is None:
            ip = get_client_ip(request)
        if duration is None:
            started = getattr(request.state, "request_started", None)
            if started is not None:
                import time

                duration = int(max(0.0, time.perf_counter() - started) * 1000)
        user = getattr(request.state, "user", None)
        if user is not None:
            if user_id is None:
                user_id = user.id
            if not username:
                username = user.account
    row = SysLog(
        id=uuid7(),
        operation=operation,
        detail=detail,
        params=_clean_params(params),
        result=_clean_params(result),
        success=success,
        error=error,
        duration=duration,
        user_id=user_id,
        username=username,
        ip=ip,
        operation_time=now(),
        create_time=now(),
        create_user=user_id,
    )
    db.add(row)
    return row


def request_actor(request: Request) -> tuple[str | None, str | None]:
    user = getattr(request.state, "user", None)
    if user is None:
        return None, None
    return user.id, user.account


import json  # noqa: E402
