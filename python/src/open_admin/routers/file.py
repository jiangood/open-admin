from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, Response, StreamingResponse
from sqlalchemy import select

from ..config import API_PREFIX
from ..core.audit import request_actor, write_log
from ..core.files import (
    PREVIEW_SUFFIXES,
    delete_by_ids,
    delete_by_object_name,
    direct_upload_complete as complete_direct_upload,
    direct_upload_multipart_abort as abort_direct_multipart,
    direct_upload_multipart_complete as complete_direct_multipart,
    direct_upload_part_url as presign_direct_part,
    direct_upload_prepare as prepare_direct_upload,
    exists_physical,
    find_by_object_name,
    folder_tree,
    mime_of,
    open_s3_stream,
    physical_path,
    storage_type,
    thumb_key_of,
    upload_file,
    upload_image,
)
from ..core.response import BusinessException, ok
from ..core.security import get_current_user, require_perm
from ..core.serializers import file_dict, user_names_map
from ..core.utils import as_bool, parse_range
from ..core.web import (
    apply_sort,
    page_params,
    page_payload,
    paginate,
    q_not_blank,
    qbool,
    read_json,
    read_json_list,
)
from ..database import DbSession
from ..models import SysFile

router = APIRouter(prefix="/sys-file", dependencies=[Depends(get_current_user)])

preview_router = APIRouter()


def _preview_location(request: Request, object_name: str) -> str:
    return f"{API_PREFIX}/file/{object_name}"


UPLOAD_READ_CHUNK = 1024 * 1024


async def _read_upload_limited(upload: UploadFile, max_bytes: int) -> bytes:
    declared_size = getattr(upload, "size", None)
    if declared_size is not None and declared_size > max_bytes:
        raise BusinessException("上传文件过大，请压缩后再试")
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(UPLOAD_READ_CHUNK)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise BusinessException("上传文件过大，请压缩后再试")
        chunks.append(chunk)
    return b"".join(chunks)


def _iter_s3_body(body, chunk_size: int = 64 * 1024):
    try:
        while True:
            chunk = body.read(chunk_size)
            if not chunk:
                break
            yield chunk
    finally:
        try:
            body.close()
        except Exception:
            pass


def _normalize_range_header(range_text: str | None, total_size: int | None) -> str | None:
    if not range_text:
        return None
    text = str(range_text).strip()
    if not text.lower().startswith("bytes="):
        return None
    spec = text[6:].strip()
    if not spec or "," in spec or "-" not in spec:
        return None
    start_text, end_text = spec.split("-", 1)
    start_text = start_text.strip()
    end_text = end_text.strip()
    try:
        if start_text == "":
            suffix = int(end_text)
            if suffix <= 0:
                return None
            if total_size is not None and total_size > 0:
                start = max(0, total_size - suffix)
                return f"bytes={start}-{total_size - 1}"
            return f"bytes=-{suffix}"
        start = int(start_text)
        if start < 0:
            return None
        if end_text == "":
            if total_size is not None and total_size > 0 and start >= total_size:
                return None
            return f"bytes={start}-"
        end = int(end_text)
        if end < start:
            return None
        if total_size is not None and total_size > 0:
            if start >= total_size:
                return None
            end = min(end, total_size - 1)
        return f"bytes={start}-{end}"
    except ValueError:
        return None


@router.get("/page")
def page(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-file:read")),
):
    stmt = select(SysFile)
    date_range = q_not_blank(request, "dateRange")
    if date_range:
        start, end = parse_range(date_range)
        if start is not None:
            stmt = stmt.where(SysFile.create_time >= start)
        if end is not None:
            stmt = stmt.where(SysFile.create_time <= end)
    origin_name = q_not_blank(request, "originName")
    if origin_name:
        stmt = stmt.where(SysFile.origin_name.like(f"%{origin_name}%"))
    object_name = q_not_blank(request, "objectName")
    if object_name:
        stmt = stmt.where(SysFile.object_name.like(f"%{object_name}%"))
    folder = q_not_blank(request, "folder")
    if folder:
        stmt = stmt.where(SysFile.object_name.like(f"{folder.rstrip('/')}/%"))
    status = q_not_blank(request, "status")
    if status:
        stmt = stmt.where(SysFile.status == status)
    file_type = q_not_blank(request, "type")
    if file_type:
        stmt = stmt.where(SysFile.type == file_type)
    stmt = apply_sort(
        stmt,
        request,
        {
            "updateTime": SysFile.update_time,
            "createTime": SysFile.create_time,
            "size": SysFile.size,
            "originName": SysFile.origin_name,
        },
        ("updateTime", "desc"),
    )
    page_no, size = page_params(request)
    rows, total = paginate(db, stmt, page_no, size)
    names = user_names_map(db)
    content = [file_dict(db, row, names) for row in rows]
    return ok(page_payload(content, total, page_no, size))


@router.get("/folder-tree")
def folder_tree_view(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-file:read")),
):
    return ok(folder_tree(db))


@router.post("/upload")
async def upload(
    request: Request,
    db: DbSession,
    file: UploadFile = File(...),
    isPublic: str = Form("true"),
):
    settings = request.app.state.settings
    max_bytes = settings.max_upload_mb * 1024 * 1024
    data = await _read_upload_limited(file, max_bytes)
    row = upload_file(
        db,
        settings,
        file.filename,
        data,
        is_public=as_bool(isPublic, True),
        create_user=request.state.user.id,
    )
    return ok(
        {"objectName": row.object_name, "name": row.origin_name},
        location=_preview_location(request, row.object_name),
    )


@router.post("/upload-image")
async def upload_image_view(
    request: Request,
    db: DbSession,
    file: UploadFile = File(...),
    thumb: UploadFile | None = File(None),
    isPublic: str = Form("true"),
):
    settings = request.app.state.settings
    max_bytes = settings.max_upload_mb * 1024 * 1024
    data = await _read_upload_limited(file, max_bytes)
    if thumb is not None:
        thumb_data = await _read_upload_limited(thumb, max_bytes)
        thumb_name = thumb.filename
    else:
        thumb_data = data
        thumb_name = file.filename
    row = upload_image(
        db,
        settings,
        file.filename,
        data,
        thumb_name,
        thumb_data,
        is_public=as_bool(isPublic, True),
        create_user=request.state.user.id,
    )
    return ok(
        {
            "objectName": row.object_name,
            "thumbObjectName": thumb_key_of(row.object_name),
            "name": row.origin_name,
        },
        location=_preview_location(request, row.object_name),
    )


@router.get("/download/{object_name:path}")
def download(
    request: Request,
    object_name: str,
    db: DbSession,
):
    object_name = object_name.lstrip("/")
    if not object_name.startswith("public/"):
        get_current_user(request, db)
    row = find_by_object_name(db, object_name)
    if row is None:
        return Response(status_code=404)
    settings = request.app.state.settings
    mime = mime_of(row.origin_name, (row.suffix or "").lower())
    if storage_type(settings) == "S3":
        if not exists_physical(settings, row.object_name):
            return Response(status_code=404)
        filename = quote(row.origin_name or row.object_name, safe="")
        stream = open_s3_stream(settings, row.object_name)
        response_headers = {
            "Content-Disposition": f"attachment; filename*=UTF-8''{filename}",
            "X-Content-Type-Options": "nosniff",
        }
        if stream.get("content_length") is not None:
            response_headers["Content-Length"] = str(stream["content_length"])
        return StreamingResponse(
            _iter_s3_body(stream["body"]),
            media_type=mime,
            headers=response_headers,
        )
    path = physical_path(settings, row.object_name)
    if not path.exists():
        return Response(status_code=404)
    return FileResponse(
        path,
        media_type=mime,
        filename=row.origin_name or row.object_name,
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.get("/detail")
def detail(request: Request, db: DbSession):
    row = find_by_object_name(db, request.query_params.get("objectName") or "")
    return ok(file_dict(db, row, user_names_map(db)) if row else None)


@router.post("/delete")
async def delete_file(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-file:delete")),
):
    payload = await read_json(request)
    object_name = payload.get("value")
    if object_name:
        delete_by_object_name(db, request.app.state.settings, str(object_name))
    actor_id, _ = request_actor(request)
    write_log(db, "文件-删除", f"删除文件「{object_name}」", user_id=actor_id, request=request)
    return ok(msg="删除成功")


@router.post("/delete-batch")
async def delete_batch(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("sys-file:delete")),
):
    ids = await read_json_list(request)
    count = delete_by_ids(db, request.app.state.settings, [str(i) for i in ids])
    actor_id, _ = request_actor(request)
    write_log(db, "文件-批量删除", f"批量删除文件 {count} 个", user_id=actor_id, request=request)
    return ok(count)


@router.post("/direct-upload/prepare")
async def direct_upload_prepare_endpoint(
    request: Request,
    db: DbSession,
):
    payload = await read_json(request)
    info = prepare_direct_upload(
        db,
        request.app.state.settings,
        payload.get("originName"),
        int(payload["size"]) if payload.get("size") is not None else None,
        payload.get("isPublic"),
        payload.get("contentType"),
        request.state.user.id,
    )
    if info.get("location"):
        return ok(info, location=info["location"])
    return ok(info)


@router.post("/direct-upload/complete")
async def direct_upload_complete_endpoint(
    request: Request,
    db: DbSession,
):
    payload = await read_json(request)
    info = complete_direct_upload(
        db, request.app.state.settings, payload.get("objectName"), request.state.user.id
    )
    return ok(
        {"objectName": info["objectName"], "name": info["name"]},
        location=info["location"],
    )


@router.post("/direct-upload/multipart/part-url")
async def direct_upload_part_endpoint(
    request: Request,
    db: DbSession,
):
    payload = await read_json(request)
    part_number = int(payload.get("partNumber") or 0)
    info = presign_direct_part(
        db,
        request.app.state.settings,
        payload.get("objectName"),
        payload.get("uploadId"),
        part_number,
        request.state.user.id,
    )
    return ok(info)


@router.post("/direct-upload/multipart/complete")
async def direct_upload_multipart_complete_endpoint(
    request: Request,
    db: DbSession,
):
    payload = await read_json(request)
    info = complete_direct_multipart(
        db,
        request.app.state.settings,
        payload.get("objectName"),
        payload.get("uploadId"),
        payload.get("parts"),
        request.state.user.id,
    )
    return ok(
        {"objectName": info["objectName"], "name": info["name"]},
        location=info["location"],
    )


@router.post("/direct-upload/multipart/abort")
async def direct_upload_multipart_abort_endpoint(
    request: Request,
    db: DbSession,
):
    payload = await read_json(request)
    abort_direct_multipart(
        db,
        request.app.state.settings,
        payload.get("objectName"),
        payload.get("uploadId"),
        request.state.user.id,
    )
    return ok()


@preview_router.get("/file/{object_name:path}")
def preview(
    request: Request,
    object_name: str,
    db: DbSession,
):
    object_name = object_name.lstrip("/")
    if not object_name.startswith("public/"):
        get_current_user(request, db)
    row = find_by_object_name(db, object_name)
    if row is None:
        return Response(status_code=404)
    suffix = (row.suffix or "").lower()
    if suffix not in PREVIEW_SUFFIXES:
        return Response(status_code=400)
    settings = request.app.state.settings
    stream_name = row.object_name
    if qbool(request, "thumb"):
        thumb_name = thumb_key_of(row.object_name)
        if exists_physical(settings, thumb_name):
            stream_name = thumb_name
    if not exists_physical(settings, stream_name):
        return Response(status_code=404)
    mime = mime_of(row.origin_name, suffix)
    filename = quote(row.origin_name or stream_name, safe="")
    headers = {
        "Content-Disposition": f"inline; filename*=UTF-8''{filename}",
        "Accept-Ranges": "bytes",
        "X-Content-Type-Options": "nosniff",
    }
    if storage_type(settings) == "S3":
        range_header = _normalize_range_header(
            request.headers.get("range"), int(row.size) if row.size is not None else None
        )
        if range_header:
            try:
                stream = open_s3_stream(settings, stream_name, range_header)
            except Exception:
                range_header = None
                stream = open_s3_stream(settings, stream_name)
        else:
            stream = open_s3_stream(settings, stream_name)
        response_headers = dict(headers)
        status_code = 200
        if range_header and stream.get("content_range"):
            status_code = 206
            response_headers["Content-Range"] = str(stream["content_range"])
        if stream.get("content_length") is not None:
            response_headers["Content-Length"] = str(stream["content_length"])
        return StreamingResponse(
            _iter_s3_body(stream["body"]),
            status_code=status_code,
            media_type=mime,
            headers=response_headers,
        )
    return FileResponse(physical_path(settings, stream_name), media_type=mime, headers=headers)
