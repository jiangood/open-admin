from __future__ import annotations

import base64
import hashlib
import json
import re
import secrets
import string
import time
from datetime import datetime, time as dt_time
from typing import Any, Iterable, Mapping
from zoneinfo import ZoneInfo

SHANGHAI = ZoneInfo("Asia/Shanghai")


def now() -> datetime:
    return datetime.now(SHANGHAI).replace(tzinfo=None)


PROCESS_START_TIME = time.time()


def process_uptime_seconds() -> int:
    return int(max(0, time.time() - PROCESS_START_TIME))


def fmt_dt(value: datetime | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    return value.strftime("%Y-%m-%d %H:%M:%S")


def parse_dt(value: str | datetime | None) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value
    text = str(value).strip()
    for pattern in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, pattern)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def parse_range(range_text: str | None) -> tuple[datetime | None, datetime | None]:
    if not range_text:
        return None, None
    raw = str(range_text)
    if "/" in raw:
        start_text, end_text = raw.split("/", 1)
    else:
        start_text, end_text = raw, ""
    start = parse_dt(start_text.strip()) if start_text.strip() else None
    end = parse_dt(end_text.strip()) if end_text.strip() else None
    if end is not None and len(end_text.strip()) <= 10:
        end = datetime.combine(end.date(), dt_time(23, 59, 59, 999999))
    if start is not None and len(start_text.strip()) <= 10:
        start = datetime.combine(start.date(), dt_time.min)
    return start, end


def as_bool(value: Any, default: bool = False) -> bool:
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    text = str(value).strip().lower()
    if text in ("true", "1", "yes", "y", "on"):
        return True
    if text in ("false", "0", "no", "n", "off"):
        return False
    return default


def as_int(value: Any, default: int | None = None) -> int | None:
    if value is None or value == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def as_float(value: Any, default: float | None = None) -> float | None:
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def json_loads(text: str | None, default: Any):
    if text is None or text == "":
        return default
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return default


def json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def like_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def slug_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:32]


def build_tree(
    items: Iterable[dict[str, Any]],
    key: str = "key",
    parent: str = "parentKey",
    children: str = "children",
    drop_empty_children: bool = True,
) -> list[dict[str, Any]]:
    nodes: list[dict[str, Any]] = [dict(item) for item in items]
    by_key = {node.get(key): node for node in nodes if node.get(key) is not None}
    for node in nodes:
        node.pop(children, None)
    roots: list[dict[str, Any]] = []
    for node in nodes:
        pid = node.get(parent)
        parent_node = by_key.get(pid) if pid is not None else None
        if parent_node is None or parent_node is node:
            roots.append(node)
        else:
            parent_node.setdefault(children, []).append(node)
    if drop_empty_children:
        def clean(branch: list[dict[str, Any]]):
            for item in branch:
                sub = item.get(children)
                if sub:
                    clean(sub)
                else:
                    item.pop(children, None)
        clean(roots)
    return roots


def walk_tree(nodes: Iterable[dict[str, Any]], children: str = "children"):
    for node in nodes or []:
        yield node
        sub = node.get(children)
        if sub:
            yield from walk_tree(sub, children)


def flatten_tree(nodes: Iterable[dict[str, Any]], children: str = "children") -> list[dict[str, Any]]:
    return list(walk_tree(nodes, children))


def find_ancestor_keys(nodes: list[dict[str, Any]], target_key: str, children: str = "children", key: str = "key") -> list[str]:
    path: list[str] = []

    def dfs(branch: list[dict[str, Any]]) -> bool:
        for node in branch or []:
            if node.get(key) == target_key:
                return True
            path.append(node.get(key))
            if dfs(node.get(children) or []):
                return True
            path.pop()
        return False

    return list(path) if dfs(nodes) else []


def format_size(size: int | None) -> str | None:
    if size is None:
        return None
    value = float(size)
    units = ["B", "KB", "MB", "GB", "TB"]
    idx = 0
    while value >= 1024 and idx < len(units) - 1:
        value /= 1024.0
        idx += 1
    if idx == 0:
        return f"{int(value)}B"
    return f"{value:.2f}".rstrip("0").rstrip(".") + " " + units[idx]


def get_client_ip(request) -> str | None:
    headers = request.headers

    def last_valid_ip(header_value: str | None) -> str | None:
        if not header_value:
            return None
        for part in reversed(str(header_value).split(",")):
            value = part.strip()
            if value and value.lower() != "unknown":
                return value
        return None

    real_ip = last_valid_ip(headers.get("x-real-ip"))
    if real_ip:
        return real_ip
    forwarded_ip = last_valid_ip(headers.get("x-forwarded-for"))
    if forwarded_ip:
        return forwarded_ip
    if request.client:
        return request.client.host
    return None


def is_inner_ip(ip: str | None) -> bool:
    if not ip:
        return False
    if ip.startswith("10.") or ip.startswith("127.") or ip == "::1":
        return True
    if ip.startswith("192.168."):
        return True
    parts = ip.split(".")
    if len(parts) == 4 and parts[0] == "172":
        try:
            second = int(parts[1])
            return 16 <= second <= 31
        except ValueError:
            return False
    return False


def friendly_past_time(value: datetime | None) -> str | None:
    if value is None:
        return None
    delta = now() - value
    seconds = int(max(0, delta.total_seconds()))
    if seconds < 60:
        return "刚刚"
    if seconds < 3600:
        return f"{seconds // 60}分钟前"
    if seconds < 86400:
        return f"{seconds // 3600}小时前"
    if seconds < 86400 * 30:
        return f"{seconds // 86400}天前"
    return fmt_dt(value)


def decode_web_password(encoded: str) -> str:
    raw = base64.b64decode(encoded, validate=True)
    decoded = bytes(((b - idx - 2) % 256) for idx, b in enumerate(raw))
    return decoded.decode("utf-8")


def encode_web_password(plain: str) -> str:
    chars = [ord(ch) + idx + 2 for idx, ch in enumerate(plain)]
    data = bytes(c & 0xFF for c in chars)
    return base64.b64encode(data).decode("ascii")


GENERATED_PREFIX = "GEN-"


def is_ascii_password(password: str | None) -> bool:
    return password is not None and bool(re.fullmatch(r"[\x20-\x7E]{1,64}", password))


def is_generated_password(password: str | None) -> bool:
    return bool(password) and password.startswith(GENERATED_PREFIX)


_STRENGTH_DICTIONARY = (
    "password", "abc123", "iloveyou", "adobe123", "123123", "sunshine",
    "1314520", "a1b2c3", "123qwe", "aaa111", "qweasd", "admin", "passwd",
)


def _count_char_types(password: str) -> tuple[int, int, int, int]:
    num = small = capital = other = 0
    for ch in password:
        code = ord(ch)
        if 48 <= code <= 57:
            num += 1
        elif 97 <= code <= 122:
            small += 1
        elif 65 <= code <= 90:
            capital += 1
        else:
            other += 1
    return num, small, capital, other


def _digit_size(value: int) -> int:
    if value == 0:
        return 1
    return len(str(abs(value)))


def _hutool_strength(passwd: str) -> int:
    """与 Java 框架使用的 hutool PasswdStrength.check 保持一致。"""
    length = len(passwd)
    num, small, capital, other = _count_char_types(passwd)
    level = 0
    if num > 0:
        level += 1
    if small > 0:
        level += 1
    if length > 4 and capital > 0:
        level += 1
    if length > 6 and other > 0:
        level += 1

    if (
        (length > 4 and num > 0 and small > 0)
        or (num > 0 and capital > 0)
        or (num > 0 and other > 0)
        or (small > 0 and capital > 0)
        or (small > 0 and other > 0)
        or (capital > 0 and other > 0)
    ):
        level += 1

    if (
        (length > 6 and num > 0 and small > 0 and capital > 0)
        or (num > 0 and small > 0 and other > 0)
        or (num > 0 and capital > 0 and other > 0)
        or (small > 0 and capital > 0 and other > 0)
    ):
        level += 1

    if length > 8 and num > 0 and small > 0 and capital > 0 and other > 0:
        level += 1

    if (
        (length > 6 and num >= 3 and small >= 3)
        or (num >= 3 and capital >= 3)
        or (num >= 3 and other >= 2)
        or (small >= 3 and capital >= 3)
        or (small >= 3 and other >= 2)
        or (capital >= 3 and other >= 2)
    ):
        level += 1

    if (
        (length > 8 and num >= 2 and small >= 2 and capital >= 2)
        or (num >= 2 and small >= 2 and other >= 2)
        or (num >= 2 and capital >= 2 and other >= 2)
        or (small >= 2 and capital >= 2 and other >= 2)
    ):
        level += 1

    if length > 10 and num >= 2 and small >= 2 and capital >= 2 and other >= 2:
        level += 1
    if other >= 3:
        level += 1
    if other >= 6:
        level += 1
    if length > 12:
        level += 1
        if length >= 16:
            level += 1

    if passwd in "abcdefghijklmnopqrstuvwxyz" or passwd in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        level -= 1
    if passwd in "qwertyuiop" or passwd in "asdfghjkl" or passwd in "zxcvbnm":
        level -= 1
    if passwd.isdigit() and (passwd in "01234567890" or passwd in "09876543210"):
        level -= 1
    if num == length or small == length or capital == length:
        level -= 1

    if length % 2 == 0 and length > 0:
        half = length // 2
        part1, part2 = passwd[:half], passwd[half:]
        if part1 == part2:
            level -= 1
        if len(set(part1)) <= 1 and len(set(part2)) <= 1:
            level -= 1
    if length % 3 == 0 and length > 0:
        third = length // 3
        part1, part2, part3 = passwd[:third], passwd[third:third * 2], passwd[third * 2:]
        if part1 == part2 == part3:
            level -= 1

    if passwd.isdigit() and 6 <= length <= 8:
        try:
            year = int(passwd[: length - 4])
            size = _digit_size(year)
            month = int(passwd[size:size + 2])
            day = int(passwd[size + 2:length])
            if 1950 <= year < 2050 and 1 <= month <= 12 and 1 <= day <= 31:
                level -= 1
        except ValueError:
            pass

    for weak in _STRENGTH_DICTIONARY:
        if passwd == weak or passwd in weak:
            level -= 1
            break

    if length <= 6:
        level -= 1
        if length <= 4:
            level -= 1
            if length <= 3:
                level = 0
    if passwd and len(set(passwd)) == 1:
        level = 0
    return max(level, 0)


def password_strength_level(password: str | None) -> str:
    if not password or not is_ascii_password(password):
        return "EASY"
    level = _hutool_strength(password)
    if level <= 3:
        return "EASY"
    if level <= 6:
        return "MIDIUM"
    if level <= 9:
        return "STRONG"
    if level <= 12:
        return "VERY_STRONG"
    return "EXTREMELY_STRONG"


def is_strength_ok(password: str | None) -> bool:
    return password_strength_level(password) != "EASY"


def validate_strength(password: str | None) -> None:
    from .response import BusinessException

    if not password:
        raise BusinessException("密码不能为空")
    if not is_ascii_password(password):
        raise BusinessException("密码仅支持英文、数字与常见符号")
    if not is_strength_ok(password):
        raise BusinessException("密码强度太低")


def validate_user_chosen_password(password: str | None) -> None:
    from .response import BusinessException

    if is_generated_password(password):
        raise BusinessException(f"密码不能以 {GENERATED_PREFIX} 开头（该前缀由系统生成密码保留）")


def random_password() -> str:
    digits = "0123456789"
    lower = string.ascii_lowercase
    upper = string.ascii_uppercase
    special = "_-!.@$^&*()+=~"
    chars = [
        secrets.choice(digits),
        secrets.choice(lower),
        secrets.choice(upper),
        secrets.choice(special),
    ]
    all_chars = digits + lower + upper + special
    chars.extend(secrets.choice(all_chars) for _ in range(12 - 4))
    secrets.SystemRandom().shuffle(chars)
    return GENERATED_PREFIX + "".join(chars)


def md5_text(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def parse_ids(values: Any) -> list[str]:
    if values is None:
        return []
    if isinstance(values, (list, tuple, set)):
        return [str(v) for v in values if v is not None and str(v).strip()]
    text = str(values).strip()
    if not text:
        return []
    if text.startswith("["):
        loaded = json_loads(text, [])
        if isinstance(loaded, list):
            return [str(v) for v in loaded if v is not None and str(v).strip()]
    return [p.strip() for p in text.split(",") if p.strip()]


def strip_none(data: Mapping[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in data.items() if v is not None}
