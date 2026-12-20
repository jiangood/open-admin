from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ..core.response import ok
from ..core.security import get_current_user, require_perm
from ..core.web import page_params, q_not_blank, qs
from ..database import DbSession
from ..schemas.article import ArticleCreateIn, ArticleDeleteIn, ArticleUpdateIn
from ..services import article as article_service

router = APIRouter(prefix="/article", dependencies=[Depends(get_current_user)])


@router.get("/page")
def page(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("article:read")),
):
    page_no, size = page_params(request)
    result = article_service.page_articles(
        db,
        code=q_not_blank(request, "code"),
        title=q_not_blank(request, "title"),
        page=page_no,
        size=size,
        sort=qs(request, "sort"),
    )
    return ok(result)


@router.post("/create")
def create(
    request: Request,
    db: DbSession,
    payload: ArticleCreateIn,
    _user=Depends(require_perm("article:create")),
):
    article_id = article_service.create_article(db, request, payload)
    return ok(article_id, msg="创建成功")


@router.post("/update")
def update(
    request: Request,
    db: DbSession,
    payload: ArticleUpdateIn,
    _user=Depends(require_perm("article:update")),
):
    article_id = article_service.update_article(db, request, payload)
    return ok(article_id, msg="更新成功")


@router.post("/delete")
def delete(
    request: Request,
    db: DbSession,
    payload: ArticleDeleteIn,
    _user=Depends(require_perm("article:delete")),
):
    article_service.delete_article(db, request, payload)
    return ok(msg="删除成功")


@router.get("/get-by-code")
def get_by_code(request: Request, db: DbSession):
    article = article_service.get_article_by_code(db, request.query_params.get("code"))
    return ok(article)


@router.get("/list-by-position")
def list_by_position(request: Request, db: DbSession):
    rows = article_service.list_articles_by_position(
        db, request.query_params.get("position")
    )
    return ok(rows)
