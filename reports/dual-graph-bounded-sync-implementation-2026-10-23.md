# 双图有限核对机制实施记录（2026-10-23）

## 结果与范围

**已完成本轮五个阶段；方案 B 默认启用。最终定向回归 73 passed、0 failed、0 skipped，35.08 秒。** 官方 `create_agent` 仍是唯一模型—工具循环；没有新增 Agent、Planner、模型工具、数据库表或迁移，没有修改历史 Run/Session。真实模型及靶场测试未执行，不能据此宣称真实图维护质量已经改善。

版本：分支 `codex/implementation-v1`，基线 HEAD `856da2e6ae6a3049ab4d2452bc22ab1d6b649f75`，工作区 dirty。工作区在本轮开始前已有双图实现、迁移及报告；这些不是本轮全部新增。Prompt 从 14 更新到 **15**。本轮最终源码的入口指纹为 `loaded-minimal-loop:7a028e7f5024ac4acb22bcfa467f1b9e62ca8454`，只覆盖既有指纹函数声明的入口，不能代表整个进程全部字节码。

## 实际修改

以下路径均相对于 `C:\xjs\rexak-agent`。

| 文件、关键入口 | 本轮修改 |
| --- | --- |
| `src/agent_workbench/contracts/session_graph.py`：Relation、Attempt、AttackState | 在真实工具 Schema 中说明 Entity→Entity、State→State、entity_refs 及自环 |
| `src/agent_workbench/domain/session_graph.py`：apply_operations、lock_graph、update_graph | 最多反馈四个端点错误，含操作下标、字段、原引用、实际/要求类型；保持原子提交；按配置初始化首次间隔；校验持久同步页 |
| `src/agent_workbench/tools/session_graph.py`：update_graph | 正确的两图例子；新增可选 page_id 参数；图更新和窗口退出同一事务；未新增工具 |
| `src/agent_workbench/domain/graph_sync.py`：graph_context、present_page、review_ready、reserve_review、finish_review | 执行事件优先过滤、连续分页、持久展示回执、有限核对窗口及客观执行事实 |
| `src/agent_workbench/agent/middleware/response_recovery.py`：awrap_model_call | 复用现有 handler 安排有限核对请求；结构错误仅允许一次修正；不为维护响应进入普通响应恢复循环 |
| `src/agent_workbench/agent/middleware/context_builder.py`：awrap_model_call | 将可信维护指令与不可信执行资料分开；预算检查后标记实际选入请求的页面 |
| `src/agent_workbench/models/invocation.py`：invoke_attempt | 在请求发送前，将窗口额度和 ModelCall pending 登记在同一事务；phase=graph_review；登记失败不发送 |
| `src/agent_workbench/agent/middleware/tool_dispatch.py`：_dispatch_tool_call | 核对响应的工具白名单，并在 Checkpoint 恢复工具节点时还原窗口关联；原权限/控制检查继续生效 |
| `src/agent_workbench/observability/model_stream.py`、`runtime/runner.py` | 按请求用途和消息 ID 隔离维护文本，避免其流片段成为用户报告；缓存有界。Runner 调度/结束生命周期没有改变 |
| `src/agent_workbench/api/routes.py`：_conversation_sources | 普通助手消息查询排除 graph_review 维护输出；维护原文仍保存在模型调用工件中 |
| `src/agent_workbench/config/settings.py`、`tools/runtime.py`、`agent/prompts/system.py` | B 开关、运行期窗口指针、简短协议说明及 Prompt 15 |
| `tests/integration/test_session_graph.py`、`test_session_graph_review.py`、`test_natural_completion_safety.py`、`tests/unit/test_model_stream_tracker.py` | 复用隔离 PostgreSQL/脚本模型；补充本轮必要断言，修正相关替身的类型声明 |

## 同步页与确认

1. 先按稳定 Session 序号和捕获的高水位筛选 tool/job/operation 事件，排除图工具自身事件，**再 limit 200**。普通状态、流文本等不消耗此额度。
2. 按实际 Operation 归集其生命周期事件，关联当前真实 Job、Artifact；不将每条事件变成一次攻击。不自动创建任何图节点/Attempt。
3. 超出 `graph_context_chars` 时停在完整事件记录边界。页面含 through_seq、high_water_seq、剩余相关事件数。若一条完整记录或完整图仍放不下，明确 overflow，保留游标并跳过本次维护，不静默确认。
4. 根据页面内容摘要生成稳定 page_id，复用已有 SessionGraphReceipt 保存 Session、图 revision、起止序号、rounds 和摘要。ContextBuilder 在完成最终预算投影后记录 presented；被整体裁掉的页面不会得到展示资格。
5. update_graph 携带 page_id 时，检查已展示、同 Session、相同图版本、起点与已确认游标连续。图变更、游标和幂等回执同一事务。模型不能传 through_seq 推进游标；无 page_id 仍可改图，但不确认历史。
6. 延迟到下一请求或运行期对象重建后，仍可凭原 page_id 确认。相同调用重放返回原结果；新调用重复使用已过期页面、跨 Session、未展示或不连续页面均拒绝，不推进游标。

presented 表示页面已选入发送请求，**不证明供应商接收成功或模型理解了页面**。若页面之后有任何图 revision 提交，旧页保守失效，需要最新页；不尝试合并版本。

## 有限核对的行为与安全边界

| 条件 | 实际行为 |
| --- | --- |
| 每五个完整、非纯图工具决策轮次 | 在下一模型节点，由同一主模型获得一次核对请求；图工具轮不增加普通五轮计数 |
| 第一次 update_graph 成功，包括空 operations | 立即关闭维护窗口；下一请求恢复正常工具集合 |
| 第一次 update_graph 返回结构校验失败 | 通过真实 ToolMessage 识别，只再允许一次核对请求 |
| 两次失败 | 持久记录 exhausted，关闭窗口，保留未确认页，返回普通工作 |
| 只调用 get_graph、无工具文本或无效维护响应 | 不无限追问；关闭窗口并交回普通工作。单独 get_graph 不确认历史 |
| 暂停、取消、控制版本变化、租约失效 | 沿用现有控制检查，迟到响应不能派发图更新或外部工具；不会为补图继续请求 |
| Segment/Checkpoint 重连 | 窗口和已消耗次数在已有 Session 回执中；不因 Runtime 指针清空而重置。已登记但没有可恢复结构错误回执的中断请求，保守结束本窗口 |

**额度计数位于真实物理调用入口之前**：reserve_review 与 ModelCall pending 一起提交，随后才调用 Provider handler。pending/unknown 也消耗额度。维护阶段绕过普通响应恢复循环；若 SDK 隐藏重试未关闭，直接拒绝维护请求。检查和递增持有与图提交一致的 Session/Run 锁，每个窗口最多两次请求。普通工作仍保留原响应恢复机制，模型也仍可在普通工作中主动使用图工具；这些不冒称有限维护请求。

**自然结束的处理按请求用途，不猜测文字语义**：维护请求明确告知模型其职责是核对，维护无工具文本只归档，随后执行原本的正常主请求。正常主请求无需更新图，可直接返回无 ToolCall 的最终 AIMessage，走官方 END。没有 tool_choice=required、关键词分类或 FinishGate。这个取舍意味着：若模型在维护请求中写出报告样式文字，该文本仍是维护记录，要由随后正常主请求给出用户最终回复；这会有一次受额度控制的维护成本。测试证明窗口失败/未确认也不阻止正常最终回答，不宣称能识别模型隐藏意图。

开关：`WORKBENCH_GRAPH_BOUNDED_REVIEW=true` 默认 B；设为 `false` 回到原 A 提醒路径，仍使用本轮分页/page_id 安全确认协议。不开启整个 Session 图时不安排核对。配置在进程启动时读取，没有改写用户 `.env`。

## Operation 摘要

保留原 Operation/Job/Artifact 关联和 certainty；新增已有 execution_resources 的 purpose、state、exit_code、termination_reason、输出总字节数、丢失总字节数和 read_job_output 定位。无用途时明确“未提供用途”；未知数值保留 null，不编造 stdout/stderr 大小。描述沿用脱敏及长度限制，不复制命令、脚本或大段输出。退出码 0 不是漏洞成功，unknown 不自动变成 negative；语义仍由模型判断，没有新增摘要模型调用。

## 测试与成本证据

阶段一、二首批既有相关用例：28 passed。后续补充端点、分页、B 及控制测试；这些与最终回归重叠，不相加。

最终命令（PowerShell，UTF-8 输出）：

```powershell
$env:PYTHONIOENCODING='utf-8'
uv run pytest tests/unit/test_session_graph_contract.py tests/unit/test_model_stream_tracker.py tests/integration/test_session_graph.py tests/integration/test_session_graph_review.py tests/integration/test_natural_completion_safety.py tests/integration/test_response_recovery.py tests/integration/test_request_budget.py -q --tb=short -o junit_family=xunit1 --junitxml=C:/Users/HP/AppData/Local/Temp/rexak-bounded-sync-tests.xml
```

结果：**73 passed、0 failed、0 skipped，35.08 秒**。16 条警告均为 SimpleNamespace 替代 Toolbox 的 Pydantic 序列化提示。未运行全项目 pytest。

套件结束后，对窗口关闭补齐了与额度递增一致的 Session 锁及 writer 复核，避免关闭与额度登记竞争；正常请求还会明确收到“本窗口核对已结束”，避免旧提醒继续要求补图。最后执行 `uv run pytest tests/integration/test_session_graph_review.py -k bounded_review -q --tb=short`：**7 passed、10 deselected**，包含全部 B 路径、关闭提示和暂停/取消/指引控制。与上述 73 项重叠，不累计为 80 项。

| 验收对象 | 关键用例与结果 |
| --- | --- |
| 两图正确批量写入、端点混用整批回滚 | test_typed_endpoints_atomic_feedback；真实来源和来源隔离用例均通过 |
| 无关事件、长度边界、连续到后页、延迟/重放/跨 Session/越页确认 | test_filtered_bounded_pages_and_durable_late_ack、test_pending_pages_failure_and_lost_runtime_snapshot 通过 |
| 首次成功、修正成功、两次失败、维护文本后自然结束 | test_bounded_review_official_agent_checkpoint_and_segment 四组通过；官方工具节点、真实 PostgreSQL Saver，多次断开/重建连接，实际 Segment yield |
| 暂停、取消、新指引控制版本与恢复额度 | test_bounded_review_control_priority_and_spent_quota 三组通过；模型在途改变控制，禁止迟到写图；隔离 fixture 的显式恢复不重置次数 |
| 原自然结束、unknown 最终报告保存/重连/API 读取、普通响应恢复、上下文预算 | test_natural_completion_safety.py、test_response_recovery.py、test_request_budget.py 全部相关测试通过 |
| Job/Artifact 不串来源、unknown 不变 negative、客观输出定位 | test_operation_digest_artifact_read_and_multiple_sources 通过 |
| interval=2/5，已有进度不重置 | test_configured_initial_interval 两组通过，旧失败已修复 |

脚本模型不是自主性效果证据，实际 Provider 网络请求为 **0**。通过物理调用入口台账观测到的模拟维护次数及 ContextBuilder 估计：

| 脚本路径 | 普通请求 | 维护请求 | 维护请求估算输入 Token | 其中图工具 Schema 估算 |
| --- | ---: | ---: | --- | ---: |
| 首次成功 | 6 | 1 | 3918 | 每次 2416 |
| 结构错误后修正 | 6 | 2 | 3918、4359 | 每次 2416 |
| 两次失败后退出 | 6 | 2 | 3918、4359 | 每次 2416 |
| 维护无工具文本后正常最终回答 | 6 | 1 | 3918 | 每次 2416 |

这是小型 fixture 的完整请求估算，含历史和宿主上下文，算法为 utf8_bytes_div_3_plus_message_overhead_v1，标记 uncertain；不是实测供应商 Token/API 费用，不可外推到真实长任务。真实维护请求另存 phase=graph_review、Context Manifest、usage，供下一轮对比。

其他实际检查：`uv sync --frozen --all-packages --group dev`（91 个包）、`uv run ruff check .`、`uv run pyright`（0 错误/警告）、`uv run python scripts/check_encoding.py`（537 个文件）、`git diff --check`、`pnpm --dir web build` 均通过。Git 仅提示既有 CRLF→LF 转换。

## 部署及历史保护

- 原桌面 `C:\Users\HP\Desktop\Rexak Agent.lnk` 指向本仓库 `start-workbench.cmd`，工作目录正确。完整启动仍包含 db-init 和 Runner；为遵守不触碰历史/不自动恢复的限制，**未执行完整桌面双击或启动 Runner**。
- 使用同一链路的 `scripts/workbench_child.py api` 单独启动新 API；`/health`、`/console/` 均 200，Prompt 15 与已加载入口版本核对。此项仅是 API/控制台启动验收，不冒称完整 Runner 实机验收。
- Kali 只读 SSH/HTTP：23 个已安装 Python 文件与本机执行端源码哈希一致，身份匹配，协议 1，trusted，active_jobs=0；执行端代码没有变化，保留原实例，没有上传、重启或执行目标操作。
- 本轮 API 在 finally 中 Ctrl+Break 退出，复核无自己启动的 API/Runner/监听残留；不关闭用户原有进程。
- 用只读连接比较真实库九张表的行数和全行排序摘要，前后一致：Run/Session 各 12、Operation 243、Job 193、SessionGraph 2、GraphReceipt 79、ModelCall 171、Event 2667、Artifact 630。测试仅写独立随机测试数据库及临时工件，未迁移/清空真实库，未恢复 paused Run。
- 没有提交或推送 Git；没有调用真实模型、访问靶场或重新验证漏洞。

## 限制与下一次真实实验

工程协议与必要控制测试通过，B 可进入用户下一次真实模型验收。尚未证明真实模型会正确选择入图信息、减少重复测试或提高多阶段任务效果。

已知边界：完整图本身超过同步预算时仅报告 overflow、保留历史，本轮未做图压缩/新翻页工具；Provider 超时、取消和供应商异常仍沿原运行控制/异常路径，不为维护偷偷重试或自动恢复；真实进程强杀、机器重启及供应商异常网络环境没有实测。Checkpoint/Segment 重连和在途控制变化由隔离数据库测试覆盖。

下一次由用户使用新 Session 执行真实实验，重点核对第五轮后的 phase=graph_review 请求数、有效 page_id 的延迟确认、State→State 错误修正，以及未确认图时是否仍自然收尾。保留真实来源语义和非空图后续使用的人工复盘；无需新增大型架构或提前继续重构上下文。
