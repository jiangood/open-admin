from __future__ import annotations

import json
import math
import threading
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select

from ..models import SysConfig
from .response import BusinessException
from .utils import as_bool, as_float, as_int


@dataclass
class ConfigSpec:
    key: str
    label: str
    type: str
    default: Any = None
    hint: str | None = None
    secret: bool = False
    public: bool = False
    required: bool = False
    allow_empty: bool = True
    options: list[dict[str, Any]] = field(default_factory=list)
    min: float | None = None
    max: float | None = None


@dataclass
class ConfigGroupDef:
    code: str
    label: str
    description: str | None = None
    items: list[ConfigSpec] = field(default_factory=list)
    seq: int = 1000


def _option(value: Any, label: str) -> dict[str, Any]:
    return {"value": value, "label": label, "data": None}


CORE_GROUPS: list[ConfigGroupDef] = [
    ConfigGroupDef(
        code="site",
        label="站点信息",
        description="登录页与后台框架展示信息，保存后立即生效",
        seq=10,
        items=[
            ConfigSpec(
                key="sys.title",
                label="系统标题",
                type="string",
                default="管理系统",
                required=True,
                public=True,
                allow_empty=False,
                hint="登录页与侧栏显示的系统名称",
            ),
            ConfigSpec(
                key="sys.short-title",
                label="系统简称",
                type="string",
                default=None,
                public=True,
                hint="侧栏、浏览器标题等空间受限处显示；留空则使用系统标题",
            ),
            ConfigSpec(
                key="sys.water-mark",
                label="显示水印",
                type="bool",
                default=False,
                public=True,
                hint="登录后页面右下角显示当前用户水印",
            ),
            ConfigSpec(
                key="sys.login-box-bottom-tip",
                label="登录框底部提示",
                type="string",
                default=None,
                public=True,
                hint="显示在登录框底部，可留空",
            ),
            ConfigSpec(
                key="sys.login-footer",
                label="登录页底部信息",
                type="string",
                default=None,
                public=True,
                hint="显示在登录页最底部，可填写技术支持、版权信息等；末尾自动显示系统版本号，留空则仅显示版本号",
            ),
        ],
    ),
    ConfigGroupDef(
        code="ui",
        label="默认界面",
        description="未自定义用户的默认主题色、页签模式与菜单模式",
        seq=15,
        items=[
            ConfigSpec(
                key="sys.ui.theme-preset",
                label="主题色",
                type="select",
                default="antd",
                public=True,
                options=[
                    _option("antd", "Ant Design 默认"),
                    _option("graphite", "石墨灰"),
                    _option("indigo", "靛蓝"),
                    _option("purple", "紫罗兰"),
                    _option("pink", "樱花粉"),
                    _option("red", "中国红"),
                    _option("orange", "暖橙"),
                    _option("green", "翠竹"),
                    _option("cyan", "青碧"),
                ],
                hint="对应顶栏「界面设置」中的主题色预设；用户自行修改后以个人设置为准",
            ),
            ConfigSpec(
                key="sys.ui.tabs-enabled",
                label="页签模式",
                type="bool",
                default=True,
                public=True,
                hint="开启后保留已打开的页签；关闭则为单页模式；用户可在顶栏自行切换",
            ),
            ConfigSpec(
                key="sys.ui.menu-mode",
                label="菜单模式",
                type="select",
                default="top_side",
                public=True,
                options=[
                    _option("top", "全顶部菜单"),
                    _option("top_side", "顶部+侧边菜单"),
                    _option("side", "全侧边菜单"),
                ],
                hint="全顶部菜单将全部层级放在顶栏下拉展开，不显示侧边栏；顶部+侧边菜单只在顶栏显示一级目录，子菜单在左侧；全侧边菜单将完整菜单树放在左侧；移动端固定使用抽屉导航",
            ),
        ],
    ),
    ConfigGroupDef(
        code="mail",
        label="邮件发送",
        description="系统通知邮件的发件账号；配置后业务模块可直接调用邮件服务发送",
        seq=20,
        items=[
            ConfigSpec(
                key="email.provider",
                label="邮箱类型",
                type="select",
                default=None,
                hint="选择服务商后无需填写 SMTP 服务器；QQ/163/126 使用授权码，Gmail 使用应用专用密码，Outlook/M365 需开启 SMTP AUTH",
                options=[
                    _option("qq", "QQ 邮箱（smtp.qq.com:465/SSL）"),
                    _option("exmail", "腾讯企业邮（smtp.exmail.qq.com:465/SSL）"),
                    _option("163", "网易 163（smtp.163.com:465/SSL）"),
                    _option("126", "网易 126（smtp.126.com:465/SSL）"),
                    _option("outlook", "Outlook / Microsoft 365（smtp.office365.com:587/STARTTLS）"),
                    _option("gmail", "Gmail（smtp.gmail.com:587/STARTTLS）"),
                    _option("aliyun", "阿里企业邮（smtp.qiye.aliyun.com:465/SSL）"),
                ],
            ),
            ConfigSpec(
                key="email.username",
                label="发件邮箱",
                type="string",
                default=None,
                hint="与授权码对应的邮箱地址",
            ),
            ConfigSpec(
                key="email.password",
                label="授权码",
                type="string",
                default=None,
                secret=True,
                hint="邮箱授权码或应用专用密码；留空表示不修改，清除请点「恢复默认」",
            ),
            ConfigSpec(
                key="email.from-name",
                label="发件人名称",
                type="string",
                default=None,
                hint="可选，显示在收件人看到的发件人位置；留空则使用发件邮箱",
            ),
            ConfigSpec(
                key="email.default-to",
                label="默认收件人",
                type="list",
                default=[],
                hint="可选，多个用逗号分隔；发送时未填收件人则使用这里",
            ),
            ConfigSpec(
                key="email.proxy",
                label="代理",
                type="proxy",
                default=None,
                hint="可选：http://user:pass@192.168.1.10:8080 或 socks5://192.168.1.10:1080；留空表示不使用代理",
            ),
        ],
    ),
]

SPECS: dict[str, ConfigSpec] = {}
GROUPS_BY_KEY: dict[str, list[str]] = {}
BUILTIN_CONFIG_GROUP_CODES = {"site", "ui", "mail"}
_CONFIG_LOCK = threading.RLock()


def _rebuild_config_registry() -> None:
    CORE_GROUPS.sort(key=lambda group: group.seq)
    SPECS.clear()
    GROUPS_BY_KEY.clear()
    for group in CORE_GROUPS:
        GROUPS_BY_KEY[group.code] = [spec.key for spec in group.items]
        for spec in group.items:
            SPECS[spec.key] = spec


_rebuild_config_registry()


def register_config_group(
    group: ConfigGroupDef, *, replace: bool = False
) -> ConfigGroupDef:
    """注册业务配置分组，启动前调用即可出现在系统参数页。"""
    if not isinstance(group, ConfigGroupDef):
        raise TypeError("group 必须是 ConfigGroupDef")
    code = str(group.code or "").strip()
    if not code:
        raise ValueError("配置分组编码不能为空")
    if not str(group.label or "").strip():
        raise ValueError("配置分组名称不能为空")
    group.code = code
    seen_keys: set[str] = set()
    for spec in group.items:
        key = str(spec.key or "").strip()
        if not key:
            raise ValueError(f"配置分组 {code} 存在空配置键")
        if key in seen_keys:
            raise ValueError(f"配置分组 {code} 存在重复配置键: {key}")
        seen_keys.add(key)
        spec.key = key
    with _CONFIG_LOCK:
        existing_index = next(
            (index for index, item in enumerate(CORE_GROUPS) if item.code == code),
            None,
        )
        if existing_index is not None and not replace:
            raise ValueError(f"配置分组已存在: {code}")
        other_keys = {
            spec.key
            for item in CORE_GROUPS
            if item.code != code
            for spec in item.items
        }
        duplicates = sorted(seen_keys & other_keys)
        if duplicates:
            raise ValueError("配置键已存在: " + ", ".join(duplicates))
        if existing_index is not None:
            CORE_GROUPS[existing_index] = group
        else:
            CORE_GROUPS.append(group)
        _rebuild_config_registry()
    return group


def unregister_config_group(code: str) -> bool:
    """移除业务注册的配置分组（内置分组不可移除）。"""
    if code in BUILTIN_CONFIG_GROUP_CODES:
        raise ValueError(f"内置配置分组不可移除: {code}")
    with _CONFIG_LOCK:
        index = next((i for i, item in enumerate(CORE_GROUPS) if item.code == code), None)
        if index is None:
            return False
        del CORE_GROUPS[index]
        _rebuild_config_registry()
        return True


def _deserialize_value(spec: ConfigSpec, raw: str | None) -> Any:
    if raw is None:
        return spec.default
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        value = raw
    return _coerce(spec, value)


def _coerce(spec: ConfigSpec, value: Any) -> Any:
    if value is None:
        return None
    if spec.type == "bool":
        return as_bool(value, bool(spec.default))
    if spec.type == "int":
        parsed = as_int(value, spec.default if isinstance(spec.default, int) else None)
        return parsed
    if spec.type == "float":
        return as_float(value, spec.default if isinstance(spec.default, (int, float)) else None)
    if spec.type == "list":
        if isinstance(value, list):
            return [str(v) for v in value]
        if value == "":
            return []
        return [part.strip() for part in str(value).split(",") if part.strip()]
    if spec.type == "select":
        return str(value)
    if spec.type == "string":
        return str(value)
    return value


def _check_range(spec: ConfigSpec, value: float) -> None:
    if spec.min is not None and value < spec.min:
        raise BusinessException(f"配置项 {spec.label} 不能小于 {spec.min:g}")
    if spec.max is not None and value > spec.max:
        raise BusinessException(f"配置项 {spec.label} 不能大于 {spec.max:g}")


def _validate_value(spec: ConfigSpec, value: Any) -> Any:
    if spec.type == "bool":
        if isinstance(value, bool):
            return value
        if isinstance(value, int) and value in (0, 1):
            return bool(value)
        text = "" if value is None else str(value).strip().lower()
        if text in ("true", "1"):
            return True
        if text in ("false", "0"):
            return False
        raise BusinessException(f"配置项 {spec.label} 需为布尔值")

    if spec.type == "int":
        if value is None or isinstance(value, bool):
            raise BusinessException(f"配置项 {spec.label} 需为整数")
        try:
            if isinstance(value, int):
                number = value
            elif isinstance(value, float):
                if not value.is_integer():
                    raise ValueError
                number = int(value)
            else:
                number = int(str(value).strip())
        except (TypeError, ValueError):
            raise BusinessException(f"配置项 {spec.label} 需为整数") from None
        _check_range(spec, number)
        return number

    if spec.type == "float":
        if value is None or isinstance(value, bool):
            raise BusinessException(f"配置项 {spec.label} 需为数字")
        try:
            number = float(value) if isinstance(value, (int, float)) else float(str(value).strip())
        except (TypeError, ValueError):
            raise BusinessException(f"配置项 {spec.label} 需为数字") from None
        if not math.isfinite(number):
            raise BusinessException(f"配置项 {spec.label} 需为数字")
        _check_range(spec, number)
        return number

    if spec.type == "list":
        if isinstance(value, list):
            items = [str(item).strip() for item in value if item is not None and str(item).strip()]
        elif value is None or value == "":
            items = []
        else:
            items = [part.strip() for part in str(value).split(",") if part.strip()]
        if (spec.required or not spec.allow_empty) and not items:
            raise BusinessException(f"配置项 {spec.label} 不能为空")
        return items

    if spec.type == "select":
        if value is None:
            if spec.required or not spec.allow_empty:
                raise BusinessException(f"配置项 {spec.label} 不能为空")
            return None
        text = str(value).strip()
        if not text:
            if spec.required or not spec.allow_empty:
                raise BusinessException(f"配置项 {spec.label} 不能为空")
            return ""
        if spec.options:
            allowed = {str(option.get("value")) for option in spec.options}
            if text not in allowed:
                raise BusinessException(f"配置项 {spec.label} 的取值不在可选范围内")
        return text

    if value is None:
        if spec.required or not spec.allow_empty:
            raise BusinessException(f"配置项 {spec.label} 不能为空")
        return None
    text = str(value).strip()
    if not text and (spec.required or not spec.allow_empty):
        raise BusinessException(f"配置项 {spec.label} 不能为空")
    return text


class ConfigService:
    def __init__(self, db, settings=None):
        self.db = db
        self.settings = settings
        self._overrides: dict[str, str] = {}
        self.reload()

    def reload(self) -> None:
        rows = self.db.execute(select(SysConfig)).scalars().all()
        self._overrides = {
            row.config_key: row.config_value
            for row in rows
            if row.config_key is not None and row.config_key in SPECS
        }

    def get(self, key: str) -> Any:
        spec = SPECS.get(key)
        if spec is None:
            raise BusinessException(f"配置项不存在: {key}")
        raw = self._overrides.get(key)
        if raw is not None:
            value = _deserialize_value(spec, raw)
            if value is not None:
                return value
        return spec.default

    def get_string(self, key: str) -> str | None:
        value = self.get(key)
        return None if value is None else str(value)

    def get_bool(self, key: str) -> bool:
        return bool(self.get(key))

    def is_overridden(self, key: str) -> bool:
        return key in self._overrides

    def _to_view(self, spec: ConfigSpec) -> dict[str, Any]:
        overridden = self.is_overridden(spec.key)
        effective = self.get(spec.key)
        secret = spec.secret
        default_value = None if secret else spec.default
        value = None if secret else effective
        has_value = bool(secret and effective not in (None, ""))
        if spec.type == "select":
            if default_value is not None:
                default_value = str(default_value)
            if value is not None:
                value = str(value)
        source = "db" if overridden else "default"
        return {
            "key": spec.key,
            "label": spec.label,
            "hint": spec.hint,
            "type": spec.type,
            "defaultValue": default_value,
            "value": value,
            "overridden": overridden,
            "secret": secret,
            "hasValue": has_value,
            "min": spec.min,
            "max": spec.max,
            "options": spec.options,
            "source": source,
            "required": spec.required,
            "allowEmpty": spec.allow_empty,
        }

    def groups(self) -> list[dict[str, Any]]:
        result = []
        for group in CORE_GROUPS:
            items = [self._to_view(spec) for spec in group.items]
            if not items:
                continue
            result.append(
                {
                    "code": group.code,
                    "label": group.label,
                    "description": group.description,
                    "items": items,
                }
            )
        return result

    def item_view(self, key: str) -> dict[str, Any]:
        spec = SPECS.get(key)
        if spec is None:
            raise BusinessException(f"配置项不存在: {key}")
        return self._to_view(spec)

    def public_values(self) -> dict[str, Any]:
        values: dict[str, Any] = {}
        for spec in SPECS.values():
            if not spec.public:
                continue
            value = self.get(spec.key)
            if value is not None:
                values[spec.key] = value
        return values

    def _serialize(self, spec: ConfigSpec, value: Any) -> str:
        coerced = _validate_value(spec, value)
        return json.dumps(coerced, ensure_ascii=False)

    def update(self, values: list[tuple[str, Any]] | dict[str, Any]) -> list[str]:
        entries = values.items() if isinstance(values, dict) else values
        changed: list[str] = []
        for key, value in entries:
            spec = SPECS.get(key)
            if spec is None:
                raise BusinessException(f"配置项 {key} 不存在")
            if spec.secret and (value is None or value == ""):
                continue
            if spec.required and (value is None or str(value).strip() == ""):
                raise BusinessException(f"请填写{spec.label}")
            row = self.db.execute(
                select(SysConfig).where(SysConfig.config_key == key)
            ).scalar_one_or_none()
            if row is None:
                row = SysConfig(config_key=key)
                self.db.add(row)
            row.config_value = self._serialize(spec, value)
            changed.append(key)
        self.db.flush()
        self.reload()
        return changed

    def reset(self, keys: list[str] | None = None) -> None:
        rows = self.db.execute(select(SysConfig)).scalars().all()
        if not keys:
            for row in rows:
                if row.config_key in SPECS:
                    self.db.delete(row)
        else:
            for key in keys:
                if key not in SPECS:
                    raise BusinessException(f"配置项不存在: {key}")
            key_set = set(keys)
            for row in rows:
                if row.config_key in key_set:
                    self.db.delete(row)
        self.db.flush()
        self.reload()
