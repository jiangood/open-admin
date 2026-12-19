from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.audit import request_actor, write_log
from ..core.response import BusinessException, ok
from ..core.security import get_current_user, require_perm
from ..core.serializers import all_dict_items, dict_type_tree
from ..core.utils import as_int, now
from ..core.web import page_payload, q_not_blank, read_json
from ..database import DbSession
from ..models import SysDictItem, SysDictType, uuid7

router = APIRouter(prefix="/dict", dependencies=[Depends(get_current_user)])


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


@router.get("/type-tree")
def type_tree(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-dict:read")),
):
    return ok(dict_type_tree(db))


@router.post("/type-create")
async def type_create(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-dict:create")),
):
    payload = await read_json(request)
    type_code = payload.get("typeCode")
    if type_code is not None and str(type_code).strip() != "":
        type_code = str(type_code).strip()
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
        pid=str(payload.get("pid")) if payload.get("pid") not in (None, "") else None,
        type_code=type_code,
        type_label=payload.get("typeLabel"),
        enabled=bool(payload.get("enabled", True)),
        seq=as_int(payload.get("seq"), 0),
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
        params=payload,
    )
    return ok(row.id, msg="创建成功")


@router.post("/type-update")
async def type_update(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-dict:update")),
):
    payload = await read_json(request)
    row = _find_type(db, payload.get("id"))
    old_type_code = row.type_code
    raw_type_code = payload.get("typeCode", row.type_code)
    if raw_type_code is not None and str(raw_type_code).strip() != "":
        type_code = str(raw_type_code).strip()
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
    if "pid" in payload:
        row.pid = str(payload.get("pid")) if payload.get("pid") not in (None, "") else None
    if "typeLabel" in payload:
        row.type_label = payload.get("typeLabel")
    if "enabled" in payload:
        row.enabled = bool(payload.get("enabled"))
    if "seq" in payload:
        row.seq = as_int(payload.get("seq"), 0)
    actor_id, _ = request_actor(request)
    row.update_time = now()
    row.update_user = actor_id
    write_log(
        db,
        "字典类型-更新",
        f"修改字典类型「{row.type_label}」",
        user_id=actor_id,
        request=request,
        params=payload,
    )
    return ok(row.id, msg="更新成功")


@router.post("/type-delete")
async def type_delete(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-dict:delete")),
):
    payload = await read_json(request)
    row = db.get(SysDictType, payload.get("id"))
    if row is None:
        return ok(msg="删除成功")
    to_delete: list[SysDictType] = []

    def collect(node: SysDictType):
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
    return ok(msg="删除成功")


@router.get("/type-options")
def type_options(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-dict:read")),
):
    search_text = q_not_blank(request, "searchText")
    rows = db.execute(select(SysDictType)).scalars().all()
    rows = [r for r in rows if r.type_code]
    rows.sort(key=lambda r: (r.seq or 0, r.id or ""))
    if search_text:
        rows = [r for r in rows if search_text in (r.type_label or "")]
    return ok([{"value": r.type_code, "label": r.type_label} for r in rows])


@router.get("/page")
def page(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-dict:read")),
):
    items = all_dict_items(db)
    type_code = q_not_blank(request, "typeCode")
    code = q_not_blank(request, "code")
    label = q_not_blank(request, "label")
    if type_code:
        items = [i for i in items if i["typeCode"] == type_code]
    if code:
        items = [i for i in items if i["code"] == code]
    if label:
        items = [i for i in items if label in (i["label"] or "")]
    size = max(len(items), 10)
    return ok(page_payload(items, len(items), 1, size))


def _require_text(value, message: str) -> str:
    text = str(value).strip() if value is not None else ""
    if not text:
        raise BusinessException(message)
    return text


def _require_dict_type(db: Session, type_code: str) -> None:
    exists = db.execute(
        select(SysDictType.id).where(SysDictType.type_code == type_code)
    ).first()
    if exists is None:
        raise BusinessException("字典类型不存在")


@router.post("/create")
async def item_create(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-dict:create")),
):
    payload = await read_json(request)
    type_code = _require_text(payload.get("typeCode"), "类型编码不能为空")
    code = _require_text(payload.get("code"), "编码不能为空")
    label = _require_text(payload.get("label"), "文本不能为空")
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
        color=payload.get("color"),
        seq=as_int(payload.get("seq"), 0),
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
        params=payload,
    )
    return ok(row.id, msg="创建成功")


@router.post("/update")
async def item_update(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-dict:update")),
):
    payload = await read_json(request)
    row = _find_item(db, payload.get("id"))
    type_code = row.type_code
    code = row.code
    label = row.label
    if "typeCode" in payload:
        type_code = _require_text(payload.get("typeCode"), "类型编码不能为空")
    if "code" in payload:
        code = _require_text(payload.get("code"), "编码不能为空")
    if "label" in payload:
        label = _require_text(payload.get("label"), "文本不能为空")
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
    if "color" in payload:
        row.color = payload.get("color")
    if "seq" in payload:
        row.seq = as_int(payload.get("seq"), 0)
    actor_id, _ = request_actor(request)
    row.update_time = now()
    row.update_user = actor_id
    write_log(
        db,
        "字典-更新",
        f"修改字典项「{row.label}」",
        user_id=actor_id,
        request=request,
        params=payload,
    )
    return ok(row.id, msg="更新成功")


@router.post("/delete")
async def item_delete(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-dict:delete")),
):
    payload = await read_json(request)
    row = _find_item(db, payload.get("id"))
    label = row.label
    db.delete(row)
    actor_id, _ = request_actor(request)
    write_log(db, "字典-删除", f"删除字典项「{label}」", user_id=actor_id, request=request)
    return ok(msg="删除成功")
