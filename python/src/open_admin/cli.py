from __future__ import annotations

import argparse
import sys

from .config import get_settings
from .core.files import cleanup_temp_files
from .core.seed import reset_admin_password, seed_database
from .database import (
    Base,
    current_database_revision,
    database_migration_history,
    downgrade_database,
    make_engine,
    make_session_factory,
    stamp_database,
    upgrade_database,
)


def _prepare(settings):
    settings.ensure_dirs()
    engine = make_engine(settings.db_url)
    Base.metadata.create_all(bind=engine)
    factory = make_session_factory(engine)
    return engine, factory


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="open-admin", description="open-admin Python backend")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("serve", help="start HTTP server")
    sub.add_parser("init-db", help="create tables and seed data")
    sub.add_parser("reset-admin-password", help="reset the admin password and print it once")
    sub.add_parser("clean-temp-files", help="clean expired temporary files")
    db_parser = sub.add_parser("db", help="manage database schema with Alembic")
    db_sub = db_parser.add_subparsers(dest="db_command")
    db_upgrade = db_sub.add_parser("upgrade", help="upgrade database schema (default: head)")
    db_upgrade.add_argument("revision", nargs="?", default="head")
    db_downgrade = db_sub.add_parser("downgrade", help="downgrade database schema")
    db_downgrade.add_argument("revision", nargs="?", default="-1")
    db_stamp = db_sub.add_parser("stamp", help="stamp database with a revision")
    db_stamp.add_argument("revision", nargs="?", default="head")
    db_sub.add_parser("current", help="show current database revision")
    db_sub.add_parser("history", help="show migration history")
    args = parser.parse_args(argv)
    settings = get_settings()

    if args.command == "db":
        if not args.db_command:
            parser.error("db 子命令不能为空（upgrade/downgrade/stamp/current/history）")
        settings.ensure_dirs()
        if args.db_command == "upgrade":
            upgrade_database(settings, args.revision)
        elif args.db_command == "downgrade":
            downgrade_database(settings, args.revision)
        elif args.db_command == "stamp":
            stamp_database(settings, args.revision)
        elif args.db_command == "current":
            current_database_revision(settings)
        elif args.db_command == "history":
            database_migration_history(settings)
        return

    if args.command in (None, "serve"):
        import uvicorn

        from .app import create_app

        app = create_app(settings)
        uvicorn.run(app, host=settings.host, port=settings.port)
        return

    engine, factory = _prepare(settings)
    with factory() as db:
        if args.command == "init-db":
            password = seed_database(db, settings)
            db.commit()
            print("数据库初始化完成")
            if password:
                print(f"管理员初始密码: {password}")
        elif args.command == "reset-admin-password":
            password = reset_admin_password(db, settings)
            db.commit()
            if not password:
                print("管理员账号 admin 不存在", file=sys.stderr)
                raise SystemExit(1)
        elif args.command == "clean-temp-files":
            count = cleanup_temp_files(db, settings)
            db.commit()
            print(f"已清理 {count} 个文件")
