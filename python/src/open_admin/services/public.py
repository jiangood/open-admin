from __future__ import annotations

import random
from typing import Any

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import API_PREFIX
from ..core.config_specs import ConfigService
from ..core.response import BusinessException
from ..core.security import (
    get_optional_user,
    get_permission_set,
    get_public_permissions,
    get_user_roles,
)
from ..models import SysArticle, SysOrg
from ..schemas.article import ArticleVO
from .article import article_to_vo
from .dict import all_dict_items
from .user import user_names_map

ZODIAC_LABELS = ["鼠", "牛", "虎", "兔", "龙", "蛇", "马", "羊", "猴", "鸡", "狗", "猪"]


def preset_list() -> list[dict[str, Any]]:
    return [
        {
            "key": f"preset:avatar-{idx}",
            "label": label,
            "url": f"{API_PREFIX}/avatars/avatar-{idx}.svg",
        }
        for idx, label in enumerate(ZODIAC_LABELS, start=1)
    ]


def site_info(db: Session, settings) -> dict[str, Any]:
    config = ConfigService(db, settings)
    return {
        "copyright": settings.copyright,
        "loginBoxBottomTip": config.get_string("sys.login-box-bottom-tip"),
        "rememberMeDays": settings.remember_me_days,
        "title": config.get_string("sys.title") or "管理系统",
        "shortTitle": config.get_string("sys.short-title"),
        "waterMark": config.get_bool("sys.water-mark"),
        "config": config.public_values(),
    }


def avatar_presets() -> dict[str, Any]:
    return {"presets": preset_list()}


def login_info(db: Session, request: Request) -> dict[str, Any]:
    sess, user = get_optional_user(request, db)
    if user is None or sess is None:
        raise BusinessException("未登录")

    if not user.avatar:
        idx = random.randint(1, 12)
        user.avatar = f"preset:avatar-{idx}"
        db.flush()

    roles = get_user_roles(db, user.id)
    role_names = ",".join(r.name for r in roles if r.name)
    permission_set = get_permission_set(db, user, request.app.state.menus)
    permissions = get_public_permissions(permission_set)

    org_name = None
    if user.org_id:
        org = db.get(SysOrg, user.org_id)
        org_name = org.name if org else None

    articles = db.execute(
        select(SysArticle)
        .where(SysArticle.enabled.is_(True))
        .order_by(SysArticle.seq.asc())
    ).scalars().all()
    user_names = user_names_map(db)
    site_articles: dict[str, list[ArticleVO]] = {}
    for article in articles:
        item = article_to_vo(db, article, user_names)
        site_articles.setdefault(article.position or "NONE", []).append(item)

    return {
        "login": True,
        "needUpdatePwd": user.last_password_change_time is None,
        "dictInfo": all_dict_items(db),
        "loginInfo": {
            "id": user.id,
            "name": user.name,
            "orgName": org_name,
            "permissions": permissions,
            "account": user.account,
            "avatar": user.avatar,
            "roleNames": role_names,
        },
        "siteArticles": site_articles,
    }
