# open-admin（Python 后端）

`open-admin` 是 open-admin 的纯 Python 后端实现（PyPI 包名 `open-admin-py`，导入名 `open_admin`，FastAPI + SQLAlchemy 2 + Pydantic v2，要求 Python 3.10 及以上），复用 `@jiangood/open-admin` 的登录页、布局、菜单/权限、ProTable、字段组件和系统管理页面。前后端统一使用**写死的 `/api` 前缀**，不引入 servlet context-path 配置。

覆盖登录认证、用户/角色/组织机构、菜单权限、字典、系统参数、文件管理、操作日志、在线用户、个人中心、文章管理、定时任务、后台任务、运行日志查看与邮件配置，并支持 SQLite（默认）与 MySQL（MySQL 完整测试在 CI 中启动服务执行）。

## 作为依赖接入业务项目（PyPI）

```bash
# 基础（SQLite）
pip install open-admin-py

# 需要 MySQL / S3 对象存储时安装 extras
pip install 'open-admin-py[mysql]'
pip install 'open-admin-py[s3]'
pip install 'open-admin-py[mysql,s3]'
```

业务项目只需维护自己的模型、路由、菜单、配置分组和定时任务：

```python
# my_project/main.py
import my_project.models  # noqa: F401  # 先导入业务模型，注册到 Base.metadata
from my_project.routers import order_router

from open_admin import Settings, create_app, get_settings

settings = get_settings()
app = create_app(settings)
app.include_router(order_router, prefix="/api")
```

```bash
# 业务非代码文件统一放在项目根目录的 resources/ 下（application.yml、menu-*.yml）：
#   resources/application.yml / application-{profile}.yml
#   resources/menu-*.yml
uvicorn my_project.main:app --host 0.0.0.0 --port 8888
open-admin db upgrade    # 可选：用包内 Alembic 迁移升级表结构
```

完整可运行示例见 [`examples/business-project/`](examples/business-project/)。业务项目从 Java 后端迁移的完整步骤见 [Java → Python 业务项目迁移指南](../docs/open-admin/migrate-business-to-python.md)。公开扩展 API（`from open_admin import ...`）：

- 应用与配置：`create_app`、`get_settings`、`Settings`、`API_PREFIX`、`__version__`
- 数据库与模型：`Base`、`AuditMixin`、`get_db` / `DbSession`、`upgrade_database`
- 响应与权限：`ok`、`err`、`BusinessException`、`require_perm`、`get_current_user`、`write_log`
- 分页工具：`page_params`、`page_payload`、`paginate`、`apply_sort`
- 文件关联：`confirm_temp_files`、`discard_temp_files`
- 业务扩展：
  - 资源目录：`resources/` 统一放配置与菜单；`Settings(resources_dir=...)` / `OPEN_ADMIN_RESOURCES_DIR` 可指定其他目录（兼容旧的 `OPEN_ADMIN_MENU_DIR` / `Settings(menu_dir=...)`）
  - 系统参数分组：`register_config_group(ConfigGroupDef(code=..., label=..., items=[ConfigSpec(...)]), replace=True)`，启动前注册后自动出现在「系统管理 → 系统参数」
  - 定时任务：`@register_job(label=...)`，业务模块在 `create_app()` 前导入即可自动注册
  - 自定义路由：`app.include_router(router, prefix="/api")`（`create_app()` 返回的应用会把业务路由排在 `/api` 静态资源之前）

## 快速开始（框架开发/独立运行）

### 1. 安装依赖

```bash
cd python
python3 -m venv .venv
. .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e '.[dev]'
```

### 2. 启动后端

```bash
open-admin serve
# 等价于: uvicorn open_admin.app:create_app --factory --host 127.0.0.1 --port 8888
```

默认监听 `127.0.0.1:8888`，所有接口与后端静态资源统一挂在固定的 `/api` 前缀下：

- `/api/**`（登录与系统管理接口）
- `/api/file/**`（文件预览）
- `/api/avatars/**`（内置头像）
- `/api/tinymce/**`（TinyMCE 静态资源）

前端 `web/src/framework/utils/ApiConfig.ts` 默认返回固定前缀 `/api`（不是配置项），`web/vite.config.js` 只需代理 `/api` 一条规则：

```js
proxy: {
    '/api': {target: 'http://127.0.0.1:8888', changeOrigin: true, ws: true},
}
```

```bash
# 另一个终端，仓库根目录
cd web
npm install
npm run dev     # http://localhost:7777
```

首次启动自动建表并初始化种子数据；管理员账号 `admin` 的初始密码为随机 `GEN-` 开头密码，**只打印在标准输出**（标记 `[INITIAL-ADMIN-PASSWORD]`），首次登录会被强制要求修改密码。后续启动若仍未改密，只输出 `[ADMIN-PASSWORD-CHECK]` 提醒，不重复输出密码。

### 3. 生产部署

```bash
open-admin serve
```

后端只提供固定的 `/api/**`，没有 servlet context 或环境变量配置。前端构建产物 `web/dist` 由静态服务器托管，Nginx 只需一条反向代理：

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:8888;
}
```

也可以直接用 Docker Compose 一键启动「Python 后端 + Nginx 静态前端」：

```bash
cd web && npm install && npm run build && cd ../python
docker compose up -d --build
# 访问 http://localhost:8080
```

- `python/Dockerfile` 构建纯后端镜像（数据卷 `/data`，默认监听 8888）；
- `python/docker-compose.yml` + `python/nginx.conf` 提供 Nginx 托管 `web/dist` 并将 `/api/` 反向代理到后端（注意 `proxy_pass` 不带尾斜杠以保留 `/api/` 前缀）；
- CI 的 `docker` job 会实际构建镜像并启动容器做 `/api/public/site-info`、头像与 TinyMCE 冒烟检查。

## 配置项（application.yml / 环境变量）

所有配置项都有默认值，业务项目**可以不放 `application.yml`**，需要覆盖时在项目根目录的 `resources/` 下放 `application.yml`（`resources/application.yml`）只写差异项即可；兼容旧位置当前目录或 `./config/`（`resources/` 优先）。环境变量优先级高于配置文件。另支持 `application-{profile}.yml`（与 `application.yml` 同目录），通过 `open-admin.profile` 或 `OPEN_ADMIN_PROFILE` 激活（可用逗号分隔多个 profile）。配置文件路径也可用 `OPEN_ADMIN_CONFIG` 指定（传目录时也会查找其下的 `resources/application.yml`）。

最小覆盖示例：

```yaml
sys:
  data-dir: /data
  file:
    store-type: S3
server:
  multipart:
    max-file-size: 100MB
database:
  url: mysql+pymysql://user:password@127.0.0.1:3306/open_admin?charset=utf8mb4
```

`application-prod.yml` 覆盖示例：

```yaml
server:
  session:
    cookie:
      same-site: none
sys:
  allowed-origins:
    - https://tauri.localhost
```

- 环境变量名为 yml 键转为大写并用 `_` 连接（如 `sys.data-dir` → `SYS_DATA_DIR`、`server.session.cookie.same-site` → `SERVER_SESSION_COOKIE_SAME_SITE`）。
- 支持占位符 `${sys.data-dir}` / `${SYS_FILE_S3_ACCESS_KEY:}`（先查环境变量，再查 yml 值，最后用默认值）。

| `application.yml` 键 | 环境变量覆盖 | 默认值 / 说明 |
|---|---|---|
| `sys.data-dir` | `SYS_DATA_DIR` | 当前目录下的 `data`；SQLite 文件、上传文件、日志均在其下派生 |
| `database.url` | `DATABASE_URL` | 空，默认 SQLite `<data-dir>/open-admin.db`；可配置 SQLite/MySQL 连接串 |
| `server.address` / `server.port` | `SERVER_ADDRESS` / `SERVER_PORT` | `127.0.0.1` / `8888` |
| `server.multipart.max-file-size` | `SERVER_MULTIPART_MAX_FILE_SIZE` | `20MB`；支持 `20MB`、`100MB` 等写法 |
| `sys.file.allow-upload` | `SYS_FILE_ALLOW_UPLOAD` | `docx,xlsx,pdf,png,jpg,jpeg,webp,mp3,mp4,wav,txt,csv` |
| `sys.file.upload-path` | `SYS_FILE_UPLOAD_PATH` | `<data-dir>/upload`，支持 `${sys.data-dir}` 占位符 |
| `sys.file.clean-temp-minutes` | `SYS_FILE_CLEAN_TEMP_MINUTES` | `120` |
| `sys.maximum-sessions` | `SYS_MAXIMUM_SESSIONS` | `5` |
| `sys.max-sessions-prevents-login` | `SYS_MAX_SESSIONS_PREVENTS_LOGIN` | `true`（并发超限时阻止新登录，`false` 为踢出旧会话） |
| `sys.session-idle-time` | `SYS_SESSION_IDLE_TIME` | `180`（分钟） |
| `sys.remember-me-days` | `SYS_REMEMBER_ME_DAYS` | `7` |
| `sys.login-lock-max-attempts` / `sys.login-lock-minutes` | `SYS_LOGIN_LOCK_MAX_ATTEMPTS` / `SYS_LOGIN_LOCK_MINUTES` | `10` / `5` |
| `sys.concurrent-login-message` / `sys.concurrent-login-blocked-message` | `SYS_CONCURRENT_LOGIN_MESSAGE` / `SYS_CONCURRENT_LOGIN_BLOCKED_MESSAGE` | 默认中文提示文案 |
| `sys.copyright` | `SYS_COPYRIGHT` | `open-admin` |
| `sys.allowed-origins` | `SYS_ALLOWED_ORIGINS` | 空；跨源携带凭证来源列表（yml 列表或逗号分隔；禁止 `*`） |
| `server.session.cookie.name` | `SERVER_SESSION_COOKIE_NAME` | `JSESSIONID` |
| `server.session.cookie.same-site` | `SERVER_SESSION_COOKIE_SAME_SITE` | `lax`；可选 `lax` / `strict` / `none` |
| `server.session.cookie.secure` | `SERVER_SESSION_COOKIE_SECURE` | `false`；`SameSite=None` 时自动启用 |
| `sys.job-enable` / `sys.job-auto-register` | `SYS_JOB_ENABLE` / `SYS_JOB_AUTO_REGISTER` | `true` / `true` |
| `sys.job-log-retain-days` / `sys.job-log-size-warn-mb` | `SYS_JOB_LOG_RETAIN_DAYS` / `SYS_JOB_LOG_SIZE_WARN_MB` | `30` / `1024` |
| `sys.file.store-type` | `SYS_FILE_STORE_TYPE` | `LOCAL`（本地）/ `S3`（对象存储） |
| `sys.file.s3.endpoint` | `SYS_FILE_S3_ENDPOINT` | 空 |
| `sys.file.s3.region` | `SYS_FILE_S3_REGION` | `us-east-1` |
| `sys.file.s3.access-key` / `sys.file.s3.secret-key` | `SYS_FILE_S3_ACCESS_KEY` / `SYS_FILE_S3_SECRET_KEY` | 空 |
| `sys.file.s3.bucket-name` | `SYS_FILE_S3_BUCKET_NAME` | 空 |
| `sys.file.s3.path-style-access` | `SYS_FILE_S3_PATH_STYLE_ACCESS` | `true`（MinIO/RustFS 通常为 true） |
| `open-admin.profile` | `OPEN_ADMIN_PROFILE` | 空；激活 `application-{profile}.yml` |
| `open-admin.resources-dir` | `OPEN_ADMIN_RESOURCES_DIR` | 空；业务资源目录，默认当前目录的 `resources/`（放 `application.yml`、`menu-*.yml`） |
| `open-admin.menu-dir` | `OPEN_ADMIN_MENU_DIR` | 空；额外菜单目录（兼容项，推荐使用 `resources/`） |
| `open-admin.debug` | `OPEN_ADMIN_DEBUG` | `false` |
| - | `OPEN_ADMIN_CONFIG` | 指定配置文件或目录路径 |

系统标题、主题色、菜单模式等运行时可改配置在「系统管理 → 系统参数」中维护，保存后立即生效。

### 跨源客户端（Tauri / WebView 等）

页面源与接口源不同时，需要把客户端源加入白名单并允许跨站 Cookie（Web 同源访问不受影响）：

```yaml
sys:
  allowed-origins:
    - https://tauri.localhost
    - https://example.com
server:
  session:
    cookie:
      same-site: none
```

- 跨源请求启用 CORS（`allowCredentials=true`，仅白名单来源），预检请求不经过登录校验；响应暴露 `Content-Disposition` / `Content-Range` / `Accept-Ranges` / `Content-Length`
- 内嵌客户端可在页面脚本前注入 `window.__OPEN_ADMIN_API_BASE__ = 'https://api.example.com'`：传入 origin 时框架自动补 `/api`，也可传完整 API 地址 `https://api.example.com/api`；`HttpClient`、`apiUrl()`、`UrlUtils.contextPath()`、文件/头像/下载/WebSocket 地址都会使用该地址
- 未注入时默认使用 `/api`；业务页面应使用 `apiUrl()` / `UrlUtils.contextPath()` 生成资源地址，不要硬编码 origin

## 数据库

### SQLite（默认，零依赖）

默认文件：`python/data/open-admin.db`；上传目录：`python/data/upload`。启动时自动建表并写入幂等种子数据。

### MySQL

```sql
CREATE DATABASE open_admin CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

```bash
export DATABASE_URL='mysql+pymysql://root:password@127.0.0.1:3306/open_admin?charset=utf8mb4'
open-admin db upgrade      # 可选：执行包内 Alembic 迁移；应用启动也会自动建表
open-admin serve
```

支持 `mysql://` 简写（自动转为 `mysql+pymysql://`），依赖 `pymysql`（安装 `open-admin-py[mysql]` 或 `pip install -e '.[dev]'`）。

### Alembic 迁移

迁移脚本随包发布，位于 `open_admin.migrations`，安装 wheel 后无需复制源码即可执行：

```bash
open-admin db upgrade            # 升级到 head（默认）
open-admin db downgrade -1       # 回退一个版本
open-admin db current            # 查看当前版本
open-admin db history            # 查看迁移历史
```

框架仓库内开发也可直接使用 `alembic upgrade head`（`alembic.ini` 已指向 `src/open_admin/migrations`）。首版迁移 `versions/0001_initial.py` 创建全部表；后续修改 `models.py` 后可继续用 Alembic 生成增量迁移。业务项目如需独立迁移，可在自己的 Alembic 配置中引入 `open_admin` 的迁移或使用启动时的自动建表。

## 命令行

```bash
open-admin serve                  # 启动 HTTP 服务
open-admin init-db                # 建表 + 幂等种子数据
open-admin reset-admin-password   # 随机重置 admin 密码（仅输出到 stdout），下次登录强制改密
open-admin clean-temp-files       # 清理过期临时文件与待删除文件
```

等价的 `python -m open_admin <command>` 也可用。

## 目录结构

```
python/
├── pyproject.toml              # PyPI 包元数据（name=open-admin-py，动态版本取自 __init__.__version__）
├── LICENSE                     # Apache-2.0
├── alembic.ini                 # 框架仓库内 Alembic 开发配置
├── examples/business-project/  # 业务项目接入示例（模型/路由/菜单/配置分组/任务）
├── src/open_admin/
│   ├── __init__.py             # 对外公开 API 与 __version__
│   ├── app.py                  # create_app() 工厂、路由挂载、静态资源、业务路由排序
│   ├── config.py               # resources/application.yml / 环境变量配置（与 Java 同名键）
│   ├── database.py             # engine/session、包内 Alembic 迁移辅助
│   ├── models.py               # SQLAlchemy 模型（sys_user / sys_role / sys_org / ...）
│   ├── migrations/             # 随包发布的 Alembic 迁移脚本
│   ├── core/
│   │   ├── response.py         # AjaxResult 响应壳
│   │   ├── security.py         # 密码编解码、会话、权限校验、登录锁定
│   │   ├── menus.py            # menu*.yml 加载与菜单权限
│   │   ├── config_specs.py     # 系统参数声明、配置服务与业务分组注册
│   │   ├── files.py            # 本地文件存储、临时文件确认/丢弃/清理
│   │   ├── seed.py             # 种子数据与内置字典
│   │   └── utils.py            # 分页、树、时间、密码工具
│   ├── schemas/                # Pydantic API 模型（入参校验/出参 camelCase，按业务域拆分）
│   ├── services/               # 业务服务层（article/dict/org/role/user/file/job/log/config 等，供 router 调用）
│   ├── routers/                # auth/public/user/role/org/dict/config/file/article/log
│   ├── resources/menu.yml      # 框架默认菜单（与 Java 框架 menu.yml 结构一致）
│   └── static/api/             # 静态资源目录即 URL 前缀（avatars/、tinymce/、public/）
└── tests/                      # pytest 契约/流程/扩展/打包测试
```

## 业务模块开发

以 `routers/dict.py` + `services/dict.py` + `schemas/dict.py` + `models.SysDictType` 或 `routers/article.py` + `services/article.py` + `schemas/article.py` + `models.SysArticle` 或 [`examples/business-project/`](examples/business-project/) 为示例，新增业务模块通常包含：

1. 在业务项目中继承 `Base` / `AuditMixin` 定义表模型（并在 `create_app()` 前导入）；
2. 新建 `APIRouter`：分页/详情/创建/更新/删除，返回 `ok(...)` / `err(...)`，通过 `app.include_router(router, prefix="/api")` 挂载；入参/出参用 Pydantic 模型（`alias_generator=to_camel`）保持 JSON camelCase 协议，路由用同步 `def` 时数据库会话自动在线程池执行，不在事件循环里阻塞；业务逻辑放 service，路由保持薄；
3. 用 `Depends(require_perm("resource:action"))` 做后端权限校验，并在项目根目录 `resources/menu-*.yml` 声明菜单与权限码（`OPEN_ADMIN_RESOURCES_DIR` 可指定其他资源目录）；
4. 含文件字段时调用 `confirm_temp_files` / `discard_temp_files`（与保存放在同一事务内，并注意更新时先丢弃旧引用再确认新引用）；
5. 写日志使用 `write_log(...)`；
6. 业务配置分组使用 `register_config_group(...)`，定时任务使用 `@register_job(...)`。

分页直接使用 `open_admin` 导出的 `page_params / page_payload / paginate / apply_sort`（也可从 `open_admin.core.web` 导入），响应结构与前端 ProTable 期望的 Spring Page JSON 一致（`page` 从 1 开始、`content`、`totalElements`、`size` 等，返回的 `size` 会反馈给 ProTable）。

## 前端兼容说明

- 响应壳：`{success, code, data, message, traceId, ...extData}`（`extData` 平铺到顶层，兼容 TinyMCE 上传返回 `location`）。
- 401：HTTP 401 + `code=401`（前端触发登录过期弹窗）；无权限：HTTP 200 + `success=false, code=403`。
- 登录密码传输：解码前端 `base64(codePoint + index + 2)` 编码，不修改前端逻辑。
- 分页：`page` 1-based、`size`、`sort=field,asc|desc`，返回 `page/size/content/empty/first/last/number/numberOfElements/totalPages/totalElements`。
- 菜单：兼容 `menus:` YAML 结构（`pid`/`seq`/`type: divider`/`perms`/`path`/`icon`），同一菜单 id 重复定义启动报错。
- 固定 `/api` 前缀：后端路由全部挂在 `/api` 下；前端 `ApiConfig.ts` 写死默认值 `/api`；`web/.env*` 不再配置 `VITE_SERVER_SERVLET_CONTEXT_PATH`；生产反向代理只需转发 `/api`。
- 静态资源按目录结构直接映射：`python/src/open_admin/static/api/**` 对应 URL `/api/**`（`api/avatars/avatar-*.svg`、`api/tinymce/tinymce.min.js` 分别提供 `/api/avatars/...`、`/api/tinymce/...`），新增资源只需放进 `static/api/` 对应子目录，无需维护路由映射。
- 文件直传：本地存储对 `POST /api/sys-file/direct-upload/prepare` 返回 `supported=false`，前端自动回退到 `/api/sys-file/upload`；`S3` 模式返回预签名 PUT / 分片上传参数，前端按契约直传对象存储；`/api/file/{objectName}` 支持缩略图参数 `?thumb=1` 与图片/PDF/视频预览；`public/` 前缀文件可匿名预览（登录页文章图片等），`private/` 前缀仍需登录；本地与 S3 存储的预览均支持 HTTP Range 分段读取（S3 流式转发，不整对象读入内存）。
- 操作日志：登录/失败/登出与各业务写操作记录操作者账号、耗时、敏感参数脱敏；登录接口按 IP 限制 10 次/60 秒。
- 后端生成并返回给浏览器的地址也带 `/api`（上传返回 `location` 为 `/api/file/{objectName}`，头像预设 `url` 为 `/api/avatars/avatar-N.svg`），可直接被浏览器加载。

## 构建与发布 PyPI

```bash
cd python
python -m build          # 生成 dist/open_admin_py-<版本>-py3-none-any.whl 与 .tar.gz
python -m twine check dist/*
```

- 版本号与仓库统一：`vX.Y.Z` 正式版对应 PyPI `X.Y.Z`；开发中版本使用 PEP 440 `X.Y.Z.dev0`，不发布到公共 PyPI
- 根仓库执行 `node scripts/release.mjs X.Y.Z` 时会同步更新 `pom.xml`、`web/package.json`、`python/src/open_admin/__init__.py`
- 推送 `vX.Y.Z` tag 后，`.github/workflows/publish.yml` 的 `python-publish` job 会校验版本、执行 ruff + pytest、构建并发布到 PyPI，同时把 wheel/sdist 附加到 GitHub Release
- 首次发布前需在 PyPI 配置 Pending Trusted Publisher：PyPI Project Name = `open-admin-py`，Owner = `jiangood`，Repository = `open-admin`，Workflow = `publish.yml`，Environment = `pypi`（GitHub 仓库 Settings → Environments 中创建同名 `pypi` 环境）
- 预览版发布：`node scripts/preview.mjs py 3.4.4-rc1`（也接受 `3.4.4rc1` 输入）会在当前 HEAD 创建 tag `preview-py-v3.4.4-rc1` 并只触发 Python 发布；CI 临时将包版本设为 PEP 440 `3.4.4rc1` 后作为预发布上传到 PyPI，不修改仓库版本文件，也不发布 Maven/npm。普通 `pip install open-admin-py` 默认不会选中预发布，需使用 `pip install --pre open-admin-py` 或指定精确版本；同一预览版本号不可重复上传。支持 `--dry-run` / `--no-push`

## 测试

```bash
cd python
pytest -q
# 如提供 MySQL 测试库，可运行同一套集成测试（见 tests/test_mysql.py）
TEST_DATABASE_URL='mysql+pymysql://root:password@127.0.0.1:3306/open_admin_test?charset=utf8mb4' pytest -q
# 静态检查（包含业务项目示例）
ruff check src tests examples
```

首版范围与差异详见 [docs/compat-matrix.md](docs/compat-matrix.md)。
