# AGENTS.md

本仓库为 open-admin 框架本体（可嵌入后台管理系统，兼框架与示例应用两职）。开发时按需查阅：

- [README.md](README.md) — 项目概览 / 快速开始 / 开发命令与启动脚本 / 发版 / Skills
- [docs/open-admin/guide.md](docs/open-admin/guide.md) — 架构设计 / 核心架构模式 / 添加业务模块 / FAQ
- [docs/open-admin/development.md](docs/open-admin/development.md) — 开发规范（命名 / REST API / 前后端要点）
- [docs/open-admin/api.md](docs/open-admin/api.md) — 后端 + 前端 API 参考
- [docs/open-admin/config.md](docs/open-admin/config.md) — 全部配置项

## 关键约定

- 改动前先分清作用域：框架源码 `src/main/java` + 前端框架 `web/src/**`；`docs/framework-sync.json` 清单声明的框架文件（当前含 `docs/open-admin/` 与 `.opencode/skills/oa-*`）会按 tag 归档同步到业务项目，修改这些文件/清单 = 修改框架对外同步内容
- 修改框架后需先 `mvn clean install -DskipTests`
- 新增业务模块六步流程见 guide.md「添加业务模块」
- **代码注释**：只给实体描述、实体名与非自明字段加注释（`age`、`name` 这类一看就懂的字段不注释）；其余代码除非逻辑极复杂，否则不写注释，写了也要精简
- **前端 UI 定位**：面向正常业务人员的**桌面端**后台，**不把无障碍（a11y）与移动端适配**作为设计/评审关注点；样式优先走 `--oa-*` CSS 变量与 antd token，禁止硬编码颜色（否则暗色主题割裂）

## 版本发布

发版使用 `scripts/release.mjs`（跨平台，需 Node.js 18+）；完整参数、流程、Maven Central 发布额度与排障见 [README「发版」](README.md#发版)（README 为发版权威文档），脚本内置 `node scripts/release.mjs --help`。

发版提交只允许修改 `*/pom.xml`、`web/package.json` 与 `python/src/open_admin/__init__.py`；改动其他文件（如 `AGENTS.md`、`docs/`、`.opencode/skills/`）需先单独 commit。

> `docs/open-admin/`、`.opencode/skills/oa-*` 等框架同步文件由 `docs/framework-sync.json` 清单声明；`oa-upgrade-docs` skill 按清单从对应 tag 源码归档同步到业务项目。修改同步范围时需同步更新清单。