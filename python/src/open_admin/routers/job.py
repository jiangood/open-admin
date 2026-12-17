from __future__ import annotations

from datetime import datetime, time as dt_time
from typing import Any

from fastapi import APIRouter, Depends, Request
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
from ..core.response import BusinessException, err, ok
from ..core.security import get_current_user, require_perm
from ..core.utils import json_dumps, now
from ..core.web import apply_sort, page_params, page_payload, paginate, qs, read_json
from ..database import DbSession
from ..models import SysJob, SysJobLog, uuid7

router = APIRouter(prefix="/job", dependencies=[Depends(get_current_user)])


def _find_job(db: Session, job_id: str | None, message: str = "任务不存在") -> SysJob:
    job = db.get(SysJob, job_id) if job_id else None
    if job is None:
        raise BusinessException(message)
    return job


@router.get("/page")
def page(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("job:read")),
):
    stmt = select(SysJob)
    search_text = (qs(request, "searchText") or "").strip()
    if search_text:
        stmt = stmt.where(
            or_(
                SysJob.name.like(f"%{search_text}%"),
                SysJob.job_class.like(f"%{search_text}%"),
                SysJob.job_key.like(f"%{search_text}%"),
            )
        )
    stmt = apply_sort(
        stmt,
        request,
        {
            "name": SysJob.name,
            "enabled": SysJob.enabled,
            "jobClass": SysJob.job_class,
            "createTime": SysJob.create_time,
            "updateTime": SysJob.update_time,
        },
        ("updateTime", "desc"),
    )
    page_no, size = page_params(request)
    rows, total = paginate(db, stmt, page_no, size)
    return ok(page_payload([job_to_dict(row) for row in rows], total, page_no, size))


@router.get("/unregistered")
def unregistered(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("job:read")),
):
    jobs = db.execute(select(SysJob)).scalars().all()
    keys = {j.job_key for j in jobs if j.job_key}
    classes = {j.job_class for j in jobs if j.job_class}
    result = []
    seen = set()
    for definition in JOB_DEFINITIONS.values():
        if definition.cls is None or not definition.auto_register or definition.job_class in seen:
            continue
        seen.add(definition.job_class)
        if definition.key in keys or definition.job_class in classes:
            continue
        result.append(definition.to_dict())
    return ok(result)


@router.post("/import")
async def import_jobs(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("job:create")),
):
    payload = await read_json(request)
    keys = payload.get("keys")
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
    return ok({"count": count}, msg=f"成功导入 {count} 个任务")


def _validate_job_class(job_class: str | None) -> None:
    resolve_job_class(job_class)


def _validate_cron_if_enabled(enabled: bool, cron: str | None) -> None:
    if enabled:
        build_cron_trigger(cron)


@router.post("/create")
async def create(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("job:create")),
):
    payload = await read_json(request)
    name = str(payload.get("name") or "").strip()
    if not name:
        raise BusinessException("任务名称不能为空")
    if db.execute(select(SysJob).where(SysJob.name == name)).scalar_one_or_none():
        raise BusinessException("任务名称已存在")
    job_class = str(payload.get("jobClass") or "").strip()
    _validate_job_class(job_class)
    cron = (str(payload.get("cron")).strip() if payload.get("cron") is not None else None) or None
    enabled = bool(payload.get("enabled", False))
    _validate_cron_if_enabled(enabled, cron)
    job_data = payload.get("jobData")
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
        extra_info=payload.get("extraInfo"),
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
        params=payload,
    )
    return ok(msg="创建成功")


@router.post("/update")
async def update(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("job:update")),
):
    payload = await read_json(request)
    job = _find_job(db, payload.get("id"))
    name = str(payload.get("name", job.name) or "").strip()
    if not name:
        raise BusinessException("任务名称不能为空")
    exists = db.execute(
        select(SysJob).where(SysJob.name == name, SysJob.id != job.id)
    ).scalar_one_or_none()
    if exists:
        raise BusinessException("任务名称已存在")
    job_class = str(payload.get("jobClass", job.job_class) or "").strip()
    _validate_job_class(job_class)
    cron = payload.get("cron", job.cron)
    cron = (str(cron).strip() if cron is not None else None) or None
    enabled = bool(payload.get("enabled", job.enabled))
    _validate_cron_if_enabled(enabled, cron)
    job.name = name
    job.cron = cron
    job.enabled = enabled
    job.job_class = job_class
    if "jobData" in payload:
        job_data = payload.get("jobData")
        job.job_data = json_dumps(job_data) if isinstance(job_data, dict) else None
    if "extraInfo" in payload:
        job.extra_info = payload.get("extraInfo")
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
        params=payload,
    )
    return ok(msg="更新成功")


@router.post("/delete")
async def delete(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("job:delete")),
):
    payload = await read_json(request)
    job = _find_job(db, payload.get("id"), "该任务已被删除，请勿重复操作")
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
    return ok(msg="删除成功")


@router.post("/trigger-job")
async def trigger_job(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("job:trigger")),
):
    payload = await read_json(request)
    job = _find_job(db, payload.get("id"), "任务不存在，可能已被删除")
    request.app.state.job_manager.trigger_manual(job.id)
    actor_id, _ = request_actor(request)
    write_log(
        db,
        "定时任务-执行一次",
        f"手动执行任务「{job.name}」",
        user_id=actor_id,
        request=request,
    )
    return ok(msg="执行一次命令已发送")


@router.post("/interrupt")
async def interrupt(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("job:trigger")),
):
    payload = await read_json(request)
    job = _find_job(db, payload.get("id"), "任务不存在，可能已被删除")
    if not request.app.state.job_manager.interrupt(job.id):
        return err("当前没有正在执行的任务，或任务不支持中断")
    actor_id, _ = request_actor(request)
    write_log(
        db,
        "定时任务-取消执行",
        f"取消任务「{job.name}」",
        user_id=actor_id,
        request=request,
    )
    return ok(msg="已发送取消请求")


@router.get("/job-class-options")
def job_class_options():
    options = []
    seen = set()
    for definition in JOB_DEFINITIONS.values():
        if definition.cls is None or definition.job_class in seen:
            continue
        seen.add(definition.job_class)
        simple_name = definition.job_class.rsplit(".", 1)[-1]
        label = f"{simple_name}（{definition.label}）" if definition.label else simple_name
        options.append({"value": definition.job_class, "label": label})
    options.sort(key=lambda item: item["value"])
    return ok(options)


@router.post("/get-job-param-fields")
async def get_job_param_fields(
    request: Request,
    db: DbSession,
):
    await read_json(request)
    class_name = request.query_params.get("className")
    if not class_name:
        raise BusinessException("缺少请求的参数className")
    _, definition = resolve_job_class(class_name)
    return ok(definition.params if definition is not None else [])


@router.get("/execute-record")
def execute_record(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("job:read")),
):
    job_id = request.query_params.get("jobId")
    if not job_id:
        raise BusinessException("缺少请求的参数jobId")
    stmt = select(SysJobLog).where(SysJobLog.job_id == job_id)
    status = (qs(request, "status") or "").strip()
    if status:
        stmt = stmt.where(SysJobLog.status == status)
    stmt = apply_sort(
        stmt,
        request,
        {
            "updateTime": SysJobLog.update_time,
            "createTime": SysJobLog.create_time,
            "beginTime": SysJobLog.begin_time,
            "endTime": SysJobLog.end_time,
            "status": SysJobLog.status,
        },
        ("updateTime", "desc"),
    )
    page_no, size = page_params(request)
    rows, total = paginate(db, stmt, page_no, size)
    content = []
    for row in rows:
        item = job_log_to_dict(row)
        job = db.get(SysJob, row.job_id)
        item["sysJob"] = job_to_dict(job) if job else None
        content.append(item)
    return ok(page_payload(content, total, page_no, size))


@router.get("/stat")
def stat(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("job:read")),
):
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
    return ok(
        {
            "jobCount": len(jobs),
            "enabledCount": sum(1 for j in jobs if bool(j.enabled)),
            "todayExecuteCount": today_execute,
            "todayFailCount": today_fail,
            "scheduler": request.app.state.job_manager.scheduler_info(),
        }
    )


@router.get("/log-size")
def log_size(
    request: Request,
    _user=Depends(require_perm("job:read")),
):
    return ok(total_job_log_size(request.app.state.settings))


@router.get("/{job_id}/log-size")
def job_log_size_view(
    request: Request,
    job_id: str,
    db: DbSession,
    _user=Depends(require_perm("job:read")),
):
    return ok(job_log_size_of_job(db, request.app.state.settings, job_id))


@router.get("/{job_id}/stat")
def job_exec_stat(
    request: Request,
    job_id: str,
    db: DbSession,
    _user=Depends(require_perm("job:read")),
):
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
    from ..core.utils import fmt_dt

    result.update(
        {
            "lastBeginTime": fmt_dt(latest.begin_time) if latest else None,
            "lastEndTime": fmt_dt(latest.end_time) if latest else None,
            "lastStatus": latest.status if latest else None,
            "lastResult": latest.result if latest else None,
            "lastRunTime": latest.job_run_time if latest else None,
        }
    )
    return ok(result)


@router.get("/{job_id}")
def detail(
    job_id: str,
    db: DbSession,
    _user=Depends(require_perm("job:read")),
):
    job = _find_job(db, job_id, "任务不存在，可能已被删除")
    return ok(job_to_dict(job))
