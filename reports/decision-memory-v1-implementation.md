# Evidence-Grounded Decision Memory：第一阶段最小实现

日期：2026-10-24（北京时间）。项目：`C:\xjs\rexak-agent`。

## 1. 交付结论与版本

| 分类 | 本轮结论 |
|---|---|
| CODE_CONFIRMED | 已实现本地只读 MemorySelector、保守条件差异、每次实际主请求重建的 Decision Blackboard，以及 Context Manifest 溯源。 |
| TEST_CONFIRMED | 最终相关回归 **118 passed / 0 failed / 0 skipped，51.01 秒**；其中新增测试 18 项。使用隔离 PostgreSQL、官方 create_agent、真实 Saver 重连、脚本模型和实际摘要 hook。 |
| NOT_EXERCISED | 真实 Provider、靶场、Executor、长期任务效果、完整 18 步 Benchmark；没有据脚本行为宣称模型决策改善。 |
| 实验开关 | 默认 `current`；仅新建 Run 采用 `blackboard_v1` 快照，旧 Run 缺少字段时固定 `current`。未修改用户环境配置或历史 Run 的模式。 |

分支 `codex/implementation-v1`，HEAD `856da2e6ae6a3049ab4d2452bc22ab1d6b649f75`。工作区包含本轮与之前未提交修改，HEAD 不是本功能实现版本。最终 API 实际加载 Prompt **16**，入口指纹 **`loaded-minimal-loop:ef173acba02c50ca0bdeb7ca8c6e6070c917253d`**；该指纹覆盖已列入的入口与选择函数，不能称整个进程的完整指纹。未提交或推送 Git。

## 2. 实际文件与入口

| 文件 | 本轮实际工作 |
|---|---|
| [contracts/decision_memory.py](C:/xjs/rexak-agent/src/agent_workbench/contracts/decision_memory.py)（新增） | DecisionInput、MemorySnapshot、MemoryUnit、ConditionDifference、DecisionBlackboard 请求投影合同；没有表或 checkpoint 通道。 |
| [domain/decision_memory.py](C:/xjs/rexak-agent/src/agent_workbench/domain/decision_memory.py)（新增） | `read_snapshot` 只读适配；`select_memory` 纯关联、闭包、聚合；`compare_dimensions` 三值比较。 |
| [agent/decision_memory.py](C:/xjs/rexak-agent/src/agent_workbench/agent/decision_memory.py)（新增） | `verified_inputs`、`focus_freshness`、`build_blackboard`；核对实际请求消息与 Command/Run，前后复核控制、授权和有关身份版本。 |
| [middleware/context_builder.py](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_builder.py:53) | wrap_model_call 阶段构板，在现有最终预算保护之前注入，最终 Manifest 记录准确投影及内容哈希。 |
| [middleware/working_context.py](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/working_context.py:23) | 实验模式保留基本目录/焦点解析，跳过自动 GraphSync；不生成第二份板。 |
| [middleware/response_recovery.py](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/response_recovery.py:209) | 实验模式跳过独立图维护窗口；普通响应恢复机制继续使用。 |
| [config/settings.py](C:/xjs/rexak-agent/src/agent_workbench/config/settings.py:19) | `decision_memory_mode` 与 `settings_for_run`；默认旧模式，恢复时采用 Run 快照。 |
| [api/routes.py](C:/xjs/rexak-agent/src/agent_workbench/api/routes.py:349) | 新 Session/新阶段写入模式快照；追加已有阶段的输入不更换模式。 |
| [runtime/runner.py](C:/xjs/rexak-agent/src/agent_workbench/runtime/runner.py:623) | 仅在原 `_run_segments` 入口装配快照模式，无新调度或结束逻辑。 |
| [agent/factory.py](C:/xjs/rexak-agent/src/agent_workbench/agent/factory.py:58) | 已加载入口指纹包含板装配及选择入口。 |
| [tests/unit/test_decision_memory.py](C:/xjs/rexak-agent/tests/unit/test_decision_memory.py)（新增） | 纯选择、聚合、语义边界、模式、焦点来源测试。 |
| [tests/integration/test_decision_memory.py](C:/xjs/rexak-agent/tests/integration/test_decision_memory.py)（新增） | PostgreSQL 只读、隔离、实际请求/Manifest、Saver 恢复、摘要顺序及 API 模式快照。 |
| [tests/unit/test_local_target_context.py](C:/xjs/rexak-agent/tests/unit/test_local_target_context.py) | 旧请求替身补充 `tools=[]`，与已有 ModelRequest/Manifest 接口一致；未修改生产权限逻辑。 |
| 本报告（新增） | 实现、测试、限制及下一阶段准备证据。 |

本轮未新增数据库表、迁移、独立持久记忆、工具、模型用途或依赖。没有修改冻结 E1/E2 文件；对任务开始时已有 `experiments/`、`tests/experiments/` 文件的 SHA256 核对未发现变化。

## 3. 读取来源、关联与降级

`build_blackboard` 在一条 **REPEATABLE READ / READ ONLY** PostgreSQL 事务里读取本地快照。没有调用 get_job、get_execution_environment、默认 get_graph 或任何 Executor 接口；没有消费 Command、更新 Job、创建同步页或回执。适配层没有反向 import Agent。

| 来源 | 实际字段与行为 |
|---|---|
| Run / Session | Session 边界、Run/control_version、当前 scope/policy、active_identity_id、event_seq；请求状态中的目标、计划/修订、摘要和 Focus。 |
| Operation | 全部当前 Session 历史，跨所有 Run，不先限最近 N 条。读取 ID、原 Run/ToolCall、工具名、执行状态、execution_context、结果标量白名单、result_artifact_ids。 |
| Job / Resource | 通过原 operation_id / origin_operation_id 聚合本地最后观察；保留 state、sync_status、remote_revision、核对时间及执行岛。不是实时台账核验。 |
| Artifact | 同 Session 元数据、原 source_operation_id、可用性、secret 限制、文件存在性、hash、类型、截断/采集信息。**不自动读取正文或摘要**；需要关键正文时由主模型使用现有 read_artifact。 |
| 双图 | 复用领域 `read_graph`，不走默认图工具。保留图对象 ID、revision、原声明与 source_refs，均标为 model_claim；来源合法不是语义验证。 |
| 计划 / 摘要 | 计划意图与摘要声明分别标 origin_kind；当前未决计划、摘要问题可作背景。无独立引用的摘要项不伪造执行来源。 |
| 既有 Lead / Finding / Identity | Lead 仅明确关联后呈现；Finding 的既有条件快照用于逐来源比较；Identity 仅读 ID/auth_revision，不读凭据。没有恢复旧领域默认写入路径。 |

主关联为明确 typed ref、来源闭包、有效 Focus 的 step/lead、计划已有 HTTP 检查入口、当前明确身份。图关系只沿现有 ID/端点/来源关联，不做标签相似合并。旧 evidence_refs 中裸 UUID 仅在本 Session 元数据唯一命中时补命名空间。

Evidence 按原 Operation 聚合 Job/Artifact。同一来源支持的不同 Attempt/模型声明保留独立记录，不合成一个“事实”。没有原工件归属时，**唯一的 Operation.result_artifact_ids 引用**可形成标明弱关联的请求期聚合；`source_operation_ref` 仍为空，不补写归属。多义引用保留独立工件；不利用 URL/digest/执行岛合并不同 Operation。

无稳定锚点时标 `focus_ambiguous_navigation`，提供最近 5 项导航和全部本地未决目录，不声称没有历史。存在材料但无可证明关联时，Manifest 保留未选候选。来源不存在或越界统一标 unavailable，避免泄漏其他 Session 是否存在该记录。目标已不在当前授权内时保留受限来源提示，隐藏相关结果/维度及模型声明正文。

## 4. 条件比较与当前不支持的语义

逐字段输出 `comparable_same / changed / insufficient`，保留旧值、新值、来源及限制。任何一种结果都不表示两次测试等价。

| 维度 | 第一版能力与限制 |
|---|---|
| method / endpoint | 真实旧 HTTP 上下文对比当前有效计划中已有 http_checks；规范化入口去 query/fragment。当前没有对应结构字段时 insufficient，不从焦点文字或脚本猜端点。 |
| identity / authentication | 明确 identity_id 与 auth_revision；认证方式作为采集事实。explicit_headers 不能用身份版本证明 Header 的主体或认证等价。 |
| scope / policy / mapping | 对比已记录修订与映射签名；变化只说明授权/路由条件不同，不等于目标软件改变。缺字段不补默认事实。 |
| executor / environment | 本地 Job 执行岛对比配置执行岛；被测应用环境仍显式 insufficient，相同岛不证明相同目标。 |
| 原有结构条件 | 仅比较该 Operation 已捕获的 source_condition_snapshots 与同 Finding 的当前条件；新来源带 Finding 修订引用。变化不自动解除 blocked。 |
| 原 Job | 独立呈现原 Job 的最后观察与同步状态；不借另一 Operation 的成功追认 unknown。 |

来源 refs 中保留原 Operation、当前 Session、必要的 `finding:<id>@revision`、`identity:<id>@auth:revision` 或计划快照引用。Artifact 目录同时保留 hash/可用性；它们不证明结论充分。

**当前不支持**：推导脚本多目标、恢复未记录环境/身份、解释自由文本前提、自动判攻击等价、验证 negative 的效果检查/对照充分性、把 blocked 改成 success、自动纠正图语义、为未知操作补结果。E1 a_aux 的误标在本轮独立夹具中保留为 `model_claim / semantic_unverified` 并列真实执行观察，没有重写冻结 E1。

## 5. 工作板实际输出摘录

以下是本轮隔离 PostgreSQL 测试调用真实选择器得到的输出字段摘录。UUID 是测试夹具 ID，不是真实业务 Run；省略其他 JSON 字段，不省略本例的关键不确定性。

```json
{
  "schema_version": "decision_blackboard/1",
  "relevant_evidence": [
    {
      "record_ref": "operation:c9193af4-fa4e-45d3-8d3d-24148c592404",
      "origin_kind": "execution_observation",
      "source_refs": [
        "operation:c9193af4-fa4e-45d3-8d3d-24148c592404",
        "job:ec5888b6-d5dd-43d6-9291-503f9cb02b0f",
        "artifact:1232bad5-c119-4876-b0a3-a947eed0f3f9"
      ],
      "support_status": "execution_metadata_only",
      "execution": {
        "operation_status": "unknown",
        "jobs_last_observed": [
          {
            "record_ref": "job:ec5888b6-d5dd-43d6-9291-503f9cb02b0f",
            "last_observed_state": "unknown",
            "sync_status": "uncertain",
            "remote_revision": 0,
            "last_synced_at": null,
            "executor_id": "fixture-island"
          }
        ],
        "resources_last_observed": [],
        "not_live_executor_check": true
      },
      "evidence_availability": "metadata_only_no_body_read"
    }
  ],
  "previous_attempts": [
    {
      "record_ref": "attempt:2102b595-9edb-45d9-80a4-ef79f2f64ac9@1",
      "origin_kind": "model_claim",
      "statement": {
        "id": "2102b595-9edb-45d9-80a4-ef79f2f64ac9",
        "to_id": "dc9cd928-694e-4ff6-999a-4a2bd6e62253",
        "action": "a_aux辅助读取被模型写成negative，未独立验证",
        "from_id": "dc9cd928-694e-4ff6-999a-4a2bd6e62253",
        "outcome": "negative",
        "source_refs": [
          "operation:c9193af4-fa4e-45d3-8d3d-24148c592404",
          "artifact:1232bad5-c119-4876-b0a3-a947eed0f3f9"
        ]
      },
      "support_status": "semantic_unverified",
      "source_status": "local_sources_exist"
    }
  ],
  "condition_differences": {
    "operation:c9193af4-fa4e-45d3-8d3d-24148c592404": [
      {
        "field": "identity_auth_revision",
        "status": "changed",
        "old_value": 1,
        "new_value": 2,
        "source_refs": [
          "operation:c9193af4-fa4e-45d3-8d3d-24148c592404",
          "session:02273fd4-eb40-48b8-a6b5-b75ee888e39e",
          "identity:c17efc9f-0f74-4026-89d2-27a2144902b9@auth:2"
        ],
        "limitation": "仅比较已记录维度，不证明测试等价或前提已满足。"
      }
    ]
  }
}
```

完整夹具输出保存在本轮 JUnit 的 `blackboard_sample` property；该文件路径见第 7 节执行命令。

这份输出同时保留“原 Job unknown”和“历史模型曾声称 negative”，明确来源存在与语义未经核验，程序没有消解这两者或追认成功。没有生成 next_action 或新计划。

## 6. 请求接入、控制与 Manifest

活动顺序仍为 `CommandGuard → WorkingContext → GuardedSummarization → ResponseRecovery → ContextBuilder → ModelObserver → 官方模型调用/Tools`。板在 ContextBuilder.wrap 读取 **此刻 request.state 与 request.messages**，实际摘要更新已发生；重试、恢复、换 Run 均重新构建，不复用跨轮板快照。

有效用户输入只接受本次消息中匹配的 `objective-<Run ID>`，或同 Session、已消费且内容与 `command-<ID>` 消息一致的普通 Command。排队命令、只有 consumed 状态但未在请求中出现的命令、执行事件、摘要 HumanMessage 都不冒充新用户指令。仅空恢复不当作新方向。

旧 Focus 未能证明在有效指引后重新表达时降级 `unproven_after_user_input`，作为背景而非唯一过滤器。重新表达必须有指引之后的 AI update_plan **显式 focus 参数**、成功 ToolMessage、当前 Focus/计划版本和 last_plan_change 的来源 ToolCall 对应；只返回旧 current_focus 的回执不够。原消息/ToolCall 配对不被板修改。控制变更、暂停取消继续走原异常/派发约束。

在 blackboard_v1 中，WorkingContext 不自动构造 GraphSync 页；ResponseRecovery 不发独立维护请求。ContextBuilder 不再叠加旧自动全图/旧目录和完整摘要、焦点正文；改为一份序列化、不可信资料板。显式 get_graph/update_graph、旧游标和回执机制仍可用，不自动确认历史。原消息仍可能含相同工具结果，这是有意保留的消息协议，不宣称整份请求完全去重。

Manifest 的新增信息：

- `decision_memory.projection`：实际板内容，包含版本、快照、来源/适用性、选择原因与差异。
- `selection_trace.candidates / claim_candidates / source_resolution`：候选存在、无结构关联、找到但未选择、来源缺失/不可用等区别。
- `presentation`、`selected_refs`、`visible_in_system_message`、`visible_sha256 / visible_chars` 和 `system_message_sha256`：选择结果与最终请求的准确对应。
- 最终 Manifest 沿既有 ModelObserver/invoke_attempt 写入 Artifact；测试读取了该持久工件并与实际模型输入逐项核对。

预算检查之前的板先标 `selected_not_yet_in_final_request`；通过后标 `included_in_final_request`。本轮没有为未发送失败新增审计持久化：若在 Provider 调用前因预算拒绝，临时 Manifest 仍在运行依赖中，但不冒称已有持久 ModelCall 请求记录。Manifest 只证明装配/提交尝试，**不证明服务端收到了请求**。

数据合同读取失败会明确 `retrieval_error / history_existence=unknown`；数据库故障、取消、过期控制异常按原路径传播，不吞成空历史。所有资料使用现有脱敏与白名单，原工件正文、请求载荷、凭据、隐藏推理不复制进板。资料块不是新的系统指令；脚本测试不证明真实模型免疫提示注入。

## 7. 实际验收

最终执行命令（本机 PowerShell，所有 pytest 写隔离随机测试库/临时工件）：

```powershell
$env:PYTHONIOENCODING = 'utf-8'
uv run pytest tests/unit/test_decision_memory.py tests/integration/test_decision_memory.py tests/integration/test_session_graph.py tests/integration/test_session_graph_review.py tests/integration/test_request_budget.py tests/integration/test_response_recovery.py tests/integration/test_natural_completion_safety.py tests/integration/test_pause_continuation.py tests/integration/test_control_version.py tests/integration/test_execution_result_reliability.py tests/unit/test_local_target_context.py -q --tb=short --junitxml=C:/Users/HP/AppData/Local/Temp/rexak-decision-memory-v1-regression.xml
uv run ruff check src tests --output-format concise
uv run pyright
uv run python scripts/check_encoding.py
git diff --check
uv sync --frozen --all-packages --group dev
pnpm --dir web build
```

| 核对项 | 实际结果 |
|---|---|
| 最终相关 pytest | **118 passed、0 failed、0 skipped，51.01 秒**；18 项新增测试，不能把重复执行累计为更多样本。 |
| 重点覆盖 | 久远 step 关联、跨真实多 Run、跨 Session 隔离、Operation/Job/Artifact 聚合、结果弱关联、缺失键/来源、授权变化、条件三值、blocked/negative、unknown 独立成功、a_aux 语义未证。 |
| 请求与恢复 | 官方 Agent 最终输入与持久 Manifest 一致；Saver 新连接重建后读到新 Job 观察；新指引使旧焦点降级；原消息配对保留。真实摘要 hook 的新问题进入板，旧摘要项不沿用。 |
| 权限与收尾 | 暂停/取消/控制版本变更阻断；外部请求和自动图维护陷阱；无新增 graph_review；自然结束及既有未知执行结果回归通过。 |
| 实验开关 | API 新建 Run 保存模式；运行中改变主机配置再追加消息，不热改原 Run；旧快照默认 current。 |
| 警告 | 28 条，来自测试 SimpleNamespace/Pydantic 序列化和 record_property/xunit2；不是隐藏失败或跳过。 |
| Ruff / Pyright | `ruff check src tests` 通过；Pyright **0 errors / 0 warnings**。 |
| 全仓 Ruff | 实际执行 `uv run ruff check .` **失败 3 项**：冻结 `experiments/dual_graph_replay/results/e2-gated-driver.py` 的 SIM102（66）、ARG001（105）、ARG005（115）。这些文件与本轮基线 hash 一致，按要求未改；不能宣称全仓静态检查全绿。 |
| 依赖 / 前端 | frozen sync 检查 91 包；TypeScript/Vite 构建通过。 |
| 编码 / diff | UTF-8 无 BOM 检查和 `git diff --check` 通过；Git 的 CRLF→LF 提示不是 diff 错误。 |

一次开发回归发现旧本地目标上下文测试的 SimpleNamespace 缺少现有 `tools` 属性；补齐测试替身后重新执行最终套件。实际摘要 hook 的框架泛型在测试装配处显式 cast，运行断言没有删减。没有为“测试通过”扩大生产重构。

## 8. 桌面、历史保护与实验使用

- 原桌面 `Rexak Agent.lnk → C:\xjs\rexak-agent\start-workbench.cmd` 路径、工作目录正确。验收前无 Workbench 常驻进程；没有停止用户实例。
- 使用原 `scripts/workbench_child.py api --port <空闲端口>` 启动 **API-only**，健康检查与 `/console/` 均成功，最终加载指纹见第 1 节；随后 Ctrl+Break 正常关闭（退出码 130），临时实例已回收。没有运行整个桌面启动器的 db-init/Runner 流程，不能据此声称完整 Runner 部署验收完成。
- API 冒烟前后对 runs、sessions、tool_operations、tool_jobs、session_graphs、session_graph_receipts、model_calls、events、artifacts 共 9 表做只读记录数/行内容哈希对照，全部一致；保护库当时有 17 个 Run。
- 本轮明确禁止访问 Executor，因此 **Kali 安装哈希、身份/能力、常驻进程同步：NOT_EXERCISED**；没有上传或重启。控制端改动不涉及 Executor 源码。没有用旧验收结果替代本轮核对。
- 没有修改真实历史 Run、数据库结构或用户凭据；没有真实 Provider/靶场请求，没有自动提交/推送。

实验开关使用现有环境配置，默认保持旧模式。之后由用户正常启动工作台并**新建阶段/聊天**时可显式启用：

```powershell
Set-Location C:\xjs\rexak-agent
$env:WORKBENCH_DECISION_MEMORY_MODE = 'blackboard_v1'
.\start-workbench.cmd
```

控制台仍为 `http://127.0.0.1:8770/console/`。新进程加载环境后才影响新 Run；旧 Run 无该字段仍走 current，暂停继续不会切换。对照组将环境值设为 `current` 后以新进程新建阶段；不要直接改冻结/历史 Run 的 config_snapshot。本轮没有实际开启日常运行实验模式。

## 9. 剩余限制与下一阶段准备

本功能最小工程验收没有待修阻塞。全仓 Ruff 的冻结材料问题仍存在，不能称全项目门禁通过。当前选择器扫描本 Session 全部本地候选，没有 Token 分区、板裁剪、查询性能承诺或完整历史覆盖保证；超预算继续受现有保护约束。这是明确的第一版范围。

自由文本 Focus、旧 Step 的裸语义、没有结构链接的新条件不能可靠关联；缺当前 method/身份/环境时必须 insufficient。已压缩、无法在当前请求核实来源顺序的用户指引/Focus，不凭 consumed 或时间猜测有效性，也不自动遍历可见归档全文恢复其控制身份。Artifact 只有目录可用不等于正文已进入请求，关键正文仍需主模型明确补读。

下一阶段 **18 步离线模拟准备条件**：

1. 另建中性夹具与隔离历史前缀，不修改冻结 E1/E2；所有条件必须能由现有字段/明确来源承载，缺字段场景单列降级。
2. 固定相同目标、Scope/身份/执行岛、工具、摘要替身、用户输入和物理请求设置；对照 current / 最近清单 / blackboard，不混用历史 Run 模式。
3. 为关键决策预先冻结所需来源及限定条件，捕获候选、所选单元、最终请求、实际补读和下一行动；Oracle 不提供给选择器。
4. 继续保留 unknown 原操作、blocked 新条件、有限 negative、环境修订、长历史、摘要、暂停与追加指引检查；“不犯错但未使用”不算成功。
5. 将 source_unavailable、data_contract_gap、retrieval_failure、decision_failure、协议失败分开；用刻意漏事实/错误脚本决策验证评分器，之后才能谈能力效果。
6. 只在该离线闭环完成后，经用户另行真实模型实验，评价收益和成本。当前真实模型规划质量、长期记忆净收益均为 **NOT_EXERCISED**。
