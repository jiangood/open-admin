from __future__ import annotations

import math
import secrets
import time
from contextlib import contextmanager
from datetime import timedelta

import bcrypt
from fastapi import Depends, Request
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..database import DbSession
from ..models import (
    SysOrg,
    SysRole,
    SysSession,
    SysUser,
    SysUserDataPerm,
    SysUserRole,
)
from .menus import MenuDef, all_perm_codes
from .response import BusinessException
from .utils import get_client_ip, now

SESSION_TOUCH_INTERVAL_SECONDS = 30


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str | None, hashed: str | None) -> bool:
    if plain is None or not hashed:
        return False
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def get_settings(request: Request):
    return request.app.state.settings


def get_menus(request: Request) -> list[MenuDef]:
    return request.app.state.menus


def resolve_session(
    request: Request, db: Session, touch: bool = True
) -> tuple[SysSession | None, SysUser | None]:
    settings = request.app.state.settings
    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        return None, None
    sess = db.get(SysSession, token)
    if sess is None:
        return None, None
    current = now()
    if sess.expires_at is not None and sess.expires_at < current:
        db.delete(sess)
        db.commit()
        return None, None
    user = db.get(SysUser, sess.user_id)
    if user is None or not bool(user.enabled):
        db.delete(sess)
        db.commit()
        return None, None
    if touch:
        last = sess.last_active_time
        if last is None or (current - last).total_seconds() >= SESSION_TOUCH_INTERVAL_SECONDS:
            sess.last_active_time = current
            if sess.remember_me:
                sess.expires_at = current + timedelta(days=settings.remember_me_days)
            else:
                sess.expires_at = current + timedelta(minutes=settings.session_idle_minutes)
            db.commit()
    request.state.session_record = sess
    request.state.user = user
    return sess, user


def get_current_user(
    request: Request, db: DbSession
) -> SysUser:
    from .response import UnauthorizedException

    sess, user = resolve_session(request, db, touch=True)
    if user is None or sess is None:
        raise UnauthorizedException()
    return user


def get_optional_user(
    request: Request, db: DbSession
) -> tuple[SysSession | None, SysUser | None]:
    return resolve_session(request, db, touch=True)


def get_user_roles(db: Session, user_id: str) -> list[SysRole]:
    rows = db.execute(
        select(SysRole)
        .join(SysUserRole, SysUserRole.role_id == SysRole.id)
        .where(SysUserRole.user_id == user_id)
    ).scalars().all()
    return sorted(rows, key=lambda r: (r.seq or 0, r.id))


def get_org_permissions(db: Session, user: SysUser) -> list[str]:
    orgs = db.execute(select(SysOrg)).scalars().all()
    all_ids = [o.id for o in orgs]
    perm_type = user.data_perm_type or "CHILDREN"
    if perm_type == "ALL":
        return all_ids
    if perm_type == "LEVEL":
        return [user.unit_id] if user.unit_id else []
    if perm_type == "CUSTOM":
        ids = db.execute(
            select(SysUserDataPerm.org_id).where(SysUserDataPerm.user_id == user.id)
        ).scalars().all()
        valid = set(all_ids)
        return [str(i) for i in ids if i in valid]
    # CHILDREN default
    root = user.unit_id or user.org_id
    if not root:
        return []
    children: dict[str | None, list[str]] = {}
    for org in orgs:
        children.setdefault(org.pid, []).append(org.id)
    result: list[str] = []
    stack = [root]
    seen: set[str] = set()
    while stack:
        current = stack.pop()
        if current in seen:
            continue
        seen.add(current)
        result.append(current)
        stack.extend(children.get(current, []))
    return result


def get_permission_set(
    db: Session, user: SysUser, menus: list[MenuDef]
) -> set[str]:
    roles = get_user_roles(db, user.id)
    result: set[str] = set()
    all_codes = all_perm_codes(menus)
    for role in roles:
        if not bool(role.enabled):
            continue
        result.add("ROLE_" + str(role.code))
        if role.code == "admin":
            result.add("*")
            result.update(all_codes)
        else:
            from .utils import json_loads

            for perm in json_loads(role.perms, []) or []:
                result.add(str(perm))
    for org_id in get_org_permissions(db, user):
        result.add("ORG_" + org_id)
    return result


def get_public_permissions(perms: set[str]) -> list[str]:
    return sorted(
        p for p in perms if not p.startswith("ROLE_") and not p.startswith("ORG_")
    )


def has_permission(db: Session, user: SysUser, menus: list[MenuDef], code: str) -> bool:
    perms = get_permission_set(db, user, menus)
    return "*" in perms or code in perms


def require_perm(code: str):
    async def dependency(
        request: Request,
        db: DbSession,
        user: SysUser = Depends(get_current_user),
    ) -> SysUser:
        from .response import ForbiddenException

        if not has_permission(db, user, get_menus(request), code):
            raise ForbiddenException()
        return user

    return dependency


@contextmanager
def _login_state_guard(app_state):
    lock = getattr(app_state, "login_state_lock", None)
    if lock is None:
        yield
    else:
        with lock:
            yield


def check_login_locked(app_state, username: str, settings) -> int | None:
    with _login_state_guard(app_state):
        record = app_state.login_attempts.get(username)
        if not record:
            return None
        locked_until = record.get("locked_until")
        current = now()
        if locked_until is not None:
            if locked_until > current:
                return max(1, math.ceil((locked_until - current).total_seconds() / 60))
            app_state.login_attempts.pop(username, None)
        return None


def record_login_failure(app_state, username: str, settings) -> None:
    with _login_state_guard(app_state):
        record = app_state.login_attempts.setdefault(
            username, {"failures": 0, "locked_until": None, "last_attempt": None}
        )
        record["failures"] += 1
        record["last_attempt"] = now()
        if record["failures"] >= settings.login_lock_max_attempts:
            record["locked_until"] = now() + timedelta(minutes=settings.login_lock_minutes)


def clear_login_failures(app_state, username: str) -> None:
    with _login_state_guard(app_state):
        app_state.login_attempts.pop(username, None)


LOGIN_RATE_LIMIT_COUNT = 10
LOGIN_RATE_LIMIT_SECONDS = 60
LOGIN_STATE_CLEANUP_INTERVAL_SECONDS = 60
LOGIN_ATTEMPT_CACHE_MAX = 10_000
LOGIN_RATE_CACHE_MAX = 10_000


def _trim_oldest(mapping: dict, max_size: int) -> None:
    while len(mapping) > max_size:
        mapping.pop(next(iter(mapping)), None)


def prune_login_state(
    app_state,
    settings,
    *,
    current=None,
    current_mono: float | None = None,
) -> None:
    with _login_state_guard(app_state):
        current = current or now()
        retain_minutes = max(1, int(getattr(settings, "login_lock_minutes", 5) or 5) * 2)
        deadline = current - timedelta(minutes=retain_minutes)
        attempts = app_state.login_attempts
        stale_users = []
        for username, record in attempts.items():
            locked_until = record.get("locked_until")
            if locked_until is not None and locked_until > current:
                continue
            last_attempt = record.get("last_attempt")
            if last_attempt is None or last_attempt < deadline:
                stale_users.append(username)
        for username in stale_users:
            attempts.pop(username, None)
        _trim_oldest(attempts, LOGIN_ATTEMPT_CACHE_MAX)

        rate = app_state.login_rate
        cutoff = (
            current_mono if current_mono is not None else time.monotonic()
        ) - LOGIN_RATE_LIMIT_SECONDS
        stale_keys = []
        for key, hits in rate.items():
            while hits and hits[0] < cutoff:
                hits.pop(0)
            if not hits:
                stale_keys.append(key)
        for key in stale_keys:
            rate.pop(key, None)
        _trim_oldest(rate, LOGIN_RATE_CACHE_MAX)




def maybe_cleanup_login_state(app_state, settings) -> None:
    with _login_state_guard(app_state):
        current_mono = time.monotonic()
        last = getattr(app_state, "login_state_cleanup_at", 0.0)
        if current_mono - last < LOGIN_STATE_CLEANUP_INTERVAL_SECONDS:
            return
        app_state.login_state_cleanup_at = current_mono
        prune_login_state(app_state, settings, current_mono=current_mono)


def active_sessions(db: Session, user_id: str | None = None) -> list[SysSession]:
    current = now()
    stmt = select(SysSession).where(
        (SysSession.expires_at.is_(None)) | (SysSession.expires_at > current)
    )
    if user_id is not None:
        stmt = stmt.where(SysSession.user_id == user_id)
    rows = db.execute(stmt).scalars().all()
    rows.sort(key=lambda s: (s.login_time or current), reverse=True)
    return list(rows)


def create_session(
    db: Session, request: Request, user: SysUser, remember_me: bool, settings
) -> SysSession:
    sessions = active_sessions(db, user.id)
    if len(sessions) >= settings.max_sessions:
        if settings.max_sessions_prevents_login:
            raise BusinessException(
                settings.concurrent_login_blocked_message, 10005
            )
        sessions.sort(key=lambda s: s.login_time or now())
        for old in sessions[: len(sessions) - settings.max_sessions + 1]:
            db.delete(old)
        db.flush()
    current = now()
    expires = current + (
        timedelta(days=settings.remember_me_days)
        if remember_me
        else timedelta(minutes=settings.session_idle_minutes)
    )
    unit_name = None
    org_name = None
    if user.unit_id:
        org = db.get(SysOrg, user.unit_id)
        unit_name = org.name if org else None
    if user.org_id:
        org = db.get(SysOrg, user.org_id)
        org_name = org.name if org else None
    sess = SysSession(
        id=secrets.token_hex(32),
        user_id=user.id,
        username=user.account,
        name=user.name,
        unit_id=user.unit_id,
        unit_name=unit_name,
        org_id=user.org_id,
        org_name=org_name,
        ip=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
        login_time=current,
        last_active_time=current,
        expires_at=expires,
        remember_me=remember_me,
    )
    db.add(sess)
    db.flush()
    return sess


def set_session_cookie(response, token: str, remember_me: bool, settings) -> None:
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        path="/",
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_same_site,
        max_age=settings.remember_me_days * 24 * 3600 if remember_me else None,
    )


def clear_session_cookie(response, settings) -> None:
    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        secure=settings.cookie_secure,
        httponly=True,
        samesite=settings.cookie_same_site,
    )


def cleanup_old_sessions(db: Session) -> None:
    current = now()
    db.execute(delete(SysSession).where(SysSession.expires_at < current))


def check_login_rate_limit(app_state, ip: str | None) -> bool:
    key = ip or "unknown"
    with _login_state_guard(app_state):
        current = time.monotonic()
        hits: list[float] = app_state.login_rate.setdefault(key, [])
        cutoff = current - LOGIN_RATE_LIMIT_SECONDS
        while hits and hits[0] < cutoff:
            hits.pop(0)
        if len(hits) >= LOGIN_RATE_LIMIT_COUNT:
            return False
        hits.append(current)
        return True
