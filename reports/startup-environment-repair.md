# 桌面启动环境修复

日期：2026-10-25。**修复及启动验收通过；`memory` 保持启用，强制关闭开关为 false。**

## 原因与修复

1. 本机 `.env` 的 Executor 令牌与 Kali 正在使用的令牌不同，导致 `/capabilities` 返回 401。通过已校验主机身份的 SSH 读取远端配置，再验证执行端身份和鉴权成功后，只更新本机 `WORKBENCH_EXECUTOR_TOKEN`。没有回显或额外保存令牌，没有修改远端配置。启动器现会给出安全的 HTTP 状态与鉴权说明，而不是只显示 `HTTPStatusError`。
2. 数据库版本为 `c416a8d2e016`，当前源码却缺少该历史分支的 9 个迁移文件。它们已从 `backups/rollback-pre-contract-20261021T082139Z/workspace-before.zip` 原样恢复；逐个确认编译结果与本机遗留的原始字节码一致。没有另造迁移或强行 stamp 版本。

当前合法目标是两个既有分支头：`c416a8d2e016` 与 `b903eaf18201`。初始化命令改用 Alembic `heads`，保留原历史分支。严格版本校验仍要求完整头集合，继续拒绝未知、缺失或未来版本。

## 备份与实际迁移

迁移前已核对运行租约、实际表结构和迁移内容，完成数据库备份并通过 `verify-backup` 校验：

`backups/startup-environment-repair/20261025T150953497050Z/`

数据库 SQL 为 505075965 字节；原工件保持原位，没有改写。备份清单见该目录 `MANIFEST.json`。

审查后的唯一待执行迁移为项目已有的 `b903eaf18201`：创建 `app.session_graphs`、`app.session_graph_receipts`，并新增对应 Alembic 版本记录。**没有重放已应用的 9 个旧迁移，没有降级、重建数据库、删除卷、更新历史业务数据。** 框架表迁移版本已是当前版本，无待执行迁移。

迁移及启动检查结束后，以备份中的 COPY 数据逐表核对当前数据：**46 张既有数据表内容完全一致，历史序列值一致**，覆盖业务记录及 checkpoint/store 数据；只有预期的新建两张空表和 Alembic 版本元数据变化。

## 启动验收

- 数据库、业务 schema、编码与 Kali Executor 检查：PASS；模型探针显式 NOT_RUN。
- 原 `start-workbench.cmd --api-only --no-browser --smoke-seconds 5`：启动通过；`/health`、`/console/` 均 HTTP 200，并正常退出清理端口。
- Runner 原入口：使用已确认不存在的 Run ID，执行 `--once --no-recover --only-run-id` 安全启动检查，正常退出；运行日志确认 `history_assistance_mode=memory`、`history_assistance_force_off=false`。
- 未启动无筛选 Runner，未自动恢复、取消或推进历史任务，未调用真实模型或进行靶场测试。验收进程已退出，桌面入口可以重新启动。
- 单元检查 23 passed；隔离 PostgreSQL 升级/生产 MVP 回归 14 passed；相关 Ruff、Pyright、UTF-8 检查通过。

详细证据位于 `reports/startup-environment-repair/`：迁移原件来源、迁移 SQL 预览、备份校验、doctor、API/Runner 日志及逐表数据对照。

现在可重新双击桌面的 **Rexak Agent**。`memory` 对新建 Run 生效；历史 Run 的模式和暂停/恢复状态没有被改写。没有 Git 提交或推送。
