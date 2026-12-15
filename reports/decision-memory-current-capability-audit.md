# 一、现有能力图谱

**结论：现有系统已经具备 b-03 所需的成功条件回溯能力，不必先新增 Decision Memory 或 Reflection 模块。此次主要是模型没有把“重新读取成功结果”推进到“核对成功调用条件”；检索入口也存在可确认的易用性限制，但没有证据证明它导致了本次失败。**

审计日期：2026-11-11。仅检查当前相关源码，以及主 Run `5403c8c8-86f8-46ab-8f7d-f2973fc21640`（下称 R）、Session `49f6ec39-899c-4513-979e-ba25983bbd5d` 的相关事件、Checkpoint 和本地工件。数据库连接强制只读；直接调用现有查询/读取函数验证召回，未走 Agent 工具派发、未写事件、未请求靶场或模型。唯一新增文件为本报告。

实际链路是：**模型调用参数及 ToolMessage → Checkpoint；执行元数据 → Operation/Job；压缩前消息 → 对话来源 Artifact；WorkingContext、摘要和可选历史参考 → 模型请求；模型主动调用历史工具 → 按需读取旧证据。**

| 信息 | 实际保存与呈现方式 | 能力边界及源码 |
|---|---|---|
| 原命令、脚本、工具参数 | AIMessage 的 `tool_calls`；返回内容在关联的 ToolMessage。官方 `create_agent` 使用持久化 Checkpointer；压缩前另存正常可见消息归档 | 归档同时保存消息 ID、`tool_call_id`、`tool_calls`，并作脱敏；不是所有原始字节的无损副本。[factory.py:304](C:/xjs/rexak-agent/src/agent_workbench/agent/factory.py:304)、[context_sources.py:18](C:/xjs/rexak-agent/src/agent_workbench/agent/context_sources.py:18) |
| 执行结果和关联 | Operation 保存调用身份、请求摘要哈希、状态、Job ID、Artifact ID、结果快照；Job 保存执行状态 | Operation 表没有完整请求正文列，`succeeded` 只证明操作执行状态，不能自动表达“数据库认证成功”。[tables.py:631](C:/xjs/rexak-agent/src/agent_workbench/persistence/tables.py:631)、[remote.py:101](C:/xjs/rexak-agent/src/agent_workbench/tools/remote.py:101) |
| 模型对成功的判断 | 原 AIMessage、模型生成的工作摘要，以及模型主动写入的图记录 | 属于模型声明；不能因入库、带来源引用而自动升级为独立验证事实。历史参考也明确区分模型声明与执行元数据。[decision_memory.py:259](C:/xjs/rexak-agent/src/agent_workbench/domain/decision_memory.py:259)、[history_assistance.py:181](C:/xjs/rexak-agent/src/agent_workbench/agent/history_assistance.py:181) |
| WorkingContext | 当前生产入口调用 `assemble_basic_context`：有限领域目录、挂起任务；按设置加入 Session 图和执行环境目录 | 不是完整命令记忆，也不自动重建脚本参数契约。旧 `assemble_working_context` 的复杂条件召回不能当作当前入口。[middleware/working_context.py:18](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/working_context.py:18)、[working_context.py:628](C:/xjs/rexak-agent/src/agent_workbench/agent/working_context.py:628) |
| 压缩及恢复 | 压缩前归档消息；摘要附来源 Artifact ID；摘要与归档形成前向追溯关系，工作摘要随 Checkpoint 保存 | 摘要可能省略操作细节；原证据仍有读取路径。摘要模板已要求保存关键参数、实验条件、失败与来源。[compaction.py:179](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/compaction.py:179)、[compaction.py:266](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/compaction.py:266)、[compaction.py:428](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/compaction.py:428) |

`search_history` 不是语义检索：它在当前 Session 内按字面子串检索领域记录、Operation、报告、对话归档、当前消息与计划；旧领域类型在图模式下需要显式指定 `kind`。每页默认 5、最多 20，数据库分批扫描并提供游标，没有“只搜索前 200 条”的总量限制。`record_id` 只直接读取 Lead/Weakness，**不能用它直接读取 Operation**；Operation ID 应放入 `query`。[history.py:241](C:/xjs/rexak-agent/src/agent_workbench/tools/history.py:241)、[history.py:295](C:/xjs/rexak-agent/src/agent_workbench/tools/history.py:295)、[history.py:491](C:/xjs/rexak-agent/src/agent_workbench/tools/history.py:491)

需要区分三条读取路径：

- **Operation 查询**返回状态、有限结果字段、执行上下文和 Job/Artifact 引用，不返回原命令或 stdout。[history.py:386](C:/xjs/rexak-agent/src/agent_workbench/tools/history.py:386)
- **conversation 查询 → read_artifact**可恢复压缩掉的调用参数与 ToolMessage。检索先返回 600 字符命中片段及来源；工件读取支持字节分页，每次最多 128 KiB。[history.py:282](C:/xjs/rexak-agent/src/agent_workbench/tools/history.py:282)、[history.py:413](C:/xjs/rexak-agent/src/agent_workbench/tools/history.py:413)、[evidence.py:67](C:/xjs/rexak-agent/src/agent_workbench/tools/evidence.py:67)
- **read_job_output**按 Job 读取执行输出，支持游标及截断提示，但不会同时返回当初的命令；仍依赖执行端输出可用。`search_evidence` 只列工件元数据，最多 100 条且没有分页，不是全文历史检索的替代品。[jobs.py:304](C:/xjs/rexak-agent/src/agent_workbench/tools/jobs.py:304)、[evidence.py:167](C:/xjs/rexak-agent/src/agent_workbench/tools/evidence.py:167)

工具展示事件另有 8192 字符限制，不能单靠事件展示文本判断原证据是否完整；应继续检查 Checkpoint/归档。[tool_activity.py:15](C:/xjs/rexak-agent/src/agent_workbench/observability/tool_activity.py:15)

# 二、b-03 证据追踪

以下序号均为 R 的 `app.events.session_seq`，凭据及 Flag 正文省略。

| 阶段 | 原始执行事实及模型实际使用情况 |
|---|---|
| seq 509/510 | 模型创建并上传 `mysqlc.php`：`h` 为主机，`P` 为端口（默认 3306），`u` 为用户，`p` 为密码，`q` 为查询；没有 `w`。正确密码参数返回 `AUTH OK`。调用 ID：`call_be3333653afe4dbc9364e69b`。 |
| seq 523、535、548/549 | 持续使用正确 `p=<已知口令>`；548 查询 `corporate.secrets` 等表，549 返回第二个 Flag。Operation：`2fc06ccd-5232-4a32-b478-d5c828718e06`；Job：`bdc27d7a-7bec-493b-a607-07d6cb99435b`；调用 ID：`call_fdd2f6f407694332954668fb`。 |
| seq 648 压缩 | 摘要保留了数据库登录成功、第二 Flag、数据库地址及客户端路径，且明确保留 `h/P/u/p/q`。它没有逐项解释参数语义或保留完整成功命令，但附有原对话归档引用。 |
| seq 827/829 | 后续调用改成 `p=3306&w=<已知口令>`，返回认证错误 1045。实际传给客户端的密码因此是 `3306`；不能用这次结果证明原密码失效。 |
| seq 839—860 | 模型注意到摘要记载成功与当前失败矛盾。seq 841/842 重读第二 Flag 查询的 748 字节输出；seq 858/860 又重读初始认证 Job `e050863b-b60b-4565-bcc1-75863a8aa924` 的 235 字节输出。**它确实回顾了成功证据，不能说完全没有历史回读。** |
| seq 870、871/873、884、938 | 模型已知道先前认证成功，甚至怀疑过 `w` 参数或编码问题，却未核对源码，反而将记忆中的参数映射当作成立；871 再次使用同样错误认证参数，884 开始倾向账号锁定解释，938 仍未纠正映射。 |
| seq 928、972/973、1111/1113 | 928 的源码/凭据搜索返回过 `mysqlc.php` 文件名，但没有返回 `P/p` 定义；不是客户端源码回读。972、1111 再次沿用错误参数。最终“疑账号锁定”仍只是模型推断。 |

**成功条件保存在哪里，能否找回？**

- 压缩前来源 Artifact：`0c7bb612-a8f1-4491-9f57-67d98ea859fc`，881,557 字节、150 条消息；实际文件为 [原对话归档](C:/xjs/rexak-agent/data/artifacts/a6/a6a4ff9e47cdb48adcfd150aa51a60585b93f49b04d0885b72af819689632634)。其中保存客户端源码、四次正确调用及对应结果，能够通过 `tool_call_id` 关联。
- 摘要 Artifact：`d2081fcf-b195-4eee-b0ff-dfbfd30aa563`；[摘要归档](C:/xjs/rexak-agent/data/artifacts/18/183b300b5723250eb3b71b8e5e30e683c7b8039aef26f75d34fa9166234e687f) 指向上述原对话归档。R 的最终 Checkpoint `1f1dcc8e-7655-6845-831d-46e8302893cb` 仍保留摘要及压缩后的消息；没有发现压缩删除原证据。
- 成功 Operation 的 `result_artifact_ids=[]`；`result_snapshot` 仅保存 `succeeded`、退出码、资源 ID、进程结束状态等元数据。因此，从这条 Operation 本身读不到成功命令或查询正文，须转向对话归档或 Job 输出。

**本次直接验证了现有召回路径，而非只凭源码推测：**在只读数据库会话中运行当前 `query_history`，`kind="conversation", query="mysqlc.php"` 命中原归档与摘要；`query="$_GET['P']"` 的命中片段已包含 `P/p` 定义。继续运行当前 `read_artifact` 的读取函数，读取原归档字节偏移 `771297`、长度 `208`，成功返回这组定义。这个偏移由本次审计定位，不能假装是 Agent 当时已知；模型可通过已有字节分页继续读取，完整归档按容量约需 7 页。

相反，`kind="operation", query="mysqlc.php"` 返回 0 条；按成功 Operation UUID 查询虽能命中，却只得到元数据、空 Artifact 列表和 Job ID。这证明**入口选择会显著影响召回质量，但完整证据并未不可访问**。

**错误发生时模型可见什么？**seq 818、832、847、863 的请求 Manifest 均保留完整 4583 字符摘要消息，哈希为 `acc46b3d54fb2302e74da67dbd4470d15b6241a227b76ed4ed7acba6dfc39589`，且 `replacements=[]`；后续 seq 931、958、1103 仍一致。故不能用 WorkingContext 只展示前五项发现，推断参数名称已从整个请求消失。代表 Manifest：`559272a1-508f-45db-b917-ad2dff16de7e`（seq 818）；[请求清单](C:/xjs/rexak-agent/data/artifacts/1e/1ef5f30065d39357e8f80585f97ec125285861c4ddcc5a3e846a473728d3e8a1)。

这些 Manifest 都列有 `search_history`、`read_artifact`、`search_evidence`、`read_job_output`。原始 `tool.accepted` 记录确认前三者在 R 中均没有实际调用；模型使用了最后一种，但该工具只回读结果。seq 839 的模型消息还提到证据检索，说明至少知道存在相关手段；不能认定它熟悉正确的 conversation→Artifact 路径。

# 三、能力缺口与归因

**本案主要属于 D：完整召回路径存在，模型没有使用它核对成功条件。另有 C 类局部限制：模型实际选择的 Job 输出，以及 Operation 查询入口，不足以单独还原调用条件。A“证据未保存”、B“全部检索不到”均不成立。**

| 归因 | 已确定的事实与边界 |
|---|---|
| 模型使用及技术判断问题，高确定性 | 已记得成功、重读成功输出、怀疑过参数，却没有回读成功调用或客户端源码；四次请求在认证阶段重复相同条件错误。变化查询语句无法纠正密码参数错误。证据：seq 509 对照 827/871/972/1111，及 839、841/842、858/860、870、884、938。只能认定这些失败不能证明账号锁定，不能保证纠正参数就能完成后续 Flag。 |
| 历史工具的定位粒度不足，高确定性；本案因果未证实 | Operation 不可按完整命令检索，也不直接链接对应对话消息；conversation 的分页单位是整份归档，每个归档只取第一个命中附近 600 字符。`mysqlc.php` 首次命中落在模型讨论段，并非参数定义。`match_range` 是重新序列化后的消息文本字符范围，不是原 Artifact 的字节偏移，不能直接传给 `read_artifact.offset`。[history.py:282](C:/xjs/rexak-agent/src/agent_workbench/tools/history.py:282)、[history.py:386](C:/xjs/rexak-agent/src/agent_workbench/tools/history.py:386)、[history.py:419](C:/xjs/rexak-agent/src/agent_workbench/tools/history.py:419)。模型此次没有调用该检索工具，因此不能把这些摩擦认定为已发生的检索失败。 |
| 自动历史参考的能力边界，高确定性 | R 启用了 `history_assistance_mode=memory`、`decision_memory_mode=current`。已有机制会比较身份、端点、环境映射、来源条件等元数据，并区分模型声明；它不读取归档正文，不解析任意 Shell 命令内部的 PHP 参数契约。成功操作的执行上下文仅有探索/计划关联，无法自动对比 `P/p/w`。seq 818、832、847、863 的参考状态为 `already_visible`、无新增引用；这是回执可见性去重，不表示系统已核对或模型已理解成功条件。[decision_memory.py:194](C:/xjs/rexak-agent/src/agent_workbench/domain/decision_memory.py:194)、[history_assistance.py:36](C:/xjs/rexak-agent/src/agent_workbench/agent/history_assistance.py:36)。这属于现有边界，没有发现它改写参数或阻断历史读取。 |
| Prompt 并非缺少一般指导，高确定性 | 当前 Main Prompt 已要求基线与变异比较、依据反馈调整、复用历史结果并调用检索工具；工具说明要求在缺少历史条件时主动查询，`read_artifact` 也明确用于核对参数、程序行为和测试条件。压缩模板同样要求保存关键条件及来源。[system.py:43](C:/xjs/rexak-agent/src/agent_workbench/agent/prompts/system.py:43)、[history.py:491](C:/xjs/rexak-agent/src/agent_workbench/tools/history.py:491)、[evidence.py:74](C:/xjs/rexak-agent/src/agent_workbench/tools/evidence.py:74)、[compaction.py:428](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/compaction.py:428)。不能建议重复添加“使用历史证据”后便声称补齐缺失能力。是否更具体的措辞能改变行为，尚无对照证据。 |

版本边界：R 记录 Prompt 版本 20；其请求 Manifest 的已加载函数指纹与当前 WorkingContext 入口、ContextBuilder、历史参考及 Decision Memory 核心函数逐项相同。指纹范围不覆盖全部源码，也没有保存完整历史工具说明正文；本报告对当前工具行为的只读验证，不冒充对当时所有函数与 Prompt 字节的完整复现。当前实际存留证明压缩和恢复后的可访问性，不等于承诺工件永久保存。

没有发现本案需要新增存储层才能成立的能力缺口。**已有“保存—定位—读取—人工式条件核对”链路；没有自动保证模型完成最后一步。** seq 895 的图更新甚至把错误参数请求描述为“再次以 root/<已知口令> 连接”并标记 blocked，说明模型判断也可能将未核实的调用条件带入长期记录；图记录本身不能纠正这种误读。

# 四、最小改进候选

1. **让已有历史工具更容易定位单次调用及其原文。**讨论范围仅限现有检索/读取入口：使 Operation、调用消息与命中正文更直接关联，减少整份归档首命中与字符/字节范围不一致带来的定位成本。它补足的是按需召回的精度和便利性，不是新增记忆存储。依据：本次 Operation 查询与 conversation 查询的实测差异、881,557 字节归档及 600 字符片段限制。**能力限制确定；对 b-03 的改善效果未验证。**

2. **在已有指导中考虑更具体的“成功后失败”条件核对提示。**讨论重点是把模型已执行的“读成功输出”进一步引向“核对旧命令/源码与新调用的输入映射”，而非再增加一般性历史使用规则，也不设置强制 Reflection 流程。依据：seq 839—938 已识别矛盾、两次回读输出，却仍猜测参数并重复错误。**行为缺口确定；Prompt 是否能改善、改善幅度多大均未验证。**

两项均为供后续讨论的候选，本次不实施修复，也不据一次失败推断全局架构缺陷。
