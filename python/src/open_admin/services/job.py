from __future__ import annotations

from datetime import datetime, time as dt_time
from typing import Any

from fastapi import Request
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..core.audit import request_actor, write_log
from ..core.jobs import (
    FAILURE_STATUSES,
    JOB_DEFINITIONS,
    auto_register_jobs,
    build_cron_trigger,
    clean_job_logs_for_file,
    job_log_size_of_job,
    job_log_to_dict,
    job_to_dict,
    resolve_job_class,
    total_job_log_size,
)
from ..core.response import BusinessException
from ..core.utils import fmt_dt, json_dumps, now
from ..core.web import apply_sort_value, page_payload, paginate
from ..models import SysJob, SysJobLog, uuid7
from ..schemas.job import (
    JobActionIn,
    JobCreateIn,
    JobImportIn,
    JobUpdateIn,
)

JOB_SORT_COLUMNS = {
    "name": SysJob.name,
    "enabled": SysJob.enabled,
    "jobClass": SysJob.job_class,
    "createTime": SysJob.create_time,
    "updateTime": SysJob.update_time,
}
JOB_LOG_SORT_COLUMNS = {
    "updateTime": SysJobLog.update_time,
    "createTime": SysJobLog.create_time,
    "beginTime": SysJobLog.begin_time,
    "endTime": SysJobLog.end_time,
    "status": SysJobLog.status,
}


def _find_job(
    db: Session, job_id: str | None, message: str = "任务不存在"
) -> SysJob:
    job = db.get(SysJob, job_id) if job_id else None
    if job is None:
        raise BusinessException(message)
    return job


def _normalize_cron(value: str | None) -> str | None:
    return (str(value).strip() if value is not None else None) or None


def _validate_job_class(job_class: str | None) -> None:
    resolve_job_class(job_class)


def _validate_cron_if_enabled(enabled: bool, cron: str | None) -> None:
    if enabled:
        build_cron_trigger(cron)


def page_jobs(
    db: Session,
    *,
    search_text: str | None = None,
    page: int = 1,
    size: int = 10,
    sort: str | None = None,
) -> dict[str, Any]:
    stmt = select(SysJob)
    if search_text:
        stmt = stmt.where(
            or_(
                SysJob.name.like(f"%{search_text}%"),
                SysJob.job_class.like(f"%{search_text}%"),
                SysJob.job_key.like(f"%{search_text}%"),
            )
        )
    stmt = apply_sort_value(stmt, sort, JOB_SORT_COLUMNS, ("updateTime", "desc"))
    rows, total = paginate(db, stmt, page, size)
    return page_payload([job_to_dict(row) for row in rows], total, page, size)


def unregistered_jobs(db: Session) -> list[dict[str, Any]]:
    jobs = db.execute(select(SysJob)).scalars().all()
    keys = {j.job_key for j in jobs if j.job_key}
    classes = {j.job_class for j in jobs if j.job_class}
    result = []
    seen = set()
    for definition in JOB_DEFINITIONS.values():
        if (
            definition.cls is None
            or not definition.auto_register
            or definition.job_class in seen
        ):
            continue
        seen.add(definition.job_class)
        if definition.key in keys or definition.job_class in classes:
            continue
        result.append(definition.to_dict())
    return result


def import_jobs(
    db: Session, request: Request, payload: JobImportIn
) -> int:
    keys = payload.keys
    keys_list = [str(k) for k in keys] if isinstance(keys, list) else None
    count = auto_register_jobs(db, keys_list)
    actor_id, _ = request_actor(request)
    write_log(
        db,
        "定时任务-导入",
        f"导入定时任务 {count} 个",
        user_id=actor_id,
        request=request,
    )
    return count


def create_job(db: Session, request: Request, payload: JobCreateIn) -> None:
    name = str(payload.name or "").strip()
    if not name:
        raise BusinessException("任务名称不能为空")
    if db.execute(
        select(SysJob).where(SysJob.name == name)
    ).scalar_one_or_none():
        raise BusinessException("任务名称已存在")
    job_class = str(payload.job_class or "").strip()
    _validate_job_class(job_class)
    cron = _normalize_cron(payload.cron)
    enabled = bool(payload.enabled)
    _validate_cron_if_enabled(enabled, cron)
    job_data = payload.job_data
    actor_id, _ = request_actor(request)
    current = now()
    job = SysJob(
        id=uuid7(),
        name=name,
        cron=cron,
        enabled=enabled,
        job_class=job_class,
        job_key=None,
        job_data=json_dumps(job_data) if isinstance(job_data, dict) else None,
        extra_info=payload.extra_info,
        create_time=current,
        update_time=current,
        create_user=actor_id,
        update_user=actor_id,
    )
    db.add(job)
    db.flush()
    request.app.state.job_manager.sync_job(job)
    write_log(
        db,
        "定时任务-创建",
        f"创建任务「{job.name}」",
        user_id=actor_id,
        request=request,
        params=payload.model_dump(by_alias=True, exclude_unset=True),
    )


def update_job(db: Session, request: Request, payload: JobUpdateIn) -> None:
    job = _find_job(db, payload.id)
    fields_set = payload.model_fields_set
    name = (
        str(payload.name or "").strip()
        if "name" in fields_set
        else job.name
    )
    if not name:
        raise BusinessException("任务名称不能为空")
    exists = db.execute(
        select(SysJob).where(SysJob.name == name, SysJob.id != job.id)
    ).scalar_one_or_none()
    if exists:
        raise BusinessException("任务名称已存在")
    job_class = (
        str(payload.job_class or "").strip()
        if "job_class" in fields_set
        else job.job_class
    )
    _validate_job_class(job_class)
    cron = (
        _normalize_cron(payload.cron)
        if "cron" in fields_set
        else _normalize_cron(job.cron)
    )
    enabled = (
        bool(payload.enabled) if "enabled" in fields_set else bool(job.enabled)
    )
    _validate_cron_if_enabled(enabled, cron)
    job.name = name
    job.cron = cron
    job.enabled = enabled
    job.job_class = job_class
    if "job_data" in fields_set:
        job_data = payload.job_data
        job.job_data = (
            json_dumps(job_data) if isinstance(job_data, dict) else None
        )
    if "extra_info" in fields_set:
        job.extra_info = payload.extra_info
    actor_id, _ = request_actor(request)
    job.update_time = now()
    job.update_user = actor_id
    db.flush()
    request.app.state.job_manager.sync_job(job)
    write_log(
        db,
        "定时任务-更新",
        f"修改任务「{job.name}」",
        user_id=actor_id,
        request=request,
        params=payload.model_dump(by_alias=True, exclude_unset=True),
    )


def delete_job(db: Session, request: Request, payload: JobActionIn) -> None:
    job = _find_job(db, payload.id, "该任务已被删除，请勿重复操作")
    job_id = job.id
    job_name = job.name
    request.app.state.job_manager.remove_job(job_id)
    clean_job_logs_for_file(db, request.app.state.settings, job_id)
    db.delete(job)
    actor_id, _ = request_actor(request)
    write_log(
        db,
        "定时任务-删除",
        f"删除任务「{job_name}」",
        user_id=actor_id,
        request=request,
    )


def trigger_job(db: Session, request: Request, payload: JobActionIn) -> None:
    job = _find_job(db, payload.id, "任务不存在，可能已被删除")
    request.app.state.job_manager.trigger_manual(job.id)
    actor_id, _ = request_actor(request)
    write_log(
        db,
        "定时任务-执行一次",
        f"手动执行任务「{job.name}」",
        user_id=actor_id,
        request=request,
    )


def interrupt_job(db: Session, request: Request, payload: JobActionIn) -> None:
    job = _find_job(db, payload.id, "任务不存在，可能已被删除")
    if not request.app.state.job_manager.interrupt(job.id):
        raise BusinessException("当前没有正在执行的任务，或任务不支持中断")
    actor_id, _ = request_actor(request)
    write_log(
        db,
        "定时任务-取消执行",
        f"取消任务「{job.name}」",
        user_id=actor_id,
        request=request,
    )


def job_class_options() -> list[dict[str, Any]]:
    options = []
    seen = set()
    for definition in JOB_DEFINITIONS.values():
        if definition.cls is None or definition.job_class in seen:
            continue
        seen.add(definition.job_class)
        simple_name = definition.job_class.rsplit(".", 1)[-1]
        label = (
            f"{simple_name}（{definition.label}）"
            if definition.label
            else simple_name
        )
        options.append({"value": definition.job_class, "label": label, "data": None})
    options.sort(key=lambda item: item["value"])
    return options


def job_param_fields(db: Session, class_name: str | None) -> list[dict[str, Any]]:
    if not class_name:
        raise BusinessException("缺少请求的参数className")
    _, definition = resolve_job_class(class_name)
    return definition.params if definition is not None else []


def execute_record(
    db: Session,
    *,
    job_id: str | None = None,
    status: str | None = None,
    page: int = 1,
    size: int = 10,
    sort: str | None = None,
) -> dict[str, Any]:
    if not job_id:
        raise BusinessException("缺少请求的参数jobId")
    stmt = select(SysJobLog).where(SysJobLog.job_id == job_id)
    if status:
        stmt = stmt.where(SysJobLog.status == status)
    stmt = apply_sort_value(
        stmt, sort, JOB_LOG_SORT_COLUMNS, ("updateTime", "desc")
    )
    rows, total = paginate(db, stmt, page, size)
    content = []
    for row in rows:
        item = job_log_to_dict(row)
        job = db.get(SysJob, row.job_id)
        item["sysJob"] = job_to_dict(job) if job else None
        content.append(item)
    return page_payload(content, total, page, size)


def stat(db: Session, request: Request) -> dict[str, Any]:
    today_start = datetime.combine(now().date(), dt_time.min)
    jobs = db.execute(select(SysJob)).scalars().all()
    logs = db.execute(
        select(SysJobLog).where(SysJobLog.begin_time >= today_start)
    ).scalars().all()
    counts: dict[str, int] = {}
    for log in logs:
        status = log.status or ""
        counts[status] = counts.get(status, 0) + 1
    today_execute = sum(counts.values())
    today_fail = sum(counts.get(status, 0) for status in FAILURE_STATUSES)
    return {
        "jobCount": len(jobs),
        "enabledCount": sum(1 for j in jobs if bool(j.enabled)),
        "todayExecuteCount": today_execute,
        "todayFailCount": today_fail,
        "scheduler": request.app.state.job_manager.scheduler_info(),
    }


def log_size(settings) -> Any:
    return total_job_log_size(settings)


def job_log_size(db: Session, settings, job_id: str) -> Any:
    return job_log_size_of_job(db, settings, job_id)


def job_stat(db: Session, job_id: str) -> dict[str, Any]:
    rows = db.execute(
        select(SysJobLog)
        .where(SysJobLog.job_id == job_id)
        .order_by(SysJobLog.begin_time.desc(), SysJobLog.create_time.desc())
    ).scalars().all()
    keys = {
        "SUCCESS": "successCount",
        "PARTIAL": "partialCount",
        "SKIPPED": "skipCount",
        "FAILED": "failCount",
        "EXCEPTION": "exceptionCount",
        "CANCELLED": "cancelledCount",
        "RUNNING": "runningCount",
    }
    counts: dict[str, int] = {}
    for row in rows:
        if row.status:
            counts[row.status] = counts.get(row.status, 0) + 1
    result: dict[str, Any] = {"recordCount": len(rows)}
    for status, field_name in keys.items():
        result[field_name] = counts.get(status, 0)
    latest = rows[0] if rows else None
    result.update(
        {
            "lastBeginTime": fmt_dt(latest.begin_time) if latest else None,
            "lastEndTime": fmt_dt(latest.end_time) if latest else None,
            "lastStatus": latest.status if latest else None,
            "lastResult": latest.result if latest else None,
            "lastRunTime": latest.job_run_time if latest else None,
        }
    )
    return result


def get_job(db: Session, job_id: str) -> dict[str, Any]:
    job = _find_job(db, job_id, "任务不存在，可能已被删除")
    return job_to_dict(job)
