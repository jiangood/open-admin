# 从 Java 后端迁移到 Python 后端（MySQL）检查清单

> Python 后端与 Java 后端共用同一套固定 `/api` 路径协议和 MySQL 表命名习惯，但并非自动双向兼容；按本清单逐项验证。业务项目从框架层到数据层的完整迁移步骤见 [业务项目迁移到 Python 后端指南](../../docs/open-admin/migrate-business-to-python.md)。

## 1. 表结构

大部分业务表名/字段名遵循 Java 实体（`sys_user` / `sys_role` / `sys_org` / `sys_dict_type` / `sys_dict_item` / `sys_file` / `sys_log` / `sys_config` / `sys_article`）并且由 Alembic 建表。对照差异：

| 表 | 说明 |
|----|------|
| `sys_job` | Python 新增 `job_key`/`job_data`/`extra_info` 与 Java 对应；`job_data` 存 JSON 文本 |
| `sys_job_log` | Python 字段 `job_id` 代替 JPA 外键 `sys_job_id`；迁移旧记录时按 `sys_job_id` 回填 `job_id` |
| `sys_task_log` | Python 字段与 Java `SysTaskLog` 对齐；旧运行中记录启动时统一标记 `FAILED`「平台重启，任务中断」 |
| `sys_session` | Python 服务端会话表，Java（Tomcat 内存 Session）无对应数据，迁移后用户需重新登录 |
| `sys_user_role` / `sys_user_data_perm` | 关联表字段一致（`user_id` + `role_id` / `org_id`） |
| `sys_file` | `object_name`/`origin_name` 等字段已对齐；`status` 枚举字符串一致（`TEMP` / `IN_USE` / `PENDING_DELETE`） |
| `sys_config` | key/value 表结构一致，`config_key`/`config_value`；Python 配置项声明见 `core/config_specs.py` |

建议流程：

1. 先在独立 MySQL 测试库执行 `open-admin db upgrade`（或仓库内 `alembic upgrade head`）建表；
2. 用数据导出/同步脚本只迁移业务表数据（跳过 `sys_session`、`sys_job_log` 外键列需映射、旧 `sys_log` 可保留）；
3. 对照 Java 与 Python 内置字典（`dict_seed`）核对 `sys_dict_item`；
4. 文件对象：本地存储需同步 `sys.data-dir/upload` 下 `public/`、`private/` 目录结构；使用 S3 时配置相同 bucket/路径即可沿用 `object_name`。

## 2. 账号与密码

- Java 使用 Spring Security `BCryptPasswordEncoder`（`$2a$` 哈希），Python 使用 `bcrypt` 库；`bcrypt.checkpw` 通常可验证 `$2a$` 哈希，迁移前请在测试库用少量账号验证登录与改密。
- 初始管理员 `admin` 若旧密码仍是 Java 随机 `GEN-` 或历史默认密码，Python 启动时会按 `lastPasswordChangeTime` 为空要求首次登录改密。
- 登录失败计数为进程内存，不迁移。

## 3. 配置与运行参数

- Python 配置读取 `resources/application.yml` / `resources/application-{profile}.yml`（兼容旧位置当前目录 / `./config/`），所有配置都有默认值，业务项目不配置即沿用默认；环境变量按 yml 键大写加下划线覆盖。与 Java 键名不同的部分：`spring.datasource.url` → `database.url`（`DATABASE_URL`）、`spring.servlet.multipart.max-file-size` → `server.multipart.max-file-size`（`SERVER_MULTIPART_MAX_FILE_SIZE`）、`server.servlet.session.cookie.*` → `server.session.cookie.*`（`SERVER_SESSION_COOKIE_*`）、`spring.profiles.active` → `open-admin.profile`（`OPEN_ADMIN_PROFILE`）；`sys.*` / `server.address` / `server.port` 保持不变。系统参数默认值来自 `core/config_specs.py`，数据库覆盖值优先级最高。
- 文件存储默认 `LOCAL`，对象存储设 `sys.file.store-type: S3` 并配置 `sys.file.s3.*`（或环境变量 `SYS_FILE_STORE_TYPE=S3` 与 `SYS_FILE_S3_*`）。
- 定时任务使用 APScheduler（进程内调度）；Java Quartz 的 6/7 段 cron 支持转换为 APScheduler 表达式，`L`/`W`/`#` 等高级语法不支持，迁移时需检查任务 cron。
- 时区统一为 `Asia/Shanghai`（GMT+8），时间格式 `yyyy-MM-dd HH:mm:ss`。

## 4. 接口与前端

- 前端共用：接口固定 `/api/**`，无需 context path；Vite 只代理 `/api`。
- 未包含在 Java 框架但需业务侧自行确认的自定义 Controller：业务项目可按 [README](../README.md) 的扩展方式用 `app.include_router(..., prefix="/api")`、自定义 `Base` 模型、`resources/menu-*.yml` 菜单、`register_config_group(...)` 配置分组与 `@register_job` 定时任务接入。
- 验证顺序：登录/强制改密 → 用户/角色/组织 → 字典/配置 → 文件上传/预览/删除 → 文章 CRUD/文件引用 → 定时任务/后台任务/日志查看 → 邮件配置/发送。
