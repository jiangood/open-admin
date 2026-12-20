from __future__ import annotations

from typing import Any

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.audit import request_actor, write_log
from ..core.files import (
    delete_by_ids,
    delete_by_object_name,
    direct_upload_complete,
    direct_upload_multipart_abort,
    direct_upload_multipart_complete,
    direct_upload_part_url,
    direct_upload_prepare,
    find_by_object_name,
    folder_tree,
)
from ..core.utils import fmt_dt, format_size, parse_range
from ..core.web import apply_sort_value, page_payload, paginate
from ..models import SysFile
from ..schemas.file import (
    DirectUploadCompleteIn,
    DirectUploadMultipartAbortIn,
    DirectUploadMultipartCompleteIn,
    DirectUploadPartUrlIn,
    DirectUploadPrepareIn,
    FileDeleteIn,
    FileVO,
)
from .user import user_names_map

FILE_SORT_COLUMNS = {
    "updateTime": SysFile.update_time,
    "createTime": SysFile.create_time,
    "size": SysFile.size,
    "originName": SysFile.origin_name,
}


def file_vo(
    db: Session,
    file: SysFile,
    user_names: dict[str, str] | None = None,
) -> FileVO:
    if user_names is None:
        user_names = user_names_map(db)
    return FileVO(
        id=file.id,
        create_time=fmt_dt(file.create_time),
        create_user=file.create_user,
        update_time=fmt_dt(file.update_time),
        update_user=file.update_user,
        origin_name=file.origin_name,
        object_name=file.object_name,
        suffix=file.suffix,
        size=file.size,
        mime_type=file.mime_type,
        type=file.type,
        status=file.status,
        title=file.title,
        description=file.description,
        hash=file.hash,
        orig_url=file.orig_url,
        join_table=file.join_table,
        join_id=file.join_id,
        extra1=file.extra1,
        extra2=file.extra2,
        extra3=file.extra3,
        name=file.origin_name,
        size_info=format_size(file.size),
        content_type=file.mime_type,
        create_user_label=(
            user_names.get(file.create_user) if file.create_user else None
        ),
    )


def page_files(
    db: Session,
    *,
    date_range: str | None = None,
    origin_name: str | None = None,
    object_name: str | None = None,
    folder: str | None = None,
    status: str | None = None,
    file_type: str | None = None,
    page: int = 1,
    size: int = 10,
    sort: str | None = None,
) -> dict[str, Any]:
    stmt = select(SysFile)
    if date_range:
        start, end = parse_range(date_range)
        if start is not None:
            stmt = stmt.where(SysFile.create_time >= start)
        if end is not None:
            stmt = stmt.where(SysFile.create_time <= end)
    if origin_name:
        stmt = stmt.where(SysFile.origin_name.like(f"%{origin_name}%"))
    if object_name:
        stmt = stmt.where(SysFile.object_name.like(f"%{object_name}%"))
    if folder:
        stmt = stmt.where(SysFile.object_name.like(f"{folder.rstrip('/')}/%"))
    if status:
        stmt = stmt.where(SysFile.status == status)
    if file_type:
        stmt = stmt.where(SysFile.type == file_type)
    stmt = apply_sort_value(
        stmt, sort, FILE_SORT_COLUMNS, ("updateTime", "desc")
    )
    rows, total = paginate(db, stmt, page, size)
    names = user_names_map(db)
    content = [file_vo(db, row, names) for row in rows]
    return page_payload(content, total, page, size)


def get_detail(db: Session, object_name: str | None) -> FileVO | None:
    row = find_by_object_name(db, object_name or "")
    if row is None:
        return None
    return file_vo(db, row, user_names_map(db))


def delete_file(
    db: Session, request: Request, payload: FileDeleteIn
) -> None:
    object_name = payload.value
    if object_name:
        delete_by_object_name(db, request.app.state.settings, str(object_name))
    actor_id, _ = request_actor(request)
    write_log(
        db,
        "文件-删除",
        f"删除文件「{object_name}」",
        user_id=actor_id,
        request=request,
    )


def delete_files_batch(
    db: Session, request: Request, ids: list[Any]
) -> int:
    count = delete_by_ids(
        db, request.app.state.settings, [str(i) for i in ids]
    )
    actor_id, _ = request_actor(request)
    write_log(
        db,
        "文件-批量删除",
        f"批量删除文件 {count} 个",
        user_id=actor_id,
        request=request,
    )
    return count


def prepare_direct_upload(
    db: Session, request: Request, payload: DirectUploadPrepareIn
) -> dict[str, Any]:
    return direct_upload_prepare(
        db,
        request.app.state.settings,
        payload.origin_name,
        payload.size,
        payload.is_public,
        payload.content_type,
        request.state.user.id,
    )


def complete_direct_upload(
    db: Session, request: Request, payload: DirectUploadCompleteIn
) -> dict[str, Any]:
    return direct_upload_complete(
        db,
        request.app.state.settings,
        payload.object_name,
        request.state.user.id,
    )


def direct_upload_part(
    db: Session, request: Request, payload: DirectUploadPartUrlIn
) -> dict[str, Any]:
    return direct_upload_part_url(
        db,
        request.app.state.settings,
        payload.object_name,
        payload.upload_id,
        payload.part_number,
        request.state.user.id,
    )


def complete_direct_multipart(
    db: Session, request: Request, payload: DirectUploadMultipartCompleteIn
) -> dict[str, Any]:
    return direct_upload_multipart_complete(
        db,
        request.app.state.settings,
        payload.object_name,
        payload.upload_id,
        payload.parts,
        request.state.user.id,
    )


def abort_direct_multipart(
    db: Session, request: Request, payload: DirectUploadMultipartAbortIn
) -> None:
    direct_upload_multipart_abort(
        db,
        request.app.state.settings,
        payload.object_name,
        payload.upload_id,
        request.state.user.id,
    )


def folder_tree_view(db: Session) -> list[dict[str, Any]]:
    return folder_tree(db)
