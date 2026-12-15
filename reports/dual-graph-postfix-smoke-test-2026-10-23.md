# 双图可靠性修复：最小回归验收（2026-10-23）

## 版本与范围

- 分支：`codex/implementation-v1`；HEAD：`856da2e6ae6a3049ab4d2452bc22ab1d6b649f75`。实际验收对象为该 HEAD **加当前未提交、含未跟踪文件的工作区**，不能用 HEAD 单独代表修复版本。
- 已阅读 `reports/dual-graph-minimal-fixes-2026-10-23.md` 和相关实际代码。本次没有修改生产代码，只在两个已有测试文件中补充一条关键测试及关联断言，另新增本报告。
- 核心源码指纹：`3197763537bd81f3ab0b66495941b8ac31f49847dfa6c6f9d2444a131ad9c85d`。计算范围为 `src/agent_workbench/` 下的 `contracts/session_graph.py`、`domain/graph_sync.py`、`domain/session_graph.py`、`runtime/runner.py`、`tools/evidence.py`、`tools/history.py`、`tools/session_graph.py`；先生成按相对路径排序的 `{path: 文件字节SHA256}`，再对其 `json.dumps(sort_keys=True,separators=(',',':'))` 的 UTF-8 字节计算 SHA256。此指纹不是运行中服务已加载版本的证明。

## 实际运行

PowerShell 中设置 `$env:PYTHONIOENCODING='utf-8'` 后执行：

| 命令 | 本次结果 |
| --- | --- |
| `uv run pytest tests/integration/test_natural_completion_safety.py tests/integration/test_session_graph.py tests/integration/test_session_graph_review.py tests/unit/test_session_graph_contract.py -q` | 补充测试前：40 passed、1 failed，38.79 秒 |
| `uv run pytest tests/integration/test_natural_completion_safety.py::test_unknown_final_checkpoint_reconnect_and_conversation_read tests/integration/test_session_graph.py::test_operation_digest_artifact_read_and_multiple_sources -q` | 补充后单独验证：2 passed，13.86 秒 |
| `uv run pytest tests/integration/test_natural_completion_safety.py tests/integration/test_session_graph.py tests/integration/test_session_graph_review.py tests/unit/test_session_graph_contract.py -q -ra` | **最终：41 passed、1 failed、0 skipped，37.00 秒**；退出码 1；6 条 Toolbox 替身序列化警告 |
| `uv run ruff check tests/integration/test_natural_completion_safety.py tests/integration/test_session_graph.py` | 通过 |
| `uv run python scripts/check_encoding.py` | 通过 |

未运行全项目测试或复跑无关模块；旧报告中的 Pyright、前端构建和部署结果不算作本轮新验证。

## 七项核心行为

下表测试路径均相对于仓库根目录，结果来自本轮实际 pytest，不来自旧报告。

| 验收项 | 结果与主要测试 |
| --- | --- |
| 最终 AIMessage + unknown Job | **通过。** 新增 `tests/integration/test_natural_completion_safety.py::test_unknown_final_checkpoint_reconnect_and_conversation_read`：官方 create_agent 的本地脚本模型生成一次最终回复，写入真实 PostgreSQL Checkpointer；关闭连接后，两次用新连接、空脚本模型、新 Runner 解析已提交 END，均返回 waiting_tool。恢复模型调用计数为 0，checkpoint_id 不变，Operation/Job 仍 unknown。现有 conversation 列表及全文 API 均 HTTP 200，恰好一个可用 result，可读取同一完整报告。已有 `test_final_reply_does_not_discard_unsettled_jobs` 还验证在隔离夹具中取得确定 Job 结果后可继续完成；`test_restart_at_committed_end_archives_once_without_model` 验证无未决执行时正常收尾。 |
| Operation → Job → Artifact → 确定性 | **通过。** `tests/integration/test_session_graph.py::test_operation_digest_artifact_read_and_multiple_sources` 补充两个 Operation 各自的 Job ID、Job/Operation 状态和确定性断言，原有 Artifact 精确归属断言通过。 |
| 多事件去重 | **通过。** 同一测试中每个 Operation 有多个生命周期事件，摘要只保留两个 Operation 条目，事件序号集合仍可追溯。 |
| unknown 不自动变 negative | **通过。** 摘要标 uncertain、不生成 outcome；补充检查生成摘要后攻击图仍无 Attempt。随后由测试显式提交含 succeeded/unknown 多来源的 negative 才产生图记录，证明程序未强制将执行状态映射为攻击结论。 |
| 来源真实且隔离 | **通过。** `test_attempt_self_loop_sources_history_and_atomic_ack`、`test_cross_session_operation_and_modified_replay_rejected` 及上述多来源测试验证真实 Operation/Artifact ID 可使用，不存在工件和跨 Session Operation 被拒绝，失败提交不推进游标。语义是否支持结论没有被冒称已自动验证。 |
| 五轮同步、游标、自然结束 | **默认五轮通过。** `test_five_rounds_empty_ack_ignore_retry_and_job_events`、`test_checkpoint_reconnect_five_rounds_sync_and_compaction`、`test_pending_pages_failure_and_lost_runtime_snapshot`、`test_sync_context_and_natural_end_without_graph_tools` 等通过，覆盖分页确认、恢复、未写图仍可自然结束；非默认间隔 2 的失败见下节。 |
| read_artifact 文本/二进制/脱敏 | **通过。** 上述工件测试验证带 charset 的 JSON 文本可读、秘密字段不回显；二进制 text 为空且提示定位 Operation 元数据；两种原件读取前后字节完全一致。Operation 历史检索可以按 ID 找到已有有限元数据且脱敏。未据此宣称可解码任意二进制或字符集。 |

测试使用仓库既有隔离夹具创建随机 PostgreSQL 测试库和临时工件目录，结束仅清理本次创建的测试资源；未清空日常数据库或 Docker 卷。使用官方 Agent 和真实 Checkpointer，但模型为本地脚本替身；未调用真实模型、访问靶场、修改真实历史 Run、提交或推送 Git。重连测试不等于操作系统进程崩溃或真实 Executor 中断测试。

## 失败与限制

- 唯一失败：`tests/integration/test_session_graph_review.py::test_configured_initial_interval[2]`，第 138 行期待第二轮 `sync_due=True`，实际 False。`domain/session_graph.py::lock_graph` 的初始 `next_sync_round` 固定为 5，默认 5 的参数用例通过。与前次修复报告一致，未为通过测试改规则或删除断言。
- unknown Job 仍可长期 waiting_tool。报告可读不等于 Job 已停止、已成功或已失败；本次没有对真实历史 unknown 做处置。
- 来源存在性、归属和关联不等于语义充分性。重要 unknown 是否入图、negative 是否正确、模型是否响应同步提示，仍需真实模型观察。
- 本次未启动桌面入口、API/Runner 服务或 Kali 进程；已有桌面运行进程保留原状。pytest 及其初始化子进程已结束，没有留下本次启动的服务。完整桌面链路和运行中版本未重新验收；上轮部署记录仅作历史参考。

## 是否可开始下一次真实模型测试

**具备在默认五轮配置、新建独立 Session 下开始下一次真实模型测试的核心工程条件；本轮回归并非全绿。** 非默认首次同步间隔 2 尚不满足配置语义。真实测试前应由用户确认启动实例加载当前工作区；本报告不证明已有进程已热更新。

下一次优先观察：① unknown 等待时报告是否持续可读；② 模型是否准确引用摘要来源并保留重要未知结果；③ 是否优先读取已有元数据/工件而减少重复外部操作。不需要先引入新的 Planner 或图框架。
