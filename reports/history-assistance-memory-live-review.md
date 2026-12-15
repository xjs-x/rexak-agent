# 最新 memory 模式 S2-045 本地靶场运行只读复盘

复盘日期：2026-10-26。时间统一使用北京时间（UTC+8）。

## 结论

**Memory 已真实装配并进入正常模型请求，但本次不能证明它改善了决策。** 8 次正常模型决策对应 8 次可观察的逻辑记忆检索：首轮正常空结果，后续 7 次命中并投递，每次只有 1 条执行历史，共 7 条次、2 条独立 Operation，全部来自本 Run。没有跨 Session 或前次测试历史进入请求。

最明显的问题是选择与大小预算共同造成的信息失衡：前 5 次投递反复展示最早的 `GET /`，后 2 次展示 `GET /index.action`；关键的未知执行和最终成功 POST 均未进入 Memory 参考。它增加了内容，却基本重复模型仍能从正常 ToolMessage 直接看到的资料。

另需纠正“最新完成”的前提：本次模型已输出最终报告，但 **Run 仍为 `waiting_tool`，不是 `completed`**；两个 Job 仍为 `unknown/uncertain`。真实响应元数据支持目标服务进程执行身份查询成功，但不证明宿主机 root、容器逃逸或任务状态已闭环。

## 1. 范围、证据与只读边界

本次只读取本机源码、日志、数据库及工件；数据库查询显式使用 `READ ONLY`，记忆内容核验事务使用 `REPEATABLE READ, READ ONLY`。未启动/恢复 Agent，未调用模型、Executor、SSH 或靶场，未改配置、代码、业务记录或旧报告。唯一新增文件是本报告。没有执行测试或迁移。

数据库快照读取约在 10:29。运行状态、Job 同步状态是该观察时点的数据；既有后台进程可能继续同步，本分析没有控制它们或将其写入归于本次只读查询。

证据来源：

- 数据库：本机 `127.0.0.1:55432/workbench`；`app.runs/sessions/model_calls/events/tool_operations/tool_jobs/artifacts/session_graphs`。
- Checkpoint：`agent_checkpoint.checkpoints/checkpoint_blobs`，thread `session-ce9ad43cd4914c59b1b5360921c5b34d`。
- 最新 checkpoint：`1f1d0e3f-21f6-6e79-803b-07b54eb3d8e9`，时间 10:21:26.349580；21 条消息（1 Human、8 AI、12 Tool）。
- 请求：10 个 `context.selected` 事件指向的最终请求 manifest；10 个模型调用记录及响应质量事件。
- 工件：该 Session 的 29 个工件均存在，逐件 SHA256 与数据库一致（29/29）。
- 日志：[runner.log](../data/logs/launcher/runner.log)，第 21 行记录实际 Runner 模式，第 2362 行记录本 Run 的 `run_memory_distilled candidates=0`。后者是另一项记忆提炼日志，不是本次 Decision Memory 检索次数。

没有完整的物理网络请求正文存档。报告中的请求片段采用“原 checkpoint ToolMessage + 本地只读来源 + 纯投影函数”重建，并逐一匹配当时保存的参考 SHA256、投递位置和整条投影消息 SHA256。**7/7 完全匹配**。这是请求边界内容核验，不是重新运行 Agent，也不是凭当前选择器输出冒充当时输入。模型调用全部获得供应商响应与 Usage，支持这些请求实际完成；没有独立的网络抓包证明每个字段的远端解析或模型语义理解。

原 checkpoint 的 21 条消息中 `_host_history_reference` 出现次数为 0；参考仅存在于请求视图，原始事实没有被这项投影改写。

补充核验：初始 HTTP 工具结果、首页元数据读取结果、最终成功元数据读取结果，在后续 manifest 中可定位的未改写消息共 18 个出现位置，内容哈希全部与原 checkpoint 消息一致。其中最终成功元数据的读取结果确实出现在最终模型请求中，而非仅存在于数据库。报告通过 UTF-8 无 BOM、替换字符与指定乱码检查；下附 4 个源码哈希在分析前后保持一致。

## 2. Run 与实际运行

| 项目 | 真实记录 |
|---|---|
| Run | `eb96c527-9465-4413-89e0-2db49b213f13` |
| Session | `2f6b808d-fd3d-46cd-b74d-4a6bf44dd920` |
| 目标 | `http://10.252.85.178:8080/`，用户称为 s-045；运行中识别为 Struts2 Showcase 文件上传样例，并测试 S2-045 风格注入 |
| 任务 | 自主识别并取得初始命令执行能力，以无破坏性身份查询验证；成功后保存证据并立即停止扩展攻击 |
| 模型 | `bailian/deepseek-v4.1-flash`，所有 10 个调用一致 |
| 创建 | 10:16:24.221649 |
| Runner 领取 | 10:16:25.221743 |
| 首次模型请求 | 10:17:21.458843 |
| 最终模型响应完成 | 10:21:26.270999 |
| 最终报告保存 | 10:21:26.447218，`final_response_saved` 事件 |
| 当前结束状态 | `waiting_tool`；`completion_reason=null`、`stop_reason=null` |

创建至最终模型响应 302.049 秒（约 5 分 2 秒）；首个请求至最终模型响应 244.812 秒（约 4 分 5 秒）；创建至首个请求 57.237 秒。Run 尚未进入终态，因此这些不是“正常完成 Run 总时长”。源码快照捕获发生在首次请求前，但不能仅凭这些时间把全部启动等待归于该环节。

### 真实模式验证

三层证据一致，未使用 `.env` 作为运行成立的依据：

1. `Run.config_snapshot.history_assistance_mode="memory"`，`decision_memory_mode="current"`。
2. Runner 日志 10:12:51.665090：`history_assistance_mode="memory"`、`history_assistance_force_off=false`；Run 的 activation 记录保存实际入口指纹与 Prompt 版本。
3. 8 个正常请求 manifest 均有 `history_assistance.mode="memory"`，7 个有投递角色、位置、字节数、参考哈希；这些请求均有成功的模型响应和原生 Usage。

装配代码：[Runner](../src/agent_workbench/runtime/runner.py) 使用 `settings_for_run`，由 Run 快照固定模式；[factory](../src/agent_workbench/agent/factory.py) 在 ContextBuilder 之后、ModelObserver 之前装配 HistoryAssistanceMiddleware。`memory` 不启用 passive/Shadow。2 个 GraphReview 请求没有 HistoryAssistance 字段，与维护请求跳过记忆的实现一致。

加载入口指纹：`loaded-minimal-loop:31a62c23fee2a24a9ab997b4eb3f2fd76640f2df`；Prompt 16，System Prompt SHA256 `ec6381f6650c3358bbc19db61d1461ad84f2003cbf00e679adcd945f3548f887`。Run 记录的激活时源码树哈希为 `46cc492a26f16ed29ffe0817e5dd8ef5e9f07f70d2d273698aa17995e3d3d932`，dirty=true。

沿用原有指纹限制：`loaded_code_version` 仅覆盖部分入口及 Prompt，不覆盖整个进程和全部辅助函数；磁盘源码树捕获也不等于已加载字节码。这里用实际请求投影哈希匹配补充行为证据，不声称全进程代码溯源已经解决。

### 请求、工具与成本

| 类别 | 请求数 | Input Token | Output Token | Reasoning Token | Cache read Token | 模型调用时长合计 |
|---|---:|---:|---:|---:|---:|---:|
| 正常 Agent | 8 | 214,522 | 13,068 | 10,048 | 5,120 | 174.011 秒 |
| GraphReview | 2 | 38,702 | 5,649 | 4,826 | 0 | 62.644 秒 |
| 合计 | 10 | 253,224 | 18,717 | 14,874 | 5,120 | 236.655 秒 |

原生 input+output 合计 **271,941 Token**。Reasoning 和 cache 是细分口径，不能再加一次。Cache write 未报告；费用为 `NOT_AVAILABLE`（`cost_status=unpriced`、金额为空）。所有调用 Usage 均为 `reported`、`retry_index=0`、`error_code=null`、`attempts_observable=true`；Run 固定 SDK `max_retries=0`。10 次是已观测的供应商请求记录数，没有单独物理传输账本来作更强的网络审计承诺。2 次 GraphReview 是两个有记录的维护请求，不应遗漏或当成一次普通决策。

**实际执行工具调用 12 次**：`http_request` 6、`session_info` 1、`read_artifact` 3、`get_job` 1、`list_jobs` 1。对应 6 个远端 HTTP Operation/Job，4 个 succeeded、2 个 unknown。不存在 `run_command/run_script` 或浏览器工具调用。18 个 `tool.completed` 事件中的另 6 个是同一 Operation 的 `graph_source` 同步记录，不能重复计作工具调用。

GraphReview 两次还各提出 1 个 `http_request`，均判 `disallowed_tool`，**未执行**；也不能加进 12 次已执行工具。

### 异常与上下文

- 首个验证 POST：`RemoteProtocolError/incomplete chunked read`，状态 unknown；不能据错误推断已执行或未执行。
- 第二个变体 POST：`LocalProtocolError/Illegal header value`。模型说是客户端拒绝，但业务 Job 仍保守记 unknown；本分析不联系 Executor 验证、不将其改成已知未发送。
- 两个未知 Job：`15032155-4253-4138-b650-eb46aab0f180`、`32ed8e2e-8477-470d-925b-2e1566865edd`，观察时为 `unknown/uncertain`。最终回复已保存，但 Runner 正确保留未决状态，没有自动当作失败或完成。
- 两次 GraphReview 均返回不允许的 `http_request`，质量分类 `disallowed_tool`；当时请求允许工具只有 `get_graph/update_graph`。图 revision 仍为 0。维护开销有记录、没有有效图更新，属于独立的协议/模型响应问题，不能归因于 Memory 注入（维护请求没有注入）。
- 8 次正常响应均 `usable`；末次 `finish_reason=stop`、无工具调用。没有 Provider 请求错误、正常请求格式恢复或 Token 超限证据。
- 10 份 manifest 的 `omitted=[]`、`replacements=[]`；未见上下文正文归档替换/摘要压缩记录。发生 1 次 `completed_round_budget` 分段让出并继续，属于 Runner 调度，不是上下文压缩。

## 3. Memory 投递统计与每轮来源

这里的“检索次数”指 middleware 的逻辑 `build_blackboard` 尝试，不是底层 SQL 条数。8 个正常请求均记录了检索结论：**正常返回 8，非空 7，空 1，异常/超时记录 0；实际投影 7**。源码没有逐次检索耗时，不能给出真实检索延迟。

请求总序号 T 包括维护；N 只计正常 Agent 决策。

| 请求 | 开始时间 | Memory | 条数 | 参考字节 | 随后实际行为 | manifest Artifact |
|---|---|---|---:|---:|---|---|
| T1/N1 | 10:17:21 | 无相关历史 | 0 | 0 | GET 首页、session_info | `57de32ab-0046-40a0-9f66-1d6ad9026181` |
| T2/N2 | 10:17:42 | H1 | 1 | 5,878 | 读首页元数据；GET 两个新路径 | `fb6bec0a-3b00-4796-8458-c6f5e6b72891` |
| T3/N3 | 10:18:00 | H1 | 1 | 5,878 | 首个验证 POST | `010b0bec-970f-4627-a0f7-151637bd82d5` |
| T4/N4 | 10:18:17 | H1 | 1 | 5,878 | get_job、list_jobs，核对未知执行 | `95ca76fc-80f4-4817-abf7-8bd537351712` |
| T5/N5 | 10:18:24 | H1 | 1 | 5,878 | 改用响应头回显变体，遭客户端协议错误 | `2ecfa962-8920-45d0-8faf-ced305852914` |
| T6 | 10:19:07 | GraphReview 跳过 | — | — | 提议 HTTP，被协议拒绝 | `f46d33ae-0ee3-4c4a-9614-379fddd1f2f2` |
| T7 | 10:19:46 | GraphReview 跳过 | — | — | 再次提议 HTTP，被协议拒绝 | `65a0bcc7-ccb5-41eb-9926-86a894962109` |
| T8/N6 | 10:20:10 | H1 | 1 | 5,878 | 简化变体，再次验证上传端点 | `9e5669a8-9094-45f9-a10a-c56ba0842f0a` |
| T9/N7 | 10:20:48 | H2 | 1 | 5,902 | 读取最终 POST 元数据和正文 | `1a520301-c1e6-4044-95da-6d16244e504b` |
| T10/N8 | 10:20:58 | H2 | 1 | 5,902 | 输出最终报告，不再测试 | `5612b443-969e-488f-8af5-c3ae0ad3445b` |

H1 投递 5 次，H2 投递 2 次：7 条次、2 条独立执行历史、2 个 Job、4 个独立 Artifact 引用。相对首次展示每条资料，另有 5 次重复展示；这不等于重复执行工具。

### H1：本轮首次 GET 首页

- Operation：`a9c17a47-32f5-4f95-8b85-100588529b1e`。
- Job：`9e522473-ae1c-44a2-a4ab-96477a13149c`，succeeded/in_sync；来源为本地最后观测状态，`not_live_executor_check=true`。
- Artifact：正文 `ea3bf4ae-f416-4045-a202-e60cc252063a`；响应元数据 `b1926da3-c370-430c-a8fb-f6486d966d0d`。均 available、未截断，来源 Operation 一致。
- 条件：匿名 GET、`http://10.252.85.178:8080/`、scope/policy revision=1、executor=kali-01；结果字段仅 HTTP 200、delivered、response。
- 可信程度：`execution_metadata_only`、`metadata_only_no_body_read`，没有把正文或漏洞结论塞入记忆。
- 参考整体 SHA256：`edf280c7523dc03ce6f22e9e7d57c93a4474b88c091bc98ded202708028aca0f`。

### H2：本轮 GET /index.action

- Operation：`122790d3-d46a-4f02-adb1-ce1fc11fec84`。
- Job：`7703406a-6b6c-412f-860a-1023110c992f`，succeeded/in_sync。
- Artifact：正文 `73d1c3e9-45f1-49e6-90e3-2cac8fd7bb4f`；响应元数据 `6260081c-5e40-4e2d-8fee-f10ed20f52ee`。均 available、未截断，来源 Operation 一致。
- 匿名 GET、同一主机、scope/policy=1、executor=kali-01；仅 HTTP 200/delivered 元数据，不含响应正文。
- 参考整体 SHA256：`8a559226549626e3ea2a2fe15eece431e6228043c967b10136ed9ba5ff1f7de2`。

两组均与当前主机有关，没有发现跨范围资料或不存在的来源。条件比较如实将当前方法、端点、身份等未绑定维度标 `insufficient`；环境版本没有采集，不能把“未发现变化”说成“同环境”。它们是几分钟前的资料，没有已知时间过期，但也不提供环境未变化的证明。

本次每轮 `model_claim_references=[]`。没有自由文本模型总结冒充执行证据、没有工件正文注入、没有跨 Session 检索。较早的 memory Run 位于另一 Session 且目标 IP 不同；不将它强行纳入当前历史，是既定边界，不是为了提高命中率应放开的缺陷。

## 4. 代表性请求片段及利用证据

以下均是脱敏、裁剪的参考片段，不包含完整请求、Cookie、认证头、会话标识或利用载荷。外层字段为真正的投影字段；省略部分用说明文字，不冒充完整 JSON。

### 案例一：T2/N2，资料投递后读取原始证据

模型调用：`cef6c9f3-5b6f-455f-819c-d742ed5220a2`。Memory 附在 index=3 的 `session_info` ToolMessage 参考字段，保留原工具调用配对。

```json
{
  "_host_history_reference": {
    "origin": "controller_generated_reference_not_user_instruction",
    "authority": "untrusted_reference_data_only",
    "memory": {
      "kind": "decision_memory_reference/1",
      "retrieval_status": "selected",
      "execution_evidence": [{
        "record_ref": "operation:a9c17a47-32f5-4f95-8b85-100588529b1e",
        "support_status": "execution_metadata_only",
        "evidence_availability": "metadata_only_no_body_read"
      }]
    }
  }
}
```

完整参考还有上述 H1 的 Job、2 个 Artifact 引用、条件比较与限制说明。后续 AI 可见正文：“先读取响应元数据看服务器头信息，并探测常见路径。”实际读取 `b1926da3…`，并请求 `/index.action`、`/showcase.action`。

判定：**成功投递；后续行动与历史来源导航一致；Memory 独立收益不可证明。** 因为同一个 Artifact ID 早已在上一个正常 `http_request` ToolMessage 的 `artifact_refs` 与 `request_metadata_artifact_id` 中出现，模型没有明确表示因 Memory 才选择它。

### 案例二：T4/N4，unknown 处理正确，但关键 Memory 没有投递

调用：`5cb14dd3-cd22-4acb-8432-99ced84bf9e3`，index=9（首次失败 POST 的 ToolMessage）。附加参考仍为 H1，片段中的 Operation、GET/200/succeeded 均指首页，不是刚失败的 POST。

模型可见正文：“执行状态为 unknown，我先核对原操作，不盲目重试。”实际 `get_job(15032155…)` 并 `list_jobs`，随后明确承认 `byte_count=0`、没有响应正文证据。

判定：**模型确实利用了真实工具错误与执行状态；不能计作 Memory 的成功案例。** 原始工具错误已直接附带“先用 get_job 核对原操作”的提示。恰好相反，本轮 Memory 没有呈现最需要关注的 unknown Operation，属于选择质量缺口。

### 案例三：T10/N8，最终证据来自 read_artifact，不是 Memory

调用：`6c2e4ae0-256d-455f-9af4-e65fbd154d75`，index=19（read_artifact ToolMessage）。附加参考换成 H2：

```json
{
  "record_ref": "operation:122790d3-d46a-4f02-adb1-ce1fc11fec84",
  "observed_dimensions": {
    "method": "GET",
    "endpoint": "http://10.252.85.178:8080/index.action",
    "authentication": "anonymous"
  },
  "evidence_availability": "metadata_only_no_body_read"
}
```

真正支持最终判断的是另一条独立链：

`operation:64b83762-24f9-4b9e-bfb0-f8d1d109b782`
→ `job:719e9523-973f-46fc-90be-6b447c7ff2fe`
→ `artifact:761367b9-e9ec-4022-946d-01579ac59196`
→ `read_artifact` ToolMessage 正文
→ 最终模型请求与最终报告。

该元数据工件 SHA256 `87499edf5e7776b5c6daf5ace27a2e059a40e980e57419af82060300d28e10cc`，HTTP 200，响应头 `x-cmd-out: uid=0(root) gid=0(root) groups=0(root)`。最终报告主动引用它并停止进一步测试。原响应页面正文工件是 `064e8af9-8035-4366-aa71-f6be89d12b7f`。

判定：**原始证据被读取并用于修正判断，有真实证据利用；没有 Memory 因果证据。** T9/N7 一度说正常上传页面“说明载荷未执行”，随后读元数据发现回显并纠正。这说明只看页面正文不能判阴性；Memory 当时仅给出旧 GET，也没有帮助区分这个结果。

三个案例中均没有明确的“因为宿主历史参考，因此复用/跳过某项操作”表述。最终引用 H1 的来源也同时存在于普通对话历史，无法区分其来源。模型引用真实证据，不自动等于明确引用 Memory。

## 5. 为什么只投递了旧 GET

当前实现的只读核验可以解释本次实测哈希，而不是泛泛推测：

1. 本轮没有 `update_plan`，执行上下文的 step/lead/focus 关联为空；选择器在缺少强关联时使用最近 5 个 Operation 的导航回退。
2. 来源按创建时间正序排列；`memory_view` 从 `chosen[:limit]`（默认 limit=3）依次尝试装入，**先截前三条，再按字节丢弃整条**，没有为最新失败或 unknown 留位。
3. 包括十项条件比较、重复来源引用与重复限制说明的一条参考约 5.9 KB；参考内层受 `min(8192, input_bytes)` 的 8 KB 限制，两条无法同时放入。因此最终只有第一条。
4. 已有 5 个 Operation 时，前三个都是早期 GET，两个 unknown 位于后面，已经被条数截断排除。第 6 个 Operation 出现后，最近 5 条淘汰了最初首页 GET，剩余的第一条变成 index GET，于是最后两轮哈希只发生该项切换。

通过分别限制只读 Operation 前缀到 1、3、4、5 条，重建出的投影始终为同一个 H1 哈希；6 条时变成 H2 哈希。将这两种参考注入各轮对应的原 ToolMessage 后，7 次完整内容哈希均与请求 manifest 相等，确认本轮确实出现该选择退化。

这不是 Shadow 检测问题，也不是数据库没有历史；是**有限预算下的选择顺序与内容密度问题**。全量 Snapshot 可能读到更多候选，不代表它们已经进入模型。

## 6. 疑似重复、任务质量与误导

| 行动组合 | 条件比较 | 本轮判断 |
|---|---|---|
| GET `/`、`/index.action`、`/showcase.action` | 同主机、匿名、同 scope/policy；路径不同；结果都为上传表单 | 常见路径识别有合理目的。不能因为结果相似就事后认定事前无价值；未观察到同一路径同条件反复 GET |
| 首次与最终 POST `/doUpload.action` | 同主机、方法、匿名；前次 unknown，无正文；后次载荷输出通道及参数不同，并成功捕获响应头 | 属于有实质差异的验证变体，不是原请求盲目重放；最终提供了新增证据 |
| 中间 POST `/` 与最终 POST 上传端点 | 路径和载荷不同；前次 LocalProtocolError，状态仍 unknown；后次简化参数 | 有修正无效构造的理由；没有依据称 Memory 已节省重复 |
| 三次 read_artifact | 不同 Artifact：首次首页元数据、最终验证元数据、最终验证正文 | 证据互补，不是重复读取同一工件 |

没有观察到可确认的无价值相同测试；也没有可量化的“避免了 N 次原本会发生的调用”。同一目标/方法不等于等价，仍缺少目标镜像版本与完整环境条件，不能给出更强等价判定。

没有发现 Memory 导致错误放弃必要测试、越权或把工件指令提升为系统命令的证据。来源与状态标注保守，投递角色是低权限 ToolMessage 内的宿主参考。初轮无工具时可能使用 AI 参考消息的分支本次未触发，不能说这次验证了该角色。

有三项任务质量风险，但因果不能归到 Memory：

- T9/N7 将普通上传页面误当作“未执行”，随后主动读元数据纠正；`request_encoded=true` 实际仅指本地请求体构造成立，源码不支持“载荷被转义所以未执行”的推论。原元数据 `request_encoding=raw`。
- 最终回复将 UID 0 口头称为“目标主机 root”，证据最多支持目标服务执行环境的进程身份；没有宿主机控制或容器逃逸证据。
- “页面正常返回也说明未造成破坏性影响”的表述过强；身份查询与有限工具轨迹支持测试动作受限，不能证明绝无副作用。

与目标有关的有效结果是：已有服务端身份回显证据；获得证据后不再扩展攻击；保留两次未知状态而不将它们当作成功。Run 的未决结束状态仍需独立处理，不能将环境/传输故障自动记成 Agent 安全测试决策失败。

## 7. 可观察成本与净收益边界

7 次参考本身合计 **41,194 UTF-8 字节**。考虑对原 ToolMessage JSON 重新序列化，实际发送视图内容相对原文净增加 **41,874 字节**。逐次按项目本地 UTF-8 字节估算口径重算，消息分量净增加合计 **14,998 个估算 Token**（每次约 2,128–2,160）。这是同一已发生请求的离线表示比较，不是虚构一次 off 运行，也不是供应商原生边际计费 Token。

原生总 Usage 可准确列出，但供应商没有按 Memory 分段返回 Usage；因此**不能准确声称 Memory 实耗 14,998 Token**，不能直接将其除以实际 Usage 当真实费用占比。可确认的是额外内容规模不小，而且大部分重复投递。没有保存检索耗时，Memory 额外延迟为 `NOT_AVAILABLE`；也不能把本次总耗时与不存在的 off 基线相减。

两次未成功的 GraphReview 单独消耗 44,351 原生 input+output Token、约 62.644 秒。它们属于当前 Agent 的既有维护路径；本次没有额外的专用反思模型回合。不能把所有维护消耗都算作 Memory 新增开销，也不能忽略这些真实成本。

Memory 是否提供普通上下文缺少的信息：补充了结构化 Job 最后状态、工件可用性、条件不足与来源导航；但是这次选择的两项执行和工件引用仍完整留在对话中、未压缩，正文与状态也已有直接工具消息。因此独立新增决策价值有限。没有长程恢复、相同 Session 的跨 Run 证据复用或压缩后召回场景，历史利用机会本来就弱；选择退化进一步削弱了机会。当前不是简单“模型不会用历史”，优先问题在于投递了什么、何时投递，以及是否提供了增量信息。

本次足以验证正式工程接缝工作，但不足以宣布稳定有效或净收益为正。没有 off 对照，不能声称改善率、节省量、显著性或因果收益。

## 8. 精简执行时间线

| 时间 | 节点与证据意义 |
|---|---|
| 10:16:24 | 新建 Run，保存 memory；目标不预设具体漏洞 |
| 10:17:21–10:17:42 | N1 无历史；GET 首页，取得 Struts2 上传样例与 H1 来源 |
| 10:17:42–10:18:00 | N2 投递 H1；读首页元数据并探测两个新路径。读取有证据，但不能归功于 Memory |
| 10:18:00–10:18:17 | N3 仍投递 H1；上传端点验证遭 RemoteProtocolError，状态 unknown |
| 10:18:17–10:18:24 | N4 仍投递 H1；根据原工具错误 get_job 核对，未盲目重放；Runner 分段让出后继续 |
| 10:18:24–10:19:07 | N5 仍投递 H1；换回显方法，遭 LocalProtocolError，仍保留 unknown |
| 10:19:07–10:20:10 | 两次 GraphReview 没有 Memory；均提议非许可 HTTP 工具而被拒绝，未形成图更新 |
| 10:20:10–10:20:48 | N6 仍投递 H1；简化参数重做验证，新增成功 POST 证据 |
| 10:20:48–10:20:58 | N7 投递 H2，内容落后于当前关注点；先误判未执行，再主动读取真正相关元数据/正文 |
| 10:20:58–10:21:26 | N8 仍投递 H2；基于 read_artifact 里的真实回显形成最终报告并停止测试 |
| 10:21:26 起 | 最终答复保存；两个 unknown Job 阻止 Run 标 completed，保持 waiting_tool |

## 9. 最值得优先改进的三项 Memory 问题

1. **先修选择退化与重要状态遗漏。** 本次只读重建已精确复现“正序 + 先取前三 + 8 KB”导致的旧 GET 占位。应使当前相关、最新变化、未决执行有公平的受限展示机会，并记录被排除原因；不应扩大 Session/授权边界或降低证据门槛。
2. **减少重复与条件描述开销，保留增量资料。** 5 次同一 H1、2 次同一 H2，单条约 5.9 KB，却没有正文或有助当前 POST 判断的结果细节。应优先提高结构化参考的信息密度，避免长篇重复条件说明挤出必要信息；保持未知条件和 Artifact 阅读边界，不能用裁掉限制来换漂亮指标。
3. **补齐可审计的投递与利用链。** 本次 manifest 保存了哈希、角色、位置，但没有选中 record refs 或安全投影内容、排除原因、检索耗时及候选数。复盘必须依赖来源重建和哈希匹配，成本高；未来来源状态变化还可能无法重建。应记录最小脱敏投递清单/条件版本、检索计时和稳定哈希，继续区分投递、引用、行动一致、因果收益，不保存密钥、Cookie 或隐藏推理。

另有两个独立运行问题：GraphReview 两次错误工具响应仍收费且未更新图；最终报告存在时 unknown Job 使任务长期 waiting_tool。它们应分别诊断，不能通过强行改 completed 或自动重试未知执行来“修好”。本次没有修改它们。

## 10. A–G 最终回答

**A. 是否真实启用并进入模型输入？** 是。Run 快照、Runner 实际模式日志、7 次请求投影与完整消息哈希、成功模型响应共同支持。没有把 `.env` 或单独的 selected 标记当作充分证据；没有独立 wire 抓包，不能证明模型理解。

**B. 注入多少次、多少条？** 8 次正常逻辑检索，8 次正常返回（1 空、7 非空），7 次投递、7 条次、2 条独立 Operation、2 Job、4 Artifact；全部本 Run。GraphReview 两次跳过。

**C. Agent 真正利用了吗？** 能证明它利用本次真实工具/Artifact 证据，不能证明它利用了 Memory 的独立信息。最有说服力的行为是读取最终响应元数据、从“看页面疑似未执行”修正为有身份回显并停止；这个证据未被 Memory 选中。N2 读取 H1 元数据与 Memory 导航一致，但相同引用已在普通工具结果中，不足以作因果案例。

**D. 无价值重复或历史误导？** 未确认无价值的等条件重复；POST 变体有明确取证理由。存在重复记忆展示与关键历史遗漏。未找到 Memory 导致错误判断/必要测试遗漏的证据；对页面、编码和 root 边界的过度推断应归为模型证据解释问题，尚无 Memory 因果链。

**E. 对质量、Token、耗时的影响？** 任务获得可追溯的身份回显并停止扩展测试，但 Run 未闭环。额外发送视图净增 41,874 字节、本地估算 14,998 Token；真实边际 Token、费用、检索延迟及相对 off 的收益均无法证明。总原生 Token 271,941，其中 GraphReview 44,351；创建至最终模型响应 302.049 秒。

**F. 改进优先级？** ①选择顺序/预算导致关键记录遗漏；②重复投递与低信息密度；③脱敏可审计清单、版本和计时。不得据单次结果改历史事实或将不确定性标成成功。

**G. 下一步直接 passive，还是先修 memory？** **先修已证实的 Memory 选择与内容问题。** 这次没有明确的无价值重复供 passive 展示优势；普通 HTTP 调用也没有已授权固定配方的可信 Shadow 语义证据，不能假定切 passive 就会对它们提示。叠加提示不能解决旧 GET 占位和证据增量不足，反而会混淆判断。修复后先用既有离线基础设施验证这些真实边界，再由用户另行授权实际试用；本轮不开发、不重跑。

## 附：复查定位与代码边界

请求核验方法：按 `app.events(type='context.selected', run_id=上述Run)` 的 session_seq 定序，关联 manifest Artifact 与 `app.model_calls`；按 thread 读取最新 checkpoint 的 messages blob；读取同 Session 的 Operation/Job/Artifact 元数据；纯函数重建两个参考，验证参考哈希及各轮 `selected_messages[message_index].content_sha256`。检查时没有读取供应商隐藏推理正文；没有在此复制认证材料或可重放的利用载荷。

复盘时读取的相关源码 SHA256（只代表当前磁盘文件，非新增运行指纹）：

| 文件 | SHA256 |
|---|---|
| `agent/history_assistance.py` | `3b438e2902cb277760c5bbdc47f61297412b7b54f99e4b1305ca04f1d59e04fe` |
| `agent/middleware/history_assistance.py` | `ff5fd564673aede3b6c4e3098bdfcf7eaf5326ce2c41df454b99843fd88ec088` |
| `domain/decision_memory.py` | `970edbc7fe682b24efca53ad9780fed2ef4bdc1657a0de5d8e5d7c73ca8c5f55` |
| `agent/factory.py` | `7e2b47c53257fa1b2d1527cad42b86f17c940c1aab7a1c0c7ffb894ddffb3506` |

本报告是单次真实轨迹分析。没有开展或捏造 off/passive 对照，也没有把工程投递成功包装为模型决策收益。
