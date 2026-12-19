from __future__ import annotations

import mimetypes
import os
import re
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import SysFile, uuid7
from .response import BusinessException
from .utils import now

BLOCKED_SUFFIXES = {
    "exe", "dll", "bat", "com", "msi", "scr", "pif", "reg", "vbs", "sh", "js",
}
PREVIEW_SUFFIXES = {"jpg", "jpeg", "png", "gif", "webp", "pdf", "mp4", "avi", "mov"}
IMAGE_SUFFIXES = {"jpg", "jpeg", "png", "gif", "webp", "bmp", "svg"}
HTML_FILE_RE = re.compile(r"file/([A-Za-z0-9_.\-/]+)")


def thumb_key_of(object_name: str) -> str:
    idx = object_name.rfind(".")
    if idx < 0:
        return object_name + ".thumb"
    return object_name[:idx] + ".thumb" + object_name[idx:]


def _validate_suffix(original: str | None, settings) -> str:
    suffix = ""
    if original and "." in original:
        suffix = original.rsplit(".", 1)[1]
    suffix = suffix.strip().lower()
    if not suffix:
        raise BusinessException("解析后缀失败")
    if suffix in BLOCKED_SUFFIXES:
        raise BusinessException(f"文件类型{suffix}不允许上传")
    allowed = settings.allowed_upload_exts
    if suffix not in allowed:
        raise BusinessException(f"文件格式{suffix}不允许上传")
    return suffix


def _mime_of(original: str | None, suffix: str) -> str:
    if original:
        mime, _ = mimetypes.guess_type(original)
        if mime:
            return mime
    mime, _ = mimetypes.guess_type("x." + suffix)
    return mime or "application/octet-stream"


def mime_of(original: str | None, suffix: str) -> str:
    return _mime_of(original, suffix)


def _gen_object_name(suffix: str, is_public: bool, image: bool = False) -> str:
    prefix = "public" if is_public else "private"
    yyyymm = now().strftime("%Y%m")
    if image:
        return f"{prefix}/img/{yyyymm}/{uuid7()}.{suffix}"
    return f"{prefix}/{yyyymm}/{uuid7()}.{suffix}"


def physical_path(settings, object_name: str) -> Path:
    root = settings.upload_dir.resolve()
    path = (root / object_name).resolve()
    if not str(path).startswith(str(root) + os.sep) and path != root:
        raise BusinessException("非法文件路径")
    return path


def storage_type(settings) -> str:
    return (getattr(settings, "file_store_type", "LOCAL") or "LOCAL").strip().upper()


def _is_s3(settings) -> bool:
    return storage_type(settings) == "S3"


def _s3_bucket(settings) -> str:
    bucket = (getattr(settings, "s3_bucket", None) or "").strip()
    if not bucket:
        raise BusinessException("未配置 S3 bucket（SYS_FILE_S3_BUCKET_NAME）")
    return bucket


def _create_s3_client(
    endpoint: str | None,
    region: str,
    access_key: str | None,
    secret_key: str | None,
    path_style: bool,
):
    try:
        import boto3
        from botocore.config import Config
    except Exception as exc:
        raise BusinessException("S3 文件存储需要安装 boto3") from exc
    kwargs = {
        "service_name": "s3",
        "endpoint_url": endpoint or None,
        "region_name": region or "us-east-1",
        "aws_access_key_id": access_key or None,
        "aws_secret_access_key": secret_key or None,
        "config": Config(
            s3={"addressing_style": "path" if path_style else "virtual"}
        ),
    }
    return boto3.client(**kwargs)


@lru_cache(maxsize=8)
def _cached_s3_client(
    endpoint: str | None,
    region: str,
    access_key: str | None,
    secret_key: str | None,
    path_style: bool,
):
    return _create_s3_client(endpoint, region, access_key, secret_key, path_style)


def _s3_client(settings):
    return _cached_s3_client(
        getattr(settings, "s3_endpoint", None) or None,
        getattr(settings, "s3_region", "us-east-1") or "us-east-1",
        getattr(settings, "s3_access_key", None) or None,
        getattr(settings, "s3_secret_key", None) or None,
        bool(getattr(settings, "s3_path_style", True)),
    )


def save_physical(settings, object_name: str, data: bytes) -> None:
    if _is_s3(settings):
        _s3_client(settings).put_object(Bucket=_s3_bucket(settings), Key=object_name, Body=data)
        return
    path = physical_path(settings, object_name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def delete_physical(settings, object_name: str) -> None:
    try:
        if _is_s3(settings):
            _s3_client(settings).delete_object(Bucket=_s3_bucket(settings), Key=object_name)
            return
        path = physical_path(settings, object_name)
        if path.exists():
            path.unlink()
    except Exception:
        pass


def exists_physical(settings, object_name: str) -> bool:
    try:
        if _is_s3(settings):
            _s3_client(settings).head_object(Bucket=_s3_bucket(settings), Key=object_name)
            return True
        return physical_path(settings, object_name).exists()
    except Exception:
        return False


def read_physical(settings, object_name: str) -> bytes:
    if _is_s3(settings):
        response = _s3_client(settings).get_object(Bucket=_s3_bucket(settings), Key=object_name)
        body = response.get("Body")
        if body is None:
            raise BusinessException("文件不存在:" + object_name)
        return body.read()
    path = physical_path(settings, object_name)
    if not path.exists():
        raise BusinessException("文件不存在:" + object_name)
    return path.read_bytes()


def open_s3_stream(settings, object_name: str, byte_range: str | None = None) -> dict:
    kwargs = {"Bucket": _s3_bucket(settings), "Key": object_name}
    if byte_range:
        kwargs["Range"] = byte_range
    response = _s3_client(settings).get_object(**kwargs)
    body = response.get("Body")
    if body is None:
        raise BusinessException("文件不存在:" + object_name)
    return {
        "body": body,
        "content_length": response.get("ContentLength"),
        "content_range": response.get("ContentRange"),
    }


def _store(
    db: Session,
    settings,
    *,
    original_filename: str | None,
    suffix: str,
    data: bytes,
    is_public: bool,
    image: bool = False,
    type_: str | None = None,
    create_user: str | None = None,
    thumb_data: bytes | None = None,
) -> SysFile:
    object_name = _gen_object_name(suffix, is_public, image=image)
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise BusinessException("上传文件过大，请压缩后再试")
    save_physical(settings, object_name, data)
    thumb_object_name = None
    if thumb_data is not None:
        thumb_object_name = thumb_key_of(object_name)
        save_physical(settings, thumb_object_name, thumb_data)
    current = now()
    row = SysFile(
        id=uuid7(),
        origin_name=original_filename,
        object_name=object_name,
        suffix=suffix,
        size=len(data),
        mime_type=_mime_of(original_filename, suffix),
        type=type_,
        status="TEMP",
        create_time=current,
        update_time=current,
        create_user=create_user,
        update_user=create_user,
    )
    db.add(row)
    db.flush()
    return row


def upload_file(
    db: Session,
    settings,
    original_filename: str | None,
    data: bytes,
    is_public: bool = True,
    create_user: str | None = None,
) -> SysFile:
    suffix = _validate_suffix(original_filename, settings)
    return _store(
        db,
        settings,
        original_filename=original_filename,
        suffix=suffix,
        data=data,
        is_public=is_public,
        create_user=create_user,
    )


def upload_image(
    db: Session,
    settings,
    original_filename: str | None,
    data: bytes,
    thumb_filename: str | None,
    thumb_data: bytes,
    is_public: bool = True,
    create_user: str | None = None,
) -> SysFile:
    suffix = _validate_suffix(original_filename, settings)
    _validate_suffix(thumb_filename or original_filename, settings)
    if len(thumb_data) > settings.max_upload_mb * 1024 * 1024:
        raise BusinessException("上传文件过大，请压缩后再试")
    return _store(
        db,
        settings,
        original_filename=original_filename,
        suffix=suffix,
        data=data,
        is_public=is_public,
        image=True,
        type_="image",
        create_user=create_user,
        thumb_data=thumb_data,
    )


def find_by_object_name(db: Session, object_name: str) -> SysFile | None:
    return db.execute(
        select(SysFile).where(SysFile.object_name == object_name)
    ).scalar_one_or_none()


def delete_file_record(db: Session, settings, file: SysFile) -> None:
    delete_physical(settings, file.object_name)
    delete_physical(settings, thumb_key_of(file.object_name))
    db.delete(file)


def delete_by_object_name(db: Session, settings, object_name: str) -> bool:
    row = find_by_object_name(db, object_name)
    if row is None:
        return False
    delete_file_record(db, settings, row)
    return True


def delete_by_ids(db: Session, settings, ids: Iterable[str]) -> int:
    count = 0
    for file_id in ids:
        row = db.get(SysFile, str(file_id))
        if row is not None:
            delete_file_record(db, settings, row)
            count += 1
    return count


def extract_object_names_from_html(html: str | None) -> list[str]:
    if not html:
        return []
    seen: list[str] = []
    for match in HTML_FILE_RE.finditer(html):
        name = match.group(1).rstrip("./")
        if name and name not in seen:
            seen.append(name)
    return seen


def file_refs_of_article(article) -> list[str]:
    refs: list[str] = []
    if article.main_image and article.main_image not in refs:
        refs.append(article.main_image)
    for name in extract_object_names_from_html(article.content):
        if name not in refs:
            refs.append(name)
    return refs


def _owned_by_other(file: SysFile, join_table: str, join_id: str) -> bool:
    if not file.join_table:
        return False
    return not (file.join_table == join_table and file.join_id == join_id)


def confirm_temp_files(
    db: Session, join_table: str, join_id: str, object_names: Iterable[str]
) -> None:
    names = [n for n in dict.fromkeys(object_names) if n]
    if not names:
        return
    rows = db.execute(select(SysFile).where(SysFile.object_name.in_(names))).scalars().all()
    conflicts = [
        row.object_name for row in rows if _owned_by_other(row, join_table, join_id)
    ]
    if conflicts:
        raise BusinessException(
            "文件已被其他业务记录引用，不允许多个业务共享同一文件: "
            + ", ".join(conflicts)
        )
    for row in rows:
        row.status = "IN_USE"
        row.join_table = join_table
        row.join_id = join_id
        row.update_time = now()
    db.flush()


def discard_temp_files(
    db: Session, join_table: str, join_id: str, object_names: Iterable[str]
) -> None:
    names = [n for n in dict.fromkeys(object_names) if n]
    if not names:
        return
    rows = db.execute(select(SysFile).where(SysFile.object_name.in_(names))).scalars().all()
    for row in rows:
        if _owned_by_other(row, join_table, join_id):
            continue
        row.status = "PENDING_DELETE"
        row.update_time = now()
    db.flush()


def cleanup_temp_files(db: Session, settings) -> int:
    rows = db.execute(select(SysFile)).scalars().all()
    current = now()
    removed = 0
    for row in rows:
        expired = False
        if row.create_time is not None:
            expired = row.create_time < current - timedelta(
                minutes=settings.clean_temp_minutes
            )
        if row.status == "TEMP" and expired:
            delete_file_record(db, settings, row)
            removed += 1
        elif row.status == "PENDING_DELETE":
            delete_file_record(db, settings, row)
            removed += 1
    if removed:
        db.flush()
    return removed


def _folder_title(segment: str) -> str:
    if segment == "public":
        return "公共文件"
    if segment == "private":
        return "私有文件"
    if segment == "img":
        return "图片"
    if len(segment) == 6 and segment.isdigit():
        return f"{segment[:4]}年{segment[4:]}月"
    return segment


def _folder_order(key: str) -> int:
    if key == "public":
        return 0
    if key == "private":
        return 1
    return 2


def folder_tree(db: Session) -> list[dict]:
    object_names = db.execute(select(SysFile.object_name)).scalars().all()
    node_map: dict[str, dict] = {}
    parent_map: dict[str, str | None] = {}
    for object_name in object_names:
        if not object_name:
            continue
        normalized = object_name.replace("\\", "/")
        slash = normalized.rfind("/")
        if slash <= 0:
            continue
        parent_key: str | None = None
        path_parts: list[str] = []
        for segment in normalized[:slash].split("/"):
            if not segment:
                continue
            path_parts.append(segment)
            key = "/".join(path_parts)
            node = node_map.get(key)
            if node is None:
                node = {"key": key, "title": _folder_title(segment), "count": 0, "children": []}
                node_map[key] = node
                parent_map[key] = parent_key
                if parent_key is not None:
                    node_map[parent_key]["children"].append(node)
            node["count"] += 1
            parent_key = key

    def sort_nodes(nodes: list[dict]) -> None:
        nodes.sort(key=lambda n: (_folder_order(n["key"]), n["key"]))
        for node in nodes:
            if node["children"]:
                sort_nodes(node["children"])
            else:
                node.pop("children", None)

    roots = [node for key, node in node_map.items() if parent_map.get(key) is None]
    sort_nodes(roots)
    return roots


def _join_target_exists(db: Session, join_table: str | None, join_id: str | None) -> bool:
    if not join_table or not join_id:
        return False
    from sqlalchemy import select as sa_select

    from ..database import Base

    table = Base.metadata.tables.get(join_table)
    if table is None:
        return True
    if "id" not in table.c:
        return True
    row = db.execute(
        sa_select(table.c.id).where(table.c.id == join_id).limit(1)
    ).first()
    return row is not None


def clean_temp_files_job(db: Session, settings) -> dict:
    current = now()
    deadline = current - timedelta(minutes=settings.clean_temp_minutes)
    rows = db.execute(select(SysFile)).scalars().all()
    temp_count = 0
    orphan_count = 0
    deleted_count = 0
    failure_count = 0

    for row in rows:
        if row.status == "TEMP" and row.create_time is not None and row.create_time < deadline:
            row.status = "PENDING_DELETE"
            row.update_time = current
            temp_count += 1

    for row in rows:
        if row.status == "IN_USE":
            try:
                if not _join_target_exists(db, row.join_table, row.join_id):
                    row.status = "PENDING_DELETE"
                    row.update_time = current
                    orphan_count += 1
            except Exception:
                failure_count += 1
    if temp_count or orphan_count:
        db.flush()

    pending = db.execute(
        select(SysFile).where(SysFile.status == "PENDING_DELETE")
    ).scalars().all()
    for row in pending:
        try:
            delete_file_record(db, settings, row)
            deleted_count += 1
        except Exception:
            failure_count += 1
    summary = (
        f"清理完成，标记临时 {temp_count} 个，标记孤儿 {orphan_count} 个，"
        f"删除待删 {deleted_count} 个，失败 {failure_count} 个"
    )
    return {
        "tempCount": temp_count,
        "orphanCount": orphan_count,
        "deletedCount": deleted_count,
        "failureCount": failure_count,
        "summary": summary,
    }


def _s3_expires() -> str:
    return (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat().replace("+00:00", "Z")


def _require_s3(settings) -> None:
    if not _is_s3(settings):
        raise BusinessException("当前文件存储不支持直传")


def _ensure_direct_owner(row: SysFile, user_id: str | None) -> None:
    if user_id and row.create_user and row.create_user != user_id:
        raise BusinessException("无权操作该文件")


def _require_direct_file(
    db: Session,
    settings,
    object_name: str | None,
    upload_id: str | None = None,
    user_id: str | None = None,
) -> SysFile:
    if not object_name:
        raise BusinessException("objectName不能为空")
    row = find_by_object_name(db, object_name)
    if row is None:
        raise BusinessException("直传文件记录不存在")
    _ensure_direct_owner(row, user_id)
    if upload_id is not None:
        if not upload_id:
            raise BusinessException("uploadId不能为空")
        if row.extra1 and upload_id != row.extra1:
            raise BusinessException("uploadId不匹配")
    return row


def _max_upload_bytes(settings) -> int:
    return settings.max_upload_mb * 1024 * 1024


def direct_upload_prepare(
    db: Session,
    settings,
    origin_name: str | None,
    size: int | None,
    is_public: bool | None,
    content_type: str | None,
    create_user: str | None = None,
) -> dict:
    if not _is_s3(settings):
        return {"supported": False}
    if size is not None and int(size) < 0:
        raise BusinessException("文件大小不合法")
    if size is not None and int(size) > _max_upload_bytes(settings):
        raise BusinessException("上传文件过大，请压缩后再试")
    if not origin_name or not str(origin_name).strip():
        raise BusinessException("文件名不能为空")
    suffix = _validate_suffix(origin_name, settings)
    pub = is_public is not False
    bucket = _s3_bucket(settings)
    client = _s3_client(settings)
    object_name = _gen_object_name(suffix, pub)
    resolved_content_type = _mime_of(origin_name, suffix)
    current = now()
    row = SysFile(
        id=uuid7(),
        origin_name=origin_name,
        object_name=object_name,
        suffix=suffix,
        size=size,
        mime_type=resolved_content_type or None,
        status="TEMP",
        create_time=current,
        update_time=current,
        create_user=create_user,
        update_user=create_user,
    )
    db.add(row)
    db.flush()
    result: dict = {
        "supported": True,
        "objectName": object_name,
        "name": origin_name,
        "location": f"/api/file/{object_name}",
        "expiresAt": _s3_expires(),
    }
    file_size = int(size) if size is not None else 0
    multipart_threshold = 8 * 1024 * 1024
    if file_size >= multipart_threshold:
        kwargs = {"Bucket": bucket, "Key": object_name}
        if resolved_content_type:
            kwargs["ContentType"] = resolved_content_type
        upload_id = client.create_multipart_upload(**kwargs).get("UploadId")
        row.extra1 = upload_id
        row.extra2 = "DIRECT_MULTIPART"
        db.flush()
        result.update(
            {
                "mode": "multipart",
                "uploadId": upload_id,
                "partSize": 5 * 1024 * 1024,
            }
        )
    else:
        params = {"Bucket": bucket, "Key": object_name}
        if resolved_content_type:
            params["ContentType"] = resolved_content_type
        upload_url = client.generate_presigned_url(
            "put_object", Params=params, ExpiresIn=1800
        )
        result.update(
            {
                "mode": "put",
                "uploadUrl": upload_url,
                "method": "PUT",
                "headers": {"Content-Type": resolved_content_type} if resolved_content_type else {},
            }
        )
    return result


def direct_upload_complete(db: Session, settings, object_name: str | None, user_id: str | None = None) -> dict:
    _require_s3(settings)
    row = _require_direct_file(db, settings, object_name, user_id=user_id)
    meta = _s3_client(settings).head_object(
        Bucket=_s3_bucket(settings), Key=row.object_name
    )
    if not meta or meta.get("ContentLength") is None:
        raise BusinessException("直传文件校验失败：对象不存在")
    content_length = int(meta.get("ContentLength") or 0)
    if content_length > _max_upload_bytes(settings):
        delete_physical(settings, row.object_name)
        raise BusinessException("上传文件过大，请压缩后再试")
    if content_length > 0:
        row.size = content_length
    if meta.get("ContentType") and not row.mime_type:
        row.mime_type = meta["ContentType"]
    row.extra1 = None
    row.extra2 = None
    row.update_time = now()
    db.flush()
    return {
        "objectName": row.object_name,
        "name": row.origin_name,
        "location": f"/api/file/{row.object_name}",
    }


def direct_upload_part_url(
    db: Session,
    settings,
    object_name: str | None,
    upload_id: str | None,
    part_number: int,
    user_id: str | None = None,
) -> dict:
    _require_s3(settings)
    if part_number <= 0:
        raise BusinessException("partNumber必须大于0")
    row = _require_direct_file(db, settings, object_name, upload_id, user_id)
    upload_url = _s3_client(settings).generate_presigned_url(
        "upload_part",
        Params={
            "Bucket": _s3_bucket(settings),
            "Key": row.object_name,
            "UploadId": upload_id,
            "PartNumber": int(part_number),
        },
        ExpiresIn=1800,
    )
    return {
        "partNumber": int(part_number),
        "uploadUrl": upload_url,
        "method": "PUT",
        "headers": {},
        "expiresAt": _s3_expires(),
    }


def direct_upload_multipart_complete(
    db: Session,
    settings,
    object_name: str | None,
    upload_id: str | None,
    parts: list | None,
    user_id: str | None = None,
) -> dict:
    _require_s3(settings)
    if not parts:
        raise BusinessException("分片信息不能为空")
    row = _require_direct_file(db, settings, object_name, upload_id, user_id)
    normalized = []
    for part in parts:
        if not isinstance(part, dict):
            continue
        number = part.get("partNumber", part.get("PartNumber"))
        etag = part.get("etag", part.get("ETag"))
        if number is None or not etag:
            continue
        normalized.append({"PartNumber": int(number), "ETag": str(etag)})
    if not normalized:
        raise BusinessException("分片信息不能为空")
    normalized.sort(key=lambda item: item["PartNumber"])
    client = _s3_client(settings)
    client.complete_multipart_upload(
        Bucket=_s3_bucket(settings),
        Key=row.object_name,
        UploadId=upload_id,
        MultipartUpload={"Parts": normalized},
    )
    meta = client.head_object(Bucket=_s3_bucket(settings), Key=row.object_name)
    if not meta:
        raise BusinessException("直传文件校验失败：对象不存在")
    content_length = int(meta.get("ContentLength") or 0)
    if content_length > _max_upload_bytes(settings):
        delete_physical(settings, row.object_name)
        raise BusinessException("上传文件过大，请压缩后再试")
    if content_length > 0:
        row.size = content_length
    if meta.get("ContentType") and not row.mime_type:
        row.mime_type = meta["ContentType"]
    row.extra1 = None
    row.extra2 = None
    row.update_time = now()
    db.flush()
    return {
        "objectName": row.object_name,
        "name": row.origin_name,
        "location": f"/api/file/{row.object_name}",
    }


def direct_upload_multipart_abort(
    db: Session,
    settings,
    object_name: str | None,
    upload_id: str | None,
    user_id: str | None = None,
) -> None:
    _require_s3(settings)
    row = find_by_object_name(db, object_name or "")
    if row is None:
        return
    _ensure_direct_owner(row, user_id)
    if upload_id and row.extra1 and upload_id != row.extra1:
        raise BusinessException("uploadId不匹配")
    uid = upload_id or row.extra1
    if uid:
        try:
            _s3_client(settings).abort_multipart_upload(
                Bucket=_s3_bucket(settings), Key=row.object_name, UploadId=uid
            )
        except Exception:
            pass
    delete_physical(settings, row.object_name)
    db.delete(row)
    db.flush()
