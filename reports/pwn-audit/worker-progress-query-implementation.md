# Main 按需查询 Worker 进度：实现与定向验证

日期：2026-11-08。参考 `worker-collaboration-trace.md`、`report-finding-audit.md` 与 `p0-engineering-fixes.md`。未修改 Main/Worker System Prompt、`report_finding`、Worker 持久化或 A2A。

## 修改文件与调用链

- `src/agent_workbench/tools/delegation.py`：扩展现有 `get_delegated_task`，保持只传 `delegation_id` 的旧调用有效；新增可选 `history_cursor` 与 `history_limit`（1–10）。先沿原 `DelegationManager.refresh/read` 核验所属 Session/Run，再调用新查询投影。
- `src/agent_workbench/domain/worker_progress.py`：只读汇总所属 Worker 的聚合 Operation、可用 Artifact、最近 finding 和 `ultra_worker.visible_events`；不调用模型、不推断漏洞发现。
- `tests/unit/test_worker_progress.py`：检验默认短索引、游标分页、单条限长及失败/空历史返回。

## Main 可见内容

默认调用沿用原有委派状态、终态摘要、结果工件 ID 和消息回执，并增加 `progress`：目标、状态、已运行秒数、最近 5 条 Worker 聚合操作（工具名、操作 ID、状态、时间）、最近 5 个该 Worker 产生且当前 available 的工件（ID、来源 Operation、简短说明、时间）、最近成功持久化的 finding 摘要，以及可见历史是否存在及起始游标。操作简述仅使用持久化工具名称，不生成技术结论。旧 Worker 没有增量历史时明确返回不可用。

显式传 `history_cursor=0` 后，按 `sequence > cursor` 升序读取至多 `history_limit` 条可见事件；返回 `next_cursor`、`has_more`。事件包含角色、普通 Assistant 可见文本、工具调用名称/参数、工具结果状态与有限正文或 Artifact 引用、时间和 `ultra_worker.visible_events` 来源标识。单条再次脱敏，超过 3000 字符的消息仅给截断预览；默认查询不读取正文，单页最多 10 条。长任务不会一次性进入 Main 上下文。

查询前验证委派属于当前 Main 的 Session/Run。Operation 用 `run_id`、`session_id` 和 `execution_context.agent_delegation_id` 限定；Artifact 还要求同 Session、同 Worker Operation 来源且 available。历史按唯一委派请求 ID 限定。Main 如需完整工件正文，继续使用原 `read_artifact` 权限和分段读取。没有读取供应商隐藏推理或改变 Worker 工作区隔离。

## 定向测试与边界

- `uv run pytest tests/unit/test_worker_progress.py -q`：2 passed；验证分页、截断和空历史。
- `uv run pytest tests/integration/test_ultra_collaboration.py -q`：5 passed；原 `get_delegated_task` 调用、运行中 finding 注入和幂等协作测试保持通过。
- 定向 Ruff 检查通过。

本次未启动 CTF 或付费模型，未做全量回归；未做真实生产 Worker 长任务查询或前端展示。历史 `visible_events` 不回填旧 Worker，且进度索引是持久化操作/工件清单，不等同自动技术总结。未执行 Git commit/push。
