# P0 工程修复记录（2026-11-08）

## 修改范围与根因

|问题|根因|最小修复及文件|
|---|---|---|
|P0-1 A2A 附件协议|控制端把 Executor `input_file` 回执中的 `path_base`、`command_cwd`、`resolved_path`、`usage_hint` 一并发给 Pi；Pi 的严格字段白名单拒绝，A2A 400 且未 reserve。|`src/agent_workbench/tools/delegation.py` 先核验成功回执并只取 Worker 字段；`src/agent_workbench/contracts/delegation.py` 将 `input_files` 改为禁止额外字段的类型；`src/agent_workbench/domain/agent_delegations.py` 核验附件顺序、Worker/Session 身份及相对路径，再提交 A2A。明确的 400/422 或 JSON-RPC 参数拒绝记 failed；传输结果不确定仍记 unknown，不自动重发。|
|P0-2 可见历史|旧 `histories` 只在 completed 时保存完整、容量受限的续接 transcript；失败、取消、中断没有逐轮记录。|`worker/src/history.ts` 增加逐消息去敏、过滤隐藏内容、限长投影；`worker/src/pi-runtime.ts` 在 `message_end` 稳定边界调用保存；`worker/src/executor.ts` 按请求分配递增序号；`worker/src/store.ts` 增加幂等写入与按 Session 读取；`migrations/versions/f2d91a4c8b77_worker_visible_events.py` 新增最小事件表。写入异常仅记录错误类别，不中止 Agent。原 completed 续接机制保留。|
|P0-3 Worker 路径|Main 工作区与 Worker 独立工作区不共享相对路径；仅传 Main 的路径文字不能使 Worker 读到文件。|复用已有 `deliver_attachment`，在每个附件交付成功且回执身份、相对路径验证通过后才提交任务。`input_files.relative_path` 指向对应 Worker 工作区原件；未交付时不提交任务。相关文件同 P0-1。没有新增通用同步或 ZIP 工具。|

## 定向验证

- `uv run pytest tests/integration/test_ultra_delegations.py tests/integration/test_attachment_materialization.py -q`：14 passed。覆盖无附件委派、ZIP 原件交付、不同 Worker 隔离路径、真实文件读取及交付失败不启动。
- `npx tsx --test test/visible-history.test.ts test/attachment-input.test.ts test/history.test.ts`：6 passed，1 skipped（数据库测试变量未设置）。覆盖 Pi 消息/工具结果顺序、失败与取消后已发出记录、模拟中断、去敏限长、重复写入及 Worker 严格任务包校验。
- Worker `npm run typecheck`、`npm run build`、定向 Ruff、仓库 UTF-8 编码检查均通过。

## 未验证范围与风险

- 未启动真实 CTF 或付费模型。A2A 路径由控制端集成 Mock、Pi 严格校验及本地文件读取分别验证；未做真实部署端到端 POST。
- 初次代码交付时迁移尚未应用（当时版本 `e05b731f4d69`）；后续部署状态见下文验收补充。
- 初次代码交付时未设置 `REXAK_TEST_DATABASE_URL`，数据库测试曾跳过；后续真实 PostgreSQL 验证见下文。写入失败不会阻断 Agent，但对应记录可能缺口，并在 Worker 日志中留下错误类别。
- 单条超大内容只保留去敏后的截断预览及现有 Artifact 引用；未交付的 Main 工作区派生文件不会自动同步到 Worker。

## 最小部署验收补充（2026-11-08）

- 迁移前确认 `ultra_worker.requests` 没有 `reserved/running` 请求；5 个既存 `recovering` Run 保留。通过项目备份命令在 `work/p0-deploy-backups/20261108T045203266180Z` 导出数据库，并用 `verify-backup` 校验通过。备份未复制工件，因为本次迁移只新增 Worker 表，不修改现有工件。
- `uv run alembic upgrade head` 成功，数据库当前版本 `f2d91a4c8b77`。原 `start_workbench.py --no-browser` 入口已重新启动 API、Runner 和 Pi Worker，Worker 监听 `127.0.0.1:8795`；没有启动真实靶场或模型任务。
- 首次真实 PostgreSQL 冒烟发现 `visible_events` 写入返回 `42501`：原 `ON CONFLICT DO UPDATE` 需要 Worker 角色不具备的 UPDATE 权限。已在 `worker/src/store.ts` 改为 `DO NOTHING` 后以 SELECT 校验既有摘要，保持最小角色权限；对应 Mock 测试和 Worker 构建通过，并重新加载 Worker。
- 使用项目 Worker 独立数据库角色与 Mock Pi 运行四种本地任务，真实 PostgreSQL 按 Session 读回：completed 6 条、failed 2 条、cancelled 4 条、模拟 interrupted 6 条，均含可见 Assistant 记录；含工具的任务也读回 `toolResult`。该测试没有调用付费模型。测试脚本位于 `work/p0_db_smoke.py` 与 `work/p0_db_smoke.mjs`。
- 仍未完成“同一笔 ZIP 附件通过真实控制端交付、真实 A2A POST 启动、Pi 再按路径读取”的联合端到端冒烟。现有定向测试分别验证真实 Executor ZIP 交付/路径读取（A2A 提交为 Mock）及 Worker 任务包严格校验；不能据此宣称该联合链路已通过。
- 当次部署时未核对 Kali Executor 已安装代码与本机哈希；后续核对结果见下文。生产服务真实模型行为、取消时真实远端操作收尾与进程硬中断恢复未验证。

## 最后一次联合验收核对（2026-11-08）

- 运行中的 Pi Worker `/health` 显示 `provider=bailian`、`model=deepseek-v4.1-flash`、`protocol=1.0`，因此对它提交可执行任务会调用真实付费模型。Kali Executor `/health` 同时显示 `active_jobs=1`。本次没有停止或切换这些服务，也没有向其发送会启动付费模型的 A2A 任务。
- Kali Executor 已安装包的 26 个 Python 源文件 SHA256 与本机 `executor/src/workbench_executor` 对应文件逐项一致；运行身份 `kali-01`、服务版本 `0.1.0`、协议版本 1，能力端点身份与协议亦一致。核对脚本为 `work/p0_version_check.py`。此前“未核对 Kali 哈希”的记录已由本项取代。
- **P0-1 最终状态：源码和分段定向测试通过；真实 ZIP 交付与真实 A2A POST 的同笔联合验收未完成。** 当前生产 Worker 的真实模型配置及 Executor 活动 Job 阻止了不调用付费模型且不干扰活动任务的安全切换。不能宣称真实 Worker 已为该 ZIP 启动。
- **P0-2 最终状态：真实 PostgreSQL 增量写入和按 Session 读取已通过 Mock 本地任务验证；真实 A2A Worker 运行中的持久化未在本次再次验证。** 已验证正常、失败、取消及模拟中断后的已保存记录。
- **P0-3 最终状态：真实 Executor ZIP 交付及 Worker 隔离路径读取的分段测试已通过；同笔真实 A2A Worker 使用任务包路径读取附件未完成。** 文件内容与 SHA256 的完整联合链路不能标为通过。
- 本次仅做运行身份、相关源文件哈希和状态检查，没有运行 CTF、付费模型或全量回归，也没有提交或推送 Git。
