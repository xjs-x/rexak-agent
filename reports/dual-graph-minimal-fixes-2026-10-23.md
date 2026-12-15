# 双图真实测试问题：最小修复交付（2026-10-23）

本次在已有未提交双图实现上修改，保留原有工作区内容；未提交或推送。未调用真实模型、访问靶场、修改历史 Run 或执行生产库迁移。测试数据仅写入 pytest 创建的隔离 PostgreSQL 数据库和临时工件目录。

## 实际修改

| 问题 | 文件与函数 | 结果 |
| --- | --- | --- |
| 最终回复被未决 Job 阻挡归档 | `src/agent_workbench/runtime/runner.py`：`_resolve_after_segment`、复用 `_archive_final_response` | 已修复归档顺序。在确认已提交 END、最终 AIMessage、控制版本及未结算 ToolCall 后，先幂等归档，再检查未决执行；waiting_tool 事件带 Job ID、实际状态和等待原因。原有对话查询通过最终结果工件指针读取正文，无需新增 API。恢复先读取已提交 END，不再次执行模型段；Job 取得确定结果后继续原有收尾。 |
| 同步来源难以对应 | `src/agent_workbench/domain/graph_sync.py`：`graph_context` | 已改为按 Operation 去重呈现：工具、ToolCall、Job、执行状态、确定性、有限结果元数据及工件引用/类型/摘要/可用性。工件通过同 Session 的原始 source_operation_id 归集。保留 event_seqs、200 事件分页、through_seq、同步回执、预算和游标；无法关联操作的辅助事件单独列出，不猜测其攻击含义。 |
| 来源合法但语义用错 | `src/agent_workbench/tools/session_graph.py`：`update_graph` 工具说明 | 部分改善。明确支持多个来源、引用须支持对应行为与结论，工具 succeeded 不等于攻击 success，unknown 不能仅因不确定就写成 negative。现有来源存在性、Session、工件可用性检查继续复用；未增加 outcome 自动分类或语义验证器，四种增量操作保留。 |
| 证据视图与元数据不易读取 | `src/agent_workbench/tools/evidence.py`：`read_artifact`；`src/agent_workbench/tools/history.py`：Operation 查询分支 | 修复 MIME 带参数及 +json/+xml 类型识别，并实际调用统一脱敏函数。二进制不猜测解码，提示从已有 Operation 元数据查找；不可用工件提示先核对而非直接重采集。历史查询加入 Operation ID 和已有快照的有限结果字段，使按 ID 检索可命中并返回有界片段。原件保持不变。 |

Operation 的 result_snapshot 没有保存的字段不会补造；某些历史 HTTP 头、时序信息仍需读取该操作的 JSON 元数据工件。同步摘要列出工件类型和摘要帮助定位，不注入完整请求响应。

未新增数据库字段、图类型、Agent、主循环、FinishGate、WorkAssessment、完成门禁或自动攻击分类。默认五轮同步、模型可忽略提醒及自然结束保持原状。

## 实际测试

执行：

```powershell
uv run pytest tests/integration/test_natural_completion_safety.py tests/integration/test_session_graph.py tests/integration/test_session_graph_review.py tests/unit/test_session_graph_contract.py -q
```

最终结果：**40 passed，1 failed，0 skipped**（17.67 秒，6 条替身对象序列化警告）。没有删除断言或跳过失败项。

通过的核心行为：

- 无未决执行时正常结束；running/unknown Job 存在时保存最终正文，重建 Runner 后重复解析提交状态仍可读取同一结果，Job 状态不变；测试将 Job 核对为确定状态后可完成收尾。这个收尾测试调用 Runner 的真实解析/归档路径，使用状态快照替身，不冒称真实进程崩溃测试。
- 真实 PostgreSQL 上的图写入、重放、版本冲突、跨 Session/不存在来源拒绝、分页、游标回执、晚到 Job 结果及事务回滚。
- 一条 negative Attempt 可引用 succeeded 和 unknown 两项 Operation，程序不按执行状态强行推断攻击结果。
- 多个生命周期事件归为一个 Operation；不同操作的 Job/Artifact 不串线；辅助读取不自动变成攻击。
- 文本 JSON 工件带 charset 时可读且脱敏；二进制明确提示，读取前后原始字节一致；按 Operation ID 可找已有元数据且秘密字段不泄漏。
- 官方 create_agent 的脚本模型工具循环、默认五轮同步、实际 PostgreSQL Checkpointer 重新连接、自然结束与历史压缩后图保留。脚本模型只验证协议，不代表真实模型规划质量。

唯一失败：`test_configured_initial_interval[2]`。现有 `lock_graph` 将初始 `next_sync_round` 固定为 5，因此配置为 2 的首次同步不触发；默认 5 的测试通过。此次没有修改该已有初始化逻辑，也没有调整用户要求保持的五轮策略。

其他检查：

| 命令 | 结果 |
| --- | --- |
| `uv sync --frozen --all-packages --group dev` | 通过，91 个包 |
| `uv run ruff check .` | 通过 |
| `uv run python scripts/check_encoding.py` | 通过，537 个文件 |
| `git diff --check` | 通过；有既有 CRLF 转 LF 提示 |
| `pnpm --dir web build` | TypeScript 检查和 Vite 构建通过 |
| `uv run pyright` | 未通过：10 项均位于已有 `test_session_graph_review.py` 的测试类型写法（可能未初始化变量、Optional 下标、替身参数类型）；本次新增测试的类型错误已修正，不宣称全仓类型检查通过 |

未运行全项目 pytest，符合本轮定向测试范围。

## 部署与进程验收

- 桌面 `Rexak Agent.lnk` 实际指向本仓库 `start-workbench.cmd`，参数为空；启动链仍使用 `scripts/start_workbench.py` 和当前源码。
- **完整双击启动未执行**：该入口无条件运行 db-init，默认还会启动 Runner；本次要求保护历史 Run，不允许自动继续核对/处理历史任务。因此只启动同一链路使用的 `scripts/workbench_child.py api`，新 API 的 `/health`、`/console/` 均 HTTP 200。未启动 Runner，不将 API 验收冒称完整桌面启动验收。
- 首次本机 HTTP 探测因回环连接超时失败，尚未启动进程；使用项目现有 `configure_local_loopback` 后 API 验收通过。
- 自己启动的 API 在 finally 中通过 Ctrl+Break 正常退出；核对无 Workbench/API/Runner 残留，8770 无监听。未关闭用户进程。
- Kali 通过只读 SSH/HTTP 核对：已安装的 23 个 Python 源码文件哈希与本机一致，Executor 身份匹配，协议 1、执行模式 trusted、active_jobs=0。本次执行端无改动，无需同步或重启，保留原进程。

## 限制与下一次实际验证

1. unknown Job 仍可能长期 waiting_tool；最终正文可读不代表远端已停止，也不代表 Run 已安全完成。历史失败样本未被补写、恢复或修复。本轮没有新增人工处置系统，也不会自动重放 unknown。
2. 来源真实性与 Session 校验不能证明语义充分性；错误 negative、重要 unknown 漏记仍可能由模型产生。M6 这类收到提醒但不写图仍允许，游标不代表全部重要事实已入图。
3. 文本读取严格 UTF-8；二进制、其他字符集、UTF-8 分段边界不进行猜测性转换。历史查询仍是有限片段，不能保证所有历史元数据均已被保存或被模型注意。

下一次由用户执行的真实模型验证优先观察：Operation 摘要能否减少错引并保留重要 unknown；是否能读取已有元数据/工件而减少重复外部验证；unknown 等待期间最终回答的实际 UI 可读性，以及获得可靠 Job 结论后的无额外模型收尾。以上效果尚未经真实模型或靶场验证。
