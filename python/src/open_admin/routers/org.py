from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ..core.response import ok
from ..core.security import get_current_user, require_perm
from ..core.web import q_not_blank, qbool, qint
from ..database import DbSession
from ..schemas.org import OrgCreateIn, OrgDeleteIn, OrgSortIn, OrgUpdateIn
from ..services import org as org_service

router = APIRouter(prefix="/sys-org", dependencies=[Depends(get_current_user)])


@router.get("/tree")
def tree(request: Request, db: DbSession):
    rows = org_service.tree(
        db,
        request.state.user,
        only_show_enabled=qbool(request, "onlyShowEnabled"),
        only_show_unit=qbool(request, "onlyShowUnit"),
        type_filter=qint(request, "type"),
        search_text=q_not_blank(request, "searchText"),
    )
    return ok(rows)


@router.post("/create")
def create(
    request: Request,
    db: DbSession,
    payload: OrgCreateIn,
    _user=Depends(require_perm("sys-org:create")),
):
    org_service.create_org(db, request, payload)
    return ok(msg="创建机构成功")


@router.post("/update")
def update(
    request: Request,
    db: DbSession,
    payload: OrgUpdateIn,
    _user=Depends(require_perm("sys-org:update")),
):
    org_service.update_org(db, request, payload)
    return ok(msg="更新机构成功")


@router.post("/delete")
def delete(
    request: Request,
    db: DbSession,
    payload: OrgDeleteIn,
    _user=Depends(require_perm("sys-org:delete")),
):
    org_service.delete_org(db, request, payload)
    return ok(msg="删除机构成功")


@router.get("/detail")
def detail(request: Request, db: DbSession):
    return ok(org_service.get_detail(db, request.query_params.get("id")))


@router.get("/type-options")
def type_options():
    return ok(
        [
            {"value": 1, "label": "单位", "data": None},
            {"value": 2, "label": "部门", "data": None},
        ]
    )


@router.post("/sort")
def sort_org(
    request: Request,
    db: DbSession,
    payload: OrgSortIn,
    _user=Depends(require_perm("sys-org:update")),
):
    org_service.sort_org(db, request, payload)
    return ok(msg="排序成功")


@router.get("/all-tree")
def all_tree(request: Request, db: DbSession):
    return ok(org_service.org_tree(db, org_service.accessible_orgs(db, request.state.user)))


@router.get("/unit-tree")
def unit_tree(request: Request, db: DbSession):
    return ok(
        org_service.org_tree(
            db,
            org_service.accessible_orgs(
                db, request.state.user, enabled=True, org_type=1
            ),
        )
    )


@router.get("/dept-tree")
def dept_tree(request: Request, db: DbSession):
    return ok(
        org_service.org_tree(
            db,
            org_service.accessible_orgs(db, request.state.user, enabled=True),
        )
    )
