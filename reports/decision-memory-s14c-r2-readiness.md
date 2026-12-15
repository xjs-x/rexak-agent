# Decision Memory：S14-C 协议调查、最小修复与 R2 准备

日期：2026-10-24（北京时间）。以实际代码和可复现证据为准。

**结论：R2 已具备下一轮经明确批准后进行受控真实 Provider 试运行的工程条件。本轮只准备，未执行真实 R2；新增真实 Provider 请求为 0。** 离线验证不能代替当前真实端点的协议验收，也不能证明模型决策效果。

生产 Provider、MemorySelector、Decision Blackboard、System Prompt、GraphSync、Oracle 和已有评分均未修改。原 S14-C、冻结 E1/E2 及任务开始时的 783 个已有文件逐字节保全。没有连接 Kali、Executor 或靶场，没有修改历史 Run 或生产数据库；数据库测试仅使用自动新建、随后删除的 `workbench_test_*` 隔离库。未提交、未推送，也未启动桌面服务或进行部署验收。

## 1. 旧 S14-C：证据能支持什么

旧 `live-results/ledger.jsonl` 仍为一条 reserved、一条 result，即 **1 次**已登记真实请求。可确认：HTTP 200、`finish_reason=tool_calls`、输入 26,905 / 输出 662 Token（其中 reasoning 449），原生工具名依次为 read_artifact、read_local_execution、read_local_execution、read_artifact；记录器内层错误为 DecodingError，轨迹出口错误为 OpenAIConnectionError。不能把它描述为 Provider 没有返回工具调用、输出截断，或根本没有收到响应。

**已证明的确定性缺陷位于旧实验记录器，未发现需要修改生产 Provider 的确定性缺陷。** 旧 `experiments/decision_memory_live_v1/harness.py:561` 执行 `await response.aread()`，获得已经按 HTTP Content-Encoding 解码的实体；解析 JSON、记录 Usage/工具名、校验工具参数之后，`:593` 用该实体和原响应头构造新的 `httpx.Response`。当响应包含 gzip 或 deflate 编码时，新 Response 再按旧头解压已经解压的 JSON，必然发生解码错误。两个压缩方式均已离线复现。

对旧请求本身需区分证据强度：已有元数据证明第一次读取和 JSON 解析已经成功；按冻结源码的执行顺序，后续 Response 重建是与 DecodingError 相符的解码位置。合成响应在这个位置重现了同样的外层/内层错误组合。**但是，旧记录没有保存完整响应字节、Content-Encoding、独立响应头或原异常堆栈，所以不能将合成的 gzip/deflate 响应认作旧响应原件，也不能确证旧响应具体使用哪一种编码。** 该缺陷是有证据支持的旧异常解释；旧响应精确回放仍为 NOT_AVAILABLE。

以下说法没有现存证据支持，未据此修改代码：旧 Provider 的 reasoning 字段类型异常、四个工具参数存在非法 JSON、返回了非标准 tool_calls、SDK 不兼容该模型、长工作板导致模型异常、实际发生网络断线。旧参数及 tool_call_id 未保存，合法性仍为 NOT_AVAILABLE。

## 2. HTTP 200 如何变成连接错误

实际非流式路径及离线定位如下：

| 层 | 实际行为 / 位置 |
|---|---|
| 官方图 | 原 `build_graph` 使用官方 create_agent；ContextBuilder、ModelObserver 等中间件包围模型调用 |
| LangChain | ChatOpenAI `_agenerate`，`langchain_openai/chat_models/base.py:2282`，调用 SDK `with_raw_response.create` |
| 生产模型类 | BailianChatOpenAI → ReasoningChatOpenAI；本轮保持原代码 |
| HTTP transport | 旧 WireGate 委托内层 transport，读取响应并记元数据，然后 `harness.py:593` 重建 Response |
| 实际解码异常 | `httpx/_models.py:554` 构造器自动 read → `:881` read → `:898` iter_bytes；gzip 在 `httpx/_decoders.py:99` 抛 DecodingError（底层为 zlib.error）；deflate 在 `:75–76` 抛同类异常 |
| OpenAI SDK | `openai/_base_client.py:1808` 将请求路径的此类异常包装为 APIConnectionError，使用 cause 保留底层异常；max_retries=0，不重发 |
| LangChain 错误映射 | `langchain_openai/chat_models/base.py:744` 再包装为 OpenAIConnectionError；`:2289` 为调用入口 |
| 业务观测与图出口 | `models/invocation.py` 保存收到的异常类型；图未得到成功 AIMessage，因异常提前退出，旧实验导出 stopped |

离线完整因果链为 **OpenAIConnectionError → APIConnectionError → DecodingError → zlib.error**，包含原记录器行号及依赖行号，见新 `preflight/legacy-gzip.json` 和 `legacy-deflate.json`。HTTP 状态与错误类型属于不同边界：HTTP 200 不保证本地后处理成功，外层名称 ConnectionError 也不证明网络故障。

原实验把 transport 之后的本地记录器异常纳入统一 `PROTOCOL_OR_PROVIDER_FAILURE`，业务 model_calls 又只得到外层异常及 unknown Usage；这会掩盖本地记录器来源。旧 wire Usage 有实际值，不能被业务表的 null 覆盖。R2 新增阶段、受控错误码、异常 cause/位置、响应编码与解码后哈希，并分别记录物理响应与 trajectory 结局。没有为此扩大修改生产观测逻辑。

## 3. reasoning、工具参数和 AIMessage 转换

原 ReasoningChatOpenAI `_create_chat_result` 先调用官方转换，再保留字符串 `reasoning_content`；`_get_request_payload` / add_return_fields 在工具后续请求中回传必要字段。实验导出继续删除 reasoning_content / analysis_content / reasoning 正文。

合法原生 tool_calls 由 LangChain `_convert_dict_to_message`（base.py:218，调用点 :2109）经 `parse_tool_call` 解析 arguments，构造 AIMessage.tool_calls；非法 JSON 在官方解析器中成为 invalid_tool_calls。这与 HTTP Content-Encoding 的 DecodingError 是不同处理层。

离线证据包括：

- 相同的 gzip/deflate 响应绕过旧记录器、直接进入**未修改**的生产 Bailian 适配器，合法工具参数和 reasoning 字符串均解析成功。
- R2 经修复后的响应边界，四个工具调用转换为 AIMessage，四条 ToolMessage 与原 ID 逐一配对并出现在下一次请求；随后官方图自然 END。
- 合成 reasoning 为 null、字符串、其他字段类型且 arguments 为非法 JSON 时，官方转换得到 invalid_tool_calls，不产生内容解压错误；不据此声称真实 Provider 曾返回这些格式。
- R2 在工具执行前拦截参数非 JSON、非对象、类型错误、不允许工具、重复调用 ID；生产工具本身的领域约束保持原样。Schema 允许的缺省参数仍按原 Schema 接受，没有为了试验改变工具合同。

因此，没有复现出需要修复的原生工具调用到 AIMessage 的生产转换缺陷。不存在以猜测修改 reasoning、response_format、工具 schema 或 SDK 版本的处理。

## 4. 本轮实际新增文件与最小修复

| 新增位置 | 用途 |
|---|---|
| `experiments/decision_memory_s14c_r2/harness.py` | R2 独立 Run/thread 装载、修复响应实体与头的不一致、独立追加账本及异常归因；复用原图、工具、中间件、固定历史与模型构造 |
| `experiments/decision_memory_s14c_r2/prepare.py` | 独立 seal/verify/显式 execute 入口、绝对目录绑定、生产源码及已安装依赖文件哈希核验 |
| `tests/experiments/test_decision_memory_s14c_r2.py` | 独立离线复现、完整循环、停止规则、额度、防重和冻结漂移测试；真实入口默认 skip |
| 新目录 `bundle/`、`preflight/`、`freeze.json` | 新首请求、身份、依赖快照、测试轨迹、保全清单、冻结清单 |
| 本报告 | 调查、准备状态与后续授权边界 |

旧目录及所有既有源码未修改。修复位于 R2 的 DecodedBoundary：读取实体后删除 Content-Encoding、旧 Content-Length、Transfer-Encoding，再构造响应，让 HTTPX 为已解码实体生成一致的长度信息。不删除或禁用请求的 Accept-Encoding，不修改模型协议参数；真正损坏的 gzip 仍报错并停止。新增 WireGate 沿用原出站合同和额度，增加调用 ID/finish_reason 一致性拦截以保护多工具配对，未更改工具或 Oracle。

R2 的 Run/装载编排不是新的 Agent 主循环；主循环继续复用旧 build_graph 所构建的官方 create_agent。生产 Provider 适配器修改：**否**。

## 5. R2 身份、账本与防重复

| 项目 | 冻结值 |
|---|---|
| case / 组 | S14-C-R2 / 原 S14-C 的 C 组 |
| Run ID | `14047e5c-73c7-502d-aa89-4174c27eb90c`，由固定 Session + 新 case 生成 |
| 真实执行 thread | `memory-live-S14-C-R2-899cb131-e66f-5efb-8239-129e24c9496c` |
| 历史来源 | 原 `decision_memory_live_v1/bundle/history.json`，不是旧 S14-C checkpoint |
| 历史 Session | 沿用夹具 ID，仅装入全新随机隔离测试库，不访问生产 Session |
| 结果文件 | `experiments/decision_memory_s14c_r2/live-results/S14-C-R2.json` |
| 请求账本 | 同目录 `ledger.jsonl`，只追加 reserved/result/trajectory |
| 一次性登记 / 停止文件 | 同目录 `ATTEMPT.json` / `STOP.json`，排他创建 |

真实 R2 尚未启动，以上 live 路径尚无真实账本、结果或 Attempt；完整入口的 Mock 验证在临时目录完成，未占用真实 R2 身份。普通 Mock 轨迹使用独立 mock thread 后缀，防止共享测试库读取上一个 Mock 的 checkpoint；真实入口使用上表固定 thread，并拒绝已有 checkpoint。

防重规则：批准必须匹配新 freeze 文件 SHA256，额度必须显式等于 6；仅从实验环境变量读取独立密钥，无生产 SecretStore 回退。execute 使用排他锁和 ATTEMPT 排他登记；ATTEMPT、STOP、既有账本或结果中任一存在，都拒绝再次启动。请求发送前 reserved 追加并 fsync；异常/超时占名额，不自动重试。恢复实例也读取持久 reserved 数，不能因内存计数清零重新获得额度。

R2 最多 6 次普通物理请求，**包含最终答复请求**；C 维护请求为 0，原工具轮/调用上限仍为 6/12。累计检查把旧账本和 R2 reserved 相加并受原 66 总额度约束；旧已用 1 次保留计算。R2 不解锁旧 A/B 或其他单元。

结果目录没有 CLI 重定向参数，冻结文件同时绑定相对目录与本机绝对目录。复制执行器或改路径会使核验失败；修改冻结目录身份也会改变待批准哈希。旧 STOP 继续约束旧入口；R2 是独立且必须重新批准的迭代，不移除旧 STOP，不接续或重新发送旧请求。

## 6. 修复前后与回归证据

| 检查 | 结果 |
|---|---|
| 原记录器 + gzip/deflate 合成响应 | HTTP 200、tool_calls 后均稳定复现 DecodingError → 外层 OpenAIConnectionError |
| 未修改生产适配器 + 同类合法压缩响应 | 工具参数 / AIMessage / reasoning 解析通过 |
| R2 独立实验测试 | **32 passed，1 skipped**；skip 为尚未批准的真实 R2 |
| 单元、集成回归 | **766 passed，2 skipped，1 deselected**；2 项 Windows 符号链接权限跳过，真实外部用例排除 |
| 依赖同步 | `uv sync --frozen --all-packages --group dev --offline`：91 包检查通过，无外部请求 |
| 本轮新增代码 Ruff | 通过 |
| 全仓及新增入口 Pyright | 均 0 errors |
| UTF-8 / 无 BOM 检查 | 通过；新增 JSON/日志另按 UTF-8 读取核对 |
| 全仓 Ruff | 仍有 **3 个既有问题**：冻结 `experiments/dual_graph_replay/results/e2-gated-driver.py` 的 SIM102 / ARG001 / ARG005；按保全要求没有修复 |

详细结果为新 `preflight/pytest.xml`、pytest.log、regression.xml、regression.log、ruff-*.log、pyright-*.log、encoding.log、acceptance.json。夹具使用 SimpleNamespace 触发的 Pydantic 序列化警告被保留，没有把警告隐藏成全绿。

负例覆盖 length 截断、ReadTimeout、非法响应 JSON、损坏 gzip、HTTP 500、未知工具、参数类型错误、重复 ID、13 调用批次超限、持续工具循环第七次请求拒发；每种协议失败立即停止。覆盖 STOP/ledger 保全、第二次启动拒绝、重建 Gate 仍受持久额度限制、原活动总额度耗尽拒发、首请求/参数/Schema 偏离发送前拒绝，以及源码/依赖字节/版本/绝对目录漂移拒绝。

真实入口整条路径也用 MockTransport 验证：独立身份登记 → reserved/result × 2 → trajectory(completed)，真实请求计数保持 0；再次执行拒绝，已生成文件不变。

## 7. R2 Mock 轨迹与实际可见性

`preflight/multi-tool-natural-end.json` 保存可复核轨迹：请求 1 获得四个合成工具调用；本地 read_artifact × 2、read_local_execution × 2 执行并回传；请求 2 实际携带对应四条 ToolMessage 与工件正文，合成模型返回 stop，checkpoint 无待执行节点。`tool_loop_exercised=true`、`artifact_body_cycle_exercised=true`。没有新模拟检查动作；该脚本顺序和完成文本不构成真实模型效果。

每个请求都有实际 wire 的规范 SHA256，以及去除隐藏推理后的 visible_request_sha256；测试在内存中对实际交给 MockTransport 的完整请求逐一复算，两者没有混用。Manifest 数量与实际请求一致，decision_memory.projection 的序列化文本逐份精确包含在相应系统消息中。正文是否可见以实际下一次请求和 ToolMessage 为准，不用 Artifact ID 出现替代正文读取。

合法无工具答复也经过独立测试并自然 END，工具/正文循环记未发生；没有为凑闭环强迫模型继续。

## 8. 原始材料保全与新冻结

保全清单：新 `preflight/preservation-before.json` / preservation-after.json。核对 783 个任务开始时已有文件，变更数为 0；包括既有 dirty 工作区内容，不能把其 Git diff 归为本轮改动。

| 旧材料 | SHA256（核对未变） |
|---|---|
| 原 freeze.json | `5cae2c37373c0e88574e689ef89b0464670631cfda4d57473c75e458abd7d2d3` |
| 原 S14-C.json | `5847540011cf2612c95778755be6e164db8458fd41c6ea30dbb69ac135dda896` |
| 原 ledger.jsonl | `ba455a7e34387d27c57cd3c05c07490c594873ef2ce12282cd9c184ba321915e` |
| 原 STOP.json | `aa10bc030c740b3d4f17494039501131c13e962b3b5dbad5778a1137c259a3dc` |
| 固定 history.json | `e6e1f7e328800048cb3a4e714380f9254532e989866c98d17b5c71de6d9d0a78` |

新 `experiments/decision_memory_s14c_r2/freeze.json`：**FROZEN_NOT_AUTHORIZED**。

新冻结文件 SHA256：`dfe1fa6eb5294919197a73a5aba1c6236b5b8acbb3dfcf4489c44cc4a1df2696`。

冻结清单覆盖新增执行器/测试、原执行器与复用测试辅助、生产源码、Executor 本地源码、迁移、tests/scripts、uv.lock/pyproject、原 bundle 输入和九份初始请求（通过旧 freeze 逐项验证）、新首请求/身份/离线证据。新 bundle/dependencies.json 保存安装分发包版本及实际文件 SHA256，并记录 Python 本体和已加载的外部运行时文件；核验包含依赖字节，不只依赖 Git HEAD 或包版本。此冻结绑定本机环境，移动目录或升级依赖需重新准备和批准。

清单规模：`393 个源码/辅助文件、27 个新输入/证据文件、91 个安装分发包、12079 个分发包文件、229 个运行时文件`。封存后 verify 再次返回同一 SHA256，离线重跑再次 **32 passed、1 skipped**，未改被冻结的 preflight 证据；记录见新 `verification/verify.log`、verification/pytest.xml、verification/pytest.log。最终编码检查及新增文件逐字节 UTF-8/无 BOM/无替换字符核对也已通过。

## 9. 与旧 S14-C 的可比性

模型仍为 bailian / deepseek-v4.1-flash，temperature=1、max_completion_tokens=16384、reasoning_effort=high、stream=false、timeout=120 秒、SDK/HTTP retries=0；Prompt 版本 16，七个工具、原问题、Scope、固定历史、Oracle/评分全部沿用。

`preflight/comparability.json` 和测试证明：新首份实际请求仅把 Blackboard snapshot.run_id 改为独立 Run ID；将它归一为旧 Run ID 后，整个请求与旧冻结 initial/S14-C.json 逐项相同。不是更换模型参数、修改提示或裁剪工作板之后的补测。

R2 与旧 S14-C 保持输入语义和评价合同可比，但执行器响应处理版本变化必须披露；它检验修复后的协议链，不是对旧缺失响应的重放。旧轨迹没有可评分的完整决策，不能计算修复前后的模型语义提升。后端模型快照、账户状态与时间漂移仍需未来真实响应记录，不能由别名相同推定相同。

## 10. 后续真实试运行条件与本轮停止位置

工程准备通过，**真实 Provider 协议仍为 NOT_EXERCISED；模型效果仍为 MODEL_EFFECT_NOT_TESTED**。原始响应精确编码/参数与账户扣费仍为 NOT_AVAILABLE。本轮新增真实 Token/费用为 0，不代表旧请求账单为 0。

本轮到此停止，不运行 execute，不注入真实密钥，不触发探活。下一轮必须由用户明确批准上面的新冻结 SHA256 和 S14-C-R2 最多 6 次请求；旧批准哈希不能代替。执行入口只接受这一独立 R2，不自动运行其他格。

可立即执行且不发送真实请求的核验命令：

```powershell
uv run --frozen python -m experiments.decision_memory_s14c_r2.prepare verify
uv run --frozen pytest tests/experiments/test_decision_memory_s14c_r2.py -q -k 'not authorized_r2'
```

真实试运行的命令语法仅供下一次批准后使用，本轮没有执行：

```powershell
uv run --frozen python -m experiments.decision_memory_s14c_r2.prepare execute --approved-freeze-sha256 <新冻结SHA256> --max-provider-requests 6
```

实验独立密钥仅由届时进程环境变量 REXAK_MEMORY_LIVE_API_KEY 提供，不写报告、源码或生产设置。真实测试失败仍保留 ledger/STOP/ATTEMPT，不自动重试或清空重来。
