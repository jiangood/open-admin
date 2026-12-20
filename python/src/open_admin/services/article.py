from __future__ import annotations

from typing import Any

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.audit import request_actor, write_log
from ..core.files import confirm_temp_files, discard_temp_files, file_refs_of_article
from ..core.response import BusinessException
from .user import user_names_map
from ..core.utils import fmt_dt, now
from ..core.web import apply_sort_value, page_payload, paginate
from ..models import SysArticle, SysUser, uuid7
from ..schemas.article import (
    ArticleCreateIn,
    ArticleDeleteIn,
    ArticleUpdateIn,
    ArticleVO,
)

JOIN_TABLE = "sys_article"
SORT_COLUMNS = {
    "seq": SysArticle.seq,
    "code": SysArticle.code,
    "title": SysArticle.title,
    "enabled": SysArticle.enabled,
    "createTime": SysArticle.create_time,
    "updateTime": SysArticle.update_time,
}


def _get_article(db: Session, article_id: str | None) -> SysArticle:
    article = db.get(SysArticle, article_id) if article_id else None
    if article is None:
        raise BusinessException("文章不存在")
    return article


def article_to_vo(
    db: Session,
    article: SysArticle,
    user_names: dict[str, str] | None = None,
) -> ArticleVO:
    label = None
    if article.create_user:
        if user_names is not None:
            label = user_names.get(article.create_user)
        else:
            user = db.get(SysUser, article.create_user)
            label = user.name if user else None
    return ArticleVO(
        id=article.id,
        create_time=fmt_dt(article.create_time),
        create_user=article.create_user,
        update_time=fmt_dt(article.update_time),
        update_user=article.update_user,
        code=article.code,
        title=article.title,
        main_image=article.main_image,
        content=article.content,
        position=article.position,
        seq=article.seq,
        enabled=bool(article.enabled),
        create_user_label=label,
    )


def page_articles(
    db: Session,
    *,
    code: str | None = None,
    title: str | None = None,
    page: int = 1,
    size: int = 10,
    sort: str | None = None,
) -> dict[str, Any]:
    stmt = select(SysArticle)
    if code:
        stmt = stmt.where(SysArticle.code.like(f"%{code}%"))
    if title:
        stmt = stmt.where(SysArticle.title.like(f"%{title}%"))
    stmt = apply_sort_value(stmt, sort, SORT_COLUMNS, ("seq", "asc"))
    rows, total = paginate(db, stmt, page, size)
    names = user_names_map(db)
    content = [article_to_vo(db, row, names) for row in rows]
    return page_payload(content, total, page, size)


def create_article(db: Session, request: Request, payload: ArticleCreateIn) -> str:
    code = payload.code
    title = payload.title
    if not code or not code.strip():
        raise BusinessException("文章编码不能为空")
    if not title or not title.strip():
        raise BusinessException("文章标题不能为空")
    code = code.strip()
    exists = db.execute(
        select(SysArticle).where(SysArticle.code == code)
    ).scalar_one_or_none()
    if exists:
        raise BusinessException("文章编码已存在")
    actor_id, _ = request_actor(request)
    current = now()
    article = SysArticle(
        id=uuid7(),
        code=code,
        title=title.strip(),
        main_image=payload.main_image,
        content=payload.content,
        position=payload.position or "NONE",
        seq=payload.seq if payload.seq is not None else 0,
        enabled=True if payload.enabled is None else payload.enabled,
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
        params=payload.model_dump(by_alias=True, exclude_unset=True),
    )
    return article.id


def update_article(db: Session, request: Request, payload: ArticleUpdateIn) -> str:
    article = _get_article(db, payload.id)
    fields_set = payload.model_fields_set
    if "code" in fields_set:
        code = payload.code
        if not code or not code.strip():
            raise BusinessException("文章编码不能为空")
        code = code.strip()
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
    if "title" in fields_set:
        title = payload.title
        if not title or not title.strip():
            raise BusinessException("文章标题不能为空")
        article.title = title.strip()
    if "main_image" in fields_set:
        article.main_image = payload.main_image
    if "content" in fields_set:
        article.content = payload.content
    if "position" in fields_set:
        article.position = payload.position or "NONE"
    if "seq" in fields_set:
        article.seq = payload.seq if payload.seq is not None else 0
    if "enabled" in fields_set:
        article.enabled = True if payload.enabled is None else payload.enabled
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
        params=payload.model_dump(by_alias=True, exclude_unset=True),
    )
    return article.id


def delete_article(db: Session, request: Request, payload: ArticleDeleteIn) -> None:
    article = _get_article(db, payload.id)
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


def get_article_by_code(db: Session, code: str | None) -> ArticleVO:
    article = db.execute(
        select(SysArticle).where(SysArticle.code == code)
    ).scalar_one_or_none() if code else None
    if article is None or not bool(article.enabled):
        raise BusinessException("文章不存在")
    return article_to_vo(db, article)


def list_articles_by_position(db: Session, position: str | None) -> list[ArticleVO]:
    if not position:
        return []
    rows = db.execute(
        select(SysArticle)
        .where(SysArticle.position == position, SysArticle.enabled.is_(True))
        .order_by(SysArticle.seq.asc())
    ).scalars().all()
    names = user_names_map(db)
    return [article_to_vo(db, row, names) for row in rows]
