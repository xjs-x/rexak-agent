# rexak-agent 核心信息流与规划能力：字段级事实调查

调查日期：2026-10-22。已阅读 `reports/agent-core-review-2026-10-22.md`；下述实现结论重新读取当前源码，不把旧报告当成当前生产证据。本次不访问靶场、不调用模型、不更新数据库或配置、不运行任务。只生成本报告；离线转换注册工具与计算Schema大小不执行工具。

标签：**CODE_CONFIRMED**=当前源码确认；**COMPUTED**=按现有代码离线确定性计算；**HISTORICAL_EVIDENCE**=此前留档数据，仅说明过去样本；**NOT_EXERCISED**=无本次能力实测；**NOT_AVAILABLE**=缺少数据。本文不复述底层运行框架，也不提出新架构。

## 1. 当前上下文完整数据流

### 1.1 最终排列与权威

CODE_CONFIRMED：下图是当前代码的结构示意，**不是恢复的历史供应商请求**。用户目标、历史资料均以通用占位符表示。

```text
运行时 request
  system_message = 静态 SYSTEM_PROMPT（恢复尝试可能已加通用响应修复反馈）
  messages       = 当前 checkpoint 消息序列（摘要中间件可能已替换历史）
  tools          = 本次 runtime 选定的完整工具集合
       ↓ ContextBuilder.awrap_model_call
SystemMessage
  1 静态系统正文/已有上游系统反馈
  2 当前任务上下文：plan_revision → objective → constraints
    → work_summary投影 → plan → current_focus → active_lead_ids → pending提示
  3 当前只读黑板：leads / findings / pending_job_ids / note
  4 scope模式、rules、target_mappings、执行起点说明
  5 可选 external skill_context（非默认启用）
messages[] 按原顺序，超预算可将长ToolMessage正文换为归档指针
tools[] 单独作为供应商请求字段，非拼进SystemMessage的一段自然语言
model_settings / tool_choice / 输出额度等由适配器序列化
```

[factory.py:118](C:/xjs/rexak-agent/src/agent_workbench/agent/factory.py:118)；[context_builder.py:40](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_builder.py:40)；[context_builder.py:271](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_builder.py:271)；[provider.py:190](C:/xjs/rexak-agent/src/agent_workbench/models/provider.py:190)

| 组成/字段 | 权威存储与读取入口 | 注入阶段/每轮重建 | 重复及裁剪边界 |
| --- | --- | --- | --- |
| 静态 SYSTEM_PROMPT | agent/prompts/system.py；factory作为system_prompt传入 | request.system_message → CB.compose，每次请求拼接 | 与通用边界提示局部重叠；CB不裁剪静态正文 |
| 目标 objective / user_constraints | 业务Run/用户指令原文；当前状态保存在checkpoint；_build_context_block读取 | System任务块，每请求构建 | objective也在初始HumanMessage；约束可在用户原文、结构化constraints、摘要pin中重复；任务块不被CB剪短 |
| messages | checkpoint当前历史；request.messages | CB selected=list(request.messages)，保留顺序 | 摘要可改state；CB仅改发送副本里的长ToolMessage，不回写为另一份历史 |
| work_summary | checkpoint；模型摘要输出+程序来源/pin元数据 | 任务块展示current_focus、四组数组各前5项、source_message_range/version | 摘要HumanMessage与系统结构化投影可重复；summary_text不是系统块全文直插 |
| plan / plan_revision / current_focus | checkpoint；_build_context_block | 版本每轮显示；计划至多12步、done/dropped近期3步参与候选；Focus有值才显示 | 计划工具回执也在历史；字段是工作记录，不是执行账本 |
| WorkingContext | 业务表+当前state；assemble_basic_context → toolbox.working_context | before_model刷新；CB深拷贝并序列化到system | 目录与工具回执重复；只读投影，不是新权威表 |
| Scope | Session.scope_snapshot → toolbox.scope.snapshot | CB每次拼scope_block | rules/mappings与用户URL有语义重复；授权真源不归模型摘要；不由CB裁剪 |
| pending_job_ids/count | ToolJob+Operation同Session查询→state.pending_job_ids及工作目录 | WorkingContext刷新，CB任务块及目录都能呈现 | 执行状态仍归真实台账；摘要pin最多64引用，目录最多20 |
| tools | registry.build_tools(selection)运行时装配 | 每次请求完整传request.tools；CB不做按轮工具筛选 | 完整Schema固定重复，预算计入tools；不参与消息摘要 |
| 其他字段 | runtime model_settings/tool_choice；AIMessage.additional_kwargs的供应商回传字段；可选skill_context | 恢复wrapper反馈在CB之前；适配器追加协议回传字段 | reasoning_content类字段计provider_return_fields；manifest仅记字段名/长度，不保存隐藏正文 |

CODE_CONFIRMED：WorkingContext在before_model阶段查数据库；CB在请求wrapper阶段组装并可能为恢复尝试重复执行。消息摘要改state、CB改发送视图、目录查询读业务表，这三者职责不同。文件开头“按优先级选择上下文”的注释不是实际任意相关性排序算法；实际逻辑是上述固定结构与有界投影。[working_context.py:12](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/working_context.py:12)；[context_builder.py:40](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_builder.py:40)；[context_builder.py:271](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_builder.py:271)

### 1.2 重复信息来源表

| 同一信息 | 位置一 / 位置二 | 目的与权威差别 | 实际可见重复 |
| --- | --- | --- | --- |
| 用户目标 | HumanMessage / System任务块 | 前者原始交流，后者固定边界；都应追溯同一用户原文 | 是，不是两份可独立写的用户目标 |
| 约束 | 原文 / user_constraints / 摘要pin | 保留原文与压缩后边界；结构化constraints可能是增量指令 | 条件性重复，不保证每Run都有独立constraints |
| Finding | propose_finding ToolMessage / 工作目录 / 摘要key_findings | 工具回执为写入结果；目录是业务表当前投影；摘要为模型总结 | 可三处呈现，摘要不是业务事实权威 |
| 计划/Focus | update_plan回执 / System当前计划/焦点 / 摘要时焦点 | 当前checkpoint与过时摘要的时间语义不同 | 会重复且可能过时；标题已区分摘要时焦点 |
| Pending | 原始工具回执 / 任务块提示 / 工作目录 / 摘要pin | 历史执行回执与当前活跃状态不同，真实状态需Job核对 | 有重复；不能把历史running回执视作当前仍running |
| 验证结果 | ToolMessage / Observation或Finding回执 / 摘要 | 原始可见结果、领域解释、模型压缩不同层次 | 存在，但无证据表明应把所有层一律删除 |
| 边界与运行模式 | 静态Prompt / 动态边界提醒与Scope说明 | 通用规则 vs 本次授权参数 | 部分重复；规则与具体授权不可混同 |

### 1.3 请求对象、估算、供应商请求和Manifest不能混为一谈

CODE_CONFIRMED：运行时request含消息对象、工具对象、系统块和模型设置；CB override得到本次发送视图。estimate_request调用request_payload，使用锁定适配器的离线序列化接缝预览消息/tools/协议设置；这仍不是网络发送抓包或供应商接收确认。真实网络请求可能还有传输/供应商包装；供应商Usage只提供整次用量。[provider.py:190](C:/xjs/rexak-agent/src/agent_workbench/models/provider.py:190)；[context_budget.py:51](C:/xjs/rexak-agent/src/agent_workbench/models/context_budget.py:51)

Manifest v3 保存：model_call_id/logical_call_id/phase，selected_messages的id/role/content_chars/content_sha256/tool_call_id/tool_call_ids/provider_return_fields名称与长度/source_artifact_id；message_count、source_versions、context_projection、working_context、replacements、omitted、trimmed/presented IDs；budget的components/allowed_input_tokens/estimated_input_tokens/estimation_method/uncertain/output_limit/payload_adapter。写在toolbox后，由invocation在网络前存Artifact并发context.selected事件。context_manifest这个State字段存在，不等于每次最终状态都会保存完整manifest。[invocation.py:488](C:/xjs/rexak-agent/src/agent_workbench/models/invocation.py:488)；[context_budget.py:51](C:/xjs/rexak-agent/src/agent_workbench/models/context_budget.py:51)；[context_builder.py:40](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_builder.py:40)

NOT_AVAILABLE：历史完整供应商请求JSON、历史完整tools Schema、所有隐藏协议字段正文及静态System完整历史字节，没有在manifest中全量保存。context_projection不含完整静态Prompt；skill_context在compose追加，但该变量不直接并入context_projection，仅可由扩展manifest和总长度辅助核对。message hash可校验已留存消息，不能从hash恢复被删正文。禁止把当前重建payload称为真实历史请求。

## 2. WorkingContext真实字段与权威来源

CODE_CONFIRMED：assemble_basic_context的实际返回结构如下。它是当前代码形状的脱敏示意，不是伪称的运行抓取；尖括号为占位符。

```json
{
  "leads": [
    {
      "lead_id": "<lead-id>",
      "hypothesis": "<本Session的待验证假设>",
      "status": "active",
      "next_action": "<通用下一步>",
      "evidence_refs": [
        "<artifact-id>"
      ]
    }
  ],
  "findings": [
    {
      "finding_id": "<finding-id>",
      "title": "<本Session候选问题摘要>",
      "status": "candidate",
      "evidence_refs": [
        "<artifact-id>"
      ]
    }
  ],
  "pending_job_ids": [
    "<job-id>"
  ],
  "note": "可选记录目录；完整历史用 search_history 查询。候选未经独立验证；无需逐次登记或关闭这些记录。"
}
```

| 目录 | 来源与筛选 | 数量/顺序 | 没有返回的内容 |
| --- | --- | --- | --- |
| leads | LeadRow.session_id==当前；merged_into_id IS NULL；如Focus有lead_id则优先 | 最多4；其后updated_at倒序/id | 不含完整条件、revision及关系邻居；按需详情可读 |
| findings | FindingRow.session_id==当前 | 最多4；updated_at倒序/id | 不含description/impact/Asset/完整条件；只返回ID/title/status/evidence_refs |
| pending_job_ids | ToolJob join ToolOperation；Operation.session_id==当前；Job state∈received/starting/running/unknown | 最多20，created_at倒序，再ID去重 | 只列ID，不含Job状态/输出全文；不等于所有资源种类状态 |
| note | 固定说明文本 | 一条 | 不携带靶场知识 |

CODE_CONFIRMED：PlanStep和CurrentFocus不在basic返回值中，由CB任务块直接从state呈现；Observation、Asset不进入basic，因为该函数没有查询它们，不是“查了但被Token裁掉”。Observation可通过search_history(kind="observation")找回；Asset没有对应kind，也没有独立注册的资产列表/详情工具。Finding详情只提供asset_id，不展开Asset表。[working_context.py:628](C:/xjs/rexak-agent/src/agent_workbench/agent/working_context.py:628)；[context_builder.py:271](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_builder.py:271)；[history.py:241](C:/xjs/rexak-agent/src/agent_workbench/tools/history.py:241)

目录对象数量有界，但hypothesis/next_action/title等在此函数没有独立字符裁剪，evidence_refs也无目录专用逐条长度上限；因此不能把4/4/20称为严格Token上界。随着总任务增长，它不会自动把全部记录塞进模型，但旧对象可能退出最近目录；需要检索而不是指望目录覆盖完整历史。CB保留旧weakness_consumption/next等裁剪/消费路径，basic不返回它们，因而不会自动删掉basic的Lead/Finding。_copy_working删execution_sources/execution_source_bindings；_trim_working只裁旧changed_weaknesses/related_leads，不是通用basic目录裁剪器。[context_builder.py:242](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_builder.py:242)；[context_builder.py:40](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_builder.py:40)

## 3. GuardedSummarization及历史检索的数据生命周期

### 3.1 两个预算视图的精确差异

| 计算项 | GuardedSummarization._estimate_main | ContextBuilder.estimate |
| --- | --- | --- |
| 输入消息 | 当前state消息或候选摘要后消息 | request.messages发送副本，可能已被恢复反馈/正文替换影响 |
| System | self.system_prompt + _build_context_block(state) + _external_skill_context | request.system_message + 任务块 + basic工作目录 + scope_block + skill_context |
| 缺失/额外字段 | 不拼WorkingContext、scope.rules/mappings/模式说明，也不显式带恢复wrapper的system反馈 | 包含上述最终系统投影 |
| 工具 | 构造时self._request_tools | 本次request.tools；当前路径集合稳定，但不是同一变量 |
| 协议设置 | model=self.model，未显式传本轮model_settings/tool_choice | 传request.model/model_settings/tool_choice，恢复尝试输出额度可不同 |
| 用途 | 触发阈值与摘要候选预算 | 最终发送预算保护 |
| 估算方法 | 均调用estimate_request / request_payload；不是供应商tokenizer | 同左，含供应商回传字段与协议开销 |

CODE_CONFIRMED：final allowed=int(max(0,context_limit-effective_output)*(1-safety_margin))，如配置max_input_tokens再取min；effective_output取本次适配器max_*设置或profile默认。压缩构造allowed=int(max_input_tokens*(1-margin))，trigger=max(1,int(allowed*context_trigger_ratio))；此处max_input_tokens是传入的profile.input_budget_tokens，不是原始context_limit。默认ratio0.6、keep=min(20000,int(allowed*0.3))且至少1。此前profile的input_budget=606784时allowed=546105，触发327663，数值仅作已知配置算例，不声称所有运行都一样。[context_budget.py:51](C:/xjs/rexak-agent/src/agent_workbench/models/context_budget.py:51)；[compaction.py:470](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/compaction.py:470)；[compaction.py:76](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/compaction.py:76)

CODE_CONFIRMED：压缩通过不保证最终CB视图一定可发送。摘要后先按摘要视图检查；若仍超限且有归档，把摘要消息换成完整摘要工件指针再估算。还超限时：原摘要视图能容纳则不提交摘要，保留原历史；否则CompactionFailed。最终CB仍会独立估算，先逐个归档≥512字符的长ToolMessage并换指针，再试裁旧弱点区块，仍超限ensure_fits阻止发送。CB不缩工具Schema，不任意丢Human/AI消息。NOT_EXERCISED：本轮未执行阈值/失败实验，预算差异是源码事实，不能当作已发生预算故障。[compaction.py:88](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/compaction.py:88)；[context_builder.py:40](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_builder.py:40)

### 3.2 正常压缩的数据变化

CODE_CONFIRMED：

```text
state.messages深拷贝并保证消息ID
→ 官方cutoff切点划分 covered / preserved（保留近期完整轮次）
→ covered先persist_history，Artifact JSON保存正常可见脱敏消息
→ _acreate_summary按预算分批，用同一绑定模型、phase=compaction生成摘要
→ RemoveMessage(REMOVE_ALL_MESSAGES) + 摘要HumanMessage + preserved
→ 固定pin用户目标/约束、pending/active lead引用及源工件ID
→ 更新work_summary和版本/来源链
→ 提交checkpoint更新
→ 下轮CB展示结构化摘要部分，并发送摘要消息+近期消息
```

归档保留id、role、content、tool_call_id、tool_calls；只保留可见text/image_url内容块并redact_api_value，不归档隐藏推理字段。已经截断的ToolMessage不会被归档机制补全。HTTP原件/执行日志按已有Artifact与执行输出文件保留，完整性仍受原采集truncated/dropped/missing_ranges/日志区间限制；“原始工件存在”不意味着任何执行都保证完整保存。[context_sources.py:18](C:/xjs/rexak-agent/src/agent_workbench/agent/context_sources.py:18)；[context_sources.py:38](C:/xjs/rexak-agent/src/agent_workbench/agent/context_sources.py:38)；[compaction.py:266](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/compaction.py:266)；[compaction.py:88](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/compaction.py:88)

滚动摘要中：源归档previous_source_artifact_id指向旧source_archive_artifact_id；新摘要工件的previous_source指向本次源归档；work_summary.previous_summary_artifact_id另指上版摘要工件。旧摘要可能再次被摘要。source_message_ids累积去重后有源工件时仅留最近64个，source_message_range=[0,len(source_ids)]是程序逻辑范围，不是数据库物理消息行号或完整稳定时间区间；全链回溯依赖归档ID。

| work_summary字段 | 实际生成/用途 |
| --- | --- |
| objective | 程序从state或前版取用户目标，不用模型摘要覆盖原文 |
| current_focus | 结构化摘要current_focus字符串；缺失回退objective，不是CurrentFocus对象 |
| key_findings / failed_approaches | 模型结构化数组；无解析结构则[] |
| unverified_hypotheses / open_questions / next_steps | 模型结构化数组；CB不显示open_questions，其他按前5项投影 |
| source_message_range | [0,len(去重source_ids)]，逻辑范围 |
| source_message_ids | 去重历史+本轮覆盖ID；有归档时末64个 |
| summary_text | 模型本次摘要正文；可能被再次摘要，不是原始证据 |
| previous_summary_text | 前版摘要正文前8000字符 |
| structured_status | parsed 或 unstructured_fallback |
| summary_version | 前版+1 |
| source_archive_artifact_id | covered可见消息归档ID；有运行context才保存 |
| summary_artifact_id | 带pin的本轮摘要消息归档ID |
| previous_summary_artifact_id | 上版摘要工件ID，可为NULL |
| previous_summary_text_truncated | 前版正文是否超过8000字符 |

CODE_CONFIRMED：摘要失败分类型处理。取消/控制失效/租约丢失直接向上传播；网络或来源保存等异常，若原摘要视图仍能装下则记录failed_original_context_retained并不替换，装不下则抛CompactionFailed。空摘要/特定截断占位会拒绝；JSON解析失败可unstructured_fallback，并非任何非JSON都拒绝。事件状态prepared_update_not_checkpoint_commit不等于checkpoint已提交。校验没有逐条核验模型总结与原输出语义一致；来源/目标pin不能把总结升级为事实或验证记录。[compaction.py:88](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/compaction.py:88)；[compaction.py:266](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/compaction.py:266)；[state.py:123](C:/xjs/rexak-agent/src/agent_workbench/agent/state.py:123)

### 3.3 模型可见检索入口及返回

```python
search_history(query: str="", kind: str|None=None, cursor: str|None=None,
               limit: int=5, record_id: str|None=None)
read_artifact(artifact_id: str, offset: int=0, limit: int=131072)
```

参数不含runtime；它由框架注入。[history.py:473](C:/xjs/rexak-agent/src/agent_workbench/tools/history.py:473)；[evidence.py:66](C:/xjs/rexak-agent/src/agent_workbench/tools/evidence.py:66)

| 入口/类型 | 可见返回/过滤 | 来源定位与限制 |
| --- | --- | --- |
| search_history关键词模式 | {items,next_cursor,retrieval:"keyword_substring",semantic_matching:false}；kind支持lead/weakness/relation/observation/operation/report/conversation/plan/message | 每页1–20，默认5；关键词casefold子串，无显式时间参数；按类型/ID或索引顺序，不按相关度/时间排 |
| 公共item | type,id,version,source,match_excerpt,match_range,excerpt_truncated；weakness/relation另有专属字段 | excerpt至多600字符；游标绑定session/query/kind/after，不是任意跨查询复用 |
| operation | 搜索tool_name/status/execution_context；source.artifact_ids/job_id | 不是按record_id直接读任意Operation；用query/空目录+kind查，再读源Artifact或get_job |
| observation | 搜索summary；source.artifact_ids/url | summary命中不代表返回整条Observation字段 |
| lead | 搜索hypothesis/status/next_action/blocked_reason/resume_condition；source.evidence_refs/merged_into_id | record_id+kind=lead可读详情，含条件、关系及邻接弱点 |
| weakness（Finding） | title/description/category/conditions等匹配；详情带asset_id/identity_id/evidence_refs/verification_id | kind不是finding；record_id非lead默认被当weakness ID，包括误传operation/asset的情况 |
| relation | 两侧ID、condition/requirement_key、source_weakness_revision、source_operation_id和证据引用 | 关系有来源，不代表链条已验证 |
| conversation | 仅Artifact.summary为可检索对话来源且available、view为visible_redacted_no_protocol_reasoning的归档 | source.artifact_id/message_ids/previous_source_artifact_id；没有归档的历史checkpoint不会自动被搜索 |
| message / plan | 当前state messages或plan，source包含checkpoint_projection/item_index/message_id/plan_revision | 只查当前状态，不遍历所有旧checkpoint |
| Asset | 不在HISTORY_KINDS中，无独立资产读取注册工具 | 可从Finding取得asset_id，或Observation/执行工件恢复URL；不能声称可直接检索Asset完整行 |

CODE_CONFIRMED：record_id路径返回两种详情结构：weakness路径={weakness,relations,related_leads,retrieval:"explicit_id",scope,note}；lead路径={lead,relations,weaknesses,retrieval:"explicit_id",scope}。weakness包括title/description(≤600)/impact(≤300)/category/status/revision、最多10条provided_conditions、applicability/connection_review与来源；Lead详情包括hypothesis(≤400)、status/next_action/blocked_reason/resume_condition/required_conditions/actionability_assessment/revision。它不是任意对象详情API。[history.py:107](C:/xjs/rexak-agent/src/agent_workbench/tools/history.py:107)；[history.py:241](C:/xjs/rexak-agent/src/agent_workbench/tools/history.py:241)

CODE_CONFIRMED：search_history业务表查询均按当前Session，归档文件也从已筛选的同Session Artifact读取；plan/message直接使用当前runtime state。关键词模式DB每批100条keyset读取，可翻页到所有匹配记录；返回next_cursor不保证一定还有下一条。没有语义召回。发现/观察时间未作为模型可见过滤参数。

read_artifact返回ToolResult envelope：schema_version、operation_id=零UUID、status/summary/data/artifact_refs/error/truncated/execution_certainty、started_at/finished_at；成功data={artifact_id,media_type,byte_size,sha256,sensitivity,captured_at,captured_by_identity,source_url,source_operation_id,view,offset,returned_bytes,truncated,encoding_note,text,note}。按同Session载入；不存在/不可用/文件缺失返回failed及NOT_FOUND。offset≥0、limit限1–131072；文本MIME严格UTF-8，切在多字节中间会encoding_note且text为空；octet-stream也不转换文本。顶层ToolResult.truncated默认值与data.truncated是不同层，不要只看顶层。[evidence.py:66](C:/xjs/rexak-agent/src/agent_workbench/tools/evidence.py:66)；[evidence.py:50](C:/xjs/rexak-agent/src/agent_workbench/tools/evidence.py:50)

**CODE_CONFIRMED：读取视图的注释与实际处理存在需区分之处。** read_artifact标记view=redacted_text并写“已脱敏”，但此入口正文直接raw.decode("utf-8")赋给text，未在函数里再调用redact_text/redact_api_value；不能据标签证明任意原始工件中的秘密都会被过滤。persist_history则确实调用脱敏函数，二者不能混同。本调查不读取或展示凭据，不以源码现象宣称本次发生过秘密泄漏。

通用找回流程（未执行示例）：search_history(kind="operation",query="<工具名>")→从source取job_id/artifact_ids→get_job或read_artifact；被压缩ToolMessage可search_history(kind="conversation",query="<本Session观察关键词>")→read_artifact(source.artifact_id)→用message_ids/source链核对→再读原执行工件。未知关键词可query=""分页；没有归档、没有可见ID或对象退出基本目录时，模型虽有读取能力仍可能难以定位入口。工具描述和system有检索提示，但没有自动把全量原件索引塞进每轮。

### 3.4 实际存储层关系

| 信息 | 权威存储 | State是否保存 | 如何进入模型 | 按需读取 |
| --- | --- | --- | --- | --- |
| 原始ToolMessage | checkpoint消息；是工具返回视图，不是远端原始字节 | messages当前保留部分 | 历史消息直接发送/压缩替换 | message检索当前；conversation检索已归档历史 |
| 执行工件 | Artifact内容文件+业务元数据；远端执行输出文件/索引 | 仅工具返回中的Artifact ID等 | 预览/ToolMessage，非自动全文 | read_artifact；read_job_output/export_execution_output按区间 |
| Operation | app.tool_operations；执行上下文和来源/Job关联 | 不保存全表副本 | ToolMessage ID、history摘录 | search_history kind=operation |
| Job | 真实执行状态归Executor台账，业务ToolJob/ExecutionResource为投影 | pending_job_ids等引用 | 工具状态返回与工作目录ID | get_job/read_job_output/list_jobs |
| Asset | app.assets，session URL/方法/身份及源工件等 | 无Asset全文 | 当前basic不注入；关系返回可有asset_id | 无独立模型读取入口；借观察/工件读已呈现URL |
| Observation | app.observations，summary/url/artifact_ids/source_run等 | 无全文 | 登记回执/检索结果 | search_history observation → artifact_ids |
| Lead | app.leads及关系业务记录 | active_lead_ids等，非全文权威 | basic4条+工具回执 | search_history lead / record_id |
| Finding | app.findings；candidate/验证状态与证据引用 | 不存完整Finding表 | basic4条/工具回执/检索 | search_history weakness / record_id |
| PlanStep | checkpoint plan+revision | 是 | System有界投影/工具回执 | search_history plan当前投影；last_plan_change的修订工件 |
| CurrentFocus | checkpoint current_focus | 是 | System焦点，执行只读关联 | 上下文或计划回执；非独立查询工具 |
| 历史摘要 | checkpoint work_summary；摘要Artifact为来源副本 | 是 | 摘要HumanMessage+系统结构化投影 | read_artifact已知summary_artifact_id或来源归档 |
| 历史对话归档 | Artifact JSON+同Session元数据 | 保存来源ID，不完整复制归档 | 按需工具结果 | search_history conversation / read_artifact |
| Context Manifest | 不可变Artifact+ModelCall关联事件 | schema有字段但发送时主要走toolbox | 用于审计，非每轮自动回灌旧manifest | 本机审计可按context.selected ID；模型已知ID时read_artifact |

### 3.5 跨Session入口必须单独标识

CODE_CONFIRMED：basic、search_history、read_artifact有当前Session过滤；但**注册的search_memory不是Session检索**。它按owner/project/可选实验读取分支搜索project_facts，并默认include_methods=True读取owner级methods；entry带source_run_id，但检索没有source_run所属Session限制，默认还包含candidate。因此其他Session经验经显式调用的ToolMessage进入当前模型历史是现有路径，不是被Session内历史过滤阻断。项目隔离≠Session盲测隔离。方法命名空间还可跨同owner项目。[knowledge.py:96](C:/xjs/rexak-agent/src/agent_workbench/tools/knowledge.py:96)；[store.py:259](C:/xjs/rexak-agent/src/agent_workbench/memory/store.py:259)；[store.py:287](C:/xjs/rexak-agent/src/agent_workbench/memory/store.py:287)

另有search_methods显式加载本地通用方法资料；项目list_test_identities返回identity_id/名称/角色/credential_available，不返回secret_ref/密码，但不是Session专属身份目录。执行模板list/get按当前Session；默认扩展未启用，CB保留可选skill_context接缝。上述均须区分“可调用数据入口”与“本Run已经自动注入”。没有证据表明此前短任务调用过这些跨任务检索；本调查也未查询跨任务内容。当前代码并未提供“每项历史经验都必须来自本Session”的统一硬过滤，不能保证所有可调用路径天然满足最严格盲测隔离。[browser.py:360](C:/xjs/rexak-agent/src/agent_workbench/tools/browser.py:360)；[execution_resources.py:603](C:/xjs/rexak-agent/src/agent_workbench/tools/execution_resources.py:603)；[context_builder.py:40](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_builder.py:40)

## 4. PlanStep、update_plan、CurrentFocus的实际交互

CODE_CONFIRMED：版本每次在System任务块以“已提交计划版本：N（可选update_plan使用expected_plan_revision）”呈现，读取state缺省0。模型签名：

```python
update_plan(expected_plan_revision: int, steps: list[PlanStepPatch]|None=None,
            focus: str|None=None, rationale: str|None=None)
```

框架注入runtime、稳定tool_call_id；不是让模型填ID生成Operation。PlanStepPatch含step_id、description、status、rationale、lead_id，extra=forbid。[context_builder.py:271](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_builder.py:271)；[task.py:58](C:/xjs/rexak-agent/src/agent_workbench/tools/task.py:58)；[plan.py:10](C:/xjs/rexak-agent/src/agent_workbench/contracts/plan.py:10)

| 动作 | 最小示意参数（非实际调用） |
| --- | --- |
| 首条步骤 | {"expected_plan_revision":0,"steps":[{"step_id":"s1","description":"分析授权入口"}]} |
| 修改描述 | {"expected_plan_revision":1,"steps":[{"step_id":"s1","description":"核对已有响应"}]} |
| 标进行中/完成/放弃 | {"expected_plan_revision":2,"steps":[{"step_id":"s1","status":"done"}]}；status可换in_progress/dropped |
| 只改Focus | {"expected_plan_revision":3,"focus":"核对已有观察的来源"} |
| 清Focus | {"expected_plan_revision":4,"focus":""} |

示例版本仅示意一次变化后加1；实际应读取上下文版本。局部upsert，省略不删除；新步骤必有description、默认pending；description/status显式null会拒绝。当前最多20步，包括done/dropped，放弃不释放槽位；代码要求复用或修改旧步骤，没有删除/重排工具。focus自由文本至多500字符，显式空串清除；WorkingContext也会根据唯一in_progress推导Focus，所以Focus变动不必每次由模型调用update_plan，但模型显式持久化自由文本方向目前走此工具。普通推理/换工具不需要先改Focus。[planning.py:20](C:/xjs/rexak-agent/src/agent_workbench/tools/planning.py:20)；[planning.py:51](C:/xjs/rexak-agent/src/agent_workbench/tools/planning.py:51)；[focus.py:50](C:/xjs/rexak-agent/src/agent_workbench/agent/focus.py:50)；[working_context.py:12](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/working_context.py:12)

版本过期、已提交头改变、同批多计划、同ID参数冲突、跨Session lead/未知字段或其他验证错误，通过ToolDispatch转成错误ToolMessage。版本冲突由程序拒绝、模型读取最新上下文后自行决定重提；没有后台Planner自动合并。成功回执={ok,plan_revision,plan_changed,focus_changed,current_focus,steps,note}；无变化不涨版本；稳定ID重放可返回{ok,replayed,plan_revision}。[planning.py:51](C:/xjs/rexak-agent/src/agent_workbench/tools/planning.py:51)；[tool_dispatch.py:96](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/tool_dispatch.py:96)

有变化先存不可变修订Artifact，含previous_change、previous_plan/plan、previous_focus/focus、稳定update_id/request_digest、来源ToolCall；再Command更新checkpoint plan/current_focus/plan_revision/last_plan_change/messages。只有提交checkpoint引用的修订才承认为生效；project_committed_plan按该来源链补幂等plan.updated事件，不是第二份可写计划。普通一次修改因此可能增加一个修订工件与工具回执，不增加独立反思模型调用。[plan_revisions.py:18](C:/xjs/rexak-agent/src/agent_workbench/tools/plan_revisions.py:18)；[plan_revisions.py:31](C:/xjs/rexak-agent/src/agent_workbench/tools/plan_revisions.py:31)；[planning.py:51](C:/xjs/rexak-agent/src/agent_workbench/tools/planning.py:51)

### Focus与执行关联不是零耦合

| 问题 | 当前真实行为 |
| --- | --- |
| 是否只影响呈现 | 否；ToolDispatch.context_from_state还读取Focus、步骤和plan_revision写执行关联元数据 |
| 关联字段 | step_id/lead_id/lead_ids/focus_source/plan_revision/association；有step再step_kind；可选source_weakness_revisions/bindings |
| 无计划如何归类 | association="exploration"，step_id/lead_id为空，可直接执行 |
| 同批更新计划+执行 | execution_context标same_batch_plan_update并说明关联原快照，不表示采用新计划 |
| 结果必须归某一步吗 | 不必；实际原始执行来源是Operation/Job/Artifact，不由Focus凭空制造 |
| 多步骤复用同一结果 | 原Operation关联元数据只记录派发时快照；没有专用“多步骤领用结果”关系。模型可反复读同工件，各步骤不是复制执行记录，也无代码要求读过证据只能用一次 |
| 步骤状态是否改变授权 | 不会改Scope/权限。会影响Focus保留/自动推导和上下文排序；用户授权、控制版本与能力检查另行决定派发 |
| 状态旧字段读取 | plan.kind、lead_ids、resume_note仍被投影/关联函数读；completion_spec/completion等不能通过新Patch写，当前执行/自然结束不以它们审批 |

[execution_context.py:29](C:/xjs/rexak-agent/src/agent_workbench/tools/execution_context.py:29)；[focus.py:50](C:/xjs/rexak-agent/src/agent_workbench/agent/focus.py:50)；[task.py:1078](C:/xjs/rexak-agent/src/agent_workbench/tools/task.py:1078)；[context_builder.py:40](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_builder.py:40)；[planning.py:51](C:/xjs/rexak-agent/src/agent_workbench/tools/planning.py:51)

CODE_CONFIRMED：保留的实际耦合是计划版本/Focus快照与执行归类、部分同批限制，不是强制规划或完成证明。Focus(step_id)旧显式对象分支可校验步骤存在且活跃；当前工具的focus文本创建step_id=None，不能把旧对象校验当成当前模型要提交的复杂Focus协议。是否这些保留关联在复杂任务中带来不必要开销=NOT_EXERCISED；本次仅陈述调用关系，不据零规划短任务判定规划不重要。

## 5. 模型可见工具清单及Schema成本

### 5.1 注册范围和估算口径

COMPUTED：调用当前build_tools(default_selection(Settings(), capabilities=None))得到53个唯一工具，整组estimate_value(schema_array)=17059；这是当前代码的默认全能力/诊断注册集合，与此前manifest的tools估算相同。生产Runner实际先读取ExecutorCapabilities再default_selection(...capabilities)，依trusted/command/pty等能力开关裁剪。**当前存活进程本轮实际request.tools全文=NOT_AVAILABLE**；本次没有启动Agent或伪造capabilities，把下面清单称为“当前注册默认全集”，不声称已抓到历史或当前网络请求。[registry.py:128](C:/xjs/rexak-agent/src/agent_workbench/tools/registry.py:128)；[registry.py:187](C:/xjs/rexak-agent/src/agent_workbench/tools/registry.py:187)

估算严格使用现有convert_to_openai_tool与context_budget.estimate_value：UTF-8规范JSON字节/3向上取整。每个Schema单独估算和=17055，整组17059（数组标点和取整差异）；实际请求预算按整组17059计一次，不叠加单个取整结果。参数数为最外层properties数量（不含框架注入runtime/tool_call_id），不是必填数，也不把嵌套对象字段算成多个顶层参数。不是供应商真实Token或费用。[context_budget.py:47](C:/xjs/rexak-agent/src/agent_workbench/models/context_budget.py:47)；[provider.py:190](C:/xjs/rexak-agent/src/agent_workbench/models/provider.py:190)

| 工具名（源码入口） | 功能类别 | 解决的问题（当前描述首句） | 可见参数数量 | 单Schema估算 |
| --- | --- | --- | --- | --- |
| [http_request](C:/xjs/rexak-agent/src/agent_workbench/tools/http.py:660) | HTTP/网络 | 对测试范围内的目标发起一次 HTTP 请求，返回统一 ToolResult。 | 16 | 1327 |
| [session_info](C:/xjs/rexak-agent/src/agent_workbench/tools/http.py:742) | 会话信息 | 查看当前会话、范围版本、身份隔离说明与工具调用统计（本地查询，无远端请求）。 | 1 | 114 |
| [list_files](C:/xjs/rexak-agent/src/agent_workbench/tools/files.py:296) | 工作区文件 | 列出**任务工作区**内的目录（只读，不联网）。 | 1 | 139 |
| [read_file](C:/xjs/rexak-agent/src/agent_workbench/tools/files.py:317) | 工作区文件 | 读取**任务工作区**内的文件（只读，不联网）。 | 3 | 258 |
| [write_file](C:/xjs/rexak-agent/src/agent_workbench/tools/files.py:351) | 工作区文件 | 在工作区内**新建或覆盖**文件。 | 3 | 241 |
| [edit_file](C:/xjs/rexak-agent/src/agent_workbench/tools/files.py:382) | 工作区文件 | 按内容替换编辑工作区内的文件。 | 5 | 278 |
| [edit_file_batch](C:/xjs/rexak-agent/src/agent_workbench/tools/files.py:418) | 工作区文件 | 原子应用一组文件替换；先 read_file 取得版本，任一替换失败则不改文件。 | 3 | 136 |
| [glob_files](C:/xjs/rexak-agent/src/agent_workbench/tools/files.py:432) | 工作区文件 | 在当前对话工作区匹配文件，支持 **；按返回 cursor 分页，不搜索工作区外。 | 4 | 139 |
| [search_files](C:/xjs/rexak-agent/src/agent_workbench/tools/files.py:446) | 工作区文件 | 有界检索工作区文件，返回路径、行号和上下文；非法编码会明确说明。 | 7 | 204 |
| [list_test_identities](C:/xjs/rexak-agent/src/agent_workbench/tools/browser.py:359) | 浏览器/身份 | 列出当前项目的测试身份 ID、名称与角色；不返回 secret_ref 或凭据。 | 0 | 72 |
| [browser_login](C:/xjs/rexak-agent/src/agent_workbench/tools/browser.py:403) | 浏览器/身份 | 用项目身份的 secret_ref 登录，并用选择器验证实际认证状态。 | 7 | 255 |
| [browser_navigate](C:/xjs/rexak-agent/src/agent_workbench/tools/browser.py:471) | 浏览器/身份 | 在无头浏览器中打开一个 URL。 | 2 | 210 |
| [browser_snapshot](C:/xjs/rexak-agent/src/agent_workbench/tools/browser.py:496) | 浏览器/身份 | 获取当前页面的结构化快照：可交互元素 + 正文（正文本体落工件）。 | 2 | 219 |
| [browser_text](C:/xjs/rexak-agent/src/agent_workbench/tools/browser.py:521) | 浏览器/身份 | 读取页面（或某个元素）的可见文本；正文落工件，上下文里只给摘要与引用。 | 2 | 148 |
| [browser_click](C:/xjs/rexak-agent/src/agent_workbench/tools/browser.py:542) | 浏览器/身份 | 点击页面元素。 | 3 | 167 |
| [browser_fill](C:/xjs/rexak-agent/src/agent_workbench/tools/browser.py:565) | 浏览器/身份 | 在输入框中填写内容（可选回车提交）。 | 4 | 190 |
| [browser_press](C:/xjs/rexak-agent/src/agent_workbench/tools/browser.py:594) | 浏览器/身份 | 按键。 | 3 | 156 |
| [browser_screenshot](C:/xjs/rexak-agent/src/agent_workbench/tools/browser.py:617) | 浏览器/身份 | 截屏并落成工件。 | 2 | 124 |
| [browser_download](C:/xjs/rexak-agent/src/agent_workbench/tools/browser.py:638) | 浏览器/身份 | 点击一个会触发下载的元素，并把文件落成工件。 | 2 | 173 |
| [read_artifact](C:/xjs/rexak-agent/src/agent_workbench/tools/evidence.py:65) | 历史/工件 | 读取一个工件的**脱敏可读视图**（原始字节保持不变）。 | 3 | 309 |
| [search_evidence](C:/xjs/rexak-agent/src/agent_workbench/tools/evidence.py:158) | 历史/工件 | 检索本会话已采集的工件清单（不返回正文，只返回引用与摘要）。 | 3 | 259 |
| [search_history](C:/xjs/rexak-agent/src/agent_workbench/tools/history.py:472) | 历史/工件 | 检索当前会话历史，空关键词可分页列目录。 | 5 | 357 |
| [get_job](C:/xjs/rexak-agent/src/agent_workbench/tools/jobs.py:213) | Job/资源管理 | 查询一个后台任务/执行资源的状态（**不做密集轮询**；有事件会通知你）。 | 1 | 180 |
| [read_job_output](C:/xjs/rexak-agent/src/agent_workbench/tools/jobs.py:304) | Job/资源管理 | **增量**读取后台任务/资源的输出。 | 4 | 311 |
| [cancel_job](C:/xjs/rexak-agent/src/agent_workbench/tools/jobs.py:397) | Job/资源管理 | 取消一个后台任务/关闭一个终端（幂等；使用持久操作身份）。 | 2 | 273 |
| [export_execution_output](C:/xjs/rexak-agent/src/agent_workbench/tools/jobs.py:557) | Job/资源管理 | 将原始输出的一个区间保存为不可变证据工件（含非法 UTF-8 字节）。 | 4 | 234 |
| [list_jobs](C:/xjs/rexak-agent/src/agent_workbench/tools/execution_resources.py:95) | Job/资源管理 | 列出**当前会话**的执行资源（跨 run 续用；分页）。 | 3 | 216 |
| [wait_for_resources](C:/xjs/rexak-agent/src/agent_workbench/tools/execution_resources.py:215) | Job/资源管理 | 按**指定条件**等待资源/事件（默认任一匹配即可继续；明确要求汇总才用 all）。 | 4 | 472 |
| [set_execution_duty](C:/xjs/rexak-agent/src/agent_workbench/tools/execution_resources.py:389) | Job/资源管理 | 建立**值班委托**：明确要求持续处理时使用（阶段结束后自动处理匹配事件）。 | 5 | 489 |
| [list_execution_duties](C:/xjs/rexak-agent/src/agent_workbench/tools/execution_resources.py:462) | Job/资源管理 | 列出当前会话的值班委托（含已取消的历史，便于审计）。 | 0 | 69 |
| [cancel_execution_duty](C:/xjs/rexak-agent/src/agent_workbench/tools/execution_resources.py:492) | Job/资源管理 | 取消值班委托：递增 revision，旧排队唤醒失效。 | 2 | 198 |
| [run_command](C:/xjs/rexak-agent/src/agent_workbench/tools/commands.py:286) | 命令/脚本/终端 | 在执行岛运行一条命令（独立命令；需要连续输入请用 shell_open 持久终端）。 | 11 | 770 |
| [run_script](C:/xjs/rexak-agent/src/agent_workbench/tools/commands.py:351) | 命令/脚本/终端 | 运行脚本（code 内联或工作区内的 path 快照），参数经 stdin JSON 传递。 | 12 | 541 |
| [start_monitor](C:/xjs/rexak-agent/src/agent_workbench/tools/commands.py:415) | 命令/脚本/终端 | 启动长期监视任务：默认后台，`watch` 命中/退出/失败产生事件。 | 8 | 537 |
| [shell_open](C:/xjs/rexak-agent/src/agent_workbench/tools/terminals.py:187) | 命令/脚本/终端 | 打开一个**持久终端**（PTY）；需要连续输入、目录/环境延续时使用。 | 12 | 773 |
| [shell_send](C:/xjs/rexak-agent/src/agent_workbench/tools/terminals.py:267) | 命令/脚本/终端 | 向持久终端发送输入。构造顺序固定：text -> submit 回车 -> keys -> hex -> paste。 | 10 | 708 |
| [shell_read](C:/xjs/rexak-agent/src/agent_workbench/tools/terminals.py:334) | 命令/脚本/终端 | 读取终端输出流或屏幕快照（有界；读操作不产生副作用）。 | 5 | 308 |
| [shell_resize](C:/xjs/rexak-agent/src/agent_workbench/tools/terminals.py:386) | 命令/脚本/终端 | 调整终端窗口尺寸（原子调整 PTY 与终端模拟器，并记录操作）。 | 3 | 110 |
| [shell_list](C:/xjs/rexak-agent/src/agent_workbench/tools/terminals.py:415) | 命令/脚本/终端 | 列出当前会话的终端（分页）：包含交互是否仍可用与状态。 | 2 | 136 |
| [shell_close](C:/xjs/rexak-agent/src/agent_workbench/tools/terminals.py:458) | 命令/脚本/终端 | 关闭终端：正常终止并必要时升级；保留日志与回执；重复调用不再产生副作用。 | 2 | 221 |
| [get_execution_environment](C:/xjs/rexak-agent/src/agent_workbench/tools/execution_resources.py:368) | 环境信息 | 读取执行岛环境能力（Linux/Python/shell、解释器、程序、代理/CA 是否配置）。 | 0 | 184 |
| [list_execution_templates](C:/xjs/rexak-agent/src/agent_workbench/tools/execution_resources.py:602) | 执行模板 | 列出当前会话的执行模板（命令/脚本）与最新版本号。 | 0 | 68 |
| [get_execution_template](C:/xjs/rexak-agent/src/agent_workbench/tools/execution_resources.py:625) | 执行模板 | 读取模板某个版本的定义（不可变；省略 revision 取最新）。 | 2 | 108 |
| [register_execution_template](C:/xjs/rexak-agent/src/agent_workbench/tools/execution_resources.py:652) | 执行模板 | 注册/更新执行模板：**只创建新版本**，不直接执行。 | 8 | 538 |
| [run_execution_template](C:/xjs/rexak-agent/src/agent_workbench/tools/execution_resources.py:756) | 执行模板 | 运行模板的**指定版本**（operation digest 包含模板哈希与参数）。 | 5 | 294 |
| [update_plan](C:/xjs/rexak-agent/src/agent_workbench/tools/task.py:57) | 动态计划 | 可选地局部更新工作计划或当前调查方向，不是工具执行的前提。 | 4 | 666 |
| [record_lead](C:/xjs/rexak-agent/src/agent_workbench/tools/task.py:96) | 漏洞/领域记录 | 可选地保存或更新调查假设，无需为每次工具调用登记线索。 | 9 | 484 |
| [record_observation](C:/xjs/rexak-agent/src/agent_workbench/tools/task.py:453) | 观察记录 | 可选记录关键观察和资产来源；无需重复登记每次工具结果。 | 7 | 573 |
| [propose_finding](C:/xjs/rexak-agent/src/agent_workbench/tools/task.py:641) | 漏洞/领域记录 | 提出一条**候选发现**（candidate）。 | 8 | 676 |
| [search_methods](C:/xjs/rexak-agent/src/agent_workbench/tools/knowledge.py:50) | 方法/跨任务记忆 | 列出或加载**版本化方法资料**。 | 1 | 203 |
| [search_memory](C:/xjs/rexak-agent/src/agent_workbench/tools/knowledge.py:95) | 方法/跨任务记忆 | 检索**本项目**的跨任务经验。 | 4 | 372 |
| [propose_memory](C:/xjs/rexak-agent/src/agent_workbench/tools/knowledge.py:165) | 方法/跨任务记忆 | 提交一条**候选**跨任务经验。 | 7 | 598 |
| [record_memory_usage](C:/xjs/rexak-agent/src/agent_workbench/tools/knowledge.py:261) | 方法/跨任务记忆 | 记录一次实际经验使用反馈，重放不累加成功次数、不自动提升经验。 | 4 | 270 |

### 5.2 开销前10项

| 工具 | 估算总量 | 移除description的边际减少 | parameters对象单独估算 | 来源分析 |
| --- | --- | --- | --- | --- |
| http_request | 1327 | 914 | 391 | 长描述含请求体模式、重定向/身份/TLS说明；16个参数、多可选JSON字符串 |
| shell_open | 773 | 454 | 297 | 启动交互终端参数及资源/等待解释；12参数 |
| run_command | 770 | 483 | 265 | shell/argv/后台/输出策略通用解释；11参数 |
| shell_send | 708 | 453 | 233 | 终端写入、等待/游标交互说明；10参数 |
| propose_finding | 676 | 456 | 196 | 候选/证据/影响说明与8参数 |
| update_plan | 666 | 281 | 363 | 仅4顶层参数，但steps内嵌PlanStepPatch、5状态枚举、长度约束及anyOf/null |
| propose_memory | 598 | 386 | 189 | 候选经验与适用/失效条件、7参数 |
| record_observation | 573 | 373 | 175 | 观察与源证据说明、7参数 |
| run_script | 541 | 235 | 284 | code/path/language等12参数与脚本输入约束 |
| register_execution_template | 538 | 304 | 206 | 模板定义及版本用途、8参数 |

COMPUTED：前10合计 7170 个估算单位。description边际为E(完整Schema)-E(去description字段的Schema)，parameters为自身独立序列化估算，因键名/结构/取整而非互斥可加成本；不能据此分摊供应商账单。命令/脚本/终端等反复携带cwd/env/timeout/wait/output策略的说明；多个领域工具重复候选/证据规则，部分是必要语义而非无效文本的证明。[context_budget.py:47](C:/xjs/rexak-agent/src/agent_workbench/models/context_budget.py:47)

### 5.3 选择性暴露与内部对象

CODE_CONFIRMED：ToolSelection已有http/browser/files/evidence/jobs/task/knowledge/skills/verification/command/terminals/environment/templates开关；completion兼容字段永不注册退役结束工具。默认skills/verification关闭；command/pty/templates按Executor声明、trusted模式及具体能力裁剪，缺能力不退回控制端执行。新runtime装配后，CB每轮完整发送其request.tools，没有基于当前任务阶段的逐轮Schema缩减。工具描述中的“按能力提供入口”不是已有语义工具搜索。没有注册search_tools/discover_tools；search_methods/执行模板目录是内容/模板发现，不是动态加载新工具Schema。[registry.py:187](C:/xjs/rexak-agent/src/agent_workbench/tools/registry.py:187)；[registry.py:128](C:/xjs/rexak-agent/src/agent_workbench/tools/registry.py:128)；[context_builder.py:40](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_builder.py:40)

按权限过滤需要分清：能力不足可以不注册；Scope和身份授权主要在工具/派发时校验，未见按目标URL逐个筛Schema的自动策略。ToolDispatch还复核控制状态/运行所有权/禁用原因，这些是执行拦截，不是模型可见工具清单自动随权限变化。内部assemble_basic_context、persist_history、apply_plan_update、revision投影、request_payload、ExecutorClient管理方法不是独立模型工具；旧propose_completion/WorkAssessment/StageReport工具也不在此53集合。[tool_dispatch.py:96](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/tool_dispatch.py:96)；[registry.py:128](C:/xjs/rexak-agent/src/agent_workbench/tools/registry.py:128)

模型不必理解账本底层字段即可发HTTP/脚本并自然报告；但证据读取/保存常规流程确实暴露artifact_id/job_id，异步等待/不确定恢复需要get_job、输出游标与资源ID。Operation作为真实来源ID保留，多数不用模型自行填写；record_observation显式来源与证据冲突时会验证。不能把自然结束不需evidence_refs误写成所有工具都隐藏了Job/Artifact对象。

## 6. 多阶段任务的现有能力边界

| 问题 | 当前代码支持与限制 | 证据边界 |
| --- | --- | --- |
| 不同目标地址访问 | Scope可有多条host/scheme/port规则；instruction模式从用户明确URL/IP解析host并允许其协议/端口。已授权且Executor可达时工具可请求不同目标 | CODE_CONFIRMED；当前无真实跨主机链路验收 |
| 发现新资产自动扩范围 | 不会；sync_instruction_scope只读取用户目标/消息/恢复指令，明确不扫events或工具工件 | CODE_CONFIRMED；Asset记录≠授权规则 |
| 复用URL/端口/观察 | 同Session历史/工件可读，Lead/Finding能带来源；Asset表含host/port/path/method/query_keys/identity_refs，但无注册的直接资产详情读工具 | CODE_CONFIRMED；自动资产全量找回不能宣称已有 |
| 凭据引用/身份 | 项目身份可列ID/角色/可用性；browser_login通过服务端secret_ref使用现有身份，HTTP/browser按identity隔离；模型无需拿明文 | 发现凭据自动登记为身份/自动跨服务复用不是由这些入口保证；NOT_EXERCISED |
| 多阶段连通性工具 | HTTP/browser、命令脚本/PTY/监视、环境发现、当前Session执行模板、显式target_mappings均存在 | 没有注册专用pivot/tunnel/路由或自动网络拓扑修复工具；通用命令存在不等于完成该能力验证 |
| 能发现但不能访问 | 授权外新主机被拒绝；localhost属于Executor，instruction模式缺映射会TargetMappingRequired；目标网络从Executor不可达时不能靠发现结果使它可达 | CODE_CONFIRMED接口边界；不运行任何连通性探测 |
| 真实多阶段效果证据 | 前份报告验证短单目标闭环，不是跨服务/跨主机链 | NOT_EXERCISED；没有新构造或重跑记录 |

[scope.py:115](C:/xjs/rexak-agent/src/agent_workbench/domain/scope.py:115)；[instruction_scope.py:70](C:/xjs/rexak-agent/src/agent_workbench/domain/instruction_scope.py:70)；[browser.py:360](C:/xjs/rexak-agent/src/agent_workbench/tools/browser.py:360)；[execution_resources.py:603](C:/xjs/rexak-agent/src/agent_workbench/tools/execution_resources.py:603)

默认工作目录与history的Session隔离不等于通用命令的文件系统沙箱：trusted命令运行能力没有由这些目录查询自动限制到只读本Session资料。这里仅指出隔离层次，未使用该能力读取其他任务资料。不得把项目记忆、项目身份或通用执行能力当作盲测跨Session答案隔离已经验证。

## 7. 当前仍然缺少的关键实验数据

- NOT_AVAILABLE：历史完整供应商请求/Schema正文、当下进程实际请求工具全集、真实按组件tokenizer数据与账单。当前17059是可复算估算，不是历史请求重放。
- NOT_EXERCISED：接近阈值时scope/工作目录/恢复反馈对压缩触发与最终预算的共同影响，超限保留原消息/阻止发送分支。
- NOT_EXERCISED：多轮滚动摘要后从来源链找回特定ToolMessage、事实/条件/原件完整性，以及二进制工件读回与缺索引情形。
- NOT_EXERCISED：20步计划扩展、状态变更、Focus切换、版本冲突、同批计划与执行关联、跨步骤结果复用的真实模型行为。
- NOT_EXERCISED：多主机授权变更、认证态和凭据引用跨服务复用、Executor到目标网络不可达时的长程恢复。
- NOT_AVAILABLE：各可调用跨任务记忆/项目身份入口在盲测任务中的完整访问策略与真实调用样本；存在代码路径不等于已发生泄漏。

本轮未修改任何提示、工具描述或运行配置；未向模型提供靶场答案。

### 源码位置与读取一致性

以下位置来自本次读取。Schema表逐个从注册对象转换，旧工具只因源码存在不会被计入。

| 主题 | 文件/入口 | 读取SHA-256 |
| --- | --- | --- |
| cb | [context_builder.py:40](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_builder.py:40) | 06c834729ce5917d18a6a6d70ba1a42d38bfc9001e3973c484ace3b8fa92d31b |
| block | [context_builder.py:271](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_builder.py:271) | 06c834729ce5917d18a6a6d70ba1a42d38bfc9001e3973c484ace3b8fa92d31b |
| trim | [context_builder.py:242](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_builder.py:242) | 06c834729ce5917d18a6a6d70ba1a42d38bfc9001e3973c484ace3b8fa92d31b |
| wm | [working_context.py:12](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/working_context.py:12) | c39724cfe69a857ac609b8552f637123011c2749df245e936c5f3017f49b7e96 |
| basic | [working_context.py:628](C:/xjs/rexak-agent/src/agent_workbench/agent/working_context.py:628) | 9856266e7c6261d7b98b7eb9e0b6272940e912beef13d9476d743c8e0d16e5a1 |
| sources | [context_sources.py:18](C:/xjs/rexak-agent/src/agent_workbench/agent/context_sources.py:18) | 93f7377b512b988635b25a98a432e3251c346678b1201244210079edaeb5d1af |
| persist | [context_sources.py:38](C:/xjs/rexak-agent/src/agent_workbench/agent/context_sources.py:38) | 93f7377b512b988635b25a98a432e3251c346678b1201244210079edaeb5d1af |
| state | [state.py:193](C:/xjs/rexak-agent/src/agent_workbench/agent/state.py:193) | f59f7a540f8cf058d2c7e403bc0b580f3a8361e171aab455f2650613fd258a8a |
| sumstate | [state.py:123](C:/xjs/rexak-agent/src/agent_workbench/agent/state.py:123) | f59f7a540f8cf058d2c7e403bc0b580f3a8361e171aab455f2650613fd258a8a |
| sum | [compaction.py:88](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/compaction.py:88) | 31a03f566254b28c9c49937696e2357d93ee97ed1a6f1ac204f74479e8315572 |
| sumestimate | [compaction.py:76](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/compaction.py:76) | 31a03f566254b28c9c49937696e2357d93ee97ed1a6f1ac204f74479e8315572 |
| sumcall | [compaction.py:266](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/compaction.py:266) | 31a03f566254b28c9c49937696e2357d93ee97ed1a6f1ac204f74479e8315572 |
| sumconfig | [compaction.py:470](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/compaction.py:470) | 31a03f566254b28c9c49937696e2357d93ee97ed1a6f1ac204f74479e8315572 |
| hist | [history.py:241](C:/xjs/rexak-agent/src/agent_workbench/tools/history.py:241) | 152ff91a1c7e9c74162df9cd3ffc92191ef1ca9f815a2b8f36536b8cb8c0d9d2 |
| detail | [history.py:107](C:/xjs/rexak-agent/src/agent_workbench/tools/history.py:107) | 152ff91a1c7e9c74162df9cd3ffc92191ef1ca9f815a2b8f36536b8cb8c0d9d2 |
| search | [history.py:473](C:/xjs/rexak-agent/src/agent_workbench/tools/history.py:473) | 152ff91a1c7e9c74162df9cd3ffc92191ef1ca9f815a2b8f36536b8cb8c0d9d2 |
| read | [evidence.py:66](C:/xjs/rexak-agent/src/agent_workbench/tools/evidence.py:66) | 1523cbf63da042511389fa5acfc52831e906653ef12d25e21a0b0e4dcc3ceb51 |
| load | [evidence.py:50](C:/xjs/rexak-agent/src/agent_workbench/tools/evidence.py:50) | 1523cbf63da042511389fa5acfc52831e906653ef12d25e21a0b0e4dcc3ceb51 |
| evidence | [evidence.py:159](C:/xjs/rexak-agent/src/agent_workbench/tools/evidence.py:159) | 1523cbf63da042511389fa5acfc52831e906653ef12d25e21a0b0e4dcc3ceb51 |
| registry | [registry.py:187](C:/xjs/rexak-agent/src/agent_workbench/tools/registry.py:187) | fe40c5a9c650f56451989f86181cd78156ddfe65a56790d688642e20d277f58d |
| select | [registry.py:128](C:/xjs/rexak-agent/src/agent_workbench/tools/registry.py:128) | fe40c5a9c650f56451989f86181cd78156ddfe65a56790d688642e20d277f58d |
| factory | [factory.py:118](C:/xjs/rexak-agent/src/agent_workbench/agent/factory.py:118) | 0f2775302876eff4b584cdbc6581fa1c8815c60019ed3a78fe2aff1fea29ceb3 |
| budget | [context_budget.py:51](C:/xjs/rexak-agent/src/agent_workbench/models/context_budget.py:51) | e3894351e7d1ae93a54b3c4eb66050a3303693e6313332323e72eb0dcfd225f8 |
| estimate | [context_budget.py:47](C:/xjs/rexak-agent/src/agent_workbench/models/context_budget.py:47) | e3894351e7d1ae93a54b3c4eb66050a3303693e6313332323e72eb0dcfd225f8 |
| payload | [provider.py:190](C:/xjs/rexak-agent/src/agent_workbench/models/provider.py:190) | 2b8880459ccdc3ad643561829744b47573089c3495f22d112c3a070a8c9fbda4 |
| invocation | [invocation.py:488](C:/xjs/rexak-agent/src/agent_workbench/models/invocation.py:488) | 11ba592bbb420ea9fde043530ca66dd69977cddebc17d7ee63e7cbeb3ee6d212 |
| task | [task.py:58](C:/xjs/rexak-agent/src/agent_workbench/tools/task.py:58) | c3413c523c289b03847c48a665f872b1d8e1d2d5669079a48375bac9814526ec |
| plan | [planning.py:51](C:/xjs/rexak-agent/src/agent_workbench/tools/planning.py:51) | 972282831a799a3ee590597923478bd3564d0c094af0c6a7ca1355b02875c33d |
| normalize | [planning.py:20](C:/xjs/rexak-agent/src/agent_workbench/tools/planning.py:20) | 972282831a799a3ee590597923478bd3564d0c094af0c6a7ca1355b02875c33d |
| patch | [plan.py:10](C:/xjs/rexak-agent/src/agent_workbench/contracts/plan.py:10) | adfc1ae548039b744bcb555187dd73556e66f2cf258393fd1d8f5a6b091bfd5e |
| focus | [focus.py:50](C:/xjs/rexak-agent/src/agent_workbench/agent/focus.py:50) | 8766d844025c92d2c974bb9f63f4e052b9292b5722ba1ef46a3cc3a30478959b |
| execution | [execution_context.py:29](C:/xjs/rexak-agent/src/agent_workbench/tools/execution_context.py:29) | 18ae43ada2ba62300d3eef1624ba7812342023e5ed2398047779ccf126b98956 |
| origin | [task.py:1078](C:/xjs/rexak-agent/src/agent_workbench/tools/task.py:1078) | c3413c523c289b03847c48a665f872b1d8e1d2d5669079a48375bac9814526ec |
| revision | [plan_revisions.py:18](C:/xjs/rexak-agent/src/agent_workbench/tools/plan_revisions.py:18) | 6f731a9e5899075ba3d03edc409f9fab111ad7fbe8329372483d84439222d02f |
| project | [plan_revisions.py:31](C:/xjs/rexak-agent/src/agent_workbench/tools/plan_revisions.py:31) | 6f731a9e5899075ba3d03edc409f9fab111ad7fbe8329372483d84439222d02f |
| dispatch | [tool_dispatch.py:96](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/tool_dispatch.py:96) | 91e4f7a91e2785e7bf3c92a20b0efd4436d2a702740cb8365ddad1d290e9cbbd |
| memory | [knowledge.py:96](C:/xjs/rexak-agent/src/agent_workbench/tools/knowledge.py:96) | e78824c7a11fc9d35e6c912e2f20042416641a57f293570f10c4584359eb29b1 |
| store | [store.py:259](C:/xjs/rexak-agent/src/agent_workbench/memory/store.py:259) | bda5d2ff7528eef812358c1bc30f17e69efef81a4372571c67e782010f225df2 |
| methods | [store.py:287](C:/xjs/rexak-agent/src/agent_workbench/memory/store.py:287) | bda5d2ff7528eef812358c1bc30f17e69efef81a4372571c67e782010f225df2 |
| scope | [scope.py:115](C:/xjs/rexak-agent/src/agent_workbench/domain/scope.py:115) | ab606745fd874ac5501877d9ee71ee6678a7adb30180b86b64f210a036e0fd32 |
| instruction | [instruction_scope.py:70](C:/xjs/rexak-agent/src/agent_workbench/domain/instruction_scope.py:70) | 268394a275277337fdf047380eb4fc533940bfef2f19ca347a6dda22ae176a87 |
| identity | [browser.py:360](C:/xjs/rexak-agent/src/agent_workbench/tools/browser.py:360) | 9e11a80be7232a47e6c7f9bd3fcbd31a69f1230043a90db8001c18371a8be8ee |
| templates | [execution_resources.py:603](C:/xjs/rexak-agent/src/agent_workbench/tools/execution_resources.py:603) | ac03298d63d582f65d73ccb26599ff174dd749fd48e7883c3246b7f9b05ba21e |

### 最后五个问题

1. **重要信息图可能与谁职责重叠？** CODE_CONFIRMED：Asset入口/身份引用、Observation观察与Artifact来源、Lead假设/条件、Finding条件和LeadWeaknessLink关系、work_summary.key_findings/next_steps及basic只读目录；Operation/Job是执行来源而非可被图猜测替代的事实。此处只列已有职责，不设计新节点/关系。
2. **分层记忆可复用什么？** 可见脱敏消息归档、Artifact存储与hash/分页读取、摘要版本和previous_source链、Context Manifest消息ID/hash、Session内关键词/按ID检索和计划修订工件；这些接口存在，不等于长期保真已经实测。
3. **主要重复注入来自哪里？** 目标HumanMessage与System投影、摘要消息与结构化摘要块、ToolMessage与领域目录/检索结果、计划回执与当前计划、历史Job状态与当前pending提示；不同时间和用途需区分，不能一概认定无效。
4. **规划与执行仍耦合吗？** 有：Focus/步骤/plan_revision作为派发快照关联元数据，同批更新标原快照；没有：必须预建计划、按计划授权、完成全部步骤才能结束。无Focus时association=exploration。
5. **53工具固定成本主要在哪里，能选择性暴露吗？** 当前默认全集E=17059，前几位http_request、shell_open、run_command、shell_send、propose_finding、update_plan，长描述和参数/嵌套Schema共同贡献；已有ToolSelection与真实能力裁剪，没有现成按每轮研究方向动态加载/搜索工具的生产机制。历史与当前进程实际wire工具全文未恢复。
