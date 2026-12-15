# 双图更新工程修复与同条件对照

日期：2026-10-28，Asia/Shanghai。源码改动已完成；历史数据只读。所有既有测试记录、失败日志、实验目录及原始工件保留。

## 1. 历史失败根因审计

历史34次update_graph中14次被拒绝，41.18%仅作背景。逐条读取完整Checkpoint的实际tool_calls/ToolMessage、context.selected工件及成功图回执before/after，不以旧报告概述代替原始参数。脱敏fixture稳定映射UUID并替换语义正文，保留原Run/Session/事件定位和参数/正文哈希；未改历史记录。

完整14案及manifest：[冻结历史证据目录](C:/xjs/rexak-agent/experiments/graph_update_engineering_fix_20261028/history/snapshot-20261028T070507678035Z)。每案含authoritative_before、failed_call、page_record、latest_visible_get_graph、visible_prior_id_mappings、request_context、source_reference_state、accepted_repair和observed_repair_chain。

历史精确单个update_graph Schema正文未保存，标NOT_AVAILABLE；保存的是整套工具request_tools_sha256、Prompt及loaded runtime。不能用当前Schema追认历史字节。图before来源为不可变成功回执，未用最终图倒推。

| 案例 / 原Run | 事件ID / ToolCall | revision / 图类型 | 直接触发字段与根因 | 修复额外调用 / 首次后续接受 |
|---|---|---|---|---|
| R1-F01 / 83276b22-37a7-4091-b3f8-d99e90248f48 | b2610933-64c5-4217-b493-5d742892ae5f / call_33efb2b89a47444c95a954ce | 1 / information,缺graph | schema_validation；operations[1] | 7（不含成功提交） / call_f74f523eccbb4334aa30b13b |
| R1-F02 / 83276b22-37a7-4091-b3f8-d99e90248f48 | eba508e0-402f-45df-a57b-37af26e5a460 / call_0e57fb5bcce44a3e989e3bc4 | 1 / attack,information | schema_validation；operations[2].add_node.data.Entity.label；operations[2].add_node.data.Entity.entity_refs；operations[2].add_node.data.Entity.summary | 1（不含成功提交） / call_f74f523eccbb4334aa30b13b |
| R1-F03 / 83276b22-37a7-4091-b3f8-d99e90248f48 | 0aa2aa7c-5ce1-45d0-9100-7c8fd5796cbe / call_e9731ff9bd6c449e80ad0be1 | 1 / attack,information | entity_reference_unavailable；operations[3].data.entity_refs[0] | 0（不含成功提交） / call_f74f523eccbb4334aa30b13b |
| R2-F01 / efac80a7-ea35-44e0-969a-22308e4aac23 | d1aa7b9c-4407-4ffb-887e-dbe9cbe7baf9 / call_1b6bdefa397d4571901f1a4d | 0 / attack,information | source_reference_unavailable；operations[1].data.source_refs[0]；operations[3].data.source_refs[1] | 0（不含成功提交） / call_547aa484f94944fca2f2572c |
| R2-F02 / efac80a7-ea35-44e0-969a-22308e4aac23 | b704902f-461b-4861-9a8e-d66f52fa67fa / call_c2e77674b9f44ac194e45374 | 1 / attack | entity_reference_unavailable；operations[0].data.entity_refs[0]；operations[1].data.entity_refs[0]；operations[2].data.from_id | 2（不含成功提交） / call_b15cfe87fe4442ec84323804 |
| R3-F01 / 7a449ccf-d58f-4cd7-9459-3b7be72c68b7 | 147cecc1-078a-4b2a-8685-c561498c9d11 / call_8a827aaf738d4148aec99064 | 2 / attack,information | edge_reference_unavailable；operations[11].data.from_id | 0（不含成功提交） / call_b861de3513c74d98a7daaf05 |
| R3-F02 / 7a449ccf-d58f-4cd7-9459-3b7be72c68b7 | e71071a9-f0f0-4802-b434-c672979639bf / call_faa97a0d62834395acfffc44 | 3 / attack,information | schema_validation；operations[2].add_node.data.Entity.label；operations[2].add_node.data.Entity.entity_refs；operations[2].add_node.data.AttackState.summary | 1（不含成功提交） / call_c9e058d2626c4e9a830f60e6 |
| R3-F03 / 7a449ccf-d58f-4cd7-9459-3b7be72c68b7 | 47564e0c-9d0a-4033-b6aa-f30992d902b3 / call_d6a0b6d6b53e48e0a8c3607e | 3 / attack,information | edge_reference_unavailable；operations[1].data.from_id | 0（不含成功提交） / call_c9e058d2626c4e9a830f60e6 |
| R4-F01 / be9a89df-84a9-4d66-956c-1a2810891399 | 1cf93563-318a-4604-91d9-88761ff80321 / call_3707173b9ea042838cdc34c6 | 1 / information | stale_page_revision；page_id | 6（不含成功提交） / call_cbc4db2d66c848dbb8765d87 |
| R4-F02 / be9a89df-84a9-4d66-956c-1a2810891399 | af4ce74a-844c-4a8a-a22c-0adcd6954cde / call_d038b2f39a034de49f8cfd88 | 1 / attack,information | schema_validation；operations[5].add_node.data.Entity.entity_refs；operations[5].add_node.data.AttackState.summary；operations[5].add_node.data.AttackState.label | 5（不含成功提交） / call_cbc4db2d66c848dbb8765d87 |
| R4-F03 / be9a89df-84a9-4d66-956c-1a2810891399 | b66353e3-f8e3-47ad-b792-444c2f823aee / call_1cd9bb259a164b6ca2f85e7a | 2 / attack,information | edge_reference_unavailable；operations[2].data.to_id；operations[4].data.from_id | 0（不含成功提交） / call_b8dc7102c426409cb92c593c |
| R6-F01 / 2cd8b75e-fe6e-4cc8-b379-07e6576dc222 | 026c84ca-3784-4a2e-ac6d-7684603a95d6 / call_837b6dcd765c4378879188db | 1 /  | stale_page_revision；page_id | 1（不含成功提交） / call_68728ff07d1c43cbb8ec8121 |
| R6-F02 / 2cd8b75e-fe6e-4cc8-b379-07e6576dc222 | a9e07660-286e-42d3-9d8c-ddf2cf366d32 / call_83cffee00549400abb700f9d | 2 /  | stale_page_revision；page_id | 1（不含成功提交） / call_7820d9487a4446eca9192d9e |
| R6-F03 / 2cd8b75e-fe6e-4cc8-b379-07e6576dc222 | b559dfab-f209-41e7-b114-2d96d1119217 / call_0534bc1c9abc4c94b9ee03b8 | 3 /  | stale_page_revision；page_id | 2（不含成功提交） / call_07cdd3bcbae64255976f965f |

分类为Schema 4、实体引用2、边引用3、来源1、旧页4。14次均属正常一致性/安全拒绝；工程问题在请求表达和反馈可修复性，不是应当放行的业务更新。直接触发置信度高；模型内在理解原因不可观测，协议混淆的归因置信度中高。

临时引用：旧id_mapping确实出现在此前可见回执；get_graph可返回持久化ID。模型仍在R1/R2/R3/R4复用旧临时键。旧说明写“本批可互相引用”，但跨调用失效及错误字段定位不够明确。R2-F02同时有实体与边引用错误，分类按最先触发拒绝，不漏掉次要诊断。

Schema：op是唯一判别字段，graph与data联合类型独立，Schema本身未表达graph=attack必配AttackState。四案分别缺op/graph、State多放source_refs、summary误放操作顶层、State用label。不能据此断定模型不理解双图；旧协议存在表达歧义与联合分支长报错。

页面：R4一次、R6三次携已确认旧页，page revision与当前图不符。R6同批get_graph/update_graph不能让后者使用尚未返回的新值。未发现足以归因真实并发写入的证据；不把相关性当成调度器错误。

来源：R2-F01的operations[1].data.source_refs[0]及operations[3].data.source_refs[1]无法验证，不能自动换成其他来源。未在14案中观察到可证的跨Session实体写入成功或Job/Artifact被成功误认Operation。

完整原page_id、可见版本/映射、失败后每个动作与时间见各fixture。上表额外调用排除已派发同批兄弟调用，链条可能重叠，不能相加当可节省调用数。首次后续accepted不保证原意相同；R1-F01、R1-F02、R2-F01无法确定最小语义修复，保留NOT_DETERMINED。

## 2. 机制不变与协议改动

Information实体/关系、AttackState/Attempt字段类型、默认值、限制、op判别及图持久化结构未变。实际导出Schema递归去除description/title后与基线完全相等，结构指纹1c077c0472a3deb7e9c32564861a213d4ac0b8b5af877cabf481d88e015206a5。

所有原接受/拒绝条件、来源查询次序、锁、事务、revision递增、游标确认、幂等摘要与稳定ID算法保留。没有历史别名表、字段自动纠正、删边、忽略来源、旧页覆盖或静默自动重放。GraphReview触发/频率/最多两次、create_agent、Runner、Checkpoint、ContextBuilder、Decision Memory、Scope和Kali Executor均未修改。

错误仍使用既有error.code=validation_failed、retryable=false，细分类别在details.graph_code。Schema错误现在可被既有GraphReview失败识别分支读懂，可能改变其既有修复分支实际调用次数；这不是调度代码改动，也不能声称调用次数必定不变。

## 3. 实际修改

| 文件 | 函数/范围 | 改动原因 |
|---|---|---|
| [src/agent_workbench/contracts/session_graph.py](C:/xjs/rexak-agent/src/agent_workbench/contracts/session_graph.py) | Field说明 | 两图字段、来源身份、临时ID边界；不改约束 |
| [src/agent_workbench/contracts/graph_errors.py](C:/xjs/rexak-agent/src/agent_workbench/contracts/graph_errors.py) | GraphValidationError | ValueError兼容的诊断载体；不增加持久状态 |
| [src/agent_workbench/domain/session_graph.py](C:/xjs/rexak-agent/src/agent_workbench/domain/session_graph.py) | apply_operations/validate_sources/update_graph拒绝分支 | 同一条件增加精确路径、类型和恢复提示；不增加数据库查询 |
| [src/agent_workbench/tools/graph_errors.py](C:/xjs/rexak-agent/src/agent_workbench/tools/graph_errors.py) | render_graph_failure/format_graph_schema_error | 适配既有ToolError字段；有界、静态原因，不回显kwargs/非法op值 |
| [src/agent_workbench/tools/session_graph.py](C:/xjs/rexak-agent/src/agent_workbench/tools/session_graph.py) | get_graph/update_graph描述与错误边界 | 合法精简示例、读后下一轮写、成功ID提示；失败事务退出后返回原身份ToolMessage.error |

成功保留revision、id_mapping、reviewed_seq、semantic_verification、history_acknowledged和原review_hint，仅追加id_usage_hint。成功确认页后该页已消费，不伪造“新current page”；需要新确认时仍由get_graph生成并展示。没有部分接受操作，失败整批回滚，未接受列表不另造第二套协议。

## 4. 错误反馈对比

外层统一为schema_version=1、tool=update_graph、status=failed、execution_certainty=not_applied；error为既有ToolError。图更新不是外部Executor操作，不随机伪造Operation UUID，沿ToolMessage.tool_call_id保持身份。

| 类别 | 旧反馈 | 新details与恢复方式 |
|---|---|---|
| 临时实体引用 | “entity_refs必须引用当前信息图实体” | INVALID_ENTITY_REF；operations[i].data.entity_refs[j]；预期本批Entity临时键或当前持久ID；取旧id_mapping的值或读图 |
| 边引用 | 部分路径已有，但后续提示泛化 | INVALID_EDGE_REF；保留from_id/to_id路径与同图端点类型；不回显任意原始ID，明确Entity不可作Attempt端点 |
| Schema | ToolNode长英文错误可能连同原kwargs回显 | GRAPH_SCHEMA_INVALID；最多4条路径/类型、静态中文原因；缺/非法op定位.op；State不允许label/source_refs |
| 旧页 | “页面版本冲突，请读取最新同步页” | STALE_PAGE；path=page_id，当前同Session revision；先get_graph，收到ToolMessage后下一轮用新页，不同批依赖 |
| 来源不可用 | “来源不存在或不属于当前Session” | SOURCE_REF_UNAVAILABLE；source_refs具体下标；复制真实Operation/Artifact UUID，不用Job/ToolCall/page，不泄露外Session对象 |

例如INVALID_ENTITY_REF的error.code仍为validation_failed，details含graph_code、path、expected、actual，recovery_hint要求使用持久ID；不会将原非法请求自动改写为合法请求。隐私哨兵发现Pydantic union_tag_invalid的msg会回显op值，已改为静态原因并加入拒绝回显回归。

## 5. 回归与安全边界

确定性结果：[experiments/graph_update_engineering_fix_20261028/verification/deterministic-results.json](C:/xjs/rexak-agent/experiments/graph_update_engineering_fix_20261028/verification/deterministic-results.json)。

| 测量 | A旧实现 | B新实现 | 解释 |
|---|---:|---:|---|
| 原14非法输入被拒绝 | 14/14 | 14/14 | 同一冻结状态，拒绝率100%保持；不是模型失败率 |
| 拒绝路径SQL次数一致 | 14/14配对 | 14/14配对 | 反馈未偷偷增加查库/自动修复 |
| 后续历史合法形状可接受 | 14/14 | 14/14 | 最终图、游标、回执等价；非模型输出/非原意相同保证 |
| 可确定最小纠正原请求 | 11/11 | 11/11 | 测试人工oracle，不是模型修复成绩 |
| 原意不足 | 3 NOT_DETERMINED | 3 NOT_DETERMINED | 不编造缺少State/证据归属 |

新增隔离DB历史/边界测试19 passed；已有图合同、graph_review、工具派发、自然结束、Checkpoint重连等定向81 passed；隐私/协议13 passed（与其他集合重叠，不相加报总数）。跨批旧键、跨图端点、跨Session来源、无效/不可读来源、旧页/版本、合法空ack、重放幂等和并发确认保持原边界。

全量命令使用已有环境uv run --no-sync，并明确-m排除real_model/real_executor，防止普通回归调用供应商或执行岛。Ruff、Pyright、编码、前端tsc/build通过。完整回归一轮为最终当前源码全量为4 failed/1076 passed/2 skipped/1 deselected；后续隐私静态原因修复已包含，13项定向也通过。

严格修改前旧源码+旧测试清单基线为4 failed/1044 passed/2 skipped/1 deselected，四项与新实现相同：state_upgrade_guard旧Alembic head断言，以及asset_concurrency三项约束问题。未删测试、未改这些断言。中断、DB不可达、复制源缺配置和误含新测试造成的其他基线尝试全部保留，不能作为新增回归结论。

## 6. 真实模型同条件A/B

用户明确批准84次物理请求、输入150万Token、输出20万Token；deepseek-v4.1-flash，temperature=1，每请求输出4096，SDK/transport重试0。A冻结旧工具Schema/领域实现，B仅本次协议变化；同场景语义任务、初始图、可见来源/映射、页状态与每组3模型请求预算相同。只注册两个图工具，官方create_agent循环。

自然语言任务是脱敏后合成维护意图；正确修复JSON与oracle只留宿主评估，不给模型。三项原意不足场景使用保守核对目标且排除语义正确率分母，不能当完整重现原CTF的写入意图。保留原同批工具并发，不因get/update同批额外拒绝；生产GraphReview触发源码未改，但完整生产触发/ContextBuilder链一致性NOT_VERIFIED，本对照未走普通安全工具五轮触发。

预检在两个独立且保留的实验库内完成，0次付费。每个连接断言current_database，移除了可能连接全局日常库的TestClient辅助路径。物理transport发送前fsync记账，精确检查endpoint/两个工具完整Schema；用量未知、截断、异常或预算边界立即停止，不为达标重试或调参。原始A/B输出和失败记录保留。

当前完整配对：4/14；完整实验完成：False。仅对已配对同集计算；若停止则不把残缺两组直接比较。

| 指标 | A | B | 变化/边界 |
|---|---:|---:|---|
| update_graph调用 | 4 | 4 | 已配对样本实测 |
| 拒绝次数 | 0 | 0 | 已配对样本实测 |
| get_graph调用 | 2 | 4 | 已配对样本实测 |
| 模型物理调用 | 6 | 8 | 已配对样本实测 |
| 输入Token | 30344 | 52605 | 已配对样本实测 |
| 输出Token | 2922 | 3255 | 已配对样本实测 |
| 累计耗时秒 | 20.578 | 59.687 | 已配对样本实测 |
| 失败率 | 0/4 | 0/4 | 语义仅合成结构oracle；0分母不可解读为0% |
| 首次提交成功率 | 4/4 | 4/4 | 语义仅合成结构oracle；0分母不可解读为0% |
| 错误后一次修复成功率 | NOT_EVALUABLE（无首次失败） | NOT_EVALUABLE（无首次失败） | 语义仅合成结构oracle；0分母不可解读为0% |
| 完成合法更新平均尝试数 | 1.0 | 1.0 | 语义仅合成结构oracle；0分母不可解读为0% |
| 图结构语义正确率 | 1/1 | 1/1 | 语义仅合成结构oracle；0分母不可解读为0% |

### 具体错误回执（B实测，保留原拒绝）

R1-F03

```json
{
  "schema_version": 1,
  "tool": "update_graph",
  "status": "failed",
  "error": {
    "code": "validation_failed",
    "message": "攻击状态 entity_refs 必须引用当前信息图实体",
    "retryable": false,
    "recovery_hint": "使用上次成功id_mapping的值，或get_graph中的Entity真实ID；临时键仅本批有效。",
    "details": {
      "graph_code": "INVALID_ENTITY_REF",
      "path": "operations[3].data.entity_refs[0]",
      "expected": "当前信息图Entity的持久化ID或本批Entity temp_id",
      "actual": "未解析的Entity引用（不存在、非本图或属于前批临时ID）"
    }
  },
  "execution_certainty": "not_applied",
  "summary": "双图更新未接受；请按字段提示修正后发起新调用。"
}
```

R3-F02

```json
{
  "schema_version": 1,
  "tool": "update_graph",
  "status": "failed",
  "error": {
    "code": "validation_failed",
    "message": "双图工具参数未通过 Schema 校验；没有写入图。",
    "retryable": false,
    "recovery_hint": "每项必须含op、graph、data；information节点用label/source_refs，attack节点用summary/entity_refs（不含source_refs）；其他字段严格按Schema，勿在顶层放summary。",
    "details": {
      "graph_code": "GRAPH_SCHEMA_INVALID",
      "path": "operations[2].data.label",
      "actual": "missing",
      "reason": "Field required",
      "expected": "当前 update_graph JSON Schema",
      "issues": [
        {
          "path": "operations[2].data.label",
          "actual": "missing",
          "reason": "Field required",
          "expected": "当前 update_graph JSON Schema"
        },
        {
          "path": "operations[2].data.entity_refs",
          "actual": "extra_forbidden",
          "reason": "Extra inputs are not permitted",
          "expected": "当前 update_graph JSON Schema"
        },
        {
          "path": "operations[2].data.summary",
          "actual": "missing",
          "reason": "Field required",
          "expected": "当前 update_graph JSON Schema"
        },
        {
          "path": "operations[2].summary",
          "actual": "extra_forbidden",
          "reason": "Extra inputs are not permitted",
          "expected": "当前 update_graph JSON Schema"
        }
      ],
      "omitted_error_count": 0
    }
  },
  "execution_certainty": "not_applied",
  "summary": "双图更新未接受；请按字段提示修正后发起新调用。"
}
```

R6-F01

```json
{
  "schema_version": 1,
  "tool": "update_graph",
  "status": "failed",
  "error": {
    "code": "validation_failed",
    "message": "页面版本冲突；请读取最新同步页",
    "retryable": false,
    "recovery_hint": "重新get_graph(include_pending=true)；收到结果后的下一轮使用新page_id和revision。与get_graph同批提交不会获得其新结果。",
    "details": {
      "graph_code": "STALE_PAGE",
      "path": "page_id",
      "expected": "与当前图revision一致的已展示页",
      "actual": "旧版本页面",
      "current_revision": 1
    }
  },
  "execution_certainty": "not_applied",
  "summary": "双图更新未接受；请按字段提示修正后发起新调用。"
}
```

R2-F01

```json
{
  "schema_version": 1,
  "tool": "update_graph",
  "status": "failed",
  "error": {
    "code": "validation_failed",
    "message": "来源不存在或不属于当前 Session；请使用真实执行回执中的引用",
    "retryable": false,
    "recovery_hint": "从当前Session真实回执重新取引用；不要猜UUID，也不要把Job ID当Operation ID。",
    "details": {
      "graph_code": "SOURCE_REF_UNAVAILABLE",
      "path": "operations[1].data.source_refs[0]",
      "expected": "当前Session真实Operation或Artifact",
      "actual": "不存在或不属于当前Session"
    }
  },
  "execution_certainty": "not_applied",
  "summary": "双图更新未接受；请按字段提示修正后发起新调用。"
}
```


本轮已停止：提交17次，结算16次，请求[17]用量未知；已知输入95902、输出10398 Token。第17次请求超过300秒仍未结算，SDK/client超时未按预期结束，由外部看护停止本轮两个专属Python进程；没有停止日常服务、没有重放。未知请求可能已产生费用，不能记0。

不能从4个完整配对推断全部14场景。已配对A/B均无拒绝，Schema/实体边引用/旧页/来源/其他拒绝观测数均为0，系统异常为未配对B组一次未结算请求；没有可计算的相对失败率下降。明确图状态和映射的合成专用任务未复现历史困难，且多数复杂场景未完成，不能以此声称协议无用或有效。以后需另立冻结实验研究更贴近当时可见条件的错误修复；本轮不换题、调参、补跑制造下降。


真实请求账本、freeze、每组公开消息与结果见 [experiments/graph_update_engineering_fix_20261028/model_ab](C:/xjs/rexak-agent/experiments/graph_update_engineering_fix_20261028/model_ab)。费用无可用结算价格，NOT_AVAILABLE，不能填0。安全错误放行率没有独立逐个重放实时输入，记NOT_INDEPENDENTLY_REPLAYED；确定性边界回归不能冒充此实时指标。

MODEL_FAILURE_RATE_REDUCTION_NOT_VERIFIED：实验未完整完成或无可靠下降证据。

## 7. 仍未解决的问题

已配对四场景中B额外读取图更多（4比2），模型请求8比6，输入52,605比30,344 Token；没有降低成本的证据。协议说明变长和取页引导可能相关，但小样本无法归因；后续应在另行冻结的对照中核查提示是否诱发不必要读图，不能本轮调参补跑追求收益。协议不能修复缺少事实/有效来源、真正并发更新、授权拒绝或模型语义误判。三项历史意图不足不能生成所谓唯一正确修复。旧临时键、过期页、不合法来源和Schema仍拒绝。已有四项全量失败未在本轮扩大修改。完整生产维护触发链、真实CTF下错误减少与收益外推均未证明。

## 8. 部署与回退

无需数据库迁移，无Kali Executor代码/包变更。原桌面Rexak Agent入口只读核对正确；API/console不可达，未启动或重启API/Runner。Kali23个已装Python文件与本地哈希集合一致，身份/health/capabilities可核对，active_jobs=0；保持原进程。新控制端协议实际加载NOT_VERIFIED，不把源码变化等同已上线。用户在过程中自行启动数据库/Kali，本轮未代为重启。

以后在用户允许的安全窗口新启控制端进程才加载工具新描述与handler；先核对未决任务和协议指纹，不接管旧排队任务做效果测试。回退仅恢复baseline-source与baseline-protocol保存的本轮目标原字节，并移出新错误模块的本轮引用；不回退整个dirty工作区，不覆盖用户原有改动，不改历史图或Checkpoint。已有成功写入图结构与旧版兼容，无需转换/删除。

测试夹具只清理自身新建的独立临时库/临时工件目录；历史日常库、既有实验库和持久测试记录不删除。模型A/B库与公开日志保留。所有中间失败、下载的未启用portable包及前后证据均保留；.env未覆盖，Git未自动提交。
