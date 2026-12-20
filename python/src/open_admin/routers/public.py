from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from ..core.response import ok
from ..core.security import clear_session_cookie, set_session_cookie
from ..database import DbSession
from ..services import auth as auth_service
from ..services import public as public_service

router = APIRouter(prefix="/auth")

public_router = APIRouter(prefix="/public")


@router.post("/login")
async def login(request: Request, db: DbSession):
    try:
        payload = await request.json()
    except Exception:
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    username = str(payload.get("username") or "").strip()
    encoded_password = str(payload.get("password") or "")
    remember_me = str(request.query_params.get("rememberMe") or "").lower() in (
        "true",
        "1",
    )
    sess = auth_service.login(
        db, request, username, encoded_password, remember_me
    )
    response = JSONResponse(ok(msg="登录成功"))
    set_session_cookie(
        response, sess.id, remember_me, request.app.state.settings
    )
    return response


@router.post("/logout")
def logout(request: Request, db: DbSession):
    settings = auth_service.logout(db, request)
    response = JSONResponse(ok())
    clear_session_cookie(response, settings)
    return response


@public_router.get("/site-info")
def site_info(request: Request, db: DbSession):
    return ok(public_service.site_info(db, request.app.state.settings))


@public_router.get("/avatar-presets")
def avatar_presets():
    return ok(public_service.avatar_presets())


@public_router.get("/login-info")
def login_info(request: Request, db: DbSession):
    return ok(public_service.login_info(db, request))
