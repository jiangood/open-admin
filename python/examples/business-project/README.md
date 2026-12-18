# 业务项目接入示例

演示业务项目如何把 `open-admin-py` 作为依赖使用：

- `biz_demo/models.py`：业务表继承 `Base` + `AuditMixin`
- `biz_demo/routers.py`：自定义 FastAPI 路由，使用 `require_perm` / `write_log` / 分页响应
- `biz_demo/config.py`：`register_config_group` 注册业务系统参数分组
- `biz_demo/jobs.py`：`@register_job` 注册业务定时任务
- `resources/menu-biz-demo.yml`：业务菜单与权限码（框架自动加载 `resources/menu*.yml`，也可通过 `Settings(resources_dir=...)` 指定目录）

## 本地运行

在仓库根目录执行：

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e './python[dev]'
pip install -e './python/examples/business-project[dev]'
SYS_DATA_DIR=./data/biz-demo uvicorn biz_demo.main:app --port 8888
```

首次启动日志中会输出 `admin` 初始密码；前端页面放在 `web/src/pages/biz/order/index.jsx` 即可访问 `/biz/order`。

## 测试扩展点

```bash
SYS_DATA_DIR=./data/biz-demo-test python - <<'PY'
from fastapi.testclient import TestClient
from biz_demo.main import build_app

app = build_app()
client = TestClient(app)
site = client.get("/api/public/site-info").json()["data"]
assert site["config"]["biz.demo.greeting"] == "欢迎使用业务示例"
print("extension smoke ok")
PY
```
