from __future__ import annotations

from typing import Any

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.audit import request_actor, write_log
from ..core.response import BusinessException
from ..core.utils import build_tree, fmt_dt, now
from ..core.web import page_payload
from ..models import SysDictItem, SysDictType, uuid7
from ..schemas.dict import (
    DictItemCreateIn,
    DictItemDeleteIn,
    DictItemUpdateIn,
    DictItemVO,
    DictTypeCreateIn,
    DictTypeDeleteIn,
    DictTypeOption,
    DictTypeUpdateIn,
    DictTypeVO,
)


def _nullable_str(value: str | None) -> str | None:
    return None if value in (None, "") else str(value)


def _require_text(value: str | None, message: str) -> str:
    text = value.strip() if value is not None else ""
    if not text:
        raise BusinessException(message)
    return text


def _find_type(db: Session, type_id: str | None) -> SysDictType:
    row = db.get(SysDictType, type_id) if type_id else None
    if row is None:
        raise BusinessException("字典类型不存在")
    return row


def _find_item(db: Session, item_id: str | None) -> SysDictItem:
    row = db.get(SysDictItem, item_id) if item_id else None
    if row is None:
        raise BusinessException("字典项不存在")
    return row


def _require_dict_type(db: Session, type_code: str) -> None:
    exists = db.execute(
        select(SysDictType.id).where(SysDictType.type_code == type_code)
    ).first()
    if exists is None:
        raise BusinessException("字典类型不存在")


def dict_type_vo(row: SysDictType) -> DictTypeVO:
    return DictTypeVO(
        id=row.id,
        pid=row.pid,
        type_code=row.type_code,
        type_label=row.type_label,
        enabled=bool(row.enabled),
        seq=row.seq,
        is_enum=bool(row.is_enum),
        create_time=fmt_dt(row.create_time),
        create_user=row.create_user,
        update_time=fmt_dt(row.update_time),
        update_user=row.update_user,
    )


def dict_item_vo(item: SysDictItem) -> DictItemVO:
    return DictItemVO(
        id=item.id,
        code=item.code,
        label=item.label,
        color=item.color,
        seq=item.seq,
        type_code=item.type_code,
        uid=f"{item.type_code}-{item.code}",
    )


def all_dict_items(db: Session) -> list[DictItemVO]:
    rows = db.execute(select(SysDictItem)).scalars().all()
    rows.sort(key=lambda r: (r.type_code or "", r.seq or 0, r.id or ""))
    return [dict_item_vo(r) for r in rows]


def dict_type_tree(db: Session) -> list[dict[str, Any]]:
    rows = db.execute(select(SysDictType)).scalars().all()
    rows.sort(key=lambda r: (r.seq or 0, r.id or ""))
    items = [dict_type_vo(row).model_dump(by_alias=True) for row in rows]
    return build_tree(items, key="id", parent="pid")


def list_type_options(db: Session, search_text: str | None) -> list[DictTypeOption]:
    rows = db.execute(select(SysDictType)).scalars().all()
    rows = [r for r in rows if r.type_code]
    rows.sort(key=lambda r: (r.seq or 0, r.id or ""))
    if search_text:
        rows = [r for r in rows if search_text in (r.type_label or "")]
    return [DictTypeOption(value=r.type_code, label=r.type_label) for r in rows]


def page_dict_items(
    db: Session,
    *,
    type_code: str | None = None,
    code: str | None = None,
    label: str | None = None,
) -> dict[str, Any]:
    items = all_dict_items(db)
    if type_code:
        items = [item for item in items if item.type_code == type_code]
    if code:
        items = [item for item in items if item.code == code]
    if label:
        items = [item for item in items if label in (item.label or "")]
    size = max(len(items), 10)
    return page_payload(items, len(items), 1, size)


def create_type(db: Session, request: Request, payload: DictTypeCreateIn) -> str:
    type_code = payload.type_code
    if type_code is not None and type_code.strip() != "":
        type_code = type_code.strip()
        exists = db.execute(
            select(SysDictType).where(SysDictType.type_code == type_code)
        ).scalar_one_or_none()
        if exists:
            raise BusinessException("类型编码已存在")
    else:
        type_code = None
    actor_id, _ = request_actor(request)
    current = now()
    row = SysDictType(
        id=uuid7(),
        pid=_nullable_str(payload.pid),
        type_code=type_code,
        type_label=payload.type_label,
        enabled=True if payload.enabled is None else payload.enabled,
        seq=payload.seq if payload.seq is not None else 0,
        is_enum=False,
        create_time=current,
        update_time=current,
        create_user=actor_id,
        update_user=actor_id,
    )
    db.add(row)
    db.flush()
    write_log(
        db,
        "字典类型-创建",
        f"创建字典类型「{row.type_label}」",
        user_id=actor_id,
        request=request,
        params=payload.model_dump(by_alias=True, exclude_unset=True),
    )
    return row.id


def update_type(db: Session, request: Request, payload: DictTypeUpdateIn) -> str:
    row = _find_type(db, payload.id)
    fields_set = payload.model_fields_set
    old_type_code = row.type_code
    if "type_code" in fields_set:
        type_code = payload.type_code
        if type_code is not None and type_code.strip() != "":
            type_code = type_code.strip()
            if type_code != old_type_code:
                exists = db.execute(
                    select(SysDictType).where(
                        SysDictType.type_code == type_code, SysDictType.id != row.id
                    )
                ).scalar_one_or_none()
                if exists:
                    raise BusinessException("类型编码已存在")
                if old_type_code:
                    items = db.execute(
                        select(SysDictItem).where(SysDictItem.type_code == old_type_code)
                    ).scalars().all()
                    for item in items:
                        item.type_code = type_code
                row.type_code = type_code
        else:
            if old_type_code:
                items = db.execute(
                    select(SysDictItem).where(SysDictItem.type_code == old_type_code)
                ).scalars().all()
                if items:
                    raise BusinessException("存在字典项时不能清空类型编码")
            row.type_code = None
    if "pid" in fields_set:
        row.pid = _nullable_str(payload.pid)
    if "type_label" in fields_set:
        row.type_label = payload.type_label
    if "enabled" in fields_set:
        row.enabled = bool(payload.enabled)
    if "seq" in fields_set:
        row.seq = payload.seq if payload.seq is not None else 0
    actor_id, _ = request_actor(request)
    row.update_time = now()
    row.update_user = actor_id
    write_log(
        db,
        "字典类型-更新",
        f"修改字典类型「{row.type_label}」",
        user_id=actor_id,
        request=request,
        params=payload.model_dump(by_alias=True, exclude_unset=True),
    )
    return row.id


def delete_type(db: Session, request: Request, payload: DictTypeDeleteIn) -> None:
    row = db.get(SysDictType, payload.id) if payload.id else None
    if row is None:
        return
    to_delete: list[SysDictType] = []

    def collect(node: SysDictType) -> None:
        to_delete.append(node)
        children = db.execute(
            select(SysDictType).where(SysDictType.pid == node.id)
        ).scalars().all()
        for child in children:
            collect(child)

    collect(row)
    for node in to_delete:
        if node.type_code:
            items = db.execute(
                select(SysDictItem).where(SysDictItem.type_code == node.type_code)
            ).scalars().all()
            for item in items:
                db.delete(item)
    for node in reversed(to_delete):
        db.delete(node)
    actor_id, _ = request_actor(request)
    write_log(
        db,
        "字典类型-删除",
        f"删除字典类型「{row.type_label}」",
        user_id=actor_id,
        request=request,
    )


def create_item(db: Session, request: Request, payload: DictItemCreateIn) -> str:
    type_code = _require_text(payload.type_code, "类型编码不能为空")
    code = _require_text(payload.code, "编码不能为空")
    label = _require_text(payload.label, "文本不能为空")
    _require_dict_type(db, type_code)
    exists = db.execute(
        select(SysDictItem).where(
            SysDictItem.type_code == type_code, SysDictItem.code == code
        )
    ).scalar_one_or_none()
    if exists:
        raise BusinessException("字典项已存在")
    actor_id, _ = request_actor(request)
    current = now()
    row = SysDictItem(
        id=uuid7(),
        type_code=type_code,
        code=code,
        label=label,
        color=payload.color,
        seq=payload.seq if payload.seq is not None else 0,
        enabled=True,
        create_time=current,
        update_time=current,
        create_user=actor_id,
        update_user=actor_id,
    )
    db.add(row)
    db.flush()
    write_log(
        db,
        "字典-创建",
        f"创建字典项「{row.label}」",
        user_id=actor_id,
        request=request,
        params=payload.model_dump(by_alias=True, exclude_unset=True),
    )
    return row.id


def update_item(db: Session, request: Request, payload: DictItemUpdateIn) -> str:
    row = _find_item(db, payload.id)
    fields_set = payload.model_fields_set
    type_code = row.type_code
    code = row.code
    label = row.label
    if "type_code" in fields_set:
        type_code = _require_text(payload.type_code, "类型编码不能为空")
    if "code" in fields_set:
        code = _require_text(payload.code, "编码不能为空")
    if "label" in fields_set:
        label = _require_text(payload.label, "文本不能为空")
    _require_dict_type(db, type_code)
    exists = db.execute(
        select(SysDictItem).where(
            SysDictItem.type_code == type_code,
            SysDictItem.code == code,
            SysDictItem.id != row.id,
        )
    ).scalar_one_or_none()
    if exists:
        raise BusinessException("字典项已存在")
    row.type_code = type_code
    row.code = code
    row.label = label
    if "color" in fields_set:
        row.color = payload.color
    if "seq" in fields_set:
        row.seq = payload.seq if payload.seq is not None else 0
    actor_id, _ = request_actor(request)
    row.update_time = now()
    row.update_user = actor_id
    write_log(
        db,
        "字典-更新",
        f"修改字典项「{row.label}」",
        user_id=actor_id,
        request=request,
        params=payload.model_dump(by_alias=True, exclude_unset=True),
    )
    return row.id


def delete_item(db: Session, request: Request, payload: DictItemDeleteIn) -> None:
    row = _find_item(db, payload.id)
    label = row.label
    db.delete(row)
    actor_id, _ = request_actor(request)
    write_log(db, "字典-删除", f"删除字典项「{label}」", user_id=actor_id, request=request)
