# Session 双图定向自动化验收（2026-10-23）

## 结论

**默认五轮配置已具备开启小规模双图真实模型测试的基本条件；本次不是全项通过。** 汇总复验 **51 PASS、1 FAIL、0 skip/error**；唯一失败是自定义 `graph_sync_interval=2` 的首次触发仍被写死为5轮。默认5轮、自然结束、来源与Session持久化、同步失败/恢复时游标保留、非空双图与来源经真实摘要替换后保留等已通过受控验收。

这里的“具备条件”只指确定性协议和隔离测试，不证明真实模型会正确选择信息、维护关系、判读negative或主动同步。未请求靶场、未调用真实供应商、未启动Docker靶场；未改动生产代码、配置、Prompt、生产数据库或既有结果。

已优先阅读 `reports/session-dual-graph-implementation-2026-10-23.md` 与决策0016，并重新读取当前实现/迁移。新增最小验收测试 `tests/integration/test_session_graph_review.py`；本次最终文档交付仅本报告，没有另建Schema或结果报告。

标签：TEST_CONFIRMED=本次实际自动化断言；CODE_CONFIRMED=源码确认；NOT_RUN=本次未执行对应效果/故障场景。PASS不自动扩大到整个模块的任意输入。

## 验收矩阵

| 项目 | 状态 | 实际证据和范围 |
|---|---|---|
| 1 信息图节点/关系、攻击状态/尝试、Session保存 | PASS | 既有持久化、空图、自环/四种结果测试；新增信息关系前向引用与update_edge修订；新增非空双图保留测试 |
| 2 工具Schema、批量、版本、幂等、来源 | PASS | 正式工具Schema排除runtime/Session/Run/ToolCall；批量临时ID引用；并发两写只成功一个；同ID同参重放、异参拒绝；不存在/跨Session来源拒绝。来源检查不是语义验证 |
| 3 默认五轮计数/空更新/游标 | PASS | 既有五轮及空ack；新增同批两工具只在两个ToolMessage齐备后计一次，重复边界不增；graph-only批次不计探索轮 |
| 3a 自定义首轮间隔 | FAIL | 新Session间隔2时第2轮sync_due=false；初始next_sync_round写死5，后续提醒才用配置值 |
| 4 普通轮不完整注图、同步轮正确呈现 | PASS | 脚本模型+真实WorkingContext/ContextBuilder捕获实际SystemMessage：前5个请求无information_graph，第6个请求有完整双图和pending；不是只检查数据库 |
| 5 失败/未调用/丢失凭据/事件分页 | PASS | 无update_graph仍结束且reviewed_seq=0；非法来源图写回滚；205条模拟工具事件分两页完整保留；模拟重建运行依赖丢凭据后主动空更新不误ack；既有故障事务回滚及真实Saver重连 |
| 6 摘要后图和来源 | PASS | 新增带真实Artifact引用的非空信息图+AttackState+negative Attempt，实际GuardedSummarization归档、替换消息并更新work_summary；新DB会话重读文档完全相等、来源文件正文仍可读；既有Saver跨连接摘要恢复也通过 |
| 7 Session/默认跨任务隔离 | PASS | 既有跨Session Operation来源拒绝；未存在Session读空图；默认注册移除knowledge四工具；图不自动回灌项目经验。当前Session旧数据仍可显式检索 |
| 8 不调用图工具自然结束、不形成新Gate | PASS | 新增5轮普通工具后直接自然最终回复，不调用get_graph/update_graph，同步到期且revision=0也能END；原自然完成安全测试全部通过 |
| 9 旧领域协议退出默认路径、历史兼容 | PASS | 默认注册断言无record_observation/record_lead/propose_finding；旧函数/表保留；新basic目录用false查询过滤旧记录；默认综合历史跳过旧类型、显式kind保留。后两项主要为源码确认，未另做旧生产数据迁移实验 |
| 10 Schema/同步上下文成本 | PASS | 当前注册离线计算及脚本请求捕获，数据见成本章；真实计费Token/账单 NOT_RUN |
| 真实模型的图语义质量、主动维护、盲测有效性 | NOT_RUN | 本次明确排除；脚本响应不代表真实自主效果 |
| OS级杀进程/断电、长时高并发、大图模型召回 | NOT_RUN | 测了事务故障、Saver重连和运行依赖重建，未宣称等价于任意物理故障 |

来源校验的未覆盖细分：本次运行的用例验证了有效Artifact来源、假Artifact、跨Session Operation和来源UUID错误；secret/不可用文件/错误原始Operation的所有排列没有逐一新增参数化测试。相关分支存在于源码，不能据上表PASS称任意来源场景已穷尽。

## 实际测试命令与结果

全部命令工作目录为 `C:/xjs/rexak-agent`，真实模型/执行岛标签均排除。

1. 首轮：
```powershell
uv run pytest tests/unit/test_session_graph_contract.py tests/integration/test_session_graph.py tests/integration/test_request_budget.py tests/integration/test_natural_completion_safety.py tests/integration/test_event_retention.py -q -m 'not real_model and not real_executor' --junitxml=C:/Users/HP/AppData/Local/Temp/session-dual-graph-review-tests.xml
```
结果：**43 passed，6个测试替身序列化warning，16.58秒**。

2. 新增测试调试阶段：`uv run pytest tests/integration/test_session_graph_review.py -q -m 'not real_model and not real_executor' --junitxml=C:/Users/HP/AppData/Local/Temp/session-dual-graph-review-extra.xml`。首次3 failed/2 passed：其中捕获模型_generate缺少位置参数、把200条“Session事件页”误认为200条“过滤后工具事件”是新增测试本身的错误，已修正；修正后 **1 failed/4 passed**，保留下述真实间隔缺陷。随后增补并行、预算溢出和关系修订测试。

3. 合并前补充复验：
```powershell
uv run pytest tests/integration/test_session_graph_review.py tests/unit/test_session_graph_contract.py tests/integration/test_session_graph.py tests/integration/test_compaction_persistence.py -q -m 'not real_model and not real_executor' --junitxml=C:/Users/HP/AppData/Local/Temp/session-dual-graph-review-final.xml
```
最后一次结果：**26 passed、1 failed，13.52秒**；其中record_property的xunit2兼容warning在最终命令改用xunit1消除。

4. 最终汇总（包含最后新增关系前向引用测试）：
```powershell
uv run pytest tests/unit/test_session_graph_contract.py tests/integration/test_session_graph.py tests/integration/test_session_graph_review.py tests/integration/test_request_budget.py tests/integration/test_natural_completion_safety.py tests/integration/test_event_retention.py tests/integration/test_compaction_persistence.py -q -m 'not real_model and not real_executor' -o junit_family=xunit1 --junitxml=C:/Users/HP/AppData/Local/Temp/session-dual-graph-review-consolidated.xml
```
结果：**51 passed、1 failed、6个SimpleNamespace替身序列化warning，19.96秒**。JUnit汇总52项、0 errors、0 skipped。不同轮次存在重叠，不能加总称为累计独立测试数。

5. `uv run ruff check tests/integration/test_session_graph_review.py`：PASS。
6. `uv run python -X utf8 scripts/check_encoding.py`：PASS，537个文件UTF-8无BOM、无乱码。新增测试仅对该文件执行ruff format；未格式化生产代码。

数据库边界：现有tests/conftest.py为每次pytest会话创建随机独占workbench_test_<UUID> PostgreSQL库，并运行db-init迁移；工件放临时根。测试结束仅自动清理本轮创建的测试库，不删除日常业务库的数据，不清空Docker卷。本轮没有对业务库执行迁移。测试正常访问真实PostgreSQL，不以mock数据库冒充持久化。

## 五轮同步的真实路径

1. WorkingContext.before_model调用completed_model_message(state)，只有最近AIMessage的全部ToolCall均已有ToolMessage才返回该消息。模型物理请求次数、HTTP请求数和工具数量均不是这里的轮数。
2. graph_context锁当前Session图并校验Run写权限；以 `round:<AIMessage.id>` 回执去重。存在任意非get_graph/update_graph工具才completed_rounds+1。并行多工具为1轮；纯图批次为0轮；一个批次同时有普通工具和图工具仍为1轮。摘要模型调用不是该探索消息，纯最终回复也不会要求补计轮数再发一次模型。
3. 默认next_sync_round=5。第五个完整工具轮结算后，下一次模型请求获得同步视图；普通轮仅版本、轮数、reviewed_seq、提示及必要pending信息，不自动注入完整两图。主动get_graph回执仍会进入消息历史，不能宣称历史中永远没有全文图。
4. 以Operation/Job持久状态、artifact_ids和remote_revision生成内容指纹，`source:<fingerprint>`去重后补投影tool.completed/graph_source事件。Session事件序号决定顺序，不是UUID或指纹排序；后到Job变化生成新序号且不增加探索轮次。
5. 查询reviewed_seq之后的最多200条Session事件，随后只向pending投影tool/job/operation元信息；因此200条事件可含run.status等，过滤后工具数量可少于200。本次205条模拟工具事件加初始状态事件，首屏199条工具元信息，第二屏6条，均保留。through_seq是扫描到的位置，remaining_events指其后事件数，不等于剩余操作数。
6. 展示时保存运行依赖graph_sync_snapshot={complete,through_seq,rounds}；delivery:<rounds>:<reviewed_seq>避免重复提醒身份。未提交图不推进游标，下一提醒默认延后一个周期，不阻止正常工作或最终回复。
7. update_graph用Session+Run+ToolCall稳定身份，锁Session再核对Run。图文档、revision、来源检查、before/after回执及reviewed_seq在同一事务。空operations仍revision+1并可确认已实际展示页；普通主动更新无展示凭据则只改图，不假装确认历史。重放先检查原请求digest，返回原结果，不再次推进。
8. 同步视图超过graph_context_chars（默认24000字符）只返回overflow提示，保留原图和游标；ContextBuilder最终预算容不下完整图时从本次发送副本移除图并清空同步凭据，不能把未展示内容ack掉。测试捕获确认这一路径仍能自然结束。
9. 进程在展示与写入之间重建时，展示凭据不是可无条件恢复的持久审批令牌；丢凭据会保守重复呈现未确认区间。测试证明无误推进，但真正OS级强杀 NOT_RUN。

代码入口：[working_context.py:14](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/working_context.py:14) → [graph_sync.py:21](C:/xjs/rexak-agent/src/agent_workbench/domain/graph_sync.py:21)；提交与来源：[session_graph.py:166](C:/xjs/rexak-agent/src/agent_workbench/domain/session_graph.py:166)、[session_graph.py:133](C:/xjs/rexak-agent/src/agent_workbench/domain/session_graph.py:133)；最终视图预算：[context_builder.py:106](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_builder.py:106)。

计数细节：即使普通内部记录/查询工具，只要不属于两个纯图工具也计探索轮；工具结果是失败/unknown也不因失败免计，关键是这一批ToolMessage已结算。这里的五轮不是“五个成功的真实外部操作”。原来的Segment分段轮数是另一调度计数，不用它替代Session图计数。

## 唯一确认缺陷及阻塞判断

**FAIL：配置间隔对新Session首次同步不生效。**

- 复现测试：test_configured_initial_interval[2]。新图连续两轮完成工具后，预期sync_due=true，实际false；默认[5]通过。
- 原因：lock_graph创建SessionGraphRow时硬编码next_sync_round=5，而graph_context后续提醒、update_graph成功确认后才使用settings.graph_sync_interval。
- 源码：[session_graph.py:108](C:/xjs/rexak-agent/src/agent_workbench/domain/session_graph.py:108)；最小复现：[test_session_graph_review.py:133](C:/xjs/rexak-agent/tests/integration/test_session_graph_review.py:133)。失败用例保留为真实失败，未xfail、未删除、未修改生产算法掩盖问题。
- 影响：非默认周期对照实验的第一段统计会错位。**计划使用2轮、1轮或其他非5初始周期时，必须先解决；不能按配置值解释首轮数据。**
- 默认session_graph_enabled=true、graph_sync_interval=5、graph_inject_every_round=false、blind_test=true的小规模真实模型试验，本次未见确定性协议阻塞。不把该有条件结论写成全项验收PASS。真实测试前需要确保实际启动配置确为这一默认组合；本次未做部署重启或加载版本验收，不能从测试库结果推定正在运行服务已加载新代码。

无需为真实模型试验重新启用Lead/Assessment或结束审批。自然完成分支没有新增图修订/同步确认条件；受控模型在第六个请求直接回答即END，revision仍0。这里没有要求真实模型必须先调用update_graph才算成功。

## 压缩、来源和隔离的证据边界

原有test_checkpoint_reconnect_five_rounds_sync_and_compaction中的摘要运行在另一个thread，且只断言图revision=1，不足以单独证明非空语义/来源保真。因此新增test_nonempty_graph_and_source_restore_after_actual_compaction：先建立可读Artifact、信息实体、关联该实体的攻击状态及带Artifact来源的negative尝试，保存文档；真实摘要中间件执行covered归档/RemoveMessage替换/work_summary更新，再用独立DB会话比较完整图字典相等，读取源文件正文并确认摘要源归档存在。

摘要模型调用接缝用本地固定AIMessage替代；没有请求真实模型。正文替换与persist_history是真实实现，但这一新增用例没有走真实供应商计费或质量判定。和原有Saver跨连接恢复用例一起证明存储边界，仍不等价于真实长任务的摘要语义质量。图是独立Session业务文档，不随checkpoint.messages裁剪；它不是独立漏洞验证或授权来源。

默认blind_test使knowledge四工具不注册；旧记录没有自动复制进图，新模式基本目录不主动呈现旧Lead/Finding。显式kind旧记录检索保留，且仍限当前Session；这与默认读取跨Session经验不同。显式关闭blind_test会重新启用跨任务入口，不在默认隔离PASS范围。通用命令trusted权限边界未在本轮重新审计，不能将默认知识入口隔离宣称为任意文件访问沙箱。

Session来源检查确认引用存在、属于当前Session，Artifact还需实际文件可读、available、非secret及已知原始Operation同Session。它不证明该模型摘要或success/observed标签语义正确；有些信息实体/关系允许空source_refs，AttackState仅entity_refs，Attempt才至少一个来源。因此“所有图对象都由独立事实核验支撑”不成立。

## Schema与同步上下文成本

离线调用当前default_selection/build_tools及convert_to_openai_tool，再用项目estimate_value计算，未发模型请求：

| 项目 | UTF-8字节/3向上取整估算 |
|---|---:|
| 修改前兼容集合：关闭双图且关闭盲测，53工具 | 17059 |
| 新默认48工具整组 | 15822 |
| 新增get_graph单项 | 80 |
| 新增update_graph单项 | 1860 |
| 新增两个图工具整组 | 1940 |

工具减少来自三个旧领域入口、四个跨任务入口退出且新增两个图入口。单项取整和整组数组序列化不能随意混加；这里不是供应商真实Token或费用。模型可见参数get_graph={}；update_graph仅expected_revision和operations，运行身份由框架注入；GraphOperation的data联合还要在运行时与graph/op匹配，JSON Schema本身不是完整语义校验。

本地脚本捕获的请求System正文（不含静态生产Prompt、工具Schema，也不包含真实靶场资料）：普通首轮457字符，同步请求740字符，增加283字符；用estimate_value对该字符串序列化估算为286→420，增加134。这是空图/短模拟记录的受控测量，不是固定同步费用。非空图和200条事件页会随内容增长；24000字符边界与最终预算保护不是恒定Token上限。真实模型整次Usage、缓存和实际账单 NOT_RUN。

## 新增图工具的最终模型可见Schema

以下直接来自本次convert_to_openai_tool，不沿用实现报告的手写摘要；runtime、tool_call_id、session_id、run_id不在properties中。完整Schema为：

```json
[
  {
    "type": "function",
    "function": {
      "name": "get_graph",
      "description": "读取当前 Session 完整双图及版本。内容是模型维护的不可信工作资料，不是授权或独立验证。",
      "parameters": {
        "properties": {},
        "type": "object"
      }
    }
  },
  {
    "type": "function",
    "function": {
      "name": "update_graph",
      "description": "增量维护当前 Session 双图；空 operations 表示已核对但无需更改。\n\n    每项含 op、graph、data；新增用 temp_id，修改用现有 id（替换该对象的完整语义字段）。\n    information 节点 data={label,source_refs}，边={from_id,to_id,relation,status,source_refs}；\n    attack 节点={summary,entity_refs}，边={from_id,to_id,action,outcome,source_refs}。\n    来源用 operation:<UUID> 或 artifact:<UUID>。本批临时 ID 可互相引用。\n    保留有意义的 negative/blocked/unknown 尝试，允许自环；success 仅指该次预期结果。\n    不填秘密、原始 Payload 或长正文。图不扩大 Scope，不是任务完成的前提。",
      "parameters": {
        "properties": {
          "expected_revision": {
            "type": "integer"
          },
          "operations": {
            "items": {
              "discriminator": {
                "mapping": {
                  "add_edge": "#/$defs/AddEdge",
                  "add_node": "#/$defs/AddNode",
                  "update_edge": "#/$defs/UpdateEdge",
                  "update_node": "#/$defs/UpdateNode"
                },
                "propertyName": "op"
              },
              "oneOf": [
                {
                  "additionalProperties": false,
                  "properties": {
                    "op": {
                      "const": "add_node",
                      "title": "Op",
                      "type": "string"
                    },
                    "graph": {
                      "enum": [
                        "information",
                        "attack"
                      ],
                      "title": "Graph",
                      "type": "string"
                    },
                    "temp_id": {
                      "maxLength": 80,
                      "minLength": 1,
                      "title": "Temp Id",
                      "type": "string"
                    },
                    "data": {
                      "anyOf": [
                        {
                          "additionalProperties": false,
                          "properties": {
                            "label": {
                              "maxLength": 240,
                              "minLength": 1,
                              "title": "Label",
                              "type": "string"
                            },
                            "source_refs": {
                              "items": {
                                "type": "string"
                              },
                              "maxItems": 32,
                              "title": "Source Refs",
                              "type": "array"
                            }
                          },
                          "required": [
                            "label"
                          ],
                          "title": "Entity",
                          "type": "object"
                        },
                        {
                          "additionalProperties": false,
                          "properties": {
                            "summary": {
                              "maxLength": 400,
                              "minLength": 1,
                              "title": "Summary",
                              "type": "string"
                            },
                            "entity_refs": {
                              "items": {
                                "type": "string"
                              },
                              "maxItems": 32,
                              "title": "Entity Refs",
                              "type": "array"
                            }
                          },
                          "required": [
                            "summary"
                          ],
                          "title": "AttackState",
                          "type": "object"
                        }
                      ],
                      "title": "Data"
                    }
                  },
                  "required": [
                    "op",
                    "graph",
                    "temp_id",
                    "data"
                  ],
                  "title": "AddNode",
                  "type": "object"
                },
                {
                  "additionalProperties": false,
                  "properties": {
                    "op": {
                      "const": "update_node",
                      "title": "Op",
                      "type": "string"
                    },
                    "graph": {
                      "enum": [
                        "information",
                        "attack"
                      ],
                      "title": "Graph",
                      "type": "string"
                    },
                    "id": {
                      "title": "Id",
                      "type": "string"
                    },
                    "data": {
                      "anyOf": [
                        {
                          "additionalProperties": false,
                          "properties": {
                            "label": {
                              "maxLength": 240,
                              "minLength": 1,
                              "title": "Label",
                              "type": "string"
                            },
                            "source_refs": {
                              "items": {
                                "type": "string"
                              },
                              "maxItems": 32,
                              "title": "Source Refs",
                              "type": "array"
                            }
                          },
                          "required": [
                            "label"
                          ],
                          "title": "Entity",
                          "type": "object"
                        },
                        {
                          "additionalProperties": false,
                          "properties": {
                            "summary": {
                              "maxLength": 400,
                              "minLength": 1,
                              "title": "Summary",
                              "type": "string"
                            },
                            "entity_refs": {
                              "items": {
                                "type": "string"
                              },
                              "maxItems": 32,
                              "title": "Entity Refs",
                              "type": "array"
                            }
                          },
                          "required": [
                            "summary"
                          ],
                          "title": "AttackState",
                          "type": "object"
                        }
                      ],
                      "title": "Data"
                    }
                  },
                  "required": [
                    "op",
                    "graph",
                    "id",
                    "data"
                  ],
                  "title": "UpdateNode",
                  "type": "object"
                },
                {
                  "additionalProperties": false,
                  "properties": {
                    "op": {
                      "const": "add_edge",
                      "title": "Op",
                      "type": "string"
                    },
                    "graph": {
                      "enum": [
                        "information",
                        "attack"
                      ],
                      "title": "Graph",
                      "type": "string"
                    },
                    "temp_id": {
                      "maxLength": 80,
                      "minLength": 1,
                      "title": "Temp Id",
                      "type": "string"
                    },
                    "data": {
                      "anyOf": [
                        {
                          "additionalProperties": false,
                          "properties": {
                            "from_id": {
                              "title": "From Id",
                              "type": "string"
                            },
                            "to_id": {
                              "title": "To Id",
                              "type": "string"
                            },
                            "relation": {
                              "maxLength": 400,
                              "minLength": 1,
                              "title": "Relation",
                              "type": "string"
                            },
                            "status": {
                              "enum": [
                                "observed",
                                "hypothesis",
                                "refuted",
                                "superseded"
                              ],
                              "title": "Status",
                              "type": "string"
                            },
                            "source_refs": {
                              "items": {
                                "type": "string"
                              },
                              "maxItems": 32,
                              "title": "Source Refs",
                              "type": "array"
                            }
                          },
                          "required": [
                            "from_id",
                            "to_id",
                            "relation",
                            "status"
                          ],
                          "title": "Relation",
                          "type": "object"
                        },
                        {
                          "additionalProperties": false,
                          "properties": {
                            "from_id": {
                              "title": "From Id",
                              "type": "string"
                            },
                            "to_id": {
                              "title": "To Id",
                              "type": "string"
                            },
                            "action": {
                              "maxLength": 400,
                              "minLength": 1,
                              "title": "Action",
                              "type": "string"
                            },
                            "outcome": {
                              "enum": [
                                "success",
                                "negative",
                                "blocked",
                                "unknown"
                              ],
                              "title": "Outcome",
                              "type": "string"
                            },
                            "source_refs": {
                              "items": {
                                "type": "string"
                              },
                              "maxItems": 32,
                              "minItems": 1,
                              "title": "Source Refs",
                              "type": "array"
                            }
                          },
                          "required": [
                            "from_id",
                            "to_id",
                            "action",
                            "outcome",
                            "source_refs"
                          ],
                          "title": "Attempt",
                          "type": "object"
                        }
                      ],
                      "title": "Data"
                    }
                  },
                  "required": [
                    "op",
                    "graph",
                    "temp_id",
                    "data"
                  ],
                  "title": "AddEdge",
                  "type": "object"
                },
                {
                  "additionalProperties": false,
                  "properties": {
                    "op": {
                      "const": "update_edge",
                      "title": "Op",
                      "type": "string"
                    },
                    "graph": {
                      "enum": [
                        "information",
                        "attack"
                      ],
                      "title": "Graph",
                      "type": "string"
                    },
                    "id": {
                      "title": "Id",
                      "type": "string"
                    },
                    "data": {
                      "anyOf": [
                        {
                          "additionalProperties": false,
                          "properties": {
                            "from_id": {
                              "title": "From Id",
                              "type": "string"
                            },
                            "to_id": {
                              "title": "To Id",
                              "type": "string"
                            },
                            "relation": {
                              "maxLength": 400,
                              "minLength": 1,
                              "title": "Relation",
                              "type": "string"
                            },
                            "status": {
                              "enum": [
                                "observed",
                                "hypothesis",
                                "refuted",
                                "superseded"
                              ],
                              "title": "Status",
                              "type": "string"
                            },
                            "source_refs": {
                              "items": {
                                "type": "string"
                              },
                              "maxItems": 32,
                              "title": "Source Refs",
                              "type": "array"
                            }
                          },
                          "required": [
                            "from_id",
                            "to_id",
                            "relation",
                            "status"
                          ],
                          "title": "Relation",
                          "type": "object"
                        },
                        {
                          "additionalProperties": false,
                          "properties": {
                            "from_id": {
                              "title": "From Id",
                              "type": "string"
                            },
                            "to_id": {
                              "title": "To Id",
                              "type": "string"
                            },
                            "action": {
                              "maxLength": 400,
                              "minLength": 1,
                              "title": "Action",
                              "type": "string"
                            },
                            "outcome": {
                              "enum": [
                                "success",
                                "negative",
                                "blocked",
                                "unknown"
                              ],
                              "title": "Outcome",
                              "type": "string"
                            },
                            "source_refs": {
                              "items": {
                                "type": "string"
                              },
                              "maxItems": 32,
                              "minItems": 1,
                              "title": "Source Refs",
                              "type": "array"
                            }
                          },
                          "required": [
                            "from_id",
                            "to_id",
                            "action",
                            "outcome",
                            "source_refs"
                          ],
                          "title": "Attempt",
                          "type": "object"
                        }
                      ],
                      "title": "Data"
                    }
                  },
                  "required": [
                    "op",
                    "graph",
                    "id",
                    "data"
                  ],
                  "title": "UpdateEdge",
                  "type": "object"
                }
              ]
            },
            "type": "array"
          }
        },
        "required": [
          "expected_revision",
          "operations"
        ],
        "type": "object"
      }
    }
  }
]
```

## 覆盖索引与尚需真实模型验证

新增最小测试入口：[test_session_graph_review.py:40](C:/xjs/rexak-agent/tests/integration/test_session_graph_review.py:40)；非空压缩来源：[test_session_graph_review.py:141](C:/xjs/rexak-agent/tests/integration/test_session_graph_review.py:141)；迁移：[b903eaf18201_session_dual_graph.py:17](C:/xjs/rexak-agent/migrations/versions/b903eaf18201_session_dual_graph.py:17)。自动化测试只在独占测试库验证新表和事务，未操作真实旧Session或迁移真实历史图。

尚未得到真实模型证据的能力：

- 能否选择重要实体而不堆积无关节点，识别同一对象并修订关系。
- 能否保留negative/blocked/unknown条件，避免把图中假设或success当成独立验证。
- 同步提示是否减少重复探索，是否在忽略提示后合理补图，是否仍按用户目标及时结束。
- 长图溢出后的get_graph/归档分页读取，真实摘要后来源找回的可用性和额外Token。
- 含外部不可信文本时的真实模型行为、未标记秘密的保存风险、长Session扫描与before/after回执增长。
- 实际用户暂停/取消、OS级进程丢失、真实异步工具及跨Session误用在真实运行中的组合情形。

**最终判断：默认五轮配置可进入受控的小规模真实模型测试；自定义首次同步周期尚不合格。** 本报告不授权或启动真实实验，也没有将脚本模型通过当成安全测试效果提升。
