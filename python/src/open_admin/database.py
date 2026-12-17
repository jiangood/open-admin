from __future__ import annotations

from pathlib import Path
from typing import Annotated, Generator

from fastapi import Depends, Request
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    pass


def normalize_database_url(url: str) -> str:
    if url.startswith("mysql://"):
        return "mysql+pymysql://" + url[len("mysql://"):]
    if url.startswith("sqlite:///"):
        return url
    return url


def _configure_sqlite(engine) -> None:
    @event.listens_for(engine, "connect")
    def _set_pragmas(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA busy_timeout=30000")
            cursor.execute("PRAGMA synchronous=NORMAL")
        finally:
            cursor.close()

    try:
        with engine.begin() as conn:
            conn.exec_driver_sql("PRAGMA journal_mode=WAL")
    except Exception:
        pass


def make_engine(url: str):
    url = normalize_database_url(url)
    kwargs: dict = {}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}
    else:
        kwargs["pool_pre_ping"] = True
        kwargs["pool_recycle"] = 3600
    engine = create_engine(url, **kwargs)
    if url.startswith("sqlite"):
        _configure_sqlite(engine)
    return engine


def make_session_factory(engine):
    return sessionmaker(bind=engine, autoflush=True, expire_on_commit=False)


def get_db(request: Request) -> Generator[Session, None, None]:
    factory = request.app.state.session_factory
    db: Session = factory()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


DbSession = Annotated[Session, Depends(get_db, scope="function")]


MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def _alembic_config(settings=None):
    from alembic.config import Config

    from .config import get_settings

    settings = settings or get_settings()
    settings.ensure_dirs()
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    config.set_main_option(
        "sqlalchemy.url", normalize_database_url(settings.db_url).replace("%", "%%")
    )
    config.attributes["open_admin_settings"] = settings
    return config


def _run_alembic(action: str, settings=None, revision: str = "head") -> None:
    from alembic import command

    config = _alembic_config(settings)
    if action == "upgrade":
        command.upgrade(config, revision)
    elif action == "downgrade":
        command.downgrade(config, revision)
    elif action == "current":
        command.current(config)
    elif action == "history":
        command.history(config)
    elif action == "stamp":
        command.stamp(config, revision)
    else:
        raise ValueError(f"不支持的数据库迁移操作: {action}")


def upgrade_database(settings=None, revision: str = "head") -> None:
    """将数据库结构升级到指定 Alembic 版本（默认 head）。"""
    _run_alembic("upgrade", settings, revision)


def downgrade_database(settings=None, revision: str = "-1") -> None:
    _run_alembic("downgrade", settings, revision)


def current_database_revision(settings=None) -> None:
    _run_alembic("current", settings)


def database_migration_history(settings=None) -> None:
    _run_alembic("history", settings)


def stamp_database(settings=None, revision: str = "head") -> None:
    _run_alembic("stamp", settings, revision)
