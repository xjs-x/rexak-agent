# Main 运行时间事实输入：最小修复验收

日期：2026-11-10。保留工作区已有修改；未提交 Git，未调用付费模型或真实靶场，未修改生产数据库。

## 1. 根因与核查

原调用链为 `tsecbench.objective.build_objective → create_session_and_run → Run.objective → AgentRunner._run_segments → RunContext → ContextBuilderMiddleware → ModelObserverMiddleware → invoke_attempt`。

TSecBench 只把预算写在 objective 中；Run 没有独立 started_at 或结构化任务时间预算字段。Run.created_at 包含首次排队时间，Session.created_at 可能早于本次任务，updated_at/租约随执行变化，均不能替代执行起点。ContextBuilder 原先只提供目标、摘要和工作资料，没有实际运行时间锚点及剩余预算。模型的旧时间估计还可能进入摘要。

## 2. 实现与文件

| 文件 | 本次改动 |
|---|---|
| `src/agent_workbench/domain/run_timing.py` | 只读查询首次 running 事件；解析明确预算；UTC 时间计算和请求时间块 |
| `src/agent_workbench/agent/context.py` | RunContext 携带从原 Run 重建的不可变时间基准 |
| `src/agent_workbench/runtime/runner.py` | 原 running 状态及事件提交后读取时间基准，传给 RunContext |
| `src/agent_workbench/agent/middleware/model_observer.py` | 每次物理模型请求准备时追加一份临时尾部时间块，更新原请求 manifest 并检查完整输入 token 预算 |
| `src/agent_workbench/agent/factory.py` | 向观察中间件传递现有 ProviderProfile，复用完整请求预算保护 |
| `src/agent_workbench/models/invocation.py` | 增加可选的请求准备回调；首次请求及每次自动重连在审计前调用 |
| `tests/unit/test_run_timing.py` | 固定时钟和实际 TSecBench 目标生成模板测试 |
| `tests/integration/test_run_timing.py` | 隔离 PostgreSQL、官方 create_agent、Checkpoint、实际压缩、重连与控制语义测试 |

`runner.py` 和 `invocation.py` 原有未提交修改保留，本次只增加上述接线。未修改固定 System Prompt、ContextBuilder、历史消息处理、委派/A2A、Executor、判题及结束机制。

起点使用当前 Run 首次 `run.status` running 事件的 `occurred_at`，按 `session_seq` 选第一条，避免系统校时误选后来的恢复事件。复用现有事件，不新增字段、迁移、运行时间表或计时事件。模型、工具、后台等待、暂停及恢复间隔都算入墙钟耗时，首次 running 前的排队不算入。

当前没有可复用的结构化时间预算，也没有随 Run 保存的独立 TSecBench max_seconds 元数据。因此仅严格匹配 Run 原始 objective 的 TSecBench 目标头及唯一预算模板行；不扫描模型、摘要、工具输出或任意数字。其他输入不推测预算。解析的是原文字中以分钟表述的软预算，未改变启动器自身 max_seconds 停止条件，也没有为 Runner 新增任务超时。

## 3. 测试实际生成的模型可见内容

```text
【宿主运行时间状态：Python UTC 墙钟计算，本次请求有效】
本块是当前运行时间的权威值；历史消息、工作摘要中的时间估计不代表当前时间。
计时包含模型调用、工具执行、后台等待、暂停及恢复间隔；不包含首次运行前的排队。
时间预算仅供自主决策参考，不要求耗尽预算，不改变自然结束、暂停或取消。
开始时间：2026-11-10 05:39:18 UTC
当前时间：2026-11-10 06:17:03 UTC
已运行：37 分 45 秒
任务预算：70 分 0 秒（来源：Run 原始 TSecBench 任务预算）
剩余预算：32 分 15 秒
```

没有明确预算时保留开始、当前和已运行时长，不输出任务预算或剩余预算。耗尽后剩余归零，另给实际超出时长；未知起点或当前 UTC 早于起点时明确标记无法可靠计算，不伪造剩余时长。

## 4. 缓存与历史

比较了三种接法：System 注入会改变固定前缀；把秒级时间放进原有持久 host_context_update 会每轮新增快照；最终选择在现有 ModelObserver 请求边界追加一条不持久化的 AIMessage 时间块。

时间块位于固定 System、历史消息和其他宿主投影之后，既不写回 response，也不通过 reducer 写进 checkpoint。重连每次从同一原请求重新追加，始终只有一份。原有稳定 host_context_update 的保留逻辑没有改动。

连续五轮测试验证固定 System 内容逐字相同、旧 ToolMessage 内容和 ID 相同、原历史公共前缀不变、时间更新、时间块不进 checkpoint、未变化的 host_context_update 不增加。公共前缀稳定到时间尾块之前；尾块本身随时间变化，不承诺整个上轮请求可被逐字复用。未调用真实供应商，未实测缓存命中率。

## 5. 恢复、压缩与自然结束

每次新 Runner 激活都只读重建同一 Run 的首个 running 事件及原始预算；Checkpoint、摘要、重连次数和当前 segment 不决定时间起点。三次 recovering → queued → running 的隔离数据库测试验证起点无漂移，即使后来的事件时间回拨仍选择首事件。

真实 GuardedSummarizationMiddleware 测试保留含“73分钟/预算耗尽”的旧摘要，同时最终模型请求尾部得到正确的“37分45秒/剩余32分15秒”及权威性说明。没有修改摘要或开发时间记忆。

三次实际公共调用层重连测试验证时间每次刷新、同 logical_call_id、每次请求 manifest 与对应模型输入一致。预算未尽、刚耗尽及超出时模型均可自然 END；重连等待中的 paused/cancelled 信号仍立即沿原路径抛出，没有继续调用模型。

## 6. 验证

- 新增专项：`uv run pytest tests/unit/test_run_timing.py tests/integration/test_run_timing.py -q`，14 passed。最终连同已有缓存专项执行 `uv run pytest tests/unit/test_run_timing.py tests/integration/test_run_timing.py tests/unit/test_prompt_cache.py -q`，19 passed（不与前一轮累加）。覆盖用户列出的十二项边界，并验证连续多轮公共前缀。
- 依赖：`uv sync --frozen --all-packages --group dev --extra benchmark` 通过；保留现有 benchmark 依赖。
- 本次六个实现文件和两个测试文件定向 Ruff、Pyright 通过；编码检查 798 个文件通过；前端 `pnpm --dir web build` 通过。
- 全仓 Ruff 357 项、Pyright 9 项问题，均在本次修改范围之外，未顺带清理。
- 完整 `uv run pytest tests/unit tests/integration -q`：1259 passed / 2 failed / 4 skipped，475.67 秒。失败为 `test_business_schema_version_rejects_older_and_future_revisions`（测试仍断言旧 e05b731f4d69，实际为 f2d91a4c8b77）和 `test_bundle_includes_continuations_but_not_other_session`（export-run CLI 30 秒超时）；此前 `reports/auto-reconnect-targeted-wakeup-20261110.md` 已记录相同两项。本轮没有修改相关断言、导出逻辑或延长超时，没有把全量标为通过。完整回归后仅把 RunContext 新字段移到末尾以保留原位置参数兼容性，由最终 19 项和定向静态检查覆盖，未重复全量。原始回归日志在本机临时目录 `rexak-run-timing-regression-20261110.log`。

## 7. 部署核对与限制

只读核对生产库：168 个 Run，含 11 paused / 3 recovering；无 running/queued/waiting_tool/cancelling。维护前后 Run 状态/控制版本/配置快照摘要一致，模型调用数仍为 3432，.env 哈希一致。未恢复历史任务。

Kali 已安装 27 个 Python 文件与本机逐文件哈希相同；Executor 身份、协议版本 1 及 HTTP/命令/浏览器/文件能力检查通过，active_jobs=0。执行端本次未改，保留同一启动实例。前后核对证据保存在本机临时目录 `rexak-run-timing-acceptance-before.json` / `rexak-run-timing-acceptance-after.json`。

桌面快捷方式仍指向 `C:\xjs\rexak-agent\start-workbench.cmd`。当前控制台服务未运行；实际入口会执行 db-init，因此遵守本次“不得修改生产数据库”的限制，没有启动该流程，原桌面新实例启动验收未完成。后续新启动的 Runner 从本机新代码加载；不宣称已有进程已热更新。

剩余限制：仅识别现有明确 TSecBench 任务预算模板，不解析任意自然语言预算或续聊改期；该分钟软预算不等于启动器从监控开始计时的精确 max_seconds。依赖主机 UTC 墙钟正确，未开发跨主机校时或时钟突变补偿。事件缺失时不猜起点。专项中的 Checkpoint 恢复使用官方 InMemorySaver 重建图，起点重读使用真实隔离 PostgreSQL；没有做生产进程崩溃演练。不含付费模型、真实靶场、真实缓存命中率或 Flag 收益验证。
