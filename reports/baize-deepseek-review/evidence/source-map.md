# 证据索引：源码位置与判定等级

本文件是主报告的事实底座。每条结论标注等级：

- **S** = 源码已证明（本轮直接读取指定文件/行）
- **T** = 现有测试证明（本轮或既有报告运行通过）
- **D** = 项目文档声明（未用源码复核）
- **U** = 尚未验证 / 推测

前缀：`R:` = `C:/xjs/rexak-agent/`，`B:` = `D:/baize/BaiZe/`，
`N:` = `C:/Users/HP/go/pkg/mod/github.com/!autumn-27/norma@v0.4.3/`（SDK，本轮由 `go build` 落盘后可读）。

基线：R `94bd7317`（工作树 661 项改动，548 未跟踪，以工作树为准）；B `db6dc2c8`（开始时干净）。

---

## 1. Skill 基础设施

| 事实 | 等级 | 位置 |
|---|---|---|
| 技能格式遵循 agentskills.io：`name/description` 必填，`license/compatibility` 可选 | S | `N:skill/skill.go:22-42` |
| 只解析 8 个 frontmatter 字段，`allowed-tools`/`version`/`metadata` **不存在** | S | `N:skill/skill.go:248-257` |
| 模型首见仅 `name: description` 列表，注入位置是**工具描述**（`Spec.Prompt`） | S | `N:skill/skill.go:100-105` |
| 目录预算 8000 字符总量 / 单条描述 500 字符，超预算降级为**只列名字**，从不丢弃 | S | `N:skill/skill.go:94-97, 174-202` |
| 正文在调用后作为**独立 user 消息**注入（`Result.Extra`），不是 tool_result | S | `N:skill/skill.go:157-160`；`N:llm/skillmsg.go` |
| `${SKILL_DIR}` 路径替换 | S | `N:skill/skill.go:132-134` |
| `LoadDir` 只扫**第一层**目录或根下裸 `.md`；嵌套子技能不注册 | S | `N:skill/skill.go:207-243` |
| 正文整文件读取，无分页 | S | `N:skill/skill.go:227-231` |
| 技能可声明 `mcps:`，加载时解锁对应 MCP 工具 | S | `N:skill/skill.go:35-38, 152-156` |
| 加载器不执行脚本（仅 ReadDir/Stat/ReadFile） | S | 同上，全函数无 exec |
| 技能正文**不在**不可信围栏内 | S | `B:agent/untrusted.go:33-39` |
| 压缩后按 5000 token/技能、25000 token 总量重注入技能正文 | S | `N:compaction/compaction.go:350-351, 404-406` |
| 每 agent 技能可见性来自 DB，关闭=删除行 | S | `B:db/config.go:1009-1081`；`B:db/schema.sql:941-971` |
| 无可见技能时连 `Skill` 工具都不注入 | S | `B:server/assembly.go:94-96` |
| 无启动扫描、无文件监听；仅在装配与列表时 `LoadDir` | S | `B:server/assembly.go:44`；`B:server/server_mgmt.go:1009` |
| 无版本、无回滚、无打包导出 API | S | `B:server/server.go:1208-1228` 路由全集 |
| R 有 5 个稳定入口（search/load/read_resource/unload/run_script），支持分页检索 | S | `R:src/agent_workbench/tools/skills.py:46,59,86,95,108` |
| R 有不可变版本 + `package_hash` + 状态 schema v5 迁移 | D/S | `R:docs/skills.md:107-118`；表 `app.skill_versions` |
| R 目录预算 `WORKBENCH_SKILL_CATALOG_TOKENS=2000`、正文 `12000` | D | `R:docs/skills.md:47-53` |
| R 同时最多 20 个活跃技能 | D | `R:docs/skills.md:69` |

## 2. 延迟工具装配（B 独有）

| 事实 | 等级 | 位置 |
|---|---|---|
| 设计：保留可调用性但扣留 schema，仅名字进系统提示 | S | `N:tool/deferred.go:14-19` |
| 两个常驻访问工具 `SearchExtraTools` / `ExecuteExtraTool` | S | `N:tool/deferred.go:22-25` |
| `UnlockSet`：schema 扣留（deferred）与调用门控（unlock）**分离** | S | `N:tool/deferred.go:27-72` |
| `<available-deferred-tools>` 块渲染规则 | S | `N:tool/deferred.go:78-97` |
| 检索支持 `select:A,B` 精确与多词关键词（`__` 归一为空格） | S | `N:tool/deferred.go:151-201` |
| 执行前 `ValidateInput` 真实校验 JSON Schema | S | `N:tool/deferred.go:266-269`；`N:tool/schema.go:13` |
| 每次工具调用都在 harness 层校验 schema（不只延迟工具） | S | `N:harness/tools.go:42` |
| 未解锁时拒绝并提示"先加载提供它的技能" | S | `N:tool/deferred.go:258-261` |
| 宿主侧：全局 MCP 直接入块，技能门控的加载后才入块 | S | `B:server/assembly.go:213-244` |
| 会话恢复时按历史 `Skill` 调用重放解锁集 | S | `B:agent/deferred.go:29-51` |
| 常规工具行可标 `deferred`，同样走 search/execute | S | `B:db/tools.go:21`；`B:server/assembly.go:250-266` |

## 3. 动作分级 / 爆炸半径 / 死循环（B 独有）

| 事实 | 等级 | 位置 |
|---|---|---|
| 动作分级 A0–A4，确定性正则判定，就高不就低，不看模型自评 | S | `B:guard/action_tier.go:13-24, 53-99` |
| A4 例：`rm -r`、`DROP TABLE`、`mkfs`、`nc -e` | S | `B:guard/action_tier.go:55-68` |
| 预算：A2≤5、A3≤1、A4 恒 0，耗尽即停不追加 | S | `B:guard/action_budget.go:16-19, 43-75` |
| 循环指纹=动作+首 host+参数；60s 内 ≥3 次熔断；仅 A2+ | S | `B:guard/action_tier.go:132-146`；`B:guard/loop_detector.go:10-13, 44-61` |
| 分层顺序：技能正文拦截→分级门禁→Fence→用户规则/LLM 裁判 | S | `B:guard/guard.go:144-221` |
| 拦截文案刻意框为"平台管控·非目标防御"，防模型当 WAF 绕过 | S | `B:guard/guard.go:374-377` |
| R 的 `command_guard` 只做控制指令消费、租约/所有权与版本复核，**不做危险命令分级** | S | `R:src/agent_workbench/agent/middleware/command_guard.py:1-45` |
| R 的范围控制是 URL/host 级，且最终放行在 Executor | S | `R:src/agent_workbench/domain/scope.py:1-20, 115-185` |

## 4. MCP

| 事实 | 等级 | 位置 |
|---|---|---|
| B 三种传输：stdio / Streamable HTTP / legacy SSE | S | `B:server/mcpdiscover.go:26-60`；`B:mcphttp/client.go:1-9` |
| 协议版本常量 `2025-06-18` / 旧 SSE `2024-11-05` | S | `B:mcphttp/client.go:31-32` |
| 配置存 DB `mcp_servers`，`env` 在 HTTP 传输下兼作 header | S | `B:db/schema.sql:886-898` |
| **每次装配即连、用完即关**；无连接池、无懒连接、无自动重连 | S | `B:server/assembly.go:138-143, 267-271` |
| 装配期失败跳过该 server；运行期 `tools/call` 失败转工具错误结果 | S | `B:server/assembly.go:139-147`；`B:mcphttp/client.go:334-336` |
| 命名 `mcp__server__tool`；跨 server 碰撞先到者赢并落安全事件 | S | `B:mcphttp/client.go:35`；`B:server/assembly.go:160-168` |
| 工具发现结果缓存 `mcp_tools_cache`，供 UI 无连接展示 | S | `B:server/mcpdiscover.go:63-84` |
| B 对外 MCP Server：无状态 `/mcp`，仅 `initialize/ping/tools/list/tools/call` | S | `B:server/mcp_server.go:22-24, 193-238` |
| 白名单 12 工具，scope 为 read/task_create/task_control | S | `B:server/mcp_server_tools.go:45-161` |
| 令牌 `artex_mcp_` + scope + 企业范围 + IP 白名单 + Origin + 审计 | S | `B:server/mcp_server.go:242-265`；`B:server/mcp_server_access.go` |
| 直接复用 `createTaskFromRequest` / `m.Task` / `applyTaskControl` | S | `B:server/mcp_server_tools.go:199, 467, 559` |
| 无 resources/prompts 能力、无 Artifact/报告下载工具 | S | `B:server/mcp_server.go:205-210`；白名单表 |
| R 当前工作树**无** MCP client / server（仅 1 处注释） | S | `R:src/agent_workbench/runtime/recovery.py:499` |
| R 旧 `execution/ctfy_mcp.py` 仍在 HEAD，工作树已删（业务退役） | S | `git show HEAD:src/.../ctfy_mcp.py`；`R:docs/decisions/0029-local-generic-ultra.md` |
| R 有 REST + 默认 `/openapi.json`，非 MCP 语义 | S | `R:src/agent_workbench/api/routes.py`；`R:src/agent_workbench/api/auth.py:98-160` |

## 5. 多智能体协作

| 事实 | 等级 | 位置 |
|---|---|---|
| B 步骤账本 `activity`：node_id/worker/kind/tool/is_error/summary/detail/token | S | `B:db/exploration.go:1205-1226` |
| summary 首行 200 字；trace 工具再截到 100 字 | S | `B:agent/capture.go:112-137`；`B:agent/tools.go:1876-1893` |
| `get_worker_trace` 三用法：摘要流 / 关键词 / step_ids 详情（≤5 步） | S | `B:agent/tools.go:1894-2000` |
| 超 5 步返回 `omitted_step_ids` + 散文提示，不报错 | S | `B:agent/tools.go:1930-1965` |
| `search_all_worker_traces` 在 summary+detail 上 ILIKE，**排除调用者自身** | S | `B:agent/tools.go:2003-2040` |
| `list_worker_traces` 只列已执行意图，先取 500 再筛，非无限分页 | S | `B:agent/tools.go:2052-2075` |
| 三个 trace 工具措辞含"通常不推荐使用" | S | `B:agent/tools.go:2005, 2055` |
| 意图领取为 CAS：`state='open' → 'running'` 单条 UPDATE | S | `B:db/exploration.go:1176-1187` |
| Worker 工具集**无** `add_intent`/`graph_overview`/`list_facts` | S | `B:agent/tools_insert.go:653-672` |
| Planner 22 工具含 `add_intent/prove_goal/kill_work/steer_work/graph_overview` | S | `B:agent/tools.go:2106-2129` |
| `delegate_task` 并行扇出：MaxConcurrency 4，goal≤16000 字符，role leaf/orchestrator，toolsets 必须是父集子集 | S | `B:agent/delegation/delegate_tool.go:72-73, 88-98, 167-185` |
| B 另有一套"房间/lead 路由/@提及"群聊栈（与渗透栈并行） | S | `B:agent/group/lead.go:1-30`；`B:agent/group/room.go` |
| R Worker allowlist：read/bash/edit/write/grep/find/skill_script + list_evidence/read_evidence/report_finding/work_item (+graph_*) | S | `R:src/agent_workbench/domain/agent_delegations.py:188` |
| R Worker→Main 单向上报：序号游标 + 不可信围栏 + 与 MissionEvent 去重 | S | `R:src/agent_workbench/agent/middleware/collaboration.py:19-99` |
| R 上报前校验证据/输出引用可达，写 `verification=unverified_candidate` | S | `R:src/agent_workbench/domain/collaboration.py:137-169` |
| R Main→Worker：delegate/get(history_cursor, findings_after)/wait/cancel/send_message | S | `R:src/agent_workbench/tools/delegation.py:29-121` |
| R Worker 可创建 Work Item（含 start_inline 原子内联） | S | `R:src/agent_workbench/domain/work_items.py:144-270`；`R:domain/work_item_channel.py:61` |
| R 共享工作市场自动调度：`ready_for_attempt(limit=8)` | S | `R:src/agent_workbench/domain/work_items.py:503-537` |
| R Main 每轮上下文含 objective/constraints/work_summary/plan/active_leads/pending_jobs + 只读 working_view + Decision Blackboard + scope + adaptive shared_graph | S | `R:src/agent_workbench/agent/middleware/context_builder.py:409-429, 461-469` |
| R 共享图为双图（information/attack），关系状态 observed/hypothesis/refuted/superseded，尝试结果 success/negative/blocked/unknown | S | `R:src/agent_workbench/domain/graph_read.py:15-58` |
| R 图读取三级披露 overview→query→full，预算 4096，超限退化为 omitted | S | `R:src/agent_workbench/domain/graph_read.py:35-91` |
| R Worker 读图需 HMAC + 远端 A2A 身份 + allowlist 三重校验 | S | `R:src/agent_workbench/domain/worker_graph.py:28-58` |
| R 无 Worker↔Worker 直连通道（无 peer 消息工具） | S | 工具清单与 allowlist 全集，未见同类入口 |

## 6. 图 / 记忆 / 证据 / 报告

| 事实 | 等级 | 位置 |
|---|---|---|
| B 探索图四表：explorations / nodes / edges / anchors；节点 7 类，边 5 类 | S | `B:db/schema.sql:153-276`；`B:db/constants.go:4-40` |
| 规划器每轮**预注入**图概览，模型无需调用 | S | `B:agent/planner.go:289, 390`；`B:agent/tools.go:363` |
| coldgraph 纯算法：R=6 轮不活跃为冷、K=2 才折叠；并查集分块 | S | `B:agent/coldgraph.go:45, 105, 210, 285` |
| 压缩阈值 minor N=20 / major M=8，冷却 60s | S | `B:agent/compaction.go:68-71` |
| digest 落库为节点 + `covers` 边，可 `expand_digest` 展开 | S | `B:db/digest.go:122-201`；`B:agent/tools_digest.go:121` |
| B 记忆检索=ILIKE + tsvector 多信号打分，**无向量** | S | `B:db/memories.go:299-317` |
| B 记忆注入预算 4000 字符、取 12 条、超预算整条丢弃并提示 | S | `B:server/memory.go:22-41`；`B:agent/memory.go:75-122` |
| B 对话后自动抽取记忆，salience 上限 0.7，最多 5 条 | S | `B:agent/memory_extract.go:24-26, 108` |
| B 证据三档：`self_claim` / `local_effect` / `remote_verified` | S | `B:db/findings.go:85-127` |
| 模型只能声明前两档；`remote_verified` 只由复测路径升级 | S | `B:db/findings.go:85-95`；`B:db/finding_retests.go:256-259` |
| 证据正文按 sha256 内容寻址落 `evidence/blobs/<xx>/<hash>.bin`，写时校验长度与哈希 | S | `B:evidence/store.go:42-60, 154-201` |
| 流量与证据解耦：原流量可删，快照留存（`source_traffic_id` 无外键） | S | `B:evidence/store.go:1-2`；`B:db/schema.sql:1283` |
| 去重不是哈希键：同类型/资产重叠/同名打分 + 人工否决表 | S | `B:db/finding_cases.go:808-843` |
| 复测有唯一活跃约束、独立会话、verdict 单次写入 | S | `B:db/schema.sql:1265`；`B:db/finding_retests.go:183-259` |
| 被动流量录制：内嵌 go-mitmproxy，SQLite + FTS5 + 内容寻址 blob | S | `B:traffic/traffic.go:40-98, 480-570` |
| Repeater 重放接口 | S | `B:server/repeater.go:60` |
| 报告格式：Markdown / HTML(A4 可打印) / CSV / md-zip / JSON；**无 Word/PDF 生成** | S | `B:report/report.go:51`；`B:report/html.go:57`；`B:report/findings.go:50,111,166` |
| 报告写回带 `evidence_version` 乐观锁，版本不符标"详细报告待更新" | S | `B:server/orchestration.go:497`；`B:report/findings.go:205` |
| R findings 有 `status=candidate/confirmed` + `verification_id` 强制验证链 | S | `R:src/agent_workbench/persistence/tables.py:496-521` |
| R 资产按 URL/identity 登记，可按键查询 | S | `R:src/agent_workbench/domain/assets.py:28, 96` |

## 7. 未能验证（明确边界）

- **U** 两套系统的真实任务完成率、协作效率差异：本轮无真实模型/靶场实验。
- **U** B 的模型是否会按预期先看技能列表再调用 `Skill`：提示层行为无法由源码证明。
- **U** B 8000 字符目录、30000 字符工具输出对应的真实 token 数（跨厂商 tokenizer 差异）。
- **U** B 的静态正则预检（技能正文/脚本）对真实恶意样本的覆盖率与绕过面。
- **U** B `mcphttp` 是否处理 `nextCursor` 分页发现：`Tools()` 未见 cursor 参数（倾向"未处理"，但 SDK 侧 wrapper 未全读，标为倾向性判断）。
- **U** R Worker 在新 Pi 实例创建后是否自动重建活跃技能集合（本轮未测，历史续用路径未验证）。
- **U** R 前端 Skill/MCP 页面的完整交互（仅读代码与 API 契约，未做浏览器操作）。

## 8. 本轮实际运行记录

见同目录 `test-log.md`。
