from __future__ import annotations

import logging
import time
import traceback
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from .config import API_PREFIX, Settings, get_settings
from .core.files import cleanup_temp_files
from .core.jobs import (
    JobManager,
    auto_register_jobs,
    cleanup_expired_job_logs,
    mark_stale_job_logs,
)
from .core.menus import load_menus
from .core.response import (
    BusinessException,
    ForbiddenException,
    UnauthorizedException,
    err,
    reset_trace_id,
    set_trace_id,
)
from .core.seed import seed_database
from .core.tasklog import TaskCancellationRegistry, mark_interrupted
from .core.utils import now
from .database import Base, make_engine, make_session_factory
from .routers import (
    article,
    config,
    dict as dict_router,
    file as file_router,
    job as job_router,
    log as log_router,
    logviewer,
    org,
    public,
    role,
    shell,
    task as task_router,
    user,
)

logger = logging.getLogger("open_admin")


class OpenAdminApp(FastAPI):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        original_add_api_route = self.router.add_api_route

        def add_api_route(*route_args, **route_kwargs):
            start = len(self.router.routes)
            result = original_add_api_route(*route_args, **route_kwargs)
            self._move_new_routes_before_static(start)
            return result

        self.router.add_api_route = add_api_route

    def _move_new_routes_before_static(self, start_index: int) -> None:
        if len(self.router.routes) <= start_index:
            return
        added = self.router.routes[start_index:]
        del self.router.routes[start_index:]
        mount_index = next(
            (
                index
                for index, route in enumerate(self.router.routes)
                if getattr(route, "name", None) == "api-static"
            ),
            None,
        )
        if mount_index is None:
            self.router.routes.extend(added)
            return
        prefix = API_PREFIX.rstrip("/")
        api_added = []
        other_added = []
        for route in added:
            path = str(getattr(route, "path", "") or "")
            if not path:
                context = getattr(route, "include_context", None)
                path = str(getattr(context, "prefix", "") or "")
            if path == prefix or path.startswith(prefix + "/"):
                api_added.append(route)
            else:
                other_added.append(route)
        self.router.routes[mount_index:mount_index] = api_added
        self.router.routes.extend(other_added)

    def include_router(self, router, *args, **kwargs):
        start = len(self.router.routes)
        result = super().include_router(router, *args, **kwargs)
        self._move_new_routes_before_static(start)
        return result

    def add_api_route(self, *args, **kwargs):
        start = len(self.router.routes)
        result = super().add_api_route(*args, **kwargs)
        self._move_new_routes_before_static(start)
        return result


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    allowed_origins = settings.allowed_origin_list
    settings.cookie_same_site
    settings.ensure_dirs()

    engine = make_engine(settings.db_url)
    Base.metadata.create_all(bind=engine)
    session_factory = make_session_factory(engine)

    menus = load_menus(settings.package_resources_dir, settings.menu_dir, settings.project_resources_dir)

    with session_factory() as db:
        initial_password = seed_database(db, settings)
        try:
            if settings.job_auto_register:
                auto_register_jobs(db)
            mark_interrupted(db)
            mark_stale_job_logs(db)
            cleanup_expired_job_logs(db, settings)
        except Exception:
            logger.exception("初始化定时任务/后台任务失败")
        try:
            cleanup_temp_files(db, settings)
        except Exception:
            logger.exception("清理临时文件失败")
        db.commit()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        manager = getattr(app.state, "job_manager", None)
        if manager is not None:
            try:
                manager.start()
            except Exception:
                logger.exception("启动定时任务调度器失败")
        try:
            yield
        finally:
            if manager is not None:
                try:
                    manager.shutdown()
                except Exception:
                    logger.exception("关闭定时任务调度器失败")

    app = OpenAdminApp(title="open-admin", lifespan=lifespan)
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.menus = menus
    app.state.login_attempts = {}
    app.state.login_rate = {}
    app.state.started_at = now()
    app.state.initial_admin_password = initial_password
    app.state.task_registry = TaskCancellationRegistry()
    app.state.job_manager = JobManager(settings, session_factory)

    @app.middleware("http")
    async def trace_middleware(request: Request, call_next):
        token = set_trace_id(uuid.uuid4().hex[:12])
        request.state.request_started = time.perf_counter()
        try:
            response = await call_next(request)
            return response
        finally:
            reset_trace_id(token)

    if allowed_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=allowed_origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
            allow_headers=["*"],
            expose_headers=[
                "Content-Disposition",
                "Content-Range",
                "Accept-Ranges",
                "Content-Length",
            ],
            max_age=3600,
        )

    @app.exception_handler(BusinessException)
    async def business_exception_handler(request: Request, exc: BusinessException):
        return JSONResponse(status_code=200, content=err(exc.message, exc.code))

    @app.exception_handler(UnauthorizedException)
    async def unauthorized_handler(request: Request, exc: UnauthorizedException):
        return JSONResponse(
            status_code=401, content=err("登录已过期，请重新登录", 401)
        )

    @app.exception_handler(ForbiddenException)
    async def forbidden_handler(request: Request, exc: ForbiddenException):
        return JSONResponse(
            status_code=200, content=err("抱歉，您没有访问权限", 403)
        )

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError):
        return JSONResponse(status_code=200, content=err("请求参数错误", 500))

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        if exc.status_code == 404:
            return JSONResponse(
                status_code=404,
                content=err("接口或资源不存在 " + request.url.path, 404),
            )
        return JSONResponse(
            status_code=exc.status_code,
            content=err(str(exc.detail), exc.status_code),
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception):
        logger.error("服务器运行异常: %s\n%s", exc, traceback.format_exc())
        message = str(exc) if settings.debug else "服务器忙，请稍后重试"
        return JSONResponse(status_code=200, content=err(message, 500))

    routers = [
        public.router,
        public.public_router,
        shell.router,
        user.router,
        user.center_router,
        role.router,
        org.router,
        dict_router.router,
        config.router,
        file_router.router,
        file_router.preview_router,
        article.router,
        log_router.router,
        log_router.online_router,
        job_router.router,
        task_router.router,
        logviewer.router,
    ]
    for router in routers:
        app.include_router(router, prefix=API_PREFIX)

    # 目录即 URL：static/api/** 直接对应 /api/**，新增静态资源无需额外映射
    static_api_dir = settings.static_dir / "api"
    if static_api_dir.exists():
        app.mount(
            API_PREFIX,
            StaticFiles(directory=str(static_api_dir)),
            name="api-static",
        )

    return app
