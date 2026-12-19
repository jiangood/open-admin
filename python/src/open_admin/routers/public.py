from __future__ import annotations

import random
import time

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select

from ..config import API_PREFIX
from ..core.audit import write_log
from ..core.config_specs import ConfigService
from ..core.response import BusinessException, err, ok
from ..core.security import (
    check_login_locked,
    check_login_rate_limit,
    clear_login_failures,
    create_session,
    get_optional_user,
    maybe_cleanup_login_state,
    get_permission_set,
    get_public_permissions,
    get_user_roles,
    set_session_cookie,
    clear_session_cookie,
    verify_password,
    record_login_failure,
)
from ..core.serializers import all_dict_items, article_dict, user_names_map
from ..core.utils import (
    decode_web_password,
    get_client_ip,
    is_strength_ok,
    now,
)
from ..database import DbSession
from ..models import SysArticle, SysSession, SysUser

router = APIRouter(prefix="/auth")

public_router = APIRouter(prefix="/public")

ZODIAC_LABELS = ["鼠", "牛", "虎", "兔", "龙", "蛇", "马", "羊", "猴", "鸡", "狗", "猪"]


def _preset_list(settings) -> list[dict]:
    return [
        {
            "key": f"preset:avatar-{idx}",
            "label": label,
            "url": f"{API_PREFIX}/avatars/avatar-{idx}.svg",
        }
        for idx, label in enumerate(ZODIAC_LABELS, start=1)
    ]


@router.post("/login")
async def login(request: Request, db: DbSession):
    settings = request.app.state.settings
    maybe_cleanup_login_state(request.app.state, settings)
    if not check_login_rate_limit(request.app.state, get_client_ip(request)):
        return err("请求过于频繁，请稍后再试")
    started = time.perf_counter()
    try:
        payload = await request.json()
    except Exception:
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    username = str(payload.get("username") or "").strip()
    encoded_password = str(payload.get("password") or "")
    remember_me = str(request.query_params.get("rememberMe") or "").lower() in ("true", "1")

    locked_minutes = check_login_locked(request.app.state, username, settings)
    if locked_minutes is not None:
        message = f"账户已被锁定，{locked_minutes}分钟后再试"
        write_log(
            db,
            "认证-登录失败",
            message,
            success=False,
            duration=int((time.perf_counter() - started) * 1000),
            username=username,
            error=message,
            params={"username": username},
            request=request,
        )
        return err(message, 10002)

    try:
        plain = decode_web_password(encoded_password)
    except Exception:
        message = "密码解析失败"
        write_log(
            db,
            "认证-登录失败",
            message,
            success=False,
            duration=int((time.perf_counter() - started) * 1000),
            username=username,
            error=message,
            request=request,
        )
        return err(message, 10003)

    if not is_strength_ok(plain):
        message = "密码强度不够，请联系管理员重置"
        write_log(
            db,
            "认证-登录失败",
            message,
            success=False,
            duration=int((time.perf_counter() - started) * 1000),
            username=username,
            error=message,
            request=request,
        )
        return err(message, 10004)

    user = db.execute(
        select(SysUser).where(SysUser.account == username)
    ).scalar_one_or_none()
    if user is None or not bool(user.enabled) or not verify_password(plain, user.password):
        record_login_failure(request.app.state, username, settings)
        message = "账号或密码错误"
        write_log(
            db,
            "认证-登录失败",
            message,
            success=False,
            duration=int((time.perf_counter() - started) * 1000),
            user_id=user.id if user else None,
            username=username,
            error=message,
            params={"username": username},
            request=request,
        )
        return err(message, 10001)

    clear_login_failures(request.app.state, username)
    try:
        sess = create_session(db, request, user, remember_me, settings)
    except BusinessException as exc:
        write_log(
            db,
            "认证-登录失败",
            exc.message,
            success=False,
            duration=int((time.perf_counter() - started) * 1000),
            user_id=user.id,
            username=user.account,
            error=exc.message,
            request=request,
        )
        return err(exc.message, exc.code)

    user.last_login_time = now()
    write_log(
        db,
        "认证-登录",
        "登录成功",
        success=True,
        duration=int((time.perf_counter() - started) * 1000),
        user_id=user.id,
        username=user.account,
        ip=get_client_ip(request),
        request=request,
    )
    response = JSONResponse(ok(msg="登录成功"))
    set_session_cookie(response, sess.id, remember_me, settings)
    return response


@router.post("/logout")
async def logout(request: Request, db: DbSession):
    settings = request.app.state.settings
    token = request.cookies.get(settings.session_cookie_name)
    sess = db.get(SysSession, token) if token else None
    user = db.get(SysUser, sess.user_id) if sess and sess.user_id else None
    if sess is not None:
        db.delete(sess)
    write_log(
        db,
        "认证-登出",
        "退出登录",
        success=True,
        user_id=user.id if user else (sess.user_id if sess else None),
        username=user.account if user else (sess.username if sess else None),
        request=request,
    )
    response = JSONResponse(ok())
    clear_session_cookie(response, settings)
    return response


@public_router.get("/site-info")
def site_info(request: Request, db: DbSession):
    settings = request.app.state.settings
    config = ConfigService(db, settings)
    data = {
        "copyright": settings.copyright,
        "loginBoxBottomTip": config.get_string("sys.login-box-bottom-tip"),
        "rememberMeDays": settings.remember_me_days,
        "title": config.get_string("sys.title") or "管理系统",
        "shortTitle": config.get_string("sys.short-title"),
        "waterMark": config.get_bool("sys.water-mark"),
        "config": config.public_values(),
    }
    return ok(data)


@public_router.get("/avatar-presets")
def avatar_presets(request: Request):
    settings = request.app.state.settings
    return ok({"presets": _preset_list(settings)})


@public_router.get("/login-info")
def login_info(request: Request, db: DbSession):
    sess, user = get_optional_user(request, db)
    if user is None or sess is None:
        return err("未登录")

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
        from ..models import SysOrg

        org = db.get(SysOrg, user.org_id)
        org_name = org.name if org else None

    articles = db.execute(
        select(SysArticle).where(SysArticle.enabled.is_(True)).order_by(SysArticle.seq.asc())
    ).scalars().all()
    user_names = user_names_map(db)
    site_articles: dict[str, list[dict]] = {}
    for article in articles:
        item = article_dict(db, article, user_names)
        site_articles.setdefault(article.position or "NONE", []).append(item)

    data = {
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
    return ok(data)
