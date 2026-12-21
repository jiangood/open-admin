from __future__ import annotations

from dataclasses import dataclass
from typing import Any

BUILTIN_DICTS: list[tuple[str, str, list[tuple[str, str, str | None]]]] = [
    (
        "dataPermType",
        "数据权限",
        [
            ("ALL", "所有", None),
            ("LEVEL", "本级", None),
            ("CHILDREN", "本级和子级", None),
            ("CUSTOM", "自定义", None),
        ],
    ),
    (
        "approveStatus",
        "审核状态",
        [
            ("DRAFT", "待提交", "DEFAULT"),
            ("PENDING", "审核中", "WARNING"),
            ("APPROVED", "审核通过", "SUCCESS"),
            ("REJECTED", "审核未通过", "ERROR"),
        ],
    ),
    (
        "yesNo",
        "是否",
        [("Y", "是", "SUCCESS"), ("N", "否", "ERROR")],
    ),
    (
        "sex",
        "性别",
        [
            ("MALE", "男", None),
            ("FEMALE", "女", None),
            ("UNKNOWN", "未知", None),
            ("OTHER", "其他", None),
        ],
    ),
    (
        "fileStatus",
        "文件状态",
        [
            ("TEMP", "临时", "DEFAULT"),
            ("IN_USE", "使用中", "SUCCESS"),
            ("PENDING_DELETE", "待删除", "ERROR"),
        ],
    ),
]


@dataclass(frozen=True)
class DictItem:
    type_code: str
    code: str
    label: str
    color: str | None = None
    seq: int = 0

    @property
    def uid(self) -> str:
        return f"{self.type_code}-{self.code}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.uid,
            "typeCode": self.type_code,
            "code": self.code,
            "label": self.label,
            "color": self.color,
            "seq": self.seq,
            "uid": self.uid,
        }


_ITEMS: tuple[DictItem, ...] | None = None
_LABELS: dict[str, dict[str, str]] | None = None


def _load() -> tuple[tuple[DictItem, ...], dict[str, dict[str, str]]]:
    global _ITEMS, _LABELS
    if _ITEMS is None or _LABELS is None:
        items: list[DictItem] = []
        labels: dict[str, dict[str, str]] = {}
        for type_code, _, entries in BUILTIN_DICTS:
            type_labels: dict[str, str] = {}
            for seq, (code, label, color) in enumerate(entries):
                items.append(DictItem(type_code, code, label, color, seq))
                type_labels[code] = label
            labels[type_code] = type_labels
        _ITEMS = tuple(items)
        _LABELS = labels
    return _ITEMS, _LABELS


def all_dict_items() -> list[dict[str, Any]]:
    items, _ = _load()
    return [item.to_dict() for item in items]


def dict_label(type_code: str, code: str | None) -> str | None:
    if code is None:
        return None
    _, labels = _load()
    return labels.get(type_code, {}).get(str(code), code)
