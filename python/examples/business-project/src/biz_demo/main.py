from __future__ import annotations

from pathlib import Path

from biz_demo import models as _models  # noqa: F401  # 先导入业务模型，注册到 Base.metadata
from biz_demo import jobs as _jobs  # noqa: F401
from biz_demo.config import register_business_config
from biz_demo.routers import router as order_router

from open_admin import Settings, create_app, get_settings

RESOURCES_DIR = Path(__file__).resolve().parents[2] / "resources"


def build_app(settings: Settings | None = None):
    register_business_config()
    settings = settings or get_settings()
    if settings.resources_dir is None:
        settings = settings.model_copy(update={"resources_dir": RESOURCES_DIR})
    app = create_app(settings)
    app.include_router(order_router, prefix="/api")
    return app


app = build_app()
