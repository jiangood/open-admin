from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .utils import build_tree, json_loads


@dataclass
class MenuDef:
    id: str
    pid: str | None = None
    name: str | None = None
    icon: str | None = None
    path: str | None = None
    seq: int = 0
    perms: list[dict[str, str]] = field(default_factory=list)
    message_count_url: str | None = None
    type: str | None = None

    @property
    def is_divider(self) -> bool:
        return self.type == "divider"

    @property
    def perm_codes(self) -> list[str]:
        codes: list[str] = []
        for perm in self.perms or []:
            code = perm.get("code")
            if not code:
                continue
            if ":" in code:
                codes.append(code)
            else:
                codes.append(f"{self.id}:{code}")
        return codes

    @property
    def perm_names(self) -> list[str]:
        return [str(p.get("name") or "") for p in (self.perms or [])]

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "pid": self.pid,
            "name": self.name,
            "icon": self.icon,
            "path": self.path,
            "seq": self.seq,
            "perms": self.perms,
            "messageCountUrl": self.message_count_url,
            "type": self.type,
            "divider": self.is_divider,
            "permCodes": self.perm_codes,
            "permNames": self.perm_names,
        }


def _parse_file(file: Path) -> dict[str, MenuDef]:
    raw = yaml.safe_load(file.read_text(encoding="utf-8")) or {}
    menus_section = raw.get("menus") or {}
    if not isinstance(menus_section, dict):
        raise RuntimeError(f"菜单配置格式错误: {file}")
    result: dict[str, MenuDef] = {}
    for menu_id, data in menus_section.items():
        if data is None:
            data = {}
        if not isinstance(data, dict):
            raise RuntimeError(f"菜单配置格式错误: {file} -> {menu_id}")
        mid = str(menu_id)
        if not mid.strip():
            raise RuntimeError(f"菜单 id 不能为空: {file}")
        perms_raw = data.get("perms") or []
        perms: list[dict[str, str]] = []
        for perm in perms_raw:
            if isinstance(perm, dict):
                perms.append(
                    {
                        "name": str(perm.get("name") or ""),
                        "code": str(perm.get("code") or ""),
                    }
                )
        result[mid] = MenuDef(
            id=mid,
            pid=str(data["pid"]) if data.get("pid") is not None else None,
            name=data.get("name"),
            icon=data.get("icon"),
            path=data.get("path"),
            seq=int(data.get("seq") or 0),
            perms=perms,
            message_count_url=data.get("messageCountUrl") or data.get("message_count_url"),
            type=data.get("type"),
        )
    return result


def load_menus(
    resources_dir: Path,
    menu_dir: Path | None = None,
    project_resources_dir: Path | None = None,
) -> list[MenuDef]:
    files: list[Path] = []
    seen: set[Path] = set()

    def add(file: Path) -> None:
        resolved = file.resolve()
        if resolved not in seen:
            seen.add(resolved)
            files.append(file)

    package_file = resources_dir / "menu.yml"
    if package_file.exists():
        add(package_file)
    for directory in (project_resources_dir, menu_dir):
        if directory and directory.exists():
            for file in sorted(directory.glob("menu*.yml")):
                add(file)
    merged: dict[str, MenuDef] = {}
    origins: dict[str, Path] = {}
    for file in files:
        part = _parse_file(file)
        for mid, menu in part.items():
            if mid in origins:
                raise RuntimeError(
                    f"菜单 id 重复: {mid}，已存在于 {origins[mid]}，又在 {file} 中定义"
                )
            origins[mid] = file
            merged[mid] = menu
    menus = list(merged.values())
    menus.sort(key=lambda m: m.seq)
    return menus


def all_perm_codes(menus: list[MenuDef]) -> set[str]:
    result: set[str] = set()
    for menu in menus:
        if not menu.is_divider:
            result.update(menu.perm_codes)
    return result


def own_menus(all_menus: list[MenuDef], roles: list[Any]) -> list[MenuDef]:
    enabled_roles = [r for r in roles if bool(r.enabled)]
    if any(r.code == "admin" for r in enabled_roles):
        return list(all_menus)
    owned_ids: set[str] = set()
    for role in enabled_roles:
        for mid in json_loads(role.menus, []) or []:
            owned_ids.add(str(mid))
    return [m for m in all_menus if m.id in owned_ids]


def menu_info_payload(menus: list[MenuDef]) -> dict[str, Any]:
    tree_items: list[dict[str, Any]] = []
    menu_map: dict[str, dict[str, Any]] = {}
    path_map: dict[str, dict[str, Any]] = {}
    for menu in menus:
        menu_map[menu.id] = menu.to_dict()
        item: dict[str, Any] = {
            "key": menu.id,
            "path": menu.path or "",
        }
        if menu.name is not None:
            item["label"] = menu.name
        if menu.icon is not None:
            item["icon"] = menu.icon
        if menu.pid is not None:
            item["parentKey"] = menu.pid
        if menu.is_divider:
            item["type"] = "divider"
        else:
            if menu.path is not None:
                path_map[menu.path] = menu.to_dict()
        tree_items.append(item)
    tree = build_tree(tree_items, key="key", parent="parentKey")
    for node in _walk(tree):
        node.pop("parentKey", None)
    for node in _walk(tree):
        if node.get("type") == "divider":
            continue
        node["type"] = "directory" if node.get("children") else "menu"
    return {"menuTree": tree, "menuMap": menu_map, "pathMenuMap": path_map}


def _walk(nodes):
    for node in nodes:
        yield node
        if node.get("children"):
            yield from _walk(node["children"])
