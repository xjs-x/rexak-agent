# Ultra 第一阶段审查补修

日期：2026-11-03。依据用户提供的六项 P1 和摘要回流意见实施；未调用审查模型，未启动真实模型或靶场测试。此次没有创建或推送 Git Commit，沿用未提交工作树。

## 修复与对应证据

| 问题 | 实际修改 | 定向验证 |
|---|---|---|
| 取消确认后 Pi 才启动 | `PiExecutor.execute` 在任何 await 和 claim 之前登记可等待句柄；取消标志与句柄一起登记。claim 后再次检查持久和本地取消标志；取消等待 execute finally 确认退出。reserved 由数据库原子取消，running/interrupted 没有句柄时不伪造终态。JSON-RPC CancelTask 先核对停止，绕开 SDK 无 event bus 时自动合成 canceled 的路径。 | 屏障停在 claim 提交后的 byTask 读取处；取消确认保持等待，释放后 Agent 创建次数为 0，执行事件为空。 |
| SDK 保存故障把活 Worker 固化为 failed | `WorkerStore.save` 不接受 SDK 生成的终态，只记录 `protocol_diagnostic`。claimed 请求的终态、Artifact、phase 只能由循环退出后的 `complete` 原子提交。 | 真实 SDK 的 WORKING 保存恰好失败一次，Pi 保持屏障阻塞；此时仍为非终态/running，解除后真实 completed 和 Artifact 一致。 |
| 恢复后旧实例改写状态 | 恢复锁定请求，在同一事务内修改 Task 和 phase；complete 必须仍为 running，普通 save 拒绝 interrupted/finished/cancelled。失锁触发进程内 fence、abortAll 和 HTTP 503。 | replacement 恢复后释放旧执行方；旧 complete 被拒绝，旧 save 不改变状态，不发布 Artifact。另在隔离数据库终止实际 advisory-lock 连接，确认停止接单和写入拒绝。 |
| Worker 故障阻断主 Executor 取消 | Runner 独立并发发起 Executor 和 Worker 两条取消链，分别保留异常诊断；Worker 取消尝试有独立时间边界，父取消须两边确认。Worker 配置/解密 OSError、协议 ValueError 保留 cancel_requested。 | 注入凭据解密 OSError，沿真实控制端 Job/Operation 关联查询路径，Fake Executor 仍接收主 Job 取消，父 Run 保持 cancelling。没有发真实 Kali Job。 |
| 无效 Artifact 阻塞其他会话取消 | 验证 Task 身份与终态后保留执行终态；结果校验失败单独写 diagnostic，拒绝写结果工件，摘要明确拒绝采信。取消候选按上次更新/尝试时间轮转，不再总选最新创建的 Run。 | 坏 Artifact 保留 completed 执行状态、无结果工件，cancel_all 可确认结束；另以持续未确认的 Ultra Run 验证，较旧 Standard 在第二轮得到取消机会。 |
| 64 个稳定 unknown 饥饿 | 每次 `_unknown` 都显式刷新 updated_at，即使状态和诊断未变；轮询优先停止意图，再按尝试时间和 ID 排序。 | 64 个旧 unknown 与第 65 个取消并存，一次轮询即投递该取消；连续相同 unknown 的时间逐次推进，保持禁止自动重发。 |
| Mock 摘要回显目标 | 成功摘要只返回 synthetic observation 数量，不拼接 goal。主 Agent 的有界 ToolResult 继续不包含 objective。 | Node 验证摘要包含真实观察数且不包含目标原文；Python 跨语言摘要断言同步修改。 |

## 关键源码

- `worker/src/executor.ts:16 execute`、`:66 confirmCancellation`、`abortRequest` / `abortAll`。
- `worker/src/store.ts:16 save`、`:76 complete`、`:103 cancelRequest`、`:125 recoverInterrupted`。
- `worker/src/server.ts:38 loseOwnership`、CancelTask 入口停止核对。
- `worker/src/pi-runtime.ts::mockStream`：基于数量生成 Mock 最终摘要。
- `src/agent_workbench/domain/agent_delegations.py::_unknown` / `_project` / `cancel_all` / `reconcile_inactive_parents`。
- `src/agent_workbench/runtime/runner.py::_candidate_runs` / `_cancel_active_jobs` / `_cancel_executor_jobs`。
- 新增 `worker/test/reliability.test.ts` 和 `tests/integration/test_ultra_review_fixes.py`。
- 修改既有 Pi/跨语言测试，强化停止证明和结果校验语义，没有删除用例。

无需新增数据库迁移。执行状态使用既有 state / remote_state；结果有效性使用 diagnostic 和 result_artifact_id，后者在拒绝结果时为空。completed 仍然不代表漏洞 confirmed。

## 实际检查结果

按用户此前要求，只运行这批修改涉及的定向验证，没有重跑全量回归。

- `uv run pytest tests/integration/test_ultra_review_fixes.py tests/integration/test_ultra_delegations.py tests/unit/test_runner_concurrency.py -q --tb=short --junitxml=reports/ultra-review-fixes/targeted.xml`：首轮 **16 passed / 2 failed**。
- 两个失败均为测试夹具问题：Node 日志断言将 `skipped` 写成 `skip`；活动 Job 夹具缺少 Operation.job_id 的真实关联。修正后只重跑两项失败用例：**2 passed / 0 failed / 0 skipped**，见 `recheck.xml/log`。本次 18 个不同的 Python 用例均已得到通过结果，不能将两轮描述为同一轮 18 passed。
- Node 故障测试由上述 Python 夹具调用 `node --import tsx --test test/reliability.test.ts test/pi-runtime.test.ts`，使用本次独占测试库：**9 passed / 0 failed / 0 skipped**，其中 4 项为新增故障屏障。见 `node-tests.log`。
- `npm --prefix worker run build`：通过，含 TS 类型检查，见 `node-build.log`。
- `uv run pyright`：**0 errors / 0 warnings**，见 `pyright.log`。
- 对修改 Python 文件执行 Ruff：通过，见 `ruff.log`。
- `uv run python scripts/check_encoding.py`：**682 个文件通过**，见 `encoding.log`。
- `uv sync --frozen --all-packages --group dev`、`pnpm --dir web build`：完成，见各自日志；前端保留现有大 bundle 提示。
- 原先的全量 1039 passed / 3 skipped 属于上轮版本，本报告不将其当作本轮完整回归结果。真实模型、真实执行工具适配和真实目标均未测试。

## 部署收尾

- 日常库仍为两个 paused Run，暂停状态摘要指纹与上次相同；原 .env 指纹不变。
- Kali 安装的 23 个 Python 文件哈希一致，身份一致、活动 Job 为 0，保留原进程；没有放宽或修改 Executor fence。见 `deployment-before.json/log`。
- 核对日常 Worker 无 reserved/running 请求后，更新本次部署的独立 Worker 进程。已验证新进程的服务鉴权和 Agent Card；构建哈希见 `worker-loaded.json`。没有恢复或创建日常任务。
- 原 `start-workbench.cmd --api-only --no-browser --smoke-seconds 8` 实际完成数据库、SSH、Executor 检查并进入新 API，随后正常退出。见 `desktop-entry.log`。日常完整 Runner 没有被启动。

## 保留限制与后续审查边界

- Worker 重启/失锁后，旧 running 请求属于 interrupted。没有运行句柄或进程退出证明时，取消继续保持待确认；不再使用 SDK fallback 把它标成已停止。需要后续设计显式人工处置或可验证的 Worker 退出证明。
- Pi 不支持无损 checkpoint 恢复；未知请求仍然不会自动重发。SDK 的协议诊断不会成为执行失败证明。
- 结果被拒绝时只确认执行已停止，持续拒绝证据采信；不会生成可信结果工件或 Finding。
- 所有 Worker 仍仅使用 Mock 模型/工具；真实 Executor 子身份、Scope/Operation 授权、共享资源隔离仍须下一阶段单独设计。
- 本次验证覆盖指定屏障和失锁故障，不宣称穷尽分布式故障。没有调用 Astra，也不冒充其复审结论。
