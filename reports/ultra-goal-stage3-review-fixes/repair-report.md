# Ultra Stage 3 专项审查修复报告

日期：2026-11-04。本轮为 Stage 1～3 定向修复，没有开发 Stage 4，没有调用 Astra，没有 commit 或 push。

已读取仓库外审查文件 `C:\Users\HP\Documents\Codex\rexak-ultra-review-20261104\Ultra-Stage1-3-专项审查.md`、Stage 3 实施报告、AGENTS.md 和实际执行链。下列结论来自工作树、实际测试和部署回执。

## 交付结论与版本边界

七项必须解决的问题及局部 P2 正确性问题已修复。SSH 连接管理没有重构，增加了连接耗时观察，并省去 finish/poll 的重复环境与能力查询。尚有的恢复、隔离及性能限制见文末，不能将本报告当成 Astra 已复核通过。

当前 Git HEAD：`a5520782651ecb5dd95a7b7d238091570fe08645`。没有创建提交。本仓库已有大量前期未提交/未跟踪内容，本报告只列本轮调整，不能将整个 git diff 归为本轮新增。

唯一一次完整回归对应 `regression-source-manifest.json`：529 个源文件，汇总 SHA256 `797463e567581732cb91c9362d594b82213c8d303578e1491e5d784a378b05c1`。结果为 **1095 通过、1 失败、3 跳过**，并非全绿。唯一失败是新增来源文本使合成模型夹具摘要溢出，已修正夹具并补验两个跨语言场景。

完整回归后只调整三个测试/夹具文件，没有再修改产品运行源码：

- `tests/integration/test_pi_tools_a2a.py`：保留八工具断言，增加只用 bash 的验收。
- `worker/test/tools-a2a-server.ts`：合成摘要排除来源 ID 文本，摘要仍取自真实工具响应。
- `tests/integration/test_ultra_stage3_repairs.py`：补充聚合记录不阻塞 FinishGate 的直接断言。

最终源清单见 `final-source-manifest.json`，汇总 SHA256 `234a1fec8329a4199cbf9fa7940d57dbbc3cce1c5b6f96936a8e0da39c486131`。上述变化分别补验通过，没有第二次运行全量，也不把不同轮次相加声称为“最终全量通过”。

## 审查问题与最小修复对应

### 1. Worker 取消走错控制接口

根因：原 settle 使用旧 `/jobs/{id}/cancel`，无法控制 execution_v1 的独立命令进程。

修复：`domain/worker_tools.py:412 settle_worker` 先持久撤销 Worker 执行授权、同步负权限，再通过原 `execution_submit(action="cancel_resource")` 取消本 Worker 叶 Operation 映射到的资源。取消包使用当前父 Run 的 generation/control/fence，不使用已经撤销的 Worker revision。资源来自本 Worker 的持久 Operation 查询，模型不能传入任意资源 ID。

取消身份为 `uuid5(delegation_id, "cancel:" + leaf_operation_id)`，发送前写入叶 Operation 的 `execution_context.cancel_operation_id`。响应丢失后查询真实资源，不盲目再次 POST；未确认退出返回 `settled=false`。这个标记不是退出证明。已知退出才更新 Operation、Job 和 Resource 投影；没有调用旧 cancel。

覆盖：`test_cancel_one_worker_uses_parent_control_and_leaves_sibling_running`、`test_cancel_response_loss_is_reconciled_without_second_post[True/False]`；独立 Linux 验收实际取消一个进程，延迟文件未生成，Main 和另一个 Worker 的文件正常生成。

### 2. 本地 running 聚合记录及未提交叶记录阻塞 Main

根因：聚合记录只有 begin/finish 生命周期，没有远端 Job；中断后仍被结束判定当成未决远端执行。叶意图提前登记，但 kernel 能力查询失败可能返回零 UUID，未收尾真正的叶记录。

修复位置：

- `worker_tools.py:397 close_worker_aggregates`：中断的本地聚合容器收尾为 failed，并标记 local_container；明确 `not_submitted` 的叶记录收尾为 not_applied。
- `tools/execution_dispatch.py:230 dispatch_operation`：在 HTTP 提交前持久 `submission_state=may_have_submitted`。此前为 not_submitted；提交边界之后即使 404 也不能推断没执行。
- `WorkerToolService._handle`：能力/控制预检失败时收尾预登记的真实叶 UUID，不再留下零 UUID 对应的悬空记录。
- `runtime/runner.py:1522`、`runtime/stopping.py:263`：只有 Worker 本地聚合容器从“无 Job 的远端未决操作”中排除；真正的叶 unknown 保留阻塞。
- `agent_delegations.py:176 _project`：远端终态或重启中断诊断到达时，也执行本地容器收尾。

覆盖：begin 后中断、缺 finish、kernel 二次能力读取失败、提交后失联、404 不重发；补充的 FinishGate 断言验证 running 聚合容器在清理前也不阻塞 Main。没有把真实远端 unknown 改成 failed 来放行。

### 3. HTTP 自动重传与 fence 变化导致误判

根因：`HttpExecutorClient._request` 在传输错误后重建连接并重发 POST。首次已执行、第二次被新 fence 拒绝时，会误报“未执行”。

修复：`execution/client.py:196` 仅 GET 保留透明重连重试；有副作用的非 GET 响应丢失直接上报传输不确定，由上层按稳定 Operation ID 查询，不再发送第二次请求。首次请求明确被拒绝时仍保留原 not_applied 语义。

覆盖：`test_http_accepted_response_loss_never_reposts_after_fence_change` 使用真实 HttpExecutorClient/MockTransport：先在 Fake Executor 受理并执行，再修改父 control_version、丢失响应。断言物理 POST 一次，按原 ID 回收真实结果，不报未执行。另有断线后查询不到记录的 unknown 用例。

### 4. 文件 helper 导入污染

根因：在 Worker 可写 cwd 中执行 `python -m`，可能先加载同名 workbench_executor 包或 json.py。

修复：`executor/command_runtime.py:303 _build_spec` 使用 Executor 自己的可信解释器运行 `python -I -m workbench_executor.worker_files`。保留原 cwd 作为文件操作根，隔离 cwd/PYTHONPATH/用户 site 的模块导入。

覆盖：`test_helper_uses_isolated_import_and_cannot_load_cwd_modules`；独立 Linux 中同时放置恶意同名包和 json.py，执行 read/grep/find 后确认 IMPORT_POLLUTION 从未生成。没有修改工具工作目录语义，也没有把命令改到 Node 执行。

### 5. 内部 Base64 回包绕过证据脱敏

根因：helper JSON 中的可逆 data_base64 被保存成普通 text/plain 历史证据，普通字段脱敏无法覆盖编码中的原文。

修复：`WorkerToolService._observe` 将文件 helper 原始回包保存为内部传输工件，标记 `worker-transport:` 和 application/octet-stream；不将 Base64 正文写入业务 JSON。`domain/worker_evidence.py:44 visible_evidence` 同时用于目录及按 ID 读取，排除此类来源。

为兼容修复前的 Stage 3 工件，过滤还根据真实叶 Operation 的 Pi 文件工具来源分类，即使旧工件没有 transport 标签、仍是 text/plain，也不会共享原始封装。未引入通用 Base64 猜测解码器。正常 UTF-8 bash 输出仍经 Stage 2 的整源脱敏、哈希校验与读取收据处理。

覆盖：`test_internal_base64_is_not_shared_and_output_refs_cannot_cross_workers` 创建合成口令，原 Worker 能正常 read；将回包改成旧版无标签元数据后，另一个 Worker 的目录仍不可见，按已知 Artifact ID 读取返回 evidence_not_available。跨 Worker 的 output_refs 同样校验失败。

### 6. 工具输出缺少可靠 output_refs

修复：`contracts/delegation.py:98 WorkerOutputRef`、`WorkerResult.output_refs` 为可选的向后兼容扩展。控制端从真实叶 Operation/Resource/Artifact 构建引用，包括 stream、SHA256、采集区间、日志大小、源字节数、缺失区间、截断及解码状态。

Node `remote-tools.ts` 机器收集控制端回包引用，PiExecutor 将它们放入 A2A WorkerResult；无需模型自己填写 Artifact ID。`worker_tools.py:494 validate_output_refs` 核对 Session、父 Run、delegation/context、Operation 的 resource、工件源与 CAS 哈希，以及持久引用元数据完全一致。`agent_delegations.py:215` 在采信结果前调用校验。

`persistence/execution_projection.py` 保留已登记的输出来源字段，防止后续资源核对覆盖引用；相应回归直接执行 sync_resource_operation 后再次验证引用。

区分：evidence_reads 是实际历史证据读取收据，output_refs 是本 Worker 自己执行产生的输出来源。后者不代表模型读完了全部原始字节，更不是 Finding confirmed。结果最多带 32 条引用，超过后显式 output_refs_truncated；完整操作归属仍可通过业务台账查阅。

覆盖：两 Worker 的真实 SDK A2A 回收、只调用 bash 且 evidence_reads 为空时仍返回 output_refs、跨 Worker 引用替换拒绝、投影刷新后引用仍可验证。

### 7. 输出截断、解码与执行确定性混淆

根因：原实现只保存前 64 KiB，长度等于上限也判截断，却将工件标成完整 text/plain；UTF-8 边界或二进制 stderr 的解码异常又被当成执行 unknown。

修复：

- `executor/execution_api.py:398 raw_output` 复用 output-index，向原 raw-output 快照增加源字节数、丢弃区间及元数据已知标记；`contracts/execution_runtime.py` 为真源，执行端副本已生成。
- `worker_tools.py:274 _observe` 先独立确认进程状态并更新投影，再处理输出。日志获取/哈希/解码失败返回 output_unavailable 等明确输出错误，保持已经确认的进程状态。
- stdout/stderr 分别保存真实原始字节和 SHA。bash 大输出取有界尾部 64 KiB，记录实际 stored_offset/next_offset/observed_size；文件传输保持单独的 6 MiB 回包上限。
- 截断依据实际未采集区间、采集丢弃或采集元数据未知判断，不再用 `len >= 65536` 猜测。工件 truncated 与引用同步。
- UTF-8 分页边界显式标记 boundary_trimmed；非法内部字节保留原始工件、标记 invalid_utf8，不静默替换或猜测其他编码。模型获得不完整提示及输出来源。

后续 retained 日志通过已有资源 raw-output/output API 按真实坐标定位；已丢弃的源字节无法恢复，引用明确记录缺失。没有新建日志系统，也没有声称有限快照就是整份原件。

覆盖：恰好 64 KiB、超过 64 KiB、UTF-8 截断、尾部 TAIL 标记、二进制 stderr、采集丢弃、日志读取失败。上述关键输出用例同时有 Fake/隔离 PostgreSQL 与独立 Linux 实际进程记录。

## P2 局部修复

| 问题 | 根因及实现位置 | 实际覆盖 |
| --- | --- | --- |
| grep limit/context | worker_files.perform 改为 rg --json，按 match 事件计数，context 不占 match 配额；不再按文本行先截掉匹配；使用 hidden 并排除内部 home/tmp 等目录 | Python 合成事件 limit=1/context=2；Linux grep 真实匹配行 |
| find 截断 | 字节上限后仅解析完整行，保留完整有效路径；不完整尾记录及不可访问项标记截断 | UTF-8 尾部不完整的合成 rg 输出；Node 文本明确提示远端结果不完整 |
| Provider 失败变取消 | pi-runtime.run/remoteTools.settle 传递 failure 与 user_cancel 的不同原因；控制端失败清理只持久执行撤销，不设置用户 cancel_requested | Node 原生 Pi Provider 错误、WorkerStore FAILED 和错误原因保留；Python failure cleanup 标志检查 |
| 运行中 ToolCall 冲突 | remoteTools.current 存工具名及规范化参数签名；相同 ID/参数共用 Promise，异参或异工具直接冲突；控制端持久 Registry 约束继续存在 | Node 并发 gate 验证相同参数只执行一次，另外两种冲突均拒绝 |
| helper ok:false | helper 业务错误输出 JSON 后退出 1；控制端也检查 ok:false，并持久 helper_ok；资源投影不覆盖已知业务失败 | edit 旧版本冲突，文件不变、叶 Operation failed；Linux helper 实际退出码 1 |
| SSH 重复握手 | open_executor 记录通道建立耗时；finish/poll 不再重复查能力和工作区。没有改造共享连接/连接池 | 基础链路回归通过；没有宣称取得生产性能改善数值 |

## 真实状态与收尾规则

| 观察到的条件 | 本地处理 |
| --- | --- |
| 聚合容器 begin 后没有 finish | 本地中断收尾；不是远端执行 unknown，不阻塞 Main 的远端执行判定 |
| 叶意图明确 not_submitted | failed/not_applied，使用真实叶 UUID |
| may_have_submitted 后失联/404 | unknown，查询原 Operation；不重新派发 |
| 远端尚在运行或等待超时 | pending；等待超时不是失败 |
| 远端退出已确认，但输出读取/解码异常 | 保持进程确定性，单独报告输出错误/不完整 |
| 取消响应丢失，资源确认退出 | 才能确认 settle；不靠取消请求回执推断 |
| 取消未确认、资源仍 running/unknown | 继续未决，不宣称进程已停止 |
| 输出/历史证据来源有效 | 仅证明来源合法，不自动升级模型结论 |

## 实际测试、失败记录与未验证范围

以下命令均从仓库运行，日志、XML 保存在本目录。重叠补验不能相加当成全量数量。

| 命令/记录 | 范围 | 通过 | 失败/错误 | 跳过 |
| --- | --- | ---: | ---: | ---: |
| `uv run pytest tests/unit tests/integration -q --tb=short --junitxml=reports/ultra-goal-stage3-review-fixes/regression.xml` | 唯一一次完整 Python 回归，含 FastAPI、Standard、Checkpoint、Stage 1～3 及 Node 启动器 | 1095 | 1 | 3 |
| 上述 XML 中 unit | 单元 | 574 | 0 | 2 |
| 上述 XML 中 integration | 集成 | 521 | 1 | 1 |
| `uv run pytest tests/integration/test_ultra_stage3_repairs.py tests/integration/test_pi_worker_tools.py::test_timeout_and_unresolved_operation_keep_distinct_outcomes tests/integration/test_pi_worker_tools.py::test_pending_cancel_and_path_boundary -q --tb=short --junitxml=.../focused-fixed.xml` | 定向修复初次收敛 | 13 | 0 | 0 |
| `uv run pytest tests/integration/test_ultra_stage3_repairs.py::test_cancel_response_loss_is_reconciled_without_second_post tests/integration/test_ultra_stage3_repairs.py::test_internal_base64_is_not_shared_and_output_refs_cannot_cross_workers tests/integration/test_ultra_stage3_repairs.py::test_output_range_decode_and_process_certainty -q --tb=short --junitxml=.../focused-final.xml` | 取消响应丢失、旧工件过滤、投影后来源校验补验 | 7 | 0 | 0 |
| `uv run pytest tests/integration/test_pi_tools_a2a.py -q --tb=short --junitxml=.../a2a-final.xml` | 夹具修复后八工具/只用 bash，两种场景各两个并行 Worker；真实 A2A SDK | 2 | 0 | 0 |
| `uv run pytest tests/integration/test_ultra_stage3_repairs.py::test_local_begin_and_pre_submission_crashes_do_not_become_remote_unknown -q --tb=short --junitxml=.../finish-gate-final.xml` | 新增 FinishGate 直接断言 | 1 | 0 | 0 |
| `node --import tsx --test test/remote-tools.test.ts` | 定向 Node，node-focused.log | 8 | 0 | 0 |
| 完整回归的 test_ultra_node_suite，实际执行 `node --import tsx --test test/*.test.ts` | 隔离 PostgreSQL 上完整 Node 套件，node-all.log | 30 | 0 | 0 |
| `node node_modules/vitest/vitest.mjs run`（web） | 前端既有回归 | 69 | 0 | 0 |

完整回归有 76 条既有序列化等警告，日志保留。跳过是两个 Windows 符号链接权限用例及一个未配置 Xiaomi Key 的真实模型用例；没有把它们算通过。

首次定向验收日志 focused-initial.log/XML 保留：16 通过、2 断言失败，另有 3 个参数化用例在 setup/teardown 合计报告 6 次错误。修复了空远端记录尚未写 unknown、已执行失败记录误当 not_applied 的分支；Windows 把超长 bytes 参数名放入环境变量超限，给参数显式短 ID 后消失。Ruff/Pyright 首轮指出的局部类型、未绑定变量及残余编辑块也已修复，没有删除测试或降低断言。

### 独立 Linux Executor 验收

执行命令：

```text
uv run python scripts/verify_ultra_review_repairs.py --wheel reports/ultra-goal-stage3-review-fixes/wheels/workbench_executor-0.1.0-py3-none-any.whl --output reports/ultra-goal-stage3-review-fixes/linux-acceptance.json
uv run python scripts/verify_ultra_review_repairs.py --readback-fixture reports/ultra-goal-stage3-review-fixes/linux-acceptance.fixture.json --output reports/ultra-goal-stage3-review-fixes/linux-acceptance.json
```

使用独立 PostgreSQL 库、临时本地工件目录、Kali 独立 venv/端口/Executor 身份/SQLite 台账/工作目录，没有在日常 Executor 台账内跑合成任务。执行 15 个合成命令/文件 Job，没有真实模型调用或目标流量。

第一次脚本在最后的预期 edit 冲突处，因为通用 complete 辅助函数错误地拒绝所有 error 字段而退出。此前取消、并行、导入、搜索和五类输出断言已经执行成功。脚本已增加 expected_error 参数。为避免重复整组真实执行，随后 readback 模式只读取保留的 spec/completion/output-index/原始日志与标记文件，独立核对全部相关结果：一个取消、另两个正常完成、恶意模块未执行、read/grep/find、五种输出边界、edit exit_code=1 且原文件未变。结果见 linux-acceptance.json，标记为 retained-execution-readback，未伪称重新完整执行脚本成功。

独立实例已按 PID/start_ticks 校验后停止，远端合成材料保留用于复核；临时 PostgreSQL 库已删除。本项直接测试 Python 控制通道与真实执行端，A2A 身份查询使用受限合成映射。实际跨语言 A2A+Pi 在独立集成测试中使用 Fake Executor，因此**没有声称本次做过真实模型 + Pi + A2A + Kali 的全部串联效果实验**。

### 静态检查与构建

- `uv sync --frozen --all-packages --group dev`：111 个包核对通过。
- `uv run ruff check src executor/src tests scripts`：通过；最终测试文件局部检查也通过。
- `uv run ruff check .`：仍有 57 个既有 experiments/冻结材料问题，见 ruff-all.log；没有擅自改动这些无关内容。
- `uv run pyright`：0 errors/0 warnings。
- `uv run python -X utf8 scripts/check_encoding.py`：734 个代码文件 UTF-8 无 BOM 检查通过。
- `uv run python scripts/generate_executor_contracts.py --check`：通过。
- Worker `npm run typecheck`、`npm run build`：通过。
- OpenAPI 导出、web `npm run generate:api`、`npm run build`：通过，生成的前端源码无额外变化。
- `uv build --package workbench-executor --out-dir .../wheels`：成功，wheel SHA256 见部署记录。

最初 OpenAPI 命令漏了输出文件参数，仅打印用法；已用 `scripts/export_openapi.py web/openapi.json` 正确生成。部分首轮 Windows 控制台中文在重定向前已变成替换字符；保留 console-original，提供明确标注的可读日志视图，结构化结果以 JUnit XML 为准。最终编码检查使用 UTF-8 输出，没有猜测解码外部证据。

未执行：真实 CTF/目标测试、真实供应商模型效果实验、Windows 上 Linux PTY 全量平台验收、长期 SSH 性能压测、Stage 4 功能。无需真实模型即可复现本轮问题，因此没有消耗用户模型额度。

## 部署、兼容与数据保留

部署前确认日常 Executor active_jobs=0、Worker reserved/running 为空；两个原任务均为 paused。备份路径：`data/backups/ultra-goal-stage3-review-fixes/20261104T053009774998Z`，数据库导出和工件复制成功，verify-backup 核对 6755 个文件通过。

Kali 按原 deploy_executor.py 流程安装并重启，没有更改系统软件、Executor 权限或 fence 策略：

- 发布目录：`/home/kali/rexak-agent-executor/releases/20261104T053648058445Z`。
- wheel SHA256：`54e42ef0ee6228ef10e90c997828c3c0212999a63b42f60d0fd9b0a9f53f652f`。
- boot_id：`2183507-f275012afe89` → `2268770-6c37d7e87528`。
- 24 个已安装 Python 文件与本机实际源码哈希一致；身份、协议、能力及 pip check 通过，active_jobs=0。

桌面 Rexak Agent.lnk 仍指向原 `start-workbench.cmd`，其调用当前 scripts/start_workbench.py。已沿该实现执行 `--api-only --no-browser --smoke-seconds 8`：数据库/SSH/Executor 检查通过，控制台启动成功后按预定时间停止；未启动 Runner 或恢复任务，未模拟桌面 GUI 点击。

Worker 已重新构建并以隐藏窗口启动新版 dist/server.js；健康检查为 Pi / A2A 1.0 / Bailian deepseek-v4.1-flash。worker-loaded.json 和 worker-process.json 记录构建哈希、健康和实际进程身份。没有通过健康检查调用模型。API 在烟测后已停止，原桌面入口可正常启动。

preservation.json 确认：36 张业务表计数一致、两个暂停任务的状态/owner/lease 快照一致、.env 哈希一致。没有新迁移或业务表重建，没有修改原 Session/Checkpoint/Plan/Memory，没有删除旧工件、凭据或暂停恢复资料。WorkerResult/raw-output 的字段是可选增量扩展，旧任务缺字段不会获得新的执行权限。

## 本轮文件清单

调整的既有文件（其中一部分在本轮开始前已是 Git 未跟踪源码）：

```text
src/agent_workbench/contracts/delegation.py
src/agent_workbench/contracts/execution_runtime.py
src/agent_workbench/domain/worker_tools.py
src/agent_workbench/domain/worker_evidence.py
src/agent_workbench/domain/agent_delegations.py
src/agent_workbench/domain/execution_delegations.py
src/agent_workbench/execution/client.py
src/agent_workbench/tools/execution_dispatch.py
src/agent_workbench/persistence/execution_projection.py
src/agent_workbench/runtime/runner.py
src/agent_workbench/runtime/stopping.py
executor/src/workbench_executor/command_runtime.py
executor/src/workbench_executor/worker_files.py
executor/src/workbench_executor/execution_api.py
executor/src/workbench_executor/_generated/contracts/execution_runtime.py
worker/src/remote-tools.ts
worker/src/pi-runtime.ts
worker/src/executor.ts
tests/unit/test_worker_file_backend.py
tests/support/pi_executor.py
tests/integration/test_pi_tools_a2a.py
worker/test/remote-tools.test.ts
worker/test/reliability.test.ts
worker/test/tools-a2a-server.ts
```

新增：`tests/integration/test_ultra_stage3_repairs.py`、`scripts/verify_ultra_review_repairs.py`、本目录报告与验收记录。无源码删除，无新依赖，无数据库迁移，无 SDK 升级。web 构建产物、Worker dist 和 Executor wheel 已重新生成。

## 剩余限制与 Stage 4 衔接

1. SSH callback 仍按调用建立通道；新增耗时日志而非连接池。建议后续基于连接建立次数/耗时决定是否复用受控连接，同时每次保留实时父控制与授权核对。这是性能项，本轮未做连接生命周期重构。
2. 对 may_have_submitted、取消未确认及远端记录缺失，继续保留 unknown。取消 POST 已登记但无法确认受理时，不自动重新发送；可等待真实退出或通过既有父控制路径显式处理，不能假称已经停止。
3. Pi 私有上下文不支持无损恢复，重启中断不重放。新修复没有实现实时消息、运行中更新、上下文续用或递归委派。
4. Worker 工作区/HOME 隔离不是 OS 沙箱；bash 仍是既有 trusted Executor 能力。未放宽 scope/identity/fence，未新增直接 SSH/本机 fs/process 执行通路。
5. output_refs 是有界快照引用，最多 32 条；超出会标记。Executor 采集限额造成的缺失字节无法恢复。旧版已生成的 bash 工件不能事后推导完整采集区间，新代码不为其补造完整性证明；旧文件 helper 原始封装已按来源过滤。
6. 未知状态的生命周期以及上述既有隔离/恢复限制仍需后续审查关注。本轮验收没有发现仍未解决的指定正确性缺陷；没有据此宣称获得 Stage 4 审批。完成本轮修复后停止，等待复核。
