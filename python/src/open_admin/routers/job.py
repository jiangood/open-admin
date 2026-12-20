from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ..core.response import ok
from ..core.security import get_current_user, require_perm
from ..core.web import page_params, qs
from ..database import DbSession
from ..schemas.job import (
    JobActionIn,
    JobCreateIn,
    JobImportIn,
    JobUpdateIn,
)
from ..services import job as job_service

router = APIRouter(prefix="/job", dependencies=[Depends(get_current_user)])


@router.get("/page")
def page(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("job:read")),
):
    page_no, size = page_params(request)
    result = job_service.page_jobs(
        db,
        search_text=(qs(request, "searchText") or "").strip(),
        page=page_no,
        size=size,
        sort=qs(request, "sort"),
    )
    return ok(result)


@router.get("/unregistered")
def unregistered(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("job:read")),
):
    return ok(job_service.unregistered_jobs(db))


@router.post("/import")
def import_jobs(
    request: Request,
    db: DbSession,
    payload: JobImportIn,
    _user=Depends(require_perm("job:create")),
):
    count = job_service.import_jobs(db, request, payload)
    return ok({"count": count}, msg=f"成功导入 {count} 个任务")


@router.post("/create")
def create(
    request: Request,
    db: DbSession,
    payload: JobCreateIn,
    _user=Depends(require_perm("job:create")),
):
    job_service.create_job(db, request, payload)
    return ok(msg="创建成功")


@router.post("/update")
def update(
    request: Request,
    db: DbSession,
    payload: JobUpdateIn,
    _user=Depends(require_perm("job:update")),
):
    job_service.update_job(db, request, payload)
    return ok(msg="更新成功")


@router.post("/delete")
def delete(
    request: Request,
    db: DbSession,
    payload: JobActionIn,
    _user=Depends(require_perm("job:delete")),
):
    job_service.delete_job(db, request, payload)
    return ok(msg="删除成功")


@router.post("/trigger-job")
def trigger_job(
    request: Request,
    db: DbSession,
    payload: JobActionIn,
    _user=Depends(require_perm("job:trigger")),
):
    job_service.trigger_job(db, request, payload)
    return ok(msg="执行一次命令已发送")


@router.post("/interrupt")
def interrupt(
    request: Request,
    db: DbSession,
    payload: JobActionIn,
    _user=Depends(require_perm("job:trigger")),
):
    job_service.interrupt_job(db, request, payload)
    return ok(msg="已发送取消请求")


@router.get("/job-class-options")
def job_class_options():
    return ok(job_service.job_class_options())


@router.post("/get-job-param-fields")
def get_job_param_fields(
    request: Request,
    db: DbSession,
):
    return ok(
        job_service.job_param_fields(db, request.query_params.get("className"))
    )


@router.get("/execute-record")
def execute_record(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("job:read")),
):
    page_no, size = page_params(request)
    result = job_service.execute_record(
        db,
        job_id=request.query_params.get("jobId"),
        status=(qs(request, "status") or "").strip(),
        page=page_no,
        size=size,
        sort=qs(request, "sort"),
    )
    return ok(result)


@router.get("/stat")
def stat(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("job:read")),
):
    return ok(job_service.stat(db, request))


@router.get("/log-size")
def log_size(
    request: Request,
    _user=Depends(require_perm("job:read")),
):
    return ok(job_service.log_size(request.app.state.settings))


@router.get("/{job_id}/log-size")
def job_log_size_view(
    request: Request,
    job_id: str,
    db: DbSession,
    _user=Depends(require_perm("job:read")),
):
    return ok(
        job_service.job_log_size(db, request.app.state.settings, job_id)
    )


@router.get("/{job_id}/stat")
def job_exec_stat(
    request: Request,
    job_id: str,
    db: DbSession,
    _user=Depends(require_perm("job:read")),
):
    return ok(job_service.job_stat(db, job_id))


@router.get("/{job_id}")
def detail(
    job_id: str,
    db: DbSession,
    _user=Depends(require_perm("job:read")),
):
    return ok(job_service.get_job(db, job_id))
