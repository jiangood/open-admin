from __future__ import annotations

import threading
import traceback
from typing import Any

from sqlalchemy import select

from ..models import SysTaskLog, uuid7
from .logs import append_log_line
from .utils import now

STATUS_RUNNING = "RUNNING"
STATUS_SUCCESS = "SUCCESS"
STATUS_FAILED = "FAILED"

MAX_ERROR_LENGTH = 1000


class TaskCancellationRegistry:
    def __init__(self):
        self._lock = threading.Lock()
        self._cancellables: dict[str, Any] = {}

    def register(self, log_id: str | None, cancellable: Any) -> None:
        if not log_id or cancellable is None:
            return
        with self._lock:
            self._cancellables[log_id] = cancellable

    def cancel(self, log_id: str | None) -> bool:
        if not log_id:
            return False
        with self._lock:
            cancellable = self._cancellables.pop(log_id, None)
        if cancellable is None:
            return False
        try:
            if hasattr(cancellable, "close"):
                cancellable.close()
            elif callable(cancellable):
                cancellable()
            elif hasattr(cancellable, "set"):
                cancellable.set()
        except Exception:
            pass
        return True

    def finish(self, log_id: str | None) -> None:
        if not log_id:
            return
        with self._lock:
            self._cancellables.pop(log_id, None)


def task_to_dict(task: SysTaskLog | None) -> dict[str, Any] | None:
    if task is None:
        return None
    from .utils import fmt_dt

    return {
        "id": task.id,
        "createTime": fmt_dt(task.create_time),
        "createUser": task.create_user,
        "updateTime": fmt_dt(task.update_time),
        "updateUser": task.update_user,
        "type": task.type,
        "logId": task.log_id,
        "title": task.title,
        "status": task.status,
        "permission": task.permission,
        "triggerUser": task.trigger_user,
        "error": task.error,
        "progress": task.progress,
        "endTime": fmt_dt(task.end_time),
        "timeSpend": task.time_spend,
    }


def find_by_log_id(db, log_id: str | None) -> SysTaskLog | None:
    if not log_id:
        return None
    return db.execute(
        select(SysTaskLog).where(SysTaskLog.log_id == log_id)
    ).scalar_one_or_none()


def current_trigger_user(request=None) -> str:
    user = getattr(getattr(request, "state", None), "user", None) if request is not None else None
    if user is not None:
        return str(getattr(user, "account", None) or "SYSTEM")
    return "SYSTEM"


def start_task(
    db,
    log_id: str,
    type_: str,
    title: str,
    permission: str | None = None,
    trigger_user: str | None = None,
) -> SysTaskLog:
    current = now()
    task = SysTaskLog(
        id=uuid7(),
        log_id=log_id,
        type=type_,
        title=(title or "")[:200],
        status=STATUS_RUNNING,
        permission=permission,
        trigger_user=(trigger_user or "SYSTEM")[:64],
        create_time=current,
        update_time=current,
    )
    db.add(task)
    db.flush()
    return task


def finish_task(db, log_id: str, success: bool, error_message: str | None = None) -> None:
    task = find_by_log_id(db, log_id)
    if task is None or task.status != STATUS_RUNNING:
        return
    current = now()
    task.status = STATUS_SUCCESS if success else STATUS_FAILED
    task.end_time = current
    if task.create_time is not None:
        task.time_spend = max(0, int((current - task.create_time).total_seconds() * 1000))
    if not success:
        task.error = (error_message or "任务失败")[:MAX_ERROR_LENGTH]
    task.update_time = current
    db.flush()


def update_progress(db, log_id: str, progress_json: str) -> None:
    task = find_by_log_id(db, log_id)
    if task is not None and task.status == STATUS_RUNNING:
        task.progress = progress_json
        task.update_time = now()
        db.flush()


def mark_interrupted(db) -> int:
    rows = db.execute(
        select(SysTaskLog).where(SysTaskLog.status == STATUS_RUNNING)
    ).scalars().all()
    current = now()
    for task in rows:
        task.status = STATUS_FAILED
        task.end_time = current
        if task.create_time is not None:
            task.time_spend = max(0, int((current - task.create_time).total_seconds() * 1000))
        task.error = "平台重启，任务中断"
        task.update_time = current
    if rows:
        db.flush()
    return len(rows)


class TaskLogContext:
    def __init__(self, settings, db, log_id: str):
        self.settings = settings
        self.db = db
        self.log_id = log_id

    def info(self, message: str) -> None:
        append_log_line(self.settings, f"task/{self.log_id}", str(message))

    def warn(self, message: str) -> None:
        append_log_line(self.settings, f"task/{self.log_id}", f"WARN {message}")

    def error(self, message: str) -> None:
        append_log_line(self.settings, f"task/{self.log_id}", f"ERROR {message}")

    def exception(self, message: str, exc: BaseException) -> None:
        append_log_line(
            self.settings,
            f"task/{self.log_id}",
            f"ERROR {message}: {exc.__class__.__name__}: {exc}\n{traceback.format_exc()}",
        )
