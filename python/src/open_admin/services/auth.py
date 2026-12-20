from __future__ import annotations

import time

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.audit import write_log
from ..core.response import BusinessException
from ..core.security import (
    check_login_locked,
    check_login_rate_limit,
    clear_login_failures,
    create_session,
    maybe_cleanup_login_state,
    record_login_failure,
    verify_password,
)
from ..core.utils import decode_web_password, get_client_ip, is_strength_ok, now
from ..models import SysSession, SysUser


def login(
    db: Session,
    request: Request,
    username: str,
    encoded_password: str,
    remember_me: bool,
) -> SysSession:
    settings = request.app.state.settings
    maybe_cleanup_login_state(request.app.state, settings)
    if not check_login_rate_limit(request.app.state, get_client_ip(request)):
        raise BusinessException("请求过于频繁，请稍后再试")
    started = time.perf_counter()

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
        db.commit()
        raise BusinessException(message, 10002)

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
        db.commit()
        raise BusinessException(message, 10003) from None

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
        db.commit()
        raise BusinessException(message, 10004)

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
        db.commit()
        raise BusinessException(message, 10001)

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
        db.commit()
        raise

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
    return sess


def logout(db: Session, request: Request):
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
    return settings
