# 方案 B 真实运行问题：定向调查与最小修复

日期：2026-10-23。仓库 `C:\xjs\rexak-agent`，分支 `codex/implementation-v1`，HEAD `856da2e6ae6a3049ab4d2452bc22ab1d6b649f75`，工作区包含此前尚未提交的双图修改。本轮没有提交、推送或改写历史 Run。

## 结论

- **RUN_CONFIRMED**：G1 发出了请求、展示了合法页面，但没有被接受的图调用；历史归档不足以恢复其原生 ToolCall 结构，不能断言“完全没有 ToolCall”或指出一个真实的错误工具名。
- **CODE_CONFIRMED / 自动化已验证**：补上维护响应分类和一次格式修正；仍受原窗口最多两次物理调用额度约束。普通模型无须补图即可自然结束。
- **CODE_CONFIRMED / 自动化已验证**：`get_graph` 默认提供当前版本的连续待审页；缺失/失效 page_id 有明确获取途径，写图本身继续不确认历史。
- **RUN_CONFIRMED**：两个 HTTP Job 的 Executor 台账均记录 `RemoteProtocolError`、响应未完整结束；没有成功结果或响应工件可供控制端补收。保留 unknown 合理，未发现应强改终态的证据。
- 定向套件 **79 passed、0 failed、0 skipped**；最后接口导入/说明调整后相关 **3 passed**，与前项重叠。真实模型修复效果 **NOT_EXERCISED**。

## 一、G1：能确认与不能确认的事实

| 来源 | 实际记录 |
| --- | --- |
| Run / Session | `d5225261-56ff-4ab3-a993-44b234534dce` / `dea9c9f2-ed50-4bf0-932b-dea539d13faa` |
| G1 ModelCall | `73d8fbfd-53ba-4a5a-94b1-89be4a5675a8`，phase=graph_review，error_code=NULL |
| 时间（北京时间） | 20:55:11.937 → 20:55:31.429 |
| 请求 Context Manifest | `10510b59-69ef-4778-aa8a-fa503a800c68` |
| 可见响应 Artifact | `d3ebad05-55a2-4fc3-8e33-27ae2df6c6cc`，text/plain，339 字节；没有结构化响应 JSON |
| 页面 | `page:e48bee9f0322f178d36cca32032ef852d2255aee`，revision=0，from_seq=0，through_seq=83，presented=true |
| 窗口回执 | review:5，attempts=1，closed，reason=maintenance_text_or_invalid_response |

1. **是否有 ToolCall、其名称为何：NOT_AVAILABLE。** 原 `_archive_response` 只保存可见正文；raw_usage 仅保留 response_metadata 的键名，未保留 ToolCall、invalid_tool_calls 或 finish_reason 的实际值。可见正文不是完整 JSON；不能从正文措辞反推原生调用结构。当前本地日志也未找到包含此 ModelCall ID 的补充结构记录。
2. **为何没被接受：只确认旧分支的合并分类。** 旧维护路径要求调用非空、没有 invalid_tool_calls，且所有名称属于 get_graph/update_graph；否则丢弃维护决策并恢复正常主请求。因此无调用、无效调用和非白名单调用都能造成同一关闭原因。
3. **为何未用第二次额度：CODE_CONFIRMED。** 旧实现仅在官方工具节点产生 update_graph 的 validation_failed ToolMessage 后允许第二次维护。G1 没有进入该工具路径，直接关闭，不是额度丢失或第二次 Provider 请求失败。
4. **页面与说明是否送达：分层确认。** G1 Manifest 的实际上下文投影包含 page_id、完整空双图、pending Operation 与“用 page_id 确认、无变化提交空 operations”的说明，未发生 overflow/预算裁剪。它没有保存完整最终 SystemMessage 或实际工具 Schema 列表，不能据此单独证明宿主前缀和 Provider wire 的全部字段。按当时已加载代码，维护请求应只传两项图工具，Schema 估算为 2416；这属于源码和估算旁证。
5. **是否有适配器/Schema 不兼容：未证实。** 同一 Run 的普通 A9 已成功提交 update_graph。现有百炼适配器沿官方解析器解析工具调用，只额外保留协议要求的推理字段；未发现应修改解析器的证据。本轮本地标准响应 fixture 能解析 update_graph/page_id，不代表已经重测真实 Provider。

历史调用链：ResponseRecovery 选择维护请求 → ContextBuilder 组装上下文 → ModelObserver/invoke_attempt 登记并调用百炼适配器 → 官方 SDK 解析 → 归档可见正文 → ResponseRecovery 判断是否交给官方 Tools。G1 在最后一步未被接受；没有进入第二套 Agent 或外部执行循环。

## 二、实际修复

| 文件、入口 | 本轮改动 |
| --- | --- |
| [response_recovery.py:47](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/response_recovery.py:47)，_review_response / awrap_model_call | 区分无调用、非白名单、无效参数、缺 page_id、解析失败、拒绝、提交工具；可修正的维护格式失败允许一次修正，工具仍只由官方 Tools 执行 |
| [graph_sync.py:23](C:/xjs/rexak-agent/src/agent_workbench/domain/graph_sync.py:23)，graph_context / review_ready / record_review_outcome | 按需准备当前连续页而不触发新维护窗口、不增加普通轮次、不提前确认；复用回执保存有限修正状态和最多四条协议观察 |
| [session_graph.py:18](C:/xjs/rexak-agent/src/agent_workbench/tools/session_graph.py:18)，get_graph / update_graph | get_graph 增加默认 true 的 include_pending；返回 pending_page。page_id 字段说明、无页提交反馈及未知执行语义更明确；有效提交才确认历史 |
| [context_builder.py:43](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_builder.py:43)，awrap_model_call | 宿主维护说明直接给出本页真实 expected_revision/page_id/空 operations 示例；Manifest 记录实际工具名称、Schema SHA256 和维护合同版本 |
| `src/agent_workbench/agent/prompts/system.py` | Prompt **16**：独立成功不得追认旧 unknown；已完成用户要求的必要确认后，停止新增外部验证并读取现有证据 |
| `tests/integration/test_session_graph_review.py`、`tests/unit/test_session_graph_contract.py` | 复用现有夹具，补验维护格式、页面重取及最终保存；无新测试框架 |

没有修改 Provider 适配器、Runner 或 Executor 的生产代码，没有新增工具、表、迁移、Planner、Agent 或图拓扑。

### 维护响应及额度

新增 `model.response_quality` 事件，scope=graph_review；只记录窗口、ModelCall/响应/ToolCall ID、工具名称、finish_reason、错误类别及结果类别。包括 no_tool_call、disallowed_tool、invalid_arguments、validation_failed、accepted_update、provider_error；submitted_update 仅指已交给工具节点，**不等于提交成功**。accepted_update 与真实图提交同一事务记录。

不记录工具参数、隐藏推理、Provider 错误正文、原始载荷或密钥。旧 G1 不补写、不伪造分类。

首次无调用/非白名单/参数无效可获得一次格式修正；结构提交错误仍通过 ToolMessage 修正。每次发送继续由 invoke_attempt 前的持久 reserve_review 计数，pending/中断也耗额度，SDK 隐藏重试仍须关闭。额度达到二次即退出，不会因为格式修正与工具修正分别再获得额度。拒绝不作为格式问题追问；Provider 异常保留原异常处理，不自动重放请求。

维护阶段不执行安全工具，也没有全局 tool_choice=required。维护文本不充当用户报告；两次仍失败后交回正常主请求。正常最终 AIMessage 仍可直接走官方 END，暂停、取消、新指引及租约检查继续优先。

### 页面获取与确认

| 情况 | 新接口行为 |
| --- | --- |
| 定期维护 | 明确展示当前 page_id/revision，并提供空更新参数例子；模型仍须实际核对 |
| 普通轮 get_graph | 默认返回当前图及 pending_page，含 page_id、revision、连续范围和 acknowledgement 参数 |
| 原页面 revision 失效 | 再调 get_graph 得到新页；旧凭据仍拒绝 |
| update_graph 省略 page_id | 仍可改图，history_acknowledged=false；提示 get_graph 重取当前页；游标不变 |
| update_graph 携带有效页 | 沿原 Session/展示资格/版本/连续起点检查，图和游标原子更新 |

`include_pending=false` 保留只读图路径。按需取页不增加五轮计数、不新建维护窗口、不改同步排期、不自动确认全部历史；回执仍只证明页面被构造并选入请求/工具返回，不证明模型理解了证据。原 A/B 切换保持。

## 三、两个 unknown Job 的调查

通过只读 SSH，以 SQLite `mode=ro`、query_only 查询既有 Executor 台账；没有调用重放/核对写接口或访问目标。

| Operation / Job | Executor 结果 | 时间（北京时间） | 可用响应工件 |
| --- | --- | --- | --- |
| `3c4936c2-595d-470a-9e46-4e6b61524897` / `d907dd14-4065-4ead-800c-8f1bb44df79d` | unknown，http_transport_error，RemoteProtocolError | 接收 20:54:38.758，错误结束 20:54:39.010 | 无 |
| `ac5825f6-8ec6-478a-94a5-f546832f2d41` / `9b159d89-81d9-4b5e-8735-fa91e81dac0d` | unknown，http_transport_error，RemoteProtocolError | 接收 20:55:10.277，错误结束 20:55:10.425 | 无 |

两条错误均指向 peer closed connection / incomplete chunked read。它们在约 0.25/0.15 秒内结束，不是交互等待阈值到期后仍在运行，也没有“Executor 成功、控制端未接收”的相反台账证据。

现有 `_run_http_job` 在 HTTP 响应无法完整读取时记录 unknown 和错误终止时间；`run_http_request` 保留不确定状态，get_job 重新查询同一台账仍只能得到 unknown。控制端两 Job 均有后续 last_synced_at，状态与台账一致。反复查询不能补回不存在的响应收尾或证明目标副作用。

**未修补终态、未重放操作。** 无法仅凭现有记录判定连接为何中断，不能区分目标、代理或其他网络因素；也不能用后续独立脚本成功追认此前两次请求。缺少可恢复结果，不能将 unknown 强行改为 failed/succeeded。本轮无需更改 Runner 最终归档。

源码定位：`executor/src/workbench_executor/api.py::_run_http_job`，`src/agent_workbench/tools/http.py::run_http_request`，`src/agent_workbench/tools/jobs.py::get_job`。Executor 的通用 unknown 摘要提及“重启”，不能据此认定本次发生重启；具体错误类别和台账时间比该通用说明更可靠。本轮没有扩张执行协议或为这一措辞重部署执行端。

## 四、测试及实际检查

```powershell
$env:PYTHONIOENCODING='utf-8'
uv run pytest tests/unit/test_session_graph_contract.py tests/integration/test_session_graph.py tests/integration/test_session_graph_review.py tests/integration/test_execution_result_reliability.py tests/integration/test_natural_completion_safety.py tests/integration/test_response_recovery.py tests/integration/test_request_budget.py -q --tb=short --junitxml=C:/Users/HP/AppData/Local/Temp/rexak-graph-review-live-fix-tests.xml
```

**79 passed，0 failed，0 skipped，48.37 秒**。27 条警告是替身 Toolbox 的 Pydantic 提示及 record_property/xunit2 提示；未运行全项目测试。

最后导入/首句说明调整后：`uv run pytest tests/unit/test_session_graph_contract.py tests/integration/test_session_graph_review.py -k 'test_review_metadata or test_get_graph_refreshes or prose' -q --tb=short`：**3 passed、24 deselected**，不与 79 项累加。

| 核心要求 | 证据 |
| --- | --- |
| 首次合法 update_graph/page_id 同时提交图与游标 | bounded_review 的 success 路径通过 |
| 无调用、非白名单的一次修正，结构错误修正，严格二次上限 | format_repair、disallowed_repair、repair、exhausted、prose 路径通过；检查真实调用入口台账 |
| 无页/失效页不推进，普通轮重取后可确认 | test_get_graph_refreshes_stale_page_without_scheduling_or_auto_ack 通过 |
| unknown 不重放或伪造 | 既有 test_http_response_interruption_records_unknown_without_retry、Job 查询及自然结束测试通过 |
| 两次维护失败、unknown 未决，最终回答仍可靠保存 | prose 路径在真实 PostgreSQL Checkpoint 结束后两次调用既有 Runner 收尾投影；无新增模型调用，最终工件可读，Job 仍 unknown |
| 暂停、取消、用户指引及恢复 | 既有控制优先三组通过；跨 Segment/Saver 重连覆盖仍保留 |
| 解析与日志边界 | 本地百炼标准响应解析成功；缺 page_id/无效参数正确分类，隐藏推理和参数哨兵不进入元数据 |

首次开发验证有一项新增测试引用了不存在的 Run 属性；修正为实际 config_snapshot 的 completion_result_artifact_id，未放松保存/未知状态断言，以上为修正后的结果。

Ruff、Pyright（0 错误/警告）、UTF-8 无 BOM 检查（537 个文件）、diff 检查、冻结依赖检查（91 包）、前端 TypeScript/Vite 构建通过。脚本模型/MockTransport 仅验证工程协议，真实 Provider 请求数为 0。

## 五、部署、数据保护与下一次验收

- 新 API-only 进程 `/health`、`/console/` 均 200，Prompt **16**，已加载入口指纹 `loaded-minimal-loop:937673f6e4f0689da105e9891810716fb150a82a`，B=true。指纹仍仅覆盖既有声明的入口，非整个进程。
- 原桌面快捷方式保持指向本仓库 start-workbench.cmd。未双击完整入口或启动 Runner，避免触发初始化/任务生命周期。没有终止用户进程；仅测试自己启动的 API 并在 finally 中关闭。完整桌面 Runner 验收未完成，不能把 API-only 等同完整部署。
- 默认端口最初探测为连接拒绝；确认既有控制端进程已不在后，也在默认端口完成新 API-only 的 200/Prompt 16 核对，并关闭本轮进程。完整桌面 Runner 启动仍未执行；开始真实测试前须确认实际运行实例加载 Prompt 16，本轮不自动启动历史任务。
- Kali 23 个安装源码文件与本机执行端哈希一致，身份匹配，协议 1、trusted、active_jobs=0；执行端无生产修改，保留原实例，没有上传或重启。
- 真实库只读核对：Run、Session、Operation、双图、图回执、ModelCall、事件、Artifact 八表行数和全行摘要前后一致。ToolJob 共 203 行，整表摘要发生变化；检查期间曾有既有 Runner 运行，Job 核对时间有更新，不宣称整库字节不变。本轮没有写真实 Job/Run，也没有用新代码修补旧图。
- 目标 Run 仍 waiting_tool、completion_reason=NULL，最终工件仍 `51da28e5-eadd-58bc-a3ad-34d54575541f`；图仍 revision=1、reviewed_seq=0、reviewed_rounds=0，两 Job 仍 unknown。

目前没有由本轮证据确认、必须继续扩张架构才能解决的代码阻塞。下一次应以新 Session 验证实际维护提交率、真实 page_id 确认和停止条件遵守程度，并查看新增分类事件。语义因果正确性仍需人工复盘，未引入新的语义完成门禁；真实网络异常处置和旧 unknown 的状态不能用本轮 Mock 测试宣称已解决。
