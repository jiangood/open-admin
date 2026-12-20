from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ..core.response import ok
from ..core.security import get_current_user, require_perm
from ..core.web import q_not_blank
from ..database import DbSession
from ..schemas.dict import (
    DictItemCreateIn,
    DictItemDeleteIn,
    DictItemUpdateIn,
    DictTypeCreateIn,
    DictTypeDeleteIn,
    DictTypeUpdateIn,
)
from ..services import dict as dict_service

router = APIRouter(prefix="/dict", dependencies=[Depends(get_current_user)])


@router.get("/type-tree")
def type_tree(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-dict:read")),
):
    return ok(dict_service.dict_type_tree(db))


@router.post("/type-create")
def type_create(
    request: Request,
    db: DbSession,
    payload: DictTypeCreateIn,
    _user=Depends(require_perm("sys-dict:create")),
):
    type_id = dict_service.create_type(db, request, payload)
    return ok(type_id, msg="创建成功")


@router.post("/type-update")
def type_update(
    request: Request,
    db: DbSession,
    payload: DictTypeUpdateIn,
    _user=Depends(require_perm("sys-dict:update")),
):
    type_id = dict_service.update_type(db, request, payload)
    return ok(type_id, msg="更新成功")


@router.post("/type-delete")
def type_delete(
    request: Request,
    db: DbSession,
    payload: DictTypeDeleteIn,
    _user=Depends(require_perm("sys-dict:delete")),
):
    dict_service.delete_type(db, request, payload)
    return ok(msg="删除成功")


@router.get("/type-options")
def type_options(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-dict:read")),
):
    rows = dict_service.list_type_options(db, q_not_blank(request, "searchText"))
    return ok(rows)


@router.get("/page")
def page(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-dict:read")),
):
    result = dict_service.page_dict_items(
        db,
        type_code=q_not_blank(request, "typeCode"),
        code=q_not_blank(request, "code"),
        label=q_not_blank(request, "label"),
    )
    return ok(result)


@router.post("/create")
def item_create(
    request: Request,
    db: DbSession,
    payload: DictItemCreateIn,
    _user=Depends(require_perm("sys-dict:create")),
):
    item_id = dict_service.create_item(db, request, payload)
    return ok(item_id, msg="创建成功")


@router.post("/update")
def item_update(
    request: Request,
    db: DbSession,
    payload: DictItemUpdateIn,
    _user=Depends(require_perm("sys-dict:update")),
):
    item_id = dict_service.update_item(db, request, payload)
    return ok(item_id, msg="更新成功")


@router.post("/delete")
def item_delete(
    request: Request,
    db: DbSession,
    payload: DictItemDeleteIn,
    _user=Depends(require_perm("sys-dict:delete")),
):
    dict_service.delete_item(db, request, payload)
    return ok(msg="删除成功")
