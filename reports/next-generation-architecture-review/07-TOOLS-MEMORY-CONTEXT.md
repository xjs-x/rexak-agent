# 07　工具、上下文与证据边界

## 一次请求进入模型前发生什么

1. agent/factory.py:182–240 按选择组装 Catalog、CommandGuard、MissionSleep、Skills、Segment、WorkingContext、恢复、上下文、历史辅助、模型观察、工具派发、压缩、协作等中间件。before_model 与 wrap_model_call 是不同钩子，列表顺序不能当成每步串行调用图。旧 checkpoint 才装兼容桥。
2. working_context.py:19–35 读领域目录、附件和图。collaboration.py:25–64 在事件出现或尚无快照时读 Mission 变化。domain/mission_changes.py:14–35 含两个分组计数、待送达数和最近 5 条观察。这是有界视图，不能据此断言所有反证都已显示。
3. context_updates.py:15–35 仅移除带宿主标志且无工具调用的旧 AI 消息。context_builder.py:52–76,105–156 将规则与临时状态分开。原目标、摘要、计划和当前焦点可部分重叠。计划显示最多 12 条，摘要各组最多 5 条，旧摘要焦点与当前焦点需要标明时态。
4. compaction.py:77–116,269–288 预估、选完整历史边界并保存原件。工具声明、当前视图以及历史参考在不同钩子中有不同预算。context_builder.py:169–304 会因裁剪和图装配多次估算。history_assistance.py:47 起对可配对消息做历史辅助，graph_review_scope 下绕开。settings.py:24–34 与 context_builder.py:60–65 有互斥分支，不应声称两份黑板每轮同时注入。
5. models/context_budget.py:43–125 基于序列化 UTF-8 字节和协议字段估算，非供应商分词器。models/invocation.py 将尝试、归档、重试与缺失用量分别记账。模型配置能列出不表示可完成请求。

## 哪些重复值得管

|对象|权威与用途|处理|
|---|---|---|
|checkpoint 消息、工作摘要与计划|图线程恢复依据|保留。不得用 Web 日志重新拼写线程|
|WorkingContext、最近变化、历史参考|请求时读取现有事实|保持可替换。记录来源版本与省略，不做另一个可写记忆|
|Session 双图与 receipt|跨轮结构化视图及核对历史|保留信息与状态类型。图边不自动成为验证依据。Graph review 调用单列成本|
|memory/store.py:34–102,214,261|项目、方法命名空间与提议、晋升、检索|与当前会话不同寿命。先查实际消费者和保留策略，禁止直接合并为共享真相|
|Worker histories、visible_events 和正文 Artifact|恢复前缀、脱敏可见投影、长原文分别存放|分开保留。前端显式区分草稿、截断、归档缺失和完整内容|
|Finding、Verification、报告快照|当前域结论、一次验证和固定发布版本|旧报告不可被当前结论覆盖。内容相同不构成可删除重复|

旧记录曾出现状态投影累积，[历史修复](../context-continuity-20261128/implementation.md) 与当前过滤代码均在。不得把修复前 30 多份快照当成当下每轮负载。当前残余不确定性是用户目标、摘要、图与临时目录的语义重叠以及压缩前后信息覆盖，不能靠删重复字符串解决。

## 实测声明口径差异

tools/registry.py:50,144,203 构造可用处理器集合。agent/middleware/tool_catalog.py:23–42 在请求包装中保留常驻、已加载及获准的 Skill 依赖。compaction.py:62,77–84 收到 factory 传入的完整 tools。用 ToolSelection(ultra=True) 默认夹具，注册 83 项，序列化 86,873 字节，估算 28,958。按零已加载、零 Skill 额外依赖过滤后 65 项，估算 25,173。差 3,785 估算单位。实际能力快照会改变这些值。

这是**声明分量口径不同**的证据。完整压缩预估还缺少最终动态投影，不能根据差值判定总量高估或发生了提前摘要。应在无外部操作的文档夹具观察同一请求的压缩估值、最终清单、provider usage、是否跨阈值和候选答案。先做只读对照，不改触发器、工具可见性或权限。固定前缀的真实命中还取决于供应商和模型，必须按任务总输入、调用数和正确答案共同判断。

## 扩展边界

- Skill 库位于 skills/service.py 和 web/src/SkillLibrary.tsx:81–194。安装、不可变版本、会话引用、实际装配、正文阅读是五个不同事实。agent/middleware/skills.py:16,73,130 与 worker/src/pi-runtime.ts:315–318 是不同消费者，Pi 提示目录截取前 30 项。UI 不应根据“已安装”承诺运行期可见。
- integrations/mcp.py:24–79 处理配置、版本、角色授权、连接和发现。mcp_runtime.py:25–132 管理连接寿命与回收。domain/mcp_client.py 关联操作。api/mcp_server.py:54–161 提供资源、读取和受控的暂停、取消、恢复。外部连接与对外服务开关独立。连接成功仅证明本次发现，不能自动证明所有工具可调用。
- Worker 的工具由授权快照与通道共同决定。worker/src/pi-runtime.ts:81–106 按消息组压缩并保留归属锚点，:220–287 构造 Agent 和顺序执行策略。worker/src/executor.ts:116–132,182–206 与 store.ts 分别处理可见消息和历史提交。不能从 Worker 报告一段文字推断已核验原件。
- 原件读取通过 evidence/artifacts.py:73,87,141,247,261。长正文引用、分页、原件哈希、来源、截断与脱敏状态要分开。对内容完整性的确认不能从“预览成功”推出。

## 成果可信度

domain/reports.py:597–629 对已确认项要求关联到该 Finding 的 confirmed、performed_by=code 记录。特定 src-evidence-review-v1 还校验断言、资料角色、缺口、确认意愿、验证时修订等于当前 revision−1 和内容哈希。不要把这一偏移写死成所有方法的通用规则。发布时还要核对原件和当前状态。web/src/pages/TaskWorkspace.tsx:12 只检查状态和 verification_id。建议服务器返回带检查时间与方法适用性的展示结论，原件未重新读取就标明“上次核验”。禁止在前端重写验证规则或凭工具成功升级结论。
