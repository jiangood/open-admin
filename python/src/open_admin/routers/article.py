from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.audit import request_actor, write_log
from ..core.files import (
    confirm_temp_files,
    discard_temp_files,
    file_refs_of_article,
)
from ..core.response import BusinessException, err, ok
from ..core.security import get_current_user, require_perm
from ..core.serializers import article_dict, user_names_map
from ..core.utils import as_int, now
from ..core.web import (
    apply_sort,
    page_params,
    page_payload,
    paginate,
    q_not_blank,
    read_json,
)
from ..database import DbSession
from ..models import SysArticle, uuid7

router = APIRouter(prefix="/article", dependencies=[Depends(get_current_user)])

JOIN_TABLE = "sys_article"


def _get_article(db: Session, article_id: str | None) -> SysArticle:
    article = db.get(SysArticle, article_id) if article_id else None
    if article is None:
        raise BusinessException("文章不存在")
    return article


@router.get("/page")
def page(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("article:read")),
):
    stmt = select(SysArticle)
    code = q_not_blank(request, "code")
    if code:
        stmt = stmt.where(SysArticle.code.like(f"%{code}%"))
    title = q_not_blank(request, "title")
    if title:
        stmt = stmt.where(SysArticle.title.like(f"%{title}%"))
    stmt = apply_sort(
        stmt,
        request,
        {
            "seq": SysArticle.seq,
            "code": SysArticle.code,
            "title": SysArticle.title,
            "enabled": SysArticle.enabled,
            "createTime": SysArticle.create_time,
            "updateTime": SysArticle.update_time,
        },
        ("seq", "asc"),
    )
    page_no, size = page_params(request)
    rows, total = paginate(db, stmt, page_no, size)
    names = user_names_map(db)
    content = [article_dict(db, row, names) for row in rows]
    return ok(page_payload(content, total, page_no, size))


@router.post("/create")
async def create(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("article:create")),
):
    payload = await read_json(request)
    code = payload.get("code")
    title = payload.get("title")
    if not code or not str(code).strip():
        raise BusinessException("文章编码不能为空")
    if not title or not str(title).strip():
        raise BusinessException("文章标题不能为空")
    code = str(code).strip()
    exists = db.execute(
        select(SysArticle).where(SysArticle.code == code)
    ).scalar_one_or_none()
    if exists:
        raise BusinessException("文章编码已存在")
    actor_id, _ = request_actor(request)
    current = now()
    position = payload.get("position") or "NONE"
    article = SysArticle(
        id=uuid7(),
        code=code,
        title=str(title).strip(),
        main_image=payload.get("mainImage"),
        content=payload.get("content"),
        position=str(position),
        seq=as_int(payload.get("seq"), 0),
        enabled=True if payload.get("enabled") is None else bool(payload.get("enabled")),
        create_time=current,
        update_time=current,
        create_user=actor_id,
        update_user=actor_id,
    )
    db.add(article)
    db.flush()
    confirm_temp_files(db, JOIN_TABLE, article.id, file_refs_of_article(article))
    write_log(
        db,
        "文章-创建",
        f"创建文章「{article.title}」",
        user_id=actor_id,
        request=request,
        params=payload,
    )
    return ok(article.id, msg="创建成功")


@router.post("/update")
async def update(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("article:update")),
):
    payload = await read_json(request)
    article = _get_article(db, payload.get("id"))
    if "code" in payload:
        code = payload.get("code")
        if not code or not str(code).strip():
            raise BusinessException("文章编码不能为空")
        code = str(code).strip()
        exists = db.execute(
            select(SysArticle).where(
                SysArticle.code == code, SysArticle.id != article.id
            )
        ).scalar_one_or_none()
        if exists:
            raise BusinessException("文章编码已存在")
        article.code = code
    old_refs = file_refs_of_article(article)
    discard_temp_files(db, JOIN_TABLE, article.id, old_refs)
    if "title" in payload:
        title = payload.get("title")
        if not title or not str(title).strip():
            raise BusinessException("文章标题不能为空")
        article.title = str(title).strip()
    if "mainImage" in payload:
        article.main_image = payload.get("mainImage")
    if "content" in payload:
        article.content = payload.get("content")
    if "position" in payload:
        article.position = str(payload.get("position") or "NONE")
    if "seq" in payload:
        article.seq = as_int(payload.get("seq"), 0)
    if "enabled" in payload:
        article.enabled = True if payload.get("enabled") is None else bool(payload.get("enabled"))
    actor_id, _ = request_actor(request)
    article.update_time = now()
    article.update_user = actor_id
    db.flush()
    confirm_temp_files(db, JOIN_TABLE, article.id, file_refs_of_article(article))
    write_log(
        db,
        "文章-更新",
        f"修改文章「{article.title}」",
        user_id=actor_id,
        request=request,
        params=payload,
    )
    return ok(article.id, msg="更新成功")


@router.post("/delete")
async def delete(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("article:delete")),
):
    payload = await read_json(request)
    article = _get_article(db, payload.get("id"))
    title = article.title
    discard_temp_files(db, JOIN_TABLE, article.id, file_refs_of_article(article))
    db.delete(article)
    actor_id, _ = request_actor(request)
    write_log(
        db,
        "文章-删除",
        f"删除文章「{title}」",
        user_id=actor_id,
        request=request,
    )
    return ok(msg="删除成功")


@router.get("/get-by-code")
def get_by_code(request: Request, db: DbSession):
    code = request.query_params.get("code")
    article = db.execute(
        select(SysArticle).where(SysArticle.code == code)
    ).scalar_one_or_none() if code else None
    if article is None or not bool(article.enabled):
        return err("文章不存在")
    return ok(article_dict(db, article))


@router.get("/list-by-position")
def list_by_position(request: Request, db: DbSession):
    position = request.query_params.get("position")
    if not position:
        return ok([])
    rows = db.execute(
        select(SysArticle)
        .where(SysArticle.position == position, SysArticle.enabled.is_(True))
        .order_by(SysArticle.seq.asc())
    ).scalars().all()
    names = user_names_map(db)
    return ok([article_dict(db, row, names) for row in rows])
