from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Any

from .utils import fmt_dt, now

MAX_LOG_CHUNK = 4 * 1024 * 1024
DEFAULT_LOG_CHUNK = 256 * 1024

_log_lock = threading.Lock()


def log_root(settings) -> Path:
    return settings.logs_dir


def normalize_log_key(key: str | None) -> str:
    if key is None or not str(key).strip():
        raise ValueError("非法的日志文件 key")
    normalized = str(key).strip()
    while normalized.startswith("/"):
        normalized = normalized[1:]
    if not normalized or "\x00" in normalized or "\\" in normalized:
        raise ValueError(f"非法的日志文件 key: {key}")
    for segment in normalized.split("/"):
        if not segment or segment in (".", ".."):
            raise ValueError(f"非法的日志文件 key: {key}")
    return normalized


def build_log_file(settings, key: str) -> Path:
    normalized = normalize_log_key(key)
    root = log_root(settings).resolve()
    path = (root / f"{normalized}.log").resolve()
    if not str(path).startswith(str(root) + os.sep):
        raise ValueError(f"非法的日志文件 key: {key}")
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def resolve_log_file(settings, key: str) -> Path:
    path = build_log_file(settings, key)
    if path.exists():
        return path
    normalized = normalize_log_key(key)
    if normalized.startswith("task/"):
        plain_key = normalized[len("task/"):]
        if plain_key and "/" not in plain_key and "\\" not in plain_key:
            plain = build_log_file(settings, plain_key)
            if plain.exists():
                return plain
    return path


def append_log_line(settings, key: str, message: str) -> None:
    try:
        path = build_log_file(settings, key)
        line = f"{fmt_dt(now())} - {message}\n"
        with _log_lock:
            with path.open("a", encoding="utf-8") as fh:
                fh.write(line)
    except Exception:
        pass


class FileLogger:
    def __init__(self, settings, key: str):
        self.settings = settings
        self.key = key

    def info(self, message: str) -> None:
        append_log_line(self.settings, self.key, str(message))

    def warn(self, message: str) -> None:
        append_log_line(self.settings, self.key, f"WARN {message}")

    warning = warn

    def error(self, message: str) -> None:
        append_log_line(self.settings, self.key, f"ERROR {message}")

    def exception(self, message: str, exc: BaseException | None = None) -> None:
        text = str(message)
        if exc is not None:
            text = f"{text}: {exc.__class__.__name__}: {exc}"
        append_log_line(self.settings, self.key, f"ERROR {text}")


def read_log_text(settings, key: str) -> str:
    try:
        path = resolve_log_file(settings, key)
    except ValueError:
        return "非法的日志文件 key"
    if not path.is_file():
        return f"文件不存在:{path}"
    return path.read_text(encoding="utf-8", errors="replace")


def read_log_chunk(settings, key: str, offset: int = 0, max_length: int = 0) -> dict[str, Any]:
    try:
        path = resolve_log_file(settings, key)
    except ValueError:
        return {"content": "", "nextOffset": 0, "eof": True}
    if not path.is_file():
        return {"content": "", "nextOffset": 0, "eof": True}
    size = DEFAULT_LOG_CHUNK if max_length <= 0 else min(max_length, MAX_LOG_CHUNK)
    length = path.stat().st_size
    start = max(0, offset)
    if length < start:
        start = 0
    remaining = length - start
    if remaining <= 0:
        return {"content": "", "nextOffset": length, "eof": True}
    read_size = int(min(remaining, size))
    with path.open("rb") as fh:
        fh.seek(start)
        data = fh.read(read_size)
    has_more = read_size < remaining
    end = len(data)
    if has_more:
        i = len(data)
        while i > 0 and (data[i - 1] & 0xC0) == 0x80:
            i -= 1
        if i > 0:
            lead = data[i - 1]
            need = 1 if lead < 0x80 else 4 if lead >= 0xF0 else 3 if lead >= 0xE0 else 2 if lead >= 0xC0 else 1
            start_char = i - 1
            if len(data) - start_char < need:
                end = start_char
    if end <= 0:
        end = len(data)
    content = data[:end].decode("utf-8", errors="replace")
    next_offset = start + end
    return {"content": content, "nextOffset": next_offset, "eof": next_offset >= length}


def delete_log_file(settings, key: str) -> None:
    try:
        path = build_log_file(settings, key)
        if path.exists():
            path.unlink()
    except Exception:
        pass


def stat_log_files(settings, dir_key: str) -> dict[str, int]:
    if not dir_key or dir_key in (".", "..") or "/" in dir_key or "\\" in dir_key:
        return {}
    directory = log_root(settings) / dir_key
    result: dict[str, int] = {}
    if not directory.is_dir():
        return result
    for item in directory.iterdir():
        if item.is_file() and item.name.endswith(".log"):
            try:
                result[item.name[:-4]] = item.stat().st_size
            except OSError:
                pass
    return result
