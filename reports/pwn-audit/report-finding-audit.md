# Pi Worker `report_finding` 只读专项审计

日期：2026-11-08。依据当前源码、`worker-collaboration-trace.md` 的既有只读证据及已有 Mock 测试；未修改代码、Prompt、数据库或服务，未调用模型或靶场。历史五个 Worker 的旧对话不能由新增 `visible_events` 补回。

## 结论

`report_finding` 的注册、鉴权、候选持久化及 Main 下次模型边界注入链路在源码中完整，已有 Mock 集成测试证明运行中上报和一次性注入可行。三道 Pwn 的历史记录中，5 个已启动 Worker、98 次模型调用对应 **0 条成功持久化 finding**；这是实际观测，不足以判定模型从未想过或从未尝试上报。机制目前要求 Worker 主动选择上报；普通中间工件不会自动变成 Main 可读的阶段性结论。

## 完整调用链与能力边界

1. **提示和注册。** `worker/src/pi-runtime.ts` 的 System Prompt 明确要求及时 `report_finding`；`worker/src/task-package.ts` 的任务文本再次提示。`createPiWorker` 在任务包 `collaboration_access === 'collaboration_v1'` 且有 evidence channel 时装配 `findingTool`。控制端 `src/agent_workbench/domain/agent_delegations.py` 创建版本化任务包时设置此访问标志，并把 `report_finding` 放入授权快照。故当前正常授权委派可见该工具；不能从历史记录证明每次供应商请求实际收到的完整工具 Schema，因为没有逐请求 Schema 快照。
2. **模型调用和参数。** `worker/src/collaboration.ts` 的工具 Schema 要求 `summary`（1–1000 字），可选 `background`（≤2000 字）、最多 8 个 `evidence_artifact_ids`，禁止其他参数。证据引用可以为空，此时仍可报未验证候选，因此没有“先取得证据才能报告”的硬门槛。非空 ID 必须来自该 Worker 已读取的 Session 证据或本 Worker 工具输出；工具将对应来源回执随请求发送。按同一 ToolCall ID 缓存请求，参数冲突拒绝。
3. **运行中提交。** Pi 工具执行时即调用带 15 秒超时的控制端内部 `/api/internal/delegations/{id}/findings`，不等待 Worker 终态；失败最多按同一身份重试一次。`worker/src/collaboration.ts` 的工具异常会返回 Pi 工具失败路径，模型可见错误并可另起调用；但 HTTP 非 2xx 只含状态码，不含控制端的具体校验原因，诊断粒度有限。
4. **鉴权与持久化。** `src/agent_workbench/api/worker_collaboration.py` 解析严格 `WorkerFindingRequest`。`src/agent_workbench/domain/collaboration.py` 用任务身份 HMAC、A2A 当前 running 状态、父 Run/Session 守卫及授权快照校验；再用 `validate_result_evidence`、`validate_output_refs` 核对来源。成功事件按稳定 ToolCall ID 生成 UUID，持久化在 `app.delegation_collaboration`，标为 `unverified_candidate`。它不是领域表中已确认漏洞；重复同参返回原事件，异参冲突。
5. **Main 接收。** `src/agent_workbench/agent/middleware/collaboration.py` 的 `abefore_model` 每次 Main 模型调用前查询最多 8 条新 finding，按 `worker-finding:<event_id>` 注入普通 HumanMessage，并在同一 checkpoint 图转换中推进 cursor。失败的 checkpoint 可重放稳定 ID；已有 `tests/integration/test_ultra_collaboration.py` 覆盖运行中收到、重放不重复注入、非法来源与鉴权拒绝。Worker 保存事件后，Main 若正在模型调用或工具执行，不会被立即打断；必须等下一个模型边界。`wait_delegated_task` 可在有界等待期间因新 finding 提前返回，并给出 ID，但不替代模型边界注入。
6. **证据正文。** 注入内容含摘要、背景和来源引用，故 Main 知道位置；大输出本体不会自动塞进消息。Main 可通过 `read_artifact` 单独读取可访问工件，并按需要核验；`get_delegated_task` 主要给状态、终态摘要/结果工件 ID及补充消息回执，不自动展开 Worker 全部中间输出。`send_delegated_message` 是 Main→指定 Worker 单向补充，不广播 Worker→Main 工件。

## 历史 Pwn 核查

`worker-collaboration-trace.md` 的范围内，7 条委派意图中 5 条真正启动，合计 98 次模型调用、110 个 bash 意图、108 个实际 Job；`app.delegation_collaboration` 有 2 条 Main→Worker 消息、**0 条 finding**，未发现成功上报回执。没有完整旧 Pi transcript，不能排除尚未派发、参数本地拒绝或 HTTP 前失败的尝试；也不能把工具调用意图为零当成模型内部决策证明。

- **pwn3（614e943b）。** Worker 保存了 seccomp 白名单解释、handler 映射脚本和本地输入测试输出等中间工件；其中部分可改变 Main 对程序行为的判断，但尚非独立确认漏洞。Main 显式读了 5 份 Worker 工件，主要为样本/目录与反汇编范围；未见显式读取 seccomp/映射脚本/本地 hello 结果的记录，也没有结构化 finding。Main 后续进行了相关输入测试，不能仅凭时间顺序把技术贡献完全归给 Worker。
- **pwn4（868a99c3 等）。** 主 Worker 的 TypeInfo 修正、NIC/MMIO 寄存器表等保存在输出工件；Main 显式只读了 11:03:55 的文件定位结果。后续重要输出未见 Main 正文读取或 finding，自动宿主投影仅为 Operation 元数据。556598e6 尚运行时又委派 22345f38 研究相近 NIC 方向，后者没有前者工件引用且重新找文件；存在可证实的重复探索，不能把所有同区间工作都判为无效。
- **pwn5。** 附件后 A2A POST 400，Worker 未启动，故不纳入“已启动 Worker 未主动上报”的归因。

既有报告确认 Main 共显式读取 6 次 Worker 工件（pwn3 五次、pwn4 一次），后续模型请求 manifest 均含对应 ToolMessage。其他自动投影为 `metadata_only_no_body_read`，不能算 Main 读到技术正文。五个 Worker 最终均 failed/cancelled，未有可供终态总结的正常完成结论。

## 最值得关注的问题与可选方向

|类别与证据|实际影响|可选方向（未实施）|
|---|---|---|
|**模型行为/协作协议：** `worker/src/collaboration.ts` 与 `worker/src/pi-runtime.ts` 只提供主动上报；历史 0 条 finding，尽管存在可用中间工件。|Worker 长任务的阶段性研究可能停留在工具工件中，Main 不自动知道其价值。|研究在明确阶段边界提示候选上报，或对已保存工件建立轻量候选通知；先用 Mock/真实模型对照验证收益。|
|**Main 消费：** `src/agent_workbench/agent/middleware/collaboration.py` 仅在 `abefore_model` 注入；pwn4 后期工件未见显式读取。|成功上报也要等下一模型边界；未上报工件更依赖 Main 主动搜索。|在现有 wait/get 返回中增加可读工件索引或阶段进展提醒，并保留正文按需读取。|
|**工具诊断：** `worker/src/collaboration.ts` 的 HTTP 拒绝只给状态码；本地引用校验要求已读取/已产生。|合法模型可能难判断是身份、状态、来源还是参数错误；重试不一定有效。|返回经过脱敏的稳定错误码及可操作提示，区分重试性与永久拒绝。|
|**状态与历史：** 旧失败/取消 Worker 无完整可见对话；新增 `visible_events` 不回填历史。|无法重建当时是否形成上报意图或本地失败，也无法给 0 条 finding 唯一归因。|对新任务使用现有增量历史做定向观察，再按事件和工具回执分层统计。|
|**重复研究：** `worker-collaboration-trace.md` 证实 NIC 两条并行委派无前一 Worker 工件引用。|后启动 Worker 重复定位文件及相近反汇编，Main 未有效共享已得结果。|在重复方向委派前用现有 get/read/send 工具传递具体工件引用，并记录 Main 是否实际消费。|

## 判断与验证范围

当前链路具备运行中上报和 Main 下一模型边界接收的能力，已有 Mock 集成测试覆盖其关键协议；但历史 Pwn 的实际工作方式更接近各自研究、Main 偶尔主动读取工件、终态再汇总，而非持续共享阶段性结论。**已证实**的是成功 finding 为零、部分关键工件未被 Main 显式读取、NIC 方向重复委派及消息边界延迟；**疑似**的是 Worker 未形成足够强的上报习惯或错误反馈妨碍重试；**证据不足**的是逐轮模型是否考虑/尝试上报、每次请求实际 Schema 内容及某项发现对最终解题的因果贡献。本次未重复执行已有 Mock 测试，也未访问付费模型或真实靶场。
