# Windows 项目盘点

核对目录为 `C:\xjs\rexak-agent`。本地 HEAD 为 `94bd7317210ebeb62276554e7d2cafb268adaee2`（master）。`git rev-list --left-right --count HEAD...origin/master` 返回 `0 0`，这里的远端分支指本地跟踪引用。开始时已跟踪文件无改动，`git status --porcelain=v1 -uall` 统计出 35,572 个未跟踪路径。整目录归档会把历史实验、本机数据和比赛材料带入迁移范围。

| 组件 | 当前来源与版本 | 状态存放 |
| --- | --- | --- |
| Main / API / Runner | `pyproject.toml`、`uv.lock`、`.python-version`。Main 环境基线 Python 3.12，项目允许 3.12 至 3.13。FastAPI/Uvicorn、LangChain/LangGraph、psycopg、Alembic、SQLAlchemy。官方 `create_agent` 在 `agent/factory.py:304` | 业务表、Checkpoint、LangGraph Store 分别由现有层维护 |
| Worker | `worker/package.json`、`worker/package-lock.json`，Node ≥22.19.0、npm 锁文件、A2A SDK 1.3.0、Pi agent/core 与 pi-ai 1.5.0。TypeScript 编译输出 `worker/dist` | 独立 `ultra_worker` schema，凭据文件由 Linux/Windows 各自的配置路径保存 |
| Web | `web/package.json` 声明 Node ≥20，锁 pnpm 11.22.0，使用 `web/pnpm-lock.yaml`。React/Vite，构建后由 API 在 `/console/` 提供 `web/dist` | 编译产物可重建。开发代理见 `web/vite.config.ts` |
| PostgreSQL | `compose.yaml` 只有 postgres 服务，镜像声明 `postgres:16.4-alpine`，本地发布 `127.0.0.1:55432`，卷 `workbench-pgdata`，容器内 `/var/lib/postgresql/data` | `workbench db-init` 初始化框架表并执行 Alembic。源码运行 `uv run --no-sync alembic heads` 得到唯一版本头 `ab71c0d28e44`。实际运行库的版本未读取 |
| Executor | `executor/pyproject.toml`、`deploy/executor-requirements.txt`、`deploy/kali/Dockerfile`、`compose.kali.yaml`。解释器范围 3.12 至 3.13，Docker 镜像使用 Python 3.13 阶段 | 独立数据卷与 SSH 主机身份卷。执行记录与控制库、模型凭据各有归属 |
| Artifact、上传件和解析视图 | `evidence/artifacts.py:76–85`、`domain/attachments.py:122–135`。内容按 SHA-256 分桶，附件表保存相对键和解析引用 | `WORKBENCH_DATA_ROOT/artifacts`。解析临时文件在同一数据根的 `tmp` |
| WorkingContext、P1 双图 | `agent/middleware/working_context.py` 按运行上下文组装。图权威是 `app.session_graphs.document` 与 revision，另有回执 | 图记录在业务库。已有合成验证，生产上线和真实效果未验收。见 [P1 技术决策](../../docs/decisions/0027-shared-graph-awareness.md) |
| Skill | `skills/service.py:103–115`、`persistence/tables.py:69–105`。用户导入目录默认为 `data/skills/user`，已安装版本涉及数据库记录及工件 | 独立 Skill 文件、安装/版本元数据、引用的 Artifact |
| 模型、MCP 与凭据 | `config/model_settings.py`、`config/secrets.py`、`execution/ctfy_mcp.py:33–49`。模型偏好与 Key 分开，MCP 现有读取分支支持进程环境或专用凭据文件 | 模型偏好 `data/settings/models.json`，模型 Key 在秘密目录。实际凭据值未读取 |

本机工具输出为 uv 0.13.0、Node 24.13.1、npm 11.8.0、pnpm 11.22.0、Docker Compose 2.40.3-desktop.1。两份 Compose 经 `config --services` 分别识别出 `postgres` 和 `kali`。仓库没有 Main / Worker / Web 的顶层 Dockerfile 或完整 Compose 编排。Windows 入口为 `start-workbench.cmd`，安装与子进程管理在 `scripts/setup_workbench.py`、`scripts/start_workbench.py`、`scripts/workbench_child.py`。本轮盘点未运行安装器或启动器。

旧 README 和快速开始仍写有 Ultra 可选或 Standard 先启的流程。当前实现状态和迁移记录更新在后，不能直接按旧流程判断。Windows Docker 的历史验收证据也不能用于证明本 VPS 已成功运行项目。见 [README](../../README.md)、[实现状态](../../docs/implementation-status.md)、[部署快速开始](../../docs/deployment-quickstart.md)、[Kali Docker 验收](../../docs/kali-docker.md)。
