# Ultra Goal 第一阶段实施报告

日期：2026-11-04（北京时间）。以当前源码、Ultra Stage 1 交付报告和后续六项 P1 修复报告为基础。没有调用 Astra，没有访问 CTF 靶场，没有 Git commit 或 push。

## 交付结果

已实现真实 Pi Provider、独立 Worker 模型配置、扩展任务交接、来源快照、稳定上下文身份和模型调用测量。保留 Mock Provider 与 Mock 工具；Standard 的模型循环、Runner 调度、Executor 授权边界没有重构。

本机 Worker 已配置百炼 `deepseek-v4.1-flash`。参数来自项目现有百炼档案：温度 1、max_tokens 393216、context_window 1000000、timeout 300 秒。使用本机已有受保护百炼密钥复制成独立 Worker 快照；没有改 Main 默认供应商或密钥，也没有把聊天中的明文密钥写入代码、报告或 A2A。当前 Main 默认选择不影响 Worker 已保存配置。

当前 HEAD：`a5520782651ecb5dd95a7b7d238091570fe08645`。本次为已有未提交 Ultra 工作树上的增量修改。旧实验、报告和其他未提交代码保留；不能将此 HEAD 当作已提交的 Ultra Goal 版本。

## 核心实现

```text
原 create_agent → delegate_task(objective, context_refs, background?, completion_requirements?)
 → DelegationManager.delegate：原父 Run 租约 / 控制版本 / Session 守卫
 → 校验工件归属和 available；生成 context_id、确定性来源元数据
 → 本地 intent + handoff_snapshot 先提交
 → 官方 Python A2A Client → 受鉴权 Node A2A Server → 持久 reserve / claim
 → PiExecutor → 独立 Pi Agent + taskPrompt + 原生 openai-completions.stream
 → 每轮模型调用前持久测量意图 → 真实 Provider → Pi 自带工具循环 / mock_observe
 → 调用用量结算 → 原子提交 WorkerResult Artifact / Task 终态
 → 官方 GetTask → 校验 task_id、worker_id、context_id、结果结构
 → CAS 结果工件 → Main 有界摘要和引用
```

- `config/worker_model.py`：独立配置校验、DPAPI 保存和读取。`start_ultra_worker.py --configure-model --provider bailian --model deepseek-v4.1-flash` 显式复制一次既有配置；`--mock` 显式使用确定性 Provider。正常启动读取独立快照；存在但损坏的配置直接失败。
- `worker/src/model-provider.ts::realStream`：使用 Pi 原生流接口，不自行构建 ReAct。关闭原生 SDK 和 Pi 请求重试。每次请求组合父取消信号与超时信号。测量落库失败时停止本次 Pi 任务，不自动重发模型请求。原始供应商错误被替换为固定类别，防止密钥或响应正文回流。
- `contracts/delegation.py`：`DelegationInput`、`ContextSource`、`WorkerTaskPackage`、可选 `WorkerUsage` 为后端契约。背景最多 8000 字符、完成要求最多 8 项且每项最多 1000 字符；目标、引用数量沿用原限制，拒绝未知字段和空白要求。开放探索可不提供完成要求。
- `domain/agent_delegations.py::delegate`：来源只含 artifact_id、sha256、byte_size、media_type、captured_at、source_operation_id。**只交接元数据，不读取工件正文**，不代表独立验证。snapshot 是发送权威；相同 ToolCall 重放不重读已变更来源、不重新发送；输入参数变化仍拒绝。空新增字段不改变旧输入摘要。
- `worker/src/task-package.ts`：严格校验版本化包并生成分区明确的任务提示。后台传入的来源仍按低信任数据处理；不把它当系统指令。
- `context_id=uuid5(delegation_id,"pi-context:v1")`，新任务使用同一值作为 A2A Task.contextId 与 Pi sessionId；返回 Artifact 也携带身份。结果身份和 Task 身份均校验。不同委派上下文独立；旧记录保持 null，不伪造历史状态。
- `worker/src/store.ts::beginModelCall/finishModelCall`：调用前写入 request_id、sequence、context_id、provider、model、started_at；结束写 duration_ms、状态、失败类别及 Token。重启未结算记录保留 interrupted/unknown；不自动恢复推理。
- `WorkerResult` 向后兼容增加 context_id、model_usage。摘要和观察有界，私有思考/完整消息历史不落业务工件。event_types 排除逐 Token 更新并限长；工具观察最多保留 32 条。结果过大仍沿原 64 KiB 拒绝策略，执行终态不因此伪装成未知。

Worker 表中的用量是独立观测，不加入控制端 app.model_calls 总账；不显示或计算费用。Pi usage.input 是扣除 cache_read/cache_write 后的输入数量，使用量分别记录，不能只看 input_tokens 当总输入。只有供应商流明确返回 usage 才写 reported；取消、断流或无 usage 时写 unknown/null。长度截断视为未完成工作，不作为成功结果。

## 修改文件

本阶段新增：

- `src/agent_workbench/config/worker_model.py`
- `worker/src/model-provider.ts`、`worker/src/task-package.ts`
- `migrations/versions/b72e409c1a36_ultra_goal_handoff.py`
- `scripts/verify_ultra_goal_model.py`
- `tests/unit/test_worker_model.py`、`tests/integration/test_ultra_goal.py`
- `worker/test/model-provider.test.ts`、`worker/test/compatible-a2a-server.ts`
- `docs/decisions/0020-ultra-goal-provider-handoff.md` 和本报告/测量材料。

本阶段修改：

- `src/agent_workbench/contracts/delegation.py`
- `src/agent_workbench/domain/agent_delegations.py`
- `src/agent_workbench/tools/delegation.py`
- `src/agent_workbench/agent/factory.py`（仅 Ultra 提示）
- `src/agent_workbench/persistence/tables.py`
- `scripts/start_ultra_worker.py`
- `worker/src/pi-runtime.ts`、`worker/src/executor.ts`、`worker/src/store.ts`、`worker/src/server.ts`
- `tests/unit/test_state_upgrade_guard.py`（精确断言新迁移 head，仍拒绝旧版/未来版）
- `web/src/console/Ultra.tsx`、`web/src/api/generated/schema.d.ts`
- `docs/implementation-status.md`。

没有删除源码或升级依赖。SDK 仍为 A2A Python/JS 1.3.0、Pi Agent/AI 1.5.0，协议 1.0；API 依据已安装类型及实现核对，未套用不同版本示例。当前 SDK 上游资料：[Pi AI](https://github.com/earendil-works/pi/tree/main/packages/ai)、[Pi Agent](https://github.com/earendil-works/pi/tree/main/packages/agent)。具体交付文件 SHA256 见 `source-manifest.json`。

## 实际执行的验证

以下执行各自独立，不相加成单次全量通过数量。主要自动化均使用隔离 PostgreSQL、Mock 模型或合成 Provider HTTP/SSE 响应，没有调用真实目标。

| 命令/范围 | 通过 | 失败 | 跳过 | 证据 |
|---|---:|---:|---:|---|
| 开发前 `uv run pytest tests/unit tests/integration -q --tb=short --junitxml=reports/ultra-goal-stage1/baseline.xml` | 1045 | 0 | 3 | baseline.xml/log |
| 开发前 `pnpm --dir web exec vitest run` | 69 | 0 | 0 | frontend-baseline.log |
| `uv run pytest tests/unit/test_worker_model.py tests/unit/test_ultra_mode.py tests/unit/test_state_upgrade_guard.py tests/unit/test_runner_concurrency.py tests/integration/test_ultra_goal.py tests/integration/test_ultra_delegations.py tests/integration/test_ultra_review_fixes.py -q --tb=short --junitxml=reports/ultra-goal-stage1/goal-tests.xml` | 39 | 0 | 0 | goal-tests.xml/log |
| 上述 Python 测试内部执行 Node reliability + Pi 原测试（同一隔离库） | 9 | 0 | 0 | goal-tests.xml 中 test_node_review_barriers_and_sdk_drain；夹具断言子进程成功且 skipped 0 |
| 首次从仓库根目录直接调用 `node --import tsx --test worker/test/...`，解析不到 Worker 局部 tsx，未进入具体用例；改到 worker 工作目录后正常 | 0 | 2 个测试文件加载失败 | 0 | 开发命令错误，已纠正，不宣称通过 |
| 在 worker 目录 `node --import tsx --test test/model-provider.test.ts test/pi-runtime.test.ts` | 12 | 0 | 0 | node-provider.log |
| 增加长度截断、测量结算故障及可重试 429 后，在 worker 目录只运行 `test/model-provider.test.ts` | 10 | 0 | 0 | node-provider-final.log |
| 补充字段限制后 `uv run pytest tests/unit/test_worker_model.py -q --junitxml=reports/ultra-goal-stage1/contract-final.xml` | 8 | 0 | 0 | contract-final.xml/log |
| 类型化快照后的两项 handoff / legacy-idempotency 用例 | 2 | 0 | 0 | handoff-final.xml/log |
| 最后 Task/Artifact 双上下文身份校验用例 | 2 | 0 | 0 | context-identity-final.xml/log |
| 修改后前端 `pnpm --dir web exec vitest run` | 69 | 0 | 0 | frontend-final.log |
| `uv run python scripts/verify_ultra_goal_model.py --real-model --output reports/ultra-goal-stage1/live-model.json` | 1 项真实任务 | 0 | 0 | live-model.json/log |

旧版完整回归的 3 项跳过：Windows 符号链接权限条件 2 项；未配置 XIAOMI_API_KEY 的原 framework compatibility 真实模型用例 1 项。本次独立百炼真实验证没有依赖这个跳过用例。完整回归为开发前修复版本；新增后未再次运行全套，不能将 baseline 数量冒充新版本全量结果。

定向覆盖：原官方 create_agent Main 委派/回收；Standard 不注册委派工具、Worker 不可用不影响 Standard；真实 A2A SDK 提交/查询/取消/Artifact；原六项修复屏障；跨 Session/过期 owner/control_version；重复请求、响应丢失、重启 unknown 不重发；新任务包来源、快照、参数冲突、新上下文；Provider 本机配置、错误/未知 usage、取消、超时、截断、测量故障。

构建与静态检查实际完成：

- `npm --prefix worker run build`：通过，包含 TypeScript 类型检查。
- `pnpm --dir web build`：通过；仍有已有的大于 500 kB bundle 提示。
- `uv run pyright`：0 errors / 0 warnings。
- `uv run ruff check src tests scripts migrations`：通过；没有将仓库历史 experiments 的检查状态宣称为通过。
- `uv run python scripts/check_encoding.py`：通过，最终记录见 encoding-final.log。
- `uv sync --frozen --all-packages --group dev`：通过。
- `scripts/export_openapi.py` + `pnpm --dir web generate:api`：从真实后端生成前端类型；未手写第二份前端枚举。

开发中发现的导入顺序、测试未使用参数和 SecretStr 构造类型问题均已修正，最终静态检查通过。没有删除测试或降低旧断言来制造通过。

## 少量真实模型验证

只进行 **1 个 Worker 任务、3 次真实百炼模型调用、2 次 Mock 工具调用**。通过生产同款 DelegationManager → 官方 A2A → Pi → Artifact 回收链；使用临时独占数据库与工件目录，结束后删除测试库，未写日常 Session。

- 每轮调用测量累计耗时 3324 ms，包含前置记账时延，不是整个 A2A/数据库流程墙钟耗时。
- 非缓存输入 1022、缓存读取 1024、输出 176、缓存写入 0；三次均收到供应商 usage。
- 结果为 completed；任务、委派和上下文 ID 分别记录于 live-model.json；任务与 delegation_id 不相同。
- 最终结果明确属于离线合成验证，无漏洞确认或真实目标证据。未保存思考文本、原始 Provider 正文或明文密钥。
- 没有真实验证供应商限流、认证失败、断线或超时；这些边界用离线确定性测试覆盖。没有额外试探生产供应商失败场景。

## 数据库与个人部署

迁移 `b72e409c1a36`（前序 a31c90f04d12）新增 app.agent_delegations.context_id / handoff_snapshot 和 ultra_worker.model_calls。旧任务不回填虚假上下文；没有改变 checkpoint、Plan、Memory、Operation、Executor fence。

- 迁移前日常业务非终态仅 2 个 paused，Worker 无 reserved/running 请求。先完成备份 `data/backups/ultra-goal-stage1/20261103T162322107991Z`，verify-backup 校验 6755 个文件。首次本机 pg_dump 不可用，改用现有 workbench-postgres 容器完成；失败的首次目录没有被当作有效备份。
- 日常库已实际增量迁移。迁移对已有 Worker 角色只授予新 Worker 表 SELECT/INSERT/UPDATE，没有控制端 app 表权限或 DDL 权限扩张。
- 新 Worker 已隐藏启动，A2A Card 鉴权及 health 核对为 bailian / deepseek-v4.1-flash / mock_only；角色可读取新测量表，当前无活动请求。构建指纹见 worker-loaded.json，启动进程记录见 worker-launch-pid.txt。
- 原桌面 Rexak Agent.lnk 实查仍指向 `C:\xjs\rexak-agent\start-workbench.cmd`。实际执行 `start-workbench.cmd --api-only --no-browser --smoke-seconds 8`，数据库、SSH、Executor、API 启动检查通过后正常退出。没有启动完整日常 Runner，也没有恢复暂停任务。
- deployment-before/after 与 preservation.json：业务表记录数量相同、两个 paused 状态指纹相同、.env 指纹相同。
- Kali 的 23 个 Python 文件与本机哈希一致，executor_id=kali-01，活动 Job=0，boot_id 保持相同；未改执行端代码，不重启既有 Kali 进程。
- 没有安装自动开机服务；Worker 仍为独立可启动进程。桌面 Standard 流程不依赖它。

## 尚未实现与下一阶段接口

1. **真实执行工具未接入**：Worker 只有 mock_observe；无 Kali、Shell、浏览器、Cookie 或真实目标网络访问能力。后续必须通过现有 ToolDispatch / Scope / Operation / 子身份授权适配，不能直接把命令工具加入 Pi。
2. **引用正文未读取**：context_sources 只提供确定性元数据。下一阶段若增加按引用读取，需要同 Session 授权、大小限制、脱敏、来源标记与工件 CAS 校验；不能把当前元数据当已读证据。
3. **上下文续用只预留身份**：context_id 与 Pi sessionId 稳定关联，但新任务不能传入旧身份，消息历史未持久化。后续需显式授权复用接口、版本/父子上下文关系及失效规则；不能仅凭 context_id 宣称无损恢复。
4. **无实时通道**：Worker 重要发现通知 Main、Main 向运行任务追加线索、Worker 间通信仍未实现；继续现有 polling 和结果回收。未提前开发任务图、固定角色、递归委派或独立 Planner。
5. **恢复限制保留**：运行中重启/失锁仍 interrupted/unknown，无句柄不能确认 Pi 退出；取消保持待确认，原请求不重放。模型请求未结算也不自动重发。未来需设计明确退出证明或人工处置协议。
6. **测量与计费分离**：Worker model_calls 与可选 WorkerResult.model_usage 已可用于后续评估，尚无统一 API/前端费用汇总或价格表。实际 token 与供应商账单仍需独立核对；任何未知不能折算为 0。
7. **超时差异**：复用 300 秒参数，Node 原生请求加整体请求信号；Python 主 Agent 仍保留 HTTPX connect/write/pool/read 分段语义。没有为了声称一致而改动 Standard。
8. **受控进程故障边界**：append-only 调用测量保留启动意图，SDK 保存、取消和恢复权威仍沿用补修逻辑。若进程在真实请求成功后、用量落库前退出，记录必须未知；不会自动取得供应商历史账单或重放请求。模型输出仍可能含不可信指令，因此结果不得直接升级为 confirmed。

以上为第一阶段完整实现与明确保留的边界，不代表第二至第五阶段已完成，也不代表真实 CTF 达成率已验证。
