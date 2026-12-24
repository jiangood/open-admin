from __future__ import annotations

import json
import math
from typing import Any

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .response import BusinessException


async def read_json(request: Request) -> dict[str, Any]:
    try:
        raw = await request.body()
    except Exception as exc:
        raise BusinessException("请求内容不可读", 400) from exc
    if not raw or not raw.strip():
        return {}
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise BusinessException("请求参数错误：请求体不是有效的 JSON", 400) from exc
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise BusinessException("请求参数错误：请求体必须是 JSON 对象", 400)
    return data


def qs(request: Request, name: str, default: str | None = None) -> str | None:
    value = request.query_params.get(name)
    if value is None:
        return default
    return value


def q_not_blank(request: Request, name: str) -> str | None:
    value = request.query_params.get(name)
    if value is None:
        return None
    value = value.strip()
    return value or None


def qbool(request: Request, name: str, default: bool = False) -> bool:
    from .utils import as_bool

    value = request.query_params.get(name)
    if value is None:
        return default
    return as_bool(value, default)


def qint(request: Request, name: str, default: int | None = None) -> int | None:
    from .utils import as_int

    return as_int(request.query_params.get(name), default)


def page_params(request: Request) -> tuple[int, int]:
    page = qint(request, "page", 1) or 1
    size = qint(request, "size", 10) or 10
    page = max(1, page)
    size = max(1, min(size, 2000))
    return page, size


def apply_sort_value(
    stmt,
    sort: str | None,
    allowed: dict[str, Any],
    default: tuple[str, str],
):
    field: str | None = None
    direction: str | None = None
    if sort:
        parts = [p.strip() for p in str(sort).split(",")]
        if parts and parts[0] in allowed:
            field = parts[0]
            direction = parts[1].lower() if len(parts) > 1 else "asc"
    if field is None:
        field, direction = default
    column = allowed.get(field)
    if column is None:
        return stmt
    if direction not in ("asc", "desc"):
        direction = "asc"
    return stmt.order_by(column.desc() if direction == "desc" else column.asc())


def apply_sort(stmt, request: Request, allowed: dict[str, Any], default: tuple[str, str]):
    return apply_sort_value(stmt, qs(request, "sort"), allowed, default)


def paginate(db: Session, stmt, page: int, size: int) -> tuple[list[Any], int]:
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    rows = db.execute(stmt.offset((page - 1) * size).limit(size)).scalars().all()
    return list(rows), int(total)


def page_payload(content: list[Any], total: int, page: int, size: int) -> dict[str, Any]:
    total_pages = math.ceil(total / size) if total else 0
    return {
        "page": page,
        "size": size,
        "content": content,
        "empty": total == 0,
        "first": page <= 1,
        "last": page >= total_pages if total_pages else True,
        "number": page,
        "numberOfElements": len(content),
        "totalPages": total_pages,
        "totalElements": total,
    }
