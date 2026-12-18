# Python 后端兼容矩阵

> 目标：复用 `@jiangood/open-admin` 前端，忠实实现其依赖的 HTTP 协议与系统管理页面接口。前后端统一使用写死的 `/api` 路径前缀，不使用 servlet context-path 配置。

## 协议与通用能力

| 项 | 状态 | 说明 |
|---|---|---|
| `AjaxResult` 响应壳 `{success, code, data, message, traceId, ...extData}` | ✅ | `extData` 平铺到顶层（TinyMCE 上传依赖 `location`） |
| 未登录 HTTP 401 + `code=401` | ✅ | 触发前端 `loginExpired` 弹窗 |
| 无权限 HTTP 200 + `success=false, code=403` | ✅ | 与 Java `AjaxResult.FORBIDDEN` 一致 |
| 分页 `page` 1-based / `size` / `sort=field,asc|desc` | ✅ | 输出 Spring Page 兼容字段，字段白名单防注入 |
| 时间格式 `yyyy-MM-dd HH:mm:ss`（GMT+8） | ✅ | 服务端统一按 Asia/Shanghai |
| ID 使用 UUIDv7 字符串（32 位 hex） | ✅ | `models.uuid7()` |
| 固定 `/api` 前缀（无 servlet context） | ✅ | 后端路由全部挂在 `/api` 下；前端 `ApiConfig.ts` 固定 `/api`；Vite 只代理一条 `/api` |
| CORS / 跨源 Cookie | ✅ | 默认同源代理；配置 `sys.allowed-origins`（或 `SYS_ALLOWED_ORIGINS`）后启用 CORS（`allowCredentials=true`，仅白名单来源，禁止 `*`），支持 `SameSite=None; Secure` 会话 Cookie；前端支持运行时 `window.__OPEN_ADMIN_API_BASE__` 覆盖 |
| 操作日志 + traceId | ✅ | 登录/失败/登出及业务写操作写入 `sys_log`；自动从当前会话补齐操作者账号与请求耗时，参数脱敏 |

## 认证与权限

| 能力 | 状态 | 说明 |
|---|---|---|
| `POST /api/auth/login` | ✅ | 解码前端密码编码；校验强度；失败返回 10001/10002/10003/10004/10005 |
| `POST /api/auth/logout` | ✅ | 销毁会话、清 Cookie、记录「认证-登出」 |
| 初始管理员随机 `GEN-` 密码仅 stdout | ✅ | 首次登录 `needUpdatePwd=true` 强制改密 |
| 登录失败锁定 | ✅ | 阈值/时长可配置；进程内计数（多 worker 不共享） |
| 登录限流 | ✅ | 与 Java `@RateLimit(10/60s)` 对齐，按客户端 IP 滑动窗口限制 |
| Remember-me / 会话空闲超时 | ✅ | 服务端会话表 `sys_session`，支持持久 Cookie |
| 最大并发会话（阻止新登录 / 踢出旧会话） | ✅ | 默认 5、阻止新登录，返回 `code=10005` |
| 用户→角色→菜单/按钮权限 | ✅ | 权限码 `{菜单id}:{code}`，管理员 `*` + 全部权限码 |
| 数据权限（ALL / LEVEL / CHILDREN / CUSTOM） | ✅ | 用于机构/用户可见范围与个人中心权限视图 |
| 菜单 YAML `menu.yml` / `menu-*.yml` | ✅ | 兼容 `menus:` 结构；自动加载项目根目录 `resources/menu*.yml`（`open-admin.resources-dir` / `OPEN_ADMIN_RESOURCES_DIR` 可覆盖），兼容 `open-admin.menu-dir` / `OPEN_ADMIN_MENU_DIR`；重复 id 启动报错 |
| 密码强度规则 | ✅ | ASCII 1–64、至少 8 位且 3 类字符；拒绝 `GEN-` 前缀自选密码 |

## 系统管理接口

| 模块 | 接口 | 状态 | 备注 |
|---|---|---|---|
| 公共 | `/api/public/site-info`、`login-info`、`avatar-presets` | ✅ | 含配置公开值、全量字典、站点文章分组 |
| 框架壳 | `/api/menu-info`、`/api/user-center/*`、`/api/my-orgs`、`/api/switch-org` | ✅ | 快捷菜单、会话管理、最近操作、权限视图 |
| 用户 | `/api/sys-user/*` | ✅ | page / by-ids / create / update / delete / pwd-strength / reset-pwd / options / get-perm-info / grant-perm / tree |
| 角色 | `/api/sys-role/*` | ✅ | page / CRUD / biz-tree / own-perms / perm-tree-table / save-perms / user-list / user-page / user-by-ids / get / grant-users / options |
| 组织机构 | `/api/sys-org/*` | ✅ | tree / CRUD / detail / type-options / sort / all-tree / unit-tree / dept-tree |
| 菜单 | `/api/sys-menu/menu-tree` | ✅ | TreeOption 结构 |
| 字典 | `/api/dict/*` | ✅ | 类型树/CRUD/选项、字典项分页/CRUD；内置枚举字典幂等同步 |
| 系统参数 | `/api/sys-config/*` | ✅ | items / system / update / reset / value；声明式配置定义；运行参数页正确显示本地/S3 存储方式与日志目录 |
| 文件 | `/api/sys-file/*`、`/api/file/{objectName}`、`/api/tinymce/*`、`/api/avatars/*` | ✅ | 上传、图片+缩略图、预览、下载、删除/批量删除、目录树；首次/CLI 清理临时文件；本地存储；静态资源目录即 URL（`static/api/**` → `/api/**`）；`public/` 文件匿名预览，本地预览支持 HTTP Range |
| 文章 | `/api/article/*` | ✅ | 分页/CRUD/get-by-code/list-by-position；文件确认/丢弃事务 |
| 操作日志 | `/api/sys-log/page` | ✅ | 条件查询、时间范围、分页 |
| 在线用户 | `/api/sys-online-user/*` | ✅ | DB 会话视图、最近操作关联、强制下线 |

## 已补齐能力（阶段一）

| 模块 | 接口 | 状态 | 说明 |
|---|---|---|---|
| 定时任务 | `/api/job/**` | ✅ | 分页/详情/CRUD/执行记录/统计/日志占用/任务类选项/参数字段/导入/触发/中断；APScheduler 调度，支持 6/7 段 Quartz cron（`?` 转 `*`，不支持 `L/W/#` 高级语法）；内置 `CleanTempFileJob` 与 `MemoryMonitorJob`；启动清扫僵死 RUNNING 执行记录、按 `job_log_retain_days` 清理过期记录与日志文件（启动 + 每日 03:30）；菜单已恢复 |
| 后台任务 | `/api/sys/task/**` | ✅ | 分页、详情、取消登记；启动时将遗留 RUNNING 任务标记为 FAILED「平台重启，任务中断」；菜单已恢复 |
| 运行日志 | `/api/sys/log/**` | ✅ | 按 key 前缀鉴权（`job`→`job:read`，`task/{logId}` 按任务 permission 动态鉴权）；支持 raw 纯文本、分片段 JSON `{content,nextOffset,eof}`、单次上限 4MB、UTF-8 边界切分 |
| 邮件发送 | 系统参数「邮件发送」分组 + `core.mail.MailService` | ✅ | QQ/企业邮/163/126/Outlook/Gmail/阿里企业邮；支持 HTML、附件、内联图片、HTTP/SOCKS5 代理；授权码为 secret 字段（留空不覆盖） |
| 临时文件清理 | `CleanTempFileJob` | ✅ | 自动注册默认定时任务（每日 03:00），标记过期临时文件/孤儿文件并删除待删记录；文件管理页清理逻辑与 CLI 保留 |
| 对象存储 / 直传 | `/api/sys-file/direct-upload/**`、`core/files.py` | ✅ | `LOCAL`（默认）与 `S3`（boto3，endpoint/region/path-style）；S3 支持预签名 PUT、分片上传 part-url/complete/abort、服务端代理上传与 S3 预览/下载/删除；fake client 单测 + moto S3 HTTP 服务端到端验证通过 |

## 尚未包含 / 后续阶段


| 项 | 说明 |
|---|---|
| 真实云端对象存储/生产环境联调 | moto S3 HTTP 服务端已端到端验证（预签名 PUT、分片上传、代理上传/预览/下载/删除）；真实 S3/MinIO/RustFS 需在目标环境再跑一遍集成测试 |
| Docker 镜像构建 | ✅ Dockerfile 与 `docker-compose.yml`/`nginx.conf` 已提供；CI 增加镜像构建与容器启动冒烟 job（本地容器无 Docker daemon，实际构建由 CI 执行） |

## 与 Java 实现的已知差异

- 会话数据存储在数据库表 `sys_session`（Java 为 Tomcat 内存 Session），因此多实例共享在线会话；会话过期由每次请求访问时惰性校验，无独立后台 Session 清理线程。
- 登录失败只保留锁定与 IP 限流（10 次/60 秒），未实现 Java 失败次数下的指数退避等待（1/2/4/8 秒）。
- 上传文件按后缀白名单与禁止后缀校验，未做 Java `FileTypeUtil` 文件头魔数检测（例如伪装后缀的可执行文件、WebP 后缀自动纠正）。
- S3 预览/下载当前由服务端读取整个对象后返回，未透传 HTTP Range 分段流（本地存储已由 FileResponse 支持 Range/206）。
- 默认按同源代理部署（Vite/Nginx 将 `/api` 转发到后端）；跨源客户端需配置 `sys.allowed-origins` / `SYS_ALLOWED_ORIGINS` 与跨站 Cookie（`server.session.cookie.same-site: none` / `SERVER_SESSION_COOKIE_SAME_SITE=none` 时自动 Secure）。
- 操作日志仅记录显式埋点的业务写操作及认证流程；业务操作失败（抛异常/校验失败）和 `@Log` 级别的方法级失败记录未自动落库，耗时通过请求中间件统一补齐。
- 登录失败计数保存在当前进程内存，多 worker/多实例部署时锁定计数不共享。
- 定时任务调度使用 APScheduler（进程内调度），不是 Quartz 集群；多实例部署下各实例都会触发同一启用的任务（后续可接入分布式锁/单实例调度）。
- 密码哈希统一使用 bcrypt（Python `bcrypt` 库）；未做与 Java 数据库用户的直接互操作迁移。
- 菜单 `menu-info` 的 `menuTree` 节点额外保留了 `parentKey`（Java 端为 `@JsonIgnore`，前端不受影响）。
- 系统参数页提供 `site` / `ui` / `mail` 三个分组。
- 不实现 servlet context，也不使用 `VITE_SERVER_SERVLET_CONTEXT_PATH` 配置：后端固定挂在 `/api` 下（原 `/admin` 前缀被 `/api` 替代，接口为 `/api/auth/**`、`/api/sys-user/**`、`/api/file/**` 等）；前端 `ApiConfig.ts` 默认返回 `/api`，原页面/组件里的 `admin/...` 调用已改为直接写资源路径；`web/vite.config.js` 只代理 `/api`；生产反向代理也只需转发 `/api`。

## 验证记录

- `pytest -q`（SQLite）：`tests/test_parity_gaps.py` 覆盖登录限流、公开/私有文件预览与 Range、审计操作者/耗时、MemoryMonitorJob、僵死执行记录/过期日志清理、S3 系统参数展示；`tests/test_cross_origin.py` 覆盖跨源 CORS 预检/白名单/响应头暴露与 `SameSite=None; Secure` 会话 Cookie；`tests/test_extension.py` 覆盖公开 API、业务配置分组注册、业务路由优先于 `/api` 静态挂载、包内 Alembic 迁移。
- Python 运行时：`requires-python >=3.10`，CI SQLite 测试覆盖 3.10 与 3.11；代码与依赖链兼容 Python 3.10（`ruff target-version = py310`）。
- Python 包打包：PyPI 包名 `open-admin-py`，动态版本与仓库统一（正式 `X.Y.Z` / 开发 `X.Y.Z.dev0`），可选 extras `[mysql]`/`[s3]`；`python -m build` 生成 wheel/sdist，`twine check` 通过；wheel 内含 `migrations/`、`resources/menu.yml`、`static/api/**`；CI `package` job 验证 wheel 内容、干净环境安装、`open-admin db upgrade/init-db`、业务示例项目扩展点。
- `pytest -q`（MySQL 8.4，独立测试库 `open_admin_py_test`，可通过 `TEST_DATABASE_URL` 本地执行或由 CI 临时启动 MySQL 服务运行）：全量通过。
- `ruff check src tests`：All checks passed。
- S3 真实 HTTP 路径（moto server + boto3）：代理上传/下载/预览、预签名 PUT、分片上传、abort、删除全部通过。
- Vite 开发服务器（端口 7777）只代理 `/api`，通过 `/api/...` 访问登录、文件上传、文章、头像与 TinyMCE 静态资源正常；直连后端访问 `/admin`、`/file`、`/avatars` 返回 404。
- Alembic `upgrade head` 在 SQLite 上创建全部 16 张表通过；MySQL 方言 DDL 编译检查通过（可选 MySQL 集成测试见 `tests/test_mysql.py`）。
- 数据库支持范围：SQLite（默认）+ MySQL；不包含 PostgreSQL。
