from __future__ import annotations

import importlib
import logging
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import select

from ..models import SysJob, SysJobLog, uuid7
from .logs import FileLogger, delete_log_file, stat_log_files
from .response import BusinessException
from .utils import fmt_dt, json_dumps, json_loads, now

logger = logging.getLogger("open_admin.jobs")

JOB_STATUS_LABELS = {
    "RUNNING": "运行中",
    "SUCCESS": "成功",
    "PARTIAL": "部分成功",
    "SKIPPED": "跳过",
    "FAILED": "失败",
    "EXCEPTION": "异常",
    "CANCELLED": "已取消",
}
FAILURE_STATUSES = ("PARTIAL", "FAILED", "EXCEPTION", "CANCELLED")
RESULT_MAX_LENGTH = 240


@dataclass
class JobResult:
    status: str
    message: str | None = None

    @classmethod
    def ok(cls, message: str) -> "JobResult":
        return cls("SUCCESS", message)

    @classmethod
    def partial(cls, message: str) -> "JobResult":
        return cls("PARTIAL", message)

    @classmethod
    def skip(cls, message: str) -> "JobResult":
        return cls("SKIPPED", message)

    @classmethod
    def fail(cls, message: str) -> "JobResult":
        return cls("FAILED", message)


@dataclass
class JobContext:
    data: dict[str, Any]
    logger: FileLogger
    db: Any
    settings: Any
    cancel_event: threading.Event


@dataclass
class JobDefinition:
    key: str
    job_class: str
    label: str
    default_cron: str | None = None
    default_enabled: bool = False
    auto_register: bool = True
    params: list[dict[str, Any]] = field(default_factory=list)
    cls: Any = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "name": self.label,
            "cron": self.default_cron,
            "enabled": bool(self.default_enabled and self.default_cron),
            "jobData": {},
            "extraInfo": None,
            "jobClassName": self.job_class,
        }


JOB_DEFINITIONS: dict[str, JobDefinition] = {}


def register_job(
    label: str,
    *,
    key: str | None = None,
    default_cron: str | None = None,
    default_enabled: bool = False,
    auto_register: bool = True,
    params: list[dict[str, Any]] | None = None,
):
    def decorator(cls):
        job_class = f"{cls.__module__}.{cls.__name__}"
        definition = JobDefinition(
            key=key or job_class,
            job_class=job_class,
            label=label or cls.__name__,
            default_cron=default_cron,
            default_enabled=default_enabled,
            auto_register=auto_register,
            params=list(params or []),
            cls=cls,
        )
        JOB_DEFINITIONS[job_class] = definition
        if definition.key:
            JOB_DEFINITIONS.setdefault(definition.key, definition)
        cls.job_definition = definition
        return cls

    return decorator


def _cron_part(value: str) -> str:
    return "*" if value in ("?", "") else value.lower()


def build_cron_trigger(expression: str | None) -> CronTrigger:
    text = (expression or "").strip()
    parts = text.split()
    if len(parts) == 5:
        parts = ["0"] + parts
    if len(parts) not in (6, 7):
        raise BusinessException(f"cron 表达式不合法: {expression}")
    second, minute, hour, day, month, day_of_week = parts[:6]
    kwargs: dict[str, Any] = {
        "second": _cron_part(second),
        "minute": _cron_part(minute),
        "hour": _cron_part(hour),
        "day": _cron_part(day),
        "month": _cron_part(month),
        "day_of_week": _cron_part(day_of_week),
        "timezone": "Asia/Shanghai",
    }
    if len(parts) == 7 and parts[6] not in ("*", "?"):
        kwargs["year"] = parts[6]
    try:
        return CronTrigger(**kwargs)
    except Exception as exc:
        raise BusinessException(f"cron 表达式不合法: {expression}") from exc


def resolve_job_class(job_class: str | None):
    if not job_class or not str(job_class).strip():
        raise BusinessException("任务执行类不能为空")
    name = str(job_class).strip()
    definition = JOB_DEFINITIONS.get(name)
    if definition is not None and definition.cls is not None:
        return definition.cls, definition
    if "." in name:
        module_name, attr = name.rsplit(".", 1)
        try:
            module = importlib.import_module(module_name)
            cls = getattr(module, attr)
        except Exception as exc:
            raise BusinessException(f"任务执行类不存在: {name}") from exc
        if not isinstance(cls, type) or not callable(getattr(cls, "execute", None)):
            raise BusinessException(f"任务执行类未实现 execute 方法: {name}")
        return cls, None
    raise BusinessException(f"任务执行类不存在: {name}")


@register_job(
    label="清理临时上传文件",
    default_cron="0 0 3 * * ?",
    default_enabled=True,
)
class CleanTempFileJob:
    def execute(self, ctx: JobContext) -> JobResult:
        from .files import clean_temp_files_job

        result = clean_temp_files_job(ctx.db, ctx.settings)
        ctx.logger.info(result["summary"])
        if result["failureCount"] > 0:
            return JobResult.partial(result["summary"])
        return JobResult.ok(result["summary"])


def _memory_text() -> str:
    rss_mb = None
    sys_used_mb = None
    sys_total_mb = None
    try:
        with open("/proc/self/status", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("VmRSS:"):
                    rss_mb = int(line.split()[1]) / 1024.0
                    break
    except OSError:
        try:
            import resource
            import sys

            rss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (
                1024.0 if sys.platform != "darwin" else 1024.0 * 1024.0
            )
        except Exception:
            rss_mb = None
    try:
        info: dict[str, int] = {}
        with open("/proc/meminfo", encoding="utf-8") as fh:
            for line in fh:
                parts = line.split()
                if len(parts) >= 2 and parts[0] in ("MemTotal:", "MemAvailable:"):
                    info[parts[0]] = int(parts[1]) // 1024
        total = info.get("MemTotal:")
        available = info.get("MemAvailable:")
        if total and available is not None:
            sys_used_mb = total - available
            sys_total_mb = total
    except OSError:
        pass
    parts = []
    if rss_mb is not None:
        parts.append(f"进程 RSS {rss_mb:.1f} MB")
    if sys_used_mb is not None and sys_total_mb:
        pct = sys_used_mb * 100.0 / sys_total_mb
        parts.append(f"系统 {pct:.1f}%（{sys_used_mb} MB / {sys_total_mb} MB）")
    return "，".join(parts) if parts else "内存使用率：不可用"


@register_job(
    label="内存监控",
    params=[
        {
            "name": "total",
            "label": "打印次数",
            "required": True,
            "placeholder": "",
            "defaultValue": "100",
            "valueType": "number",
            "componentProps": None,
        },
        {
            "name": "intervalSeconds",
            "label": "打印间隔（秒）",
            "required": True,
            "placeholder": "",
            "defaultValue": "5",
            "valueType": "number",
            "componentProps": None,
        },
    ],
)
class MemoryMonitorJob:
    def execute(self, ctx: JobContext) -> JobResult:
        def read_int(key: str, default: int, low: int, high: int) -> int:
            raw = ctx.data.get(key, default)
            try:
                number = int(str(raw).strip()) if isinstance(raw, str) else int(raw)
            except (TypeError, ValueError):
                number = default
            return max(low, min(number, high))

        total = read_int("total", 100, 1, 10_000)
        interval_seconds = read_int("intervalSeconds", 5, 1, 3_600)
        for index in range(1, total + 1):
            ctx.logger.info(f"#{index} 内存使用率：{_memory_text()}")
            if index < total and ctx.cancel_event.wait(interval_seconds):
                break
        return JobResult.ok(
            f"已打印 {total} 次内存使用率（间隔 {interval_seconds} 秒）"
        )


def mark_stale_job_logs(db) -> int:
    rows = db.execute(
        select(SysJobLog).where(SysJobLog.status == "RUNNING")
    ).scalars().all()
    if not rows:
        return 0
    current = now()
    for row in rows:
        row.status = "EXCEPTION"
        row.result = "执行中断（调度器中已无此任务）"
        row.end_time = current
        row.update_time = current
    db.flush()
    return len(rows)


def cleanup_expired_job_logs(db, settings) -> int:
    days = getattr(settings, "job_log_retain_days", 30)
    if days is None or int(days) <= 0:
        return 0
    deadline = now() - timedelta(days=int(days))
    rows = db.execute(
        select(SysJobLog).where(
            SysJobLog.update_time.is_not(None), SysJobLog.update_time < deadline
        )
    ).scalars().all()
    for row in rows:
        delete_log_file(settings, f"job/{row.id}")
        db.delete(row)
    if rows:
        db.flush()
    return len(rows)


def auto_register_jobs(db, only_keys: list[str] | None = None) -> int:
    current = now()
    selected = set(only_keys) if only_keys else None
    created = 0
    seen_classes: set[str] = set()
    for definition in list(JOB_DEFINITIONS.values()):
        if definition.cls is None or not definition.auto_register:
            continue
        if definition.job_class in seen_classes:
            continue
        seen_classes.add(definition.job_class)
        if selected is not None and definition.key not in selected and definition.job_class not in selected:
            continue
        existing = db.execute(
            select(SysJob).where(SysJob.job_key == definition.key)
        ).scalar_one_or_none()
        if existing is not None:
            continue
        by_class = db.execute(
            select(SysJob).where(SysJob.job_class == definition.job_class)
        ).scalars().all()
        if by_class:
            legacy = by_class[0]
            if not legacy.job_key:
                legacy.job_key = definition.key
            continue
        cron = (definition.default_cron or "").strip() or None
        enabled = bool(definition.default_enabled and cron)
        simple_name = definition.job_class.rsplit(".", 1)[-1]
        name = definition.label or simple_name
        if db.execute(select(SysJob).where(SysJob.name == name)).scalar_one_or_none():
            name = f"{name}（{simple_name}）"
        db.add(
            SysJob(
                id=uuid7(),
                name=name,
                cron=cron,
                enabled=enabled,
                job_class=definition.job_class,
                job_key=definition.key,
                job_data=json_dumps({}),
                create_time=current,
                update_time=current,
            )
        )
        created += 1
    db.flush()
    return created


def normalize_job_result(result: Any) -> JobResult:
    if result is None:
        return JobResult("EXCEPTION", "任务执行完成但未返回结果")
    if not isinstance(result, JobResult):
        return JobResult("EXCEPTION", "返回结果格式不正确")
    if result.status not in JOB_STATUS_LABELS or result.status == "RUNNING":
        return JobResult("EXCEPTION", "返回结果缺少状态" if not result.status else "任务不能返回运行中状态")
    message = result.message
    if message is None or not str(message).strip():
        message = JOB_STATUS_LABELS.get(result.status, result.status)
    message = str(message)
    if len(message) > RESULT_MAX_LENGTH:
        message = message[:RESULT_MAX_LENGTH]
    return JobResult(result.status, message)


class JobManager:
    def __init__(self, settings, session_factory):
        self.settings = settings
        self.session_factory = session_factory
        self.enabled = bool(settings.job_enable)
        self.scheduler = BackgroundScheduler(timezone="Asia/Shanghai")
        self.started = False
        self.running_since: datetime | None = None
        self.jobs_executed = 0
        self.running: dict[str, dict[str, Any]] = {}
        self.lock = threading.Lock()

    def start(self) -> None:
        if not self.enabled or self.started:
            return
        jobs: list[dict[str, Any]] = []
        with self.session_factory() as db:
            rows = db.execute(
                select(SysJob).where(SysJob.enabled.is_(True))
            ).scalars().all()
            for row in rows:
                jobs.append(
                    {
                        "id": row.id,
                        "cron": row.cron,
                        "enabled": row.enabled,
                    }
                )
        try:
            self.scheduler.start()
            self.started = True
            self.running_since = now()
        except Exception:
            logger.exception("启动定时任务调度器失败")
            self.started = False
            return
        for job in jobs:
            self._schedule(job["id"], job["cron"], job["enabled"])
        if int(getattr(self.settings, "job_log_retain_days", 0) or 0) > 0:
            try:
                self.scheduler.add_job(
                    self._cleanup_expired_logs,
                    CronTrigger(hour=3, minute=30, timezone="Asia/Shanghai"),
                    id="__open_admin_job_log_cleanup__",
                    replace_existing=True,
                    coalesce=True,
                    max_instances=1,
                )
            except Exception:
                logger.exception("注册任务日志清理定时器失败")

    def _cleanup_expired_logs(self) -> None:
        try:
            with self.session_factory() as db:
                cleanup_expired_job_logs(db, self.settings)
                db.commit()
        except Exception:
            logger.exception("清理过期任务日志失败")

    def shutdown(self) -> None:
        self.started = False
        try:
            if self.scheduler.running:
                self.scheduler.shutdown(wait=False)
        except Exception:
            logger.exception("关闭定时任务调度器失败")

    def _schedule(self, job_id: str, cron: str | None, enabled: bool) -> None:
        try:
            self.scheduler.remove_job(job_id)
        except Exception:
            pass
        if not self.started or not enabled:
            return
        try:
            trigger = build_cron_trigger(cron)
            self.scheduler.add_job(
                self._scheduled_run,
                trigger,
                id=job_id,
                kwargs={"job_id": job_id},
                replace_existing=True,
                coalesce=True,
                max_instances=1,
            )
        except Exception as exc:
            logger.warning("注册定时任务失败 job_id=%s: %s", job_id, exc)

    def sync_job(self, job: SysJob | None) -> None:
        if job is None:
            return
        if not self.enabled:
            return
        self._schedule(job.id, job.cron, bool(job.enabled))

    def remove_job(self, job_id: str) -> None:
        try:
            self.scheduler.remove_job(job_id)
        except Exception:
            pass

    def _scheduled_run(self, job_id: str) -> None:
        self._execute_job(job_id)

    def trigger_manual(self, job_id: str) -> bool:
        thread = threading.Thread(
            target=self._execute_job,
            args=(job_id,),
            daemon=True,
            name=f"open-admin-job-{job_id}",
        )
        thread.start()
        return True

    def interrupt(self, job_id: str) -> bool:
        with self.lock:
            entry = self.running.get(job_id)
        if entry is None:
            return False
        entry["cancel"].set()
        return True

    def _execute_job(self, job_id: str) -> None:
        cancel_event = threading.Event()
        with self.lock:
            if job_id in self.running:
                return
            self.running[job_id] = {
                "cancel": cancel_event,
                "thread": threading.current_thread(),
            }
        current = now()
        try:
            with self.session_factory() as meta_db:
                job = meta_db.get(SysJob, job_id)
                if job is None:
                    with self.lock:
                        self.running.pop(job_id, None)
                    return
                job_name = job.name
                job_class = job.job_class
                job_data_raw = job.job_data
                log_id = uuid7()
                job_log = SysJobLog(
                    id=log_id,
                    job_id=job.id,
                    status="RUNNING",
                    fire_instance_id=uuid7(),
                    begin_time=current,
                    create_time=current,
                    update_time=current,
                )
                meta_db.add(job_log)
                meta_db.commit()
        except Exception:
            logger.exception("创建任务执行记录失败 job_id=%s", job_id)
            with self.lock:
                self.running.pop(job_id, None)
            return

        file_logger = FileLogger(self.settings, f"job/{log_id}")
        file_logger.info("开始执行操作")
        started_at = time.perf_counter()
        result: JobResult | None = None
        try:
            cls, _definition = resolve_job_class(job_class)
            data = json_loads(job_data_raw, {}) if job_data_raw else {}
            if not isinstance(data, dict):
                data = {}
            with self.session_factory() as work_db:
                ctx = JobContext(
                    data=data,
                    logger=file_logger,
                    db=work_db,
                    settings=self.settings,
                    cancel_event=cancel_event,
                )
                result = cls().execute(ctx)
                work_db.commit()
            result = normalize_job_result(result)
            if cancel_event.is_set():
                result = JobResult("CANCELLED", "已取消")
        except BaseException as exc:
            result = JobResult(
                "EXCEPTION",
                (str(exc).strip() if str(exc).strip() else exc.__class__.__name__),
            )
            try:
                file_logger.exception("任务执行异常", exc)
            except Exception:
                pass
        finally:
            duration_ms = int(max(0, (time.perf_counter() - started_at) * 1000))
            final_result = normalize_job_result(result)
            try:
                file_logger.info(
                    f"执行结束 状态{JOB_STATUS_LABELS.get(final_result.status, final_result.status)} "
                    f"返回值{final_result.message}"
                )
            except Exception:
                pass
            end_time = now()
            try:
                with self.session_factory() as final_db:
                    row = final_db.get(SysJobLog, log_id)
                    if row is not None:
                        row.status = final_result.status
                        row.result = final_result.message
                        row.job_run_time = duration_ms
                        row.end_time = end_time
                        row.update_time = end_time
                    final_db.commit()
            except Exception:
                logger.exception("保存任务执行记录失败 job=%s", job_name)
            with self.lock:
                self.running.pop(job_id, None)
            self.jobs_executed += 1

    def scheduler_info(self) -> dict[str, Any]:
        info: dict[str, Any] = {
            "version": "APScheduler",
            "schedulerName": "open-admin",
            "instanceId": uuid.uuid4().hex[:8],
            "started": bool(self.started),
            "standby": False,
            "runningSince": fmt_dt(self.running_since),
            "jobsExecuted": self.jobs_executed,
            "threadPoolSize": 1,
            "jobStoreClass": "MemoryJobStore",
            "persistent": False,
            "clustered": False,
            "error": None,
        }
        try:
            from apscheduler import __version__ as scheduler_version

            info["version"] = scheduler_version
        except Exception:
            pass
        if not self.enabled:
            info["started"] = False
            info["error"] = "定时任务已关闭（OPEN_ADMIN_JOB_ENABLE=false）"
        return info

    def is_running(self, job_id: str) -> bool:
        with self.lock:
            return job_id in self.running


def job_to_dict(job: SysJob) -> dict[str, Any]:
    data = json_loads(job.job_data, None) if job.job_data else None
    if not isinstance(data, dict):
        data = None
    simple_name = job.job_class.rsplit(".", 1)[-1] if job.job_class else None
    return {
        "id": job.id,
        "createTime": fmt_dt(job.create_time),
        "createUser": job.create_user,
        "updateTime": fmt_dt(job.update_time),
        "updateUser": job.update_user,
        "name": job.name,
        "cron": job.cron,
        "enabled": job.enabled,
        "jobClass": job.job_class,
        "jobClassName": simple_name,
        "jobKey": job.job_key,
        "jobData": data,
        "extraInfo": job.extra_info,
    }


def job_log_to_dict(log: SysJobLog) -> dict[str, Any]:
    duration = log.job_run_time
    return {
        "id": log.id,
        "createTime": fmt_dt(log.create_time),
        "createUser": log.create_user,
        "updateTime": fmt_dt(log.update_time),
        "updateUser": log.update_user,
        "beginTime": fmt_dt(log.begin_time),
        "endTime": fmt_dt(log.end_time),
        "result": log.result,
        "status": log.status,
        "fireInstanceId": log.fire_instance_id,
        "jobRunTime": duration,
        "jobRunTimeLabel": f"{duration} ms" if duration is not None else None,
    }


def total_job_log_size(settings) -> dict[str, Any]:
    files = stat_log_files(settings, "job")
    total_bytes = sum(files.values())
    warn_mb = settings.job_log_size_warn_mb
    result: dict[str, Any] = {
        "bytes": total_bytes,
        "files": len(files),
        "warnMb": warn_mb if warn_mb and warn_mb > 0 else None,
        "warn": (total_bytes >= warn_mb * 1024 * 1024) if warn_mb and warn_mb > 0 else None,
    }
    return result


def job_log_size_of_job(db, settings, job_id: str) -> dict[str, Any]:
    ids = db.execute(
        select(SysJobLog.id).where(SysJobLog.job_id == job_id)
    ).scalars().all()
    files = stat_log_files(settings, "job")
    total = 0
    count = 0
    for log_id in ids:
        size = files.get(log_id)
        if size is not None:
            total += size
            count += 1
    return {"bytes": total, "files": count}


def clean_job_logs_for_file(db, settings, job_id: str) -> None:
    rows = db.execute(
        select(SysJobLog).where(SysJobLog.job_id == job_id)
    ).scalars().all()
    for row in rows:
        delete_log_file(settings, f"job/{row.id}")
    if rows:
        for row in rows:
            db.delete(row)
