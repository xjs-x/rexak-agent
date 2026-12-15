# rexak-agent × BaiZe 深度对照研究

**范围**：Skill 基础设施、工具系统与实际能力、MCP 双向能力、多智能体协作、图/记忆/证据/报告、可落地改进方案。
**性质**：只读研究 + 隔离测试 + 方案设计。**未修改任何功能代码、测试或配置**，未新增迁移，未恢复历史任务，
未触碰日常工作库，未运行真实模型与真实靶场。
**基线**：R = `C:/xjs/rexak-agent@94bd7317`（工作树 661 项未提交改动，以工作树为准）；B = `D:/baize/BaiZe@db6dc2c8`（开始时干净）。

证据等级贯穿全文：**S**=源码证明，**T**=测试证明，**D**=文档声明，**U**=未验证推测。
逐条路径:行号见 [`evidence/source-map.md`](evidence/source-map.md)，实测命令与输出见 [`evidence/test-log.md`](evidence/test-log.md)。

---

## 0. 先给结论

1. **不要换架构。** rexak 的「自主 Main + 独立 Worker + 可选 Work Item + MissionEvent + Artifact + Checkpoint」
   在"模型自主性"和"长期任务一致性"两件事上不弱于 BaiZe，部分维度更强（Worker 可自建工作、共享图带结构化
   假设/反证状态、证据引用做可达性校验）。BaiZe 的 Planner→Intent→Worker 是**以调度为中心**的设计，
   换成它意味着放弃"Main 自主判断何时结束"——这正是 0030/0031 明确锁定不让位的东西。

2. **Skill 不需要重建，只需要两个补口。** rexak 已有统一根目录、显式发布、不可变版本、按需加载、
   资源分页、脚本分发、前端管理（S：`docs/skills.md` 与 `tools/skills.py`）。BaiZe 的 Skill 机制反而更简陋
   （无版本、无检索、只扫一层目录）。真正值得借的只有一件事：**Skill 加载时解锁一组工具**。

3. **最有价值的三个真实缺口**（按"影响任务完成率"排序）：

   | 缺口 | 现状 | 影响 |
   |---|---|---|
   | 跨 Worker 的**过程**复用 | 只能复用数据与结论，拿不到"别人试过什么、为什么失败" | 重复踩坑，长任务里最贵的浪费 |
   | **危险动作分级**与爆炸半径预算 | `command_guard` 只管控制指令；范围控制是 URL 级 | 自主性越强，误伤面越大 |
   | **MCP 双向通道** | 当前为零 | 接不进外部工具生态，也对外不可被调用 |

4. **一项 rexak 领先、不要照抄反向改的**：BaiZe 的 Worker **不能**创建新探索方向（`WorkerTools` 无 `add_intent`），
   只能写 fact 等 Planner 决定；rexak 的 Worker 可以直接 `work_item create` 并进入共享调度。这一条不要退回去。

5. **工具数量不是能力。** BaiZe 有 562 个 Go 文件、数百个 API 路由、12 个对外 MCP 工具，
   但它的"实际测试能力"里同样没有 sqlmap/xray/二进制逆向/登录态管理（S）。rexak 通过 Kali Executor +
   bash 覆盖了其中大部分。差距集中在**封装**与**证据留存**，不在"有没有 nmap"。

---

## 1. 两个项目的完整能力对照

判定口径（严格区分，避免把"实现方式不同"误判成"缺失"）：

- **已具备**：源码有完整链路，模型可达。
- **底层有、缺封装**：能力真实存在（多为 bash/Kali 可达），但没有类型化工具、没有结构化回执。
- **等价实现**：目的相同，组织方式不同。
- **真缺口**：审查范围内找不到任何路径。

| 能力域 | rexak-agent | BaiZe | 判定 |
|---|---|---|---|
| 长期目标实体 | Mission + `completing` 结算窗口 | Task + Planner 事件循环 | 等价（R 语义更严） |
| 主循环 | 官方 `create_agent` + middleware | norma harness + 自建 Planner | 等价 |
| 任务分解者 | Main 自主（无固定规划器） | 固定 Planner 每轮读图造 intent | **不同哲学**，R 保留 |
| 工作单元 | Work Item（可 claim/额度/内联） | intent（Planner 建，Worker CAS 领取） | 等价，R 更灵活 |
| Worker 能否新建方向 | **能**（work_item create） | **不能**（仅 record_fact） | **R 领先** |
| 并发调度 | `ready_for_attempt` 槽位制 | `ClaimIntent` CAS + 引擎派发 | 等价 |
| 重要结果上报 | `report_finding`→校验→MissionEvent | `record_fact`/`report_finding`→图 | 等价 |
| Main→Worker 补充 | `send_delegated_message` | `steer_work` / `hint` | 等价 |
| Main 读 Worker 过程 | `get_delegated_task(history_cursor)` | `get_worker_trace`（3 用法） | 等价，B 更细 |
| **Worker 读其他 Worker 过程** | **无** | `search_all_worker_traces` | **真缺口（R）** |
| Worker↔Worker 直连消息 | 无 | 无（群聊栈是独立设施） | 都不具备 |
| 共享图 | 双图 + 关系状态 + 预算披露 | 探索图 + 概览预注入 | R 结构更严，B 注入更主动 |
| 图冷热压缩 | 有界上下文 + 摘要 | `coldgraph` 折叠 + `expand_digest` | **B 更成熟**（长任务） |
| 证据分级 | candidate/confirmed + verification_id | self_claim/local_effect/remote_verified | **B 三档更细** |
| 证据版本一致性 | 有报告版本 | `evidence_version` 乐观锁 + 过期标记 | B 更显式 |
| 被动 HTTP 流量 | 无代理录制 | 内嵌 mitmproxy + FTS + blob | **真缺口（R）** |
| 请求重放（Repeater） | 无 | 有 | **真缺口（R）** |
| 报告 | Markdown + HTML 工件 | MD/HTML/CSV/md-zip | 等价（R 够用） |
| Skill 机制 | 版本化 + 检索 + 脚本分发 | 单目录 + 元工具 + 工具解锁 | **R 更强，B 有一招可借** |
| 延迟工具装配 | 无 | `SearchExtraTools/ExecuteExtraTool` | **真缺口（R）** |
| MCP Client | 无 | stdio/HTTP/SSE | **真缺口（R）** |
| MCP Server | 无 | 无状态 `/mcp` + 令牌 scope | **真缺口（R）** |
| 危险动作分级 | 无（仅 URL 范围） | A0–A4 + 预算 + 循环熔断 | **真缺口（R）** |
| 长期记忆 | MemoryStore + candidate + 历史续用 | 三级 scope + 自动抽取 + 实体图 + 管理页 | 等价，B 的 UX 更完整 |

---

## 2. Skill 系统专项

### 2.1 结论

> **rexak 已经具备一套统一、简洁、可扩展、适合模型自主使用的 Skill 机制。**
> 它最大的问题不是机制，而是"还没被真实的大库压过"。BaiZe 的 Skill 系统在工程上**更弱**，
> 唯一值得移植的是它把 Skill 当成"工具授权的钥匙"这一层语义。

### 2.2 BaiZe 的真实实现（S，本轮已读 SDK 源码）

早前无法确认的部分，本轮通过 `go build` 落盘 SDK 后直接核实。要点：

- **格式**：agentskills.io 开放标准（`name`/`description` + 可选 `license`/`compatibility`），
  兼容 `whenToUse`、`mcps`。`N:skill/skill.go:22-42, 248-257`
  → 注意：**没有** `allowed-tools`、`version`、`metadata`。仓库里带 `allowed-tools` 的技能是无效声明。
- **发现**：只有两种时机触发 `LoadDir`——agent 工具装配时、管理页拉列表时。**无启动扫描、无 watcher**。
  `LoadDir` 只扫一层（子目录或根下裸 `.md`），嵌套 818 个子技能不会被逐个注册。`N:skill/skill.go:207-243`
- **披露**：模型首见只有 `- name: description` 列表，且注入位置是 **`Skill` 工具的 description**，
  不是 system prompt。`N:skill/skill.go:100-105`
- **预算**：目录 8000 字符封顶、单条描述 500 字符；超预算后剩余项**降级为只列名字**（从不丢弃）。`N:skill/skill.go:94-97, 174-202`
- **正文注入**：调用后正文作为**独立 user 消息**（`<system-reminder>` 包裹）进入对话，tool_result 只是一句回执。
  这样做的目的是让压缩后能原文重注入。`N:skill/skill.go:157-160` + `N:compaction/compaction.go:350-351, 404-406`
- **资源**：没有专用读取器，靠正文里的 `${SKILL_DIR}` 绝对路径 + 通用 Read/Glob/Grep 自行读取。
- **信任**：技能正文**被明确排除**在不可信围栏之外（`B:agent/untrusted.go:33-39`），只有正则预检 +
  用户 deny 规则 + tree-hash 溯源三道"规则型"防线，**没有** 结构化隔离。
- **执行**：加载器不执行任何脚本；脚本能否跑取决于 agent 有没有 Bash。
- **版本**：没有。改了就是改了，无回滚、无并发安全基线。
- **工具解锁**（唯一亮点）：技能 frontmatter 可写 `mcps:`，加载时把对应 MCP 工具加入 `UnlockSet` 并渲染名字块。
  `N:skill/skill.go:35-38, 152-156`；宿主侧 `B:server/assembly.go:213-244`

### 2.3 rexak 现状（S/D）

| 维度 | rexak | 评价 |
|---|---|---|
| 统一根目录 | `WORKBENCH_SKILLS_ROOT`，缺省 `data/skills/user` | 与 B 同构，够用 |
| 发布模型 | 显式 rescan/import → 不可变版本 + `package_hash` | **强于 B**（B 无版本） |
| 发现 | 5 个稳定入口，`search_skills` 带 `cursor/limit` + 关键词 | **强于 B**（B 只有全量列表） |
| 渐进披露 | 目录→正文→资源三层，资源按 `offset/limit` 分页 | 与 B 等价，更规整 |
| 上下文预算 | `CATALOG_TOKENS=2000` / `CONTEXT_TOKENS=12000`，最多 20 个活跃 | 与 B 的 8000 字符同量级 |
| 脚本 | 包哈希分发到 Kali，`skill-output/<调用ID>/`，复用命令台账 | **强于 B**（B 靠裸 bash） |
| 恢复 | 活跃技能固定 `version_id + package_hash`，靠 checkpoint | **强于 B**（B 靠消息文本重放） |
| 工具解锁 | **无** | 唯一实质缺口 |
| 大库浏览 | 可搜索分页，但无任意深度自动发现、无目录树视图 | 体验缺口，非机制缺口 |
| 依赖诊断 | `rexak.yaml requires` 有声明，缺"可用/缺失/未知"的可见回执 | 小缺口 |

### 2.4 该做什么

**不要**移植 BaiZe 的技能内容，**不要**换掉现有机制。只做两件事：

1.（可选）`rexak.yaml` 增加 `tools: [{server_id, names}]`，Skill 加载时把这批工具加入**当前会话的可见/可调用集合**。
   注意三个约束：只做**交集**（用户配置 ∩ delegation allowlist），绝不提升权限；
   只影响可见性与门控，不是授权来源；目录快照要记录依赖版本，旧技能无此字段按原行为跑。
2. 大库体验：`GET /skills/root-status` 只读回执（配置根、上次扫描、诊断）+ 目录前缀过滤 + `files_cursor`。

> 判定：**Skill 基础设施不是本轮的主要矛盾**。把它冻结，把精力放到第 5 节的协作缺口上。

---

## 3. 工具系统覆盖与实际缺口

按你要求的三分法逐项判定（不做"名字对照"）。

### 3.1 真缺口（底层也不存在）

| 能力 | 证据 | 影响 | 建议 |
|---|---|---|---|
| **被动 HTTP 流量录制** | R 无代理；B 内嵌 mitmproxy 全量落 `exchanges` + FTS5 + 256KB 溢出 blob（S: `traffic/traffic.go:40-98, 480-570`） | 模型"看过但没写进 finding"的响应永久丢失；复现与报告取证只能靠当时抓的 artifact | 中期。不是装个代理，而是要解决"控制端不解密、执行端录制、工件回传"的链路 |
| **请求重放** | R 无；B 有 `POST /api/repeater/send`（S: `server/repeater.go:60`） | 验证一个猜测要模型重写一遍请求，易漂移 | 可与上条合并：有录制才有重放 |
| **动作分级与爆炸半径** | R 的 `command_guard` 只处理控制指令/租约（S: `middleware/command_guard.py:1-45`） | bash 在 Kali 上无差别可执行 `rm -rf`/`DROP`/横向扫描 | **优先**，见 §7.2 |
| **MCP Client / Server** | R 全树无实现（S） | 接不进生态，也不可被外部 Agent 调用 | 见 §4 |

### 3.2 底层有、缺封装（最容易被误判为"缺失"）

| 能力 | R 的底层 | 缺什么 | 值不值得补 |
|---|---|---|---|
| Worker 端 HTTP | Kali bash + curl；Main 有类型化 `http` | Worker 无 `http` 类型化工具 → 请求参数、状态码、响应头无结构，靠模型从 stdout 里抠 | **值得**（中等）。补 `http` 到 worker allowlist 比分发 bash 更可审计 |
| Worker 端浏览器 | Kali 可跑 playwright CLI | 无会话/句柄归属，Cookie 不落地为工件 | 中等；先做登录态登记，不做全自动浏览器 |
| Cookie / 登录态管理 | 无统一模型；B 也只有"登记"（`CredentialAccount.Cookie`）而非会话复用（S） | 两边都缺 | **不急**。B 也没解决，不是可抄对象 |
| 二进制分析 | Kali 自带 objdump/gdb/strings/binwalk | 无类型化封装、无结构化回执 | **不急**。bash 可达；真实瓶颈是模型会不会用，属提示词/技能域 |
| 网络诊断 | nmap/dig/httpx 都在 Kali | 同上下 | 不急，同上 |
| 资产查询 | 有 `assets` 域 + API | 模型侧无 `list_assets` 类工具（B 有 DSL 查询） | 值得补一个只读查询工具（低成本） |
| 外部 CLI 调用 | `run_command`/`run_script`/PTY + Job 台账 | 无"命令模板化"（B 有 `kind=command` 自定义工具） | 可选；rexak 已有 execution templates |

### 3.3 等价实现（不要动）

命令执行、文件读写编辑、后台 Job、输出归档、取消/超时、artifact 内容寻址、Main 的 HTTP/浏览器 —— 目的都达到了，
只是组织不同。**不要**因为 BaiZe 叫 `Bash`、rexak 叫 `run_command` 就认为有差距。

### 3.4 一处需要纠正的直觉

BaiZe 的工具目录（`tools` 表 + `ToolResolve`）看起来像"运行时工具市场"，但**handler 永远在代码里**，
DB 只能改描述、默认值、启用与 agent 绑定（S: `agent/toolcatalog.go:14-15` 注释明说）。
它不是"模型自己造工具"，只是"运营改文案"。rexak 若要做同类能力，价值在**描述可运营 + 可见性可配**，
不在"动态注册代码"。

---

## 4. MCP Client / Server 专项

### 4.1 BaiZe 的真实形态（S）

**Client**：
- 三种传输：stdio / Streamable HTTP / legacy SSE（`server/mcpdiscover.go:26-60`，协议 `2025-06-18`）。
- 配置存 DB `mcp_servers`，`env` 在 HTTP 下兼作 header。
- **每次 agent 装配即连、用完即关**（`server/assembly.go:138-143, 267-271`）：无连接池、无懒连接、无自动重连。
- 装配期失败 → 跳过该 server 并记日志；运行期 `tools/call` 失败 → 转成工具错误结果给模型。
- 命名 `mcp__server__tool`，跨 server 碰撞先到者赢并落安全事件（`assembly.go:160-168`）。
- 工具默认 **deferred**（schema 扣留）＋ `UnlockSet` 门控。

**Server**：
- 无状态 `POST /mcp`，只支持 `initialize/ping/tools/list/tools/call`，**无 SSE 会话、无 resources、无 prompts**。
- 12 个白名单工具（任务查询/建/控 + 漏洞 + 企业 + 分类 + LLM 档案），scope 三档（read/task_create/task_control）。
- 鉴权：`artex_mcp_` 令牌 + scope + 企业范围 + IP 白名单 + Origin 校验 + 调用审计。
- **直接调用内部服务**（`createTaskFromRequest`/`m.Task`/`applyTaskControl`），不绕 HTTP，不建第二套任务系统。
- 无 Artifact/报告下载工具。

### 4.2 rexak 现状与最小方案

现状：**零**。旧的 `ctfy_mcp.py` 是 CTFy 平台专用客户端，随业务退役删除（S: `decisions/0029`），
不能当作"已有通用 MCP"。

建议形态（不建第二套任务系统）：

```
contracts/mcp.py         ServerConfig(稳定 id, transport, endpoint/command, secret_ref, enabled, roles)
                         ToolRef / ResourceRef / ConnectionStatus —— 配置身份与运行状态分离
integrations/mcp/        用官方 Python SDK（不要手写 JSON-RPC）；初始化/stdio/HTTP，SSE 按需
                         catalog：tools/list（含 cursor 分页）+ resources/list，缓存可重建
tools/mcp.py             发现结果 → 类型化工具；执行前 OperationRegistry.prepare；
                         响应原件落 Artifact，ToolResult 只给摘要 + 引用
api/mcp.py + 前端       连接测试 / 发现 / 启停 / Agent 绑定 / 错误状态
```

四条硬约束：

1. **副作用不重放**。连接断了可以重连；**已提交 `tools/call` 但响应不明**必须走现有 unknown 语义，
   不能因为"重连成功"就再发一次。
2. **命名空间用稳定 `server_id`**，不要用可改的显示名（B 用 `m.Name` 同时当命名空间与 owner，同名行会互相放行，是弱点）。
3. **凭据不进工具目录、不进 Worker**。
4. **schema digest 固定**：运行中不悄悄替换已绑定的工具；新 schema 只对下一个 Run 生效。

**Server 侧**最小门面（复用领域服务，不经本机 HTTP 绕行）：

| 工具 | 复用 |
|---|---|
| `list_missions` / `get_mission` | `domain/missions.py` |
| `list_work_items` / `get_work_item` | `domain/work_items.py`（保留 Attempt/Claim/unknown 来源） |
| `list_operations` / `get_operation` | 现有操作台账 + Artifact 引用 |
| `read_artifact` | 既有分页与权限 |
| `control_mission` | `/missions/{id}/control` 同一条领域链 |
| `add_guidance` | 现有用户输入/Mission 唤醒路径（低信任进入） |

先只读、后控制；长任务立即返回 Mission ID，查询走现有服务，**不在 MCP 请求里另起执行循环**。

---

## 5. 多智能体协作专项（重点）

### 5.1 先看清两边的信息流

**BaiZe**（S）：

```
Planner ──add_intent──► 探索图(intent)  ──ClaimIntent(CAS)──► Worker
   ▲                        ▲                                   │
   │                   record_fact / report_finding              │
   └──── graph_overview（每轮预注入）────────────────────────────┘
                                  activity（每步 summary 200 / detail 全文）
                                     ▲
                    search_all_worker_traces / get_worker_trace ┘  ← 任意 Worker 可读
```

关键点：**`activity` 是"过程"的权威账本**，Worker 可跨意图检索它，这是 BaiZe 协作质量的主要来源。
另有一套 hermes 式 `delegate_task`（扇出子代理，`MaxConcurrency=4`）和房间/lead 群聊栈，与渗透主循环并行，
**不是同一套东西**，不要混为一谈。

**rexak**（S）：

```
Main ──delegate_task──► AgentDelegation（固定 handoff/authorization）──A2A──► Pi Worker
  ▲                                                                          │
  │◄── report_finding（候选）→ 证据/输出引用校验 → MissionEvent ──────────────┤
  │◄── work_item create（可 start_inline 原子内联）→ ready_for_attempt ───────┤
  │                                                                          │
  └── get_delegated_task(history_cursor) / list_work_items / 共享图 ──────────┘

Worker 可见：read/bash/edit/write/grep/find/skill_script
           + list_evidence / read_evidence / report_finding / work_item
           + graph_overview / graph_query / read_shared_graph（开关开启时）
```

### 5.2 四个问题，逐一回答

#### Q1：Worker A 调查过某方向但没形成 Finding，Worker B 后来遇到同一问题，能否主动发现并复用 A 的证据？

**能复用"数据"和"结论"，不能复用"过程"。**

- ✅ B 可以通过 `list_evidence` / `read_evidence` 拿到**同一会话**的全部工件（curl 响应、截图、文件），
  按 `source_url` 过滤。`R:domain/worker_evidence.py:45-151`
- ✅ B 可以通过共享图看到 A 产生的**结构化结论**：关系状态区分 `hypothesis`/`refuted`，尝试结果区分
  `success`/`negative`/`blocked`/`unknown`。`R:domain/graph_read.py:45-58`
- ❌ B 拿不到 A 的**过程**：跑过哪些命令、哪一步报错、参数是怎么试的、哪条路已经证明走不通。
  这些信息只存在于 A 的 Pi 会话历史里，而 R 没有对外暴露"跨 Worker 过程检索"的入口。

这是最有价值的缺口：**失败路径的信息量通常大于成功路径**，而失败路径恰恰不会被写进 finding。

**BaiZe 的做法**（S）：
- `activity` 表按 `(exploration, node=intent, worker)` 记录每一步，`summary` 首行 200 字、`detail` 全文。
- `search_all_worker_traces(q)`：在 summary+detail 上 ILIKE，**自动排除调用者自己的意图**，返回带 `intent_id` 的摘要。
- `get_worker_trace(intent_id, step_ids=[...])`：一次最多取 5 步全文，超出返回 `omitted_step_ids` + 散文说明，
  **不报错**——让模型自己判断是否值得再取。
- 三个工具的措辞里都写着"通常不推荐使用，因为系统中已经给了大部分信息了"（S: `tools.go:2005, 2055`）。
  这个"主动劝阻过度检索"的设计值得学：工具存在，但不鼓励滥用。

#### Q2：Worker A 发现新方向，能否让其他 Worker 继续推进，而不必等 Main 逐项分配？

**rexak 已经支持，而且比 BaiZe 强。**

- R：Worker 可 `work_item create`（含 `start_inline` 原子绑定当前宿主），未内联的进入共享池，
  Runner 的 `ready_for_attempt(limit=8)` 在 Mission 开放、有空槽位时自动起尝试（S: `domain/work_items.py:144-270, 503-537`）。
  **Main 不参与分配**。
- B：Worker 工具集**没有** `add_intent`（S: `tools_insert.go:653-672`），只能 `record_fact` 写事实，
  由 Planner 下一轮从 `graph_overview` 看到再决定要不要开新 intent。

**结论：这一项不要借鉴，反而要保护。** 唯一可补的是"可见性"——Main 需要知道"这条工作是谁提出的、
基于哪条证据"，R 已有 `origin_delegation_id` / `source_work_item_id`，够用。

#### Q3：不同 Worker 能否交换重要假设、反证和中间结果，同时避免大量普通工具输出占用上下文？

**交换"结论"的机制够了，交换"假设"的通道偏窄。**

- R 的双图本身就是"假设板"：边有 `observed/hypothesis/refuted/superseded` 状态，
  且读取走三级披露（overview→query→full，overview 默认预算 4096 token，超限退化为 `omitted` 并说明怎么取）。
  这比 BaiZe 的 fact 节点更适合表达"我怀疑 X，但已被证伪"。
- 但 **Worker 只能写 finding**（候选弱点）。`record_observation_ref` 在 `src/` 里**没有生产调用方**
  （只在测试里用），也就是说 Worker 无法主动把"假设/反证"写进共享图，只能逐条上报 Main 或写进 finding。
- BaiZe 也没有 Worker→Worker 直连消息；它靠 `record_fact` 把中间结论写进共享图，别的 Worker 读图。

**可落地的小改动**：给 Worker 一个低信任的 `publish_observation`（或允许 `work_item` finish 时附带
`hypothesis/refutation` 字段），写入时统一标 `verification=unverified_candidate` + `source_delegation_id`，
**不冒充事实**。这比开一条"Worker 群聊"便宜得多，也符合 0031 的候选/确认边界。

#### Q4：Main 能否及时掌握全局状态，并在发现重要反证后调整决策？

**已经够用，且比 BaiZe 更省上下文。**

- 推送：MissionEvent（重要发现/完成/阻塞/回顾到期）+ 稳定消息 ID + 同 checkpoint 提交回执（S: `0030`）。
- 拉取：`list_work_items` 返回 mission 预算与各状态计数；`get_work_item` 下钻结果与来源。
- 每轮上下文：objective/constraints/work_summary/plan/active_leads/pending_jobs + 只读 working_view +
  Decision Blackboard + scope + 自适应的 shared_graph（S: `context_builder.py:409-469`）。
- BaiZe 的差异是"每轮**预注入** graph_overview（含 goals/hints/open_intents/recent_facts/coverage/cold_digests）"，
  模型不用调；R 是"按需调用 + 事件推送"。

**判断：R 的方式更适合长任务**（不会每轮固定烧一份图快照），但有一个真实弱点——**Main 在空闲被唤醒时，
可能不知道该看什么**。建议不引入"每轮全量注入"，而是在两个时刻注入一个极小的**状态摘要**（≤400 字符）：
被 MissionEvent 唤醒时、以及 `no_work` 回顾时。内容只放"未结算工作数 / 最近三条反证 / 预算余量"。

### 5.3 协作能力的净判断

| 维度 | 谁更好 | 理由 |
|---|---|---|
| 自主性 | **R** | Main 自主判断结束；Worker 可自建工作 |
| 过程可复用 | **B** | 只有 B 有跨 Worker 过程检索 |
| 结论结构化 | **R** | 双图 + 状态语义 + 预算披露 |
| 长期一致性 | **R** | Mission 结算窗口、控制版本、unknown 语义、锁顺序 |
| 并发安全 | **R** | 0031 与 1128 验收有真实 deadlock 复现与修复证据 |
| 上下文经济 | **R** | 按需 + 预算裁剪，不做每轮全量注入 |

---

## 6. 图、记忆、证据、报告专项

### 6.1 图

- **R**：双图（information/attack），关系状态四档、尝试结果四档，读写分离，Worker 读图走 HMAC+远端身份+allowlist 三重校验。
- **B**：探索图（7 类节点/5 类边）+ 资产图，**每轮预注入概览**；`coldgraph` 用"R=6 轮不活跃为冷、K=2 才折叠"
  把冷节点折成 `digest` 节点（`covers` 边保留成员，可 `expand_digest` 还原），是**为超长任务准备的内存管理**。
- 差距：R 没有"把已冷却的子图折叠成一段摘要"的能力。R 的压缩是**上下文级**（消息），
  B 的是**图结构级**（节点可展开）。任务跑到第 100 轮时，这个差别会显现。
- 但**不要照搬**：B 的折叠依赖 `round_no` 这种"轮次"概念，R 的 Run 边界不连续（会 sleep/wake）。要做得基于
  "最后一次被引用的证据时间/修订号"，而不是轮次。

### 6.2 记忆

- **B**：`global/company/task` 三级 scope、`fact/preference/lesson/note` 四类、指纹去重、
  ILIKE + tsvector 多信号打分（**无向量**）、对话后自动抽取（最多 5 条、salience ≤0.7）、
  4000 字符注入预算、超预算整条丢弃并提示"还有 N 条可用 recall 取"、实体图、管理页。
- **R**：MemoryStore + candidate 语义 + 历史续用（decision 0024）+ 记忆蒸馏。
- 差距不在存储，在**沉淀时机与可管理性**：B 在对话结束时自动抽取，R 依赖模型主动写。
  这是"经验能不能积累"的关键差别。但自动抽取会引入污染风险，B 自己也要用 `UnsafeMemoryReason` 双过滤。
  建议：**先做"会话结束时的候选记忆提议 + 人工/规则确认"**，不要直接写活跃记忆。

### 6.3 证据

| 维度 | R | B |
|---|---|---|
| 分级 | `candidate` / `confirmed`（confirmed 必须有 verification 记录，DB CHECK 兜底） | `self_claim` / `local_effect` / `remote_verified` |
| 谁能升级 | 验证记录 | 只有复测路径能升到 `remote_verified` |
| 正文 | 内容寻址 Artifact | `evidence/blobs/<xx>/<hash>.bin`，写时校验长度+sha256 |
| 与原始流量 | 引用 operation/artifact | 快照与流量解耦（可删原流量） |
| 版本一致性 | 报告有版本 | `evidence_version` 乐观锁；证据变了报告标"待更新" |

**B 的两点确实更好**：
1. **三档而不是两档**。`local_effect`（本地能复现、非远端独立验证）是一个真实且常见的中间态。
   R 只有 candidate/confirmed 会把"我本地打通了"挤进 candidate，丢失信息。
2. **报告与证据的版本绑定**。R 有报告版本，但没有"证据变了这份报告就过期"的显式标记。

### 6.4 报告

- **B**：MD / HTML(A4 可打印) / CSV / md-zip（一漏洞一文件 + 证据附件）/ JSON；模板写在 Go 代码里；无 Word/PDF 生成。
- **R**：Markdown + HTML **双工件**（`domain/reports.py:472-520`），有版本与导出接口。
- 判定：**基本等价**。R 缺 CSV（批量交付常用）与"一漏洞一文件"打包，属工程便利，不是能力差距。

---

## 7. BaiZe 中值得直接借鉴的成熟设计

每项含：源码位置 → rexak 现状 → 实际缺口 → 推荐设计 → 涉及模块 → 复杂度 → 收益 → 最小验收 → 依赖注意。

### 7.1 跨 Worker 过程检索（最高优先）

- **B 位置**：`agent/tools.go:1894-2075`（三工具）、`db/exploration.go:1205-1226`（activity 账本）、`agent/capture.go:101-137`（写入）。
- **R 现状**：Main 有 `get_delegated_task(history_cursor)`；Worker 只有 evidence + graph；无跨 Worker 过程检索。
- **缺口**：Worker 无法知道"别人试过什么、为什么失败"。
- **推荐设计**：**只做读投影，不建新权威表**。

  ```
  domain/worker_traces.py（建议）
    list_worker_traces(mission_id, states?, cursor?, limit<=50)
    search_worker_traces(q, delegation_ids?, work_item_id?, cursor?, limit<=20)
    get_worker_trace(delegation_id, after_sequence?, step_ids?, include_detail=false)
    read_worker_trace_output(operation_id | artifact_id, offset, limit)

  数据来源（按优先级合并，不造 ID）：
    visible_events（文本/摘要，已有 sequence/hash）
    ToolOperation（命令、状态、退出码、耗时）
    Artifact（原件指针 + sha256）
  返回每条：step_ref / delegation_id / work_item_id / operation_id / artifact_refs
           / summary / truncated / source / available / next_cursor
  ```

  三条硬规则：
  1. `search_scope` 字段显式声明“只在可见文本与元数据里搜”。**不要**声称能搜到被截断的原始输出全文。
  2. 命中后必须能下钻到 `artifact` 原件（B 的 `detail` 也存在截断问题，R 不要重犯）。
  3. 一次最多返回 5 条完整内容，超出给 `omitted` + 下钻建议（照抄 B 的 `omitted_step_ids` 语义）。
     并照抄它的**劝阻措辞**：默认路径是"先看摘要，确有必要再取"。

- **涉及模块**：`domain/worker_traces.py`（新）、`contracts/worker_tools.py`（工具名）、
  `domain/agent_delegations.py:188`（allowlist）、`worker/src/remote-tools.ts`（Worker 侧暴露）、
  `api/internal/*`（HMAC 通道复用 `worker_graph.py` 的三重校验）。
- **复杂度**：中（纯读，无迁移，无调度改动）。
- **收益**：减少重复尝试；失败路径可复用；Main 也获得同源视图。
- **最小验收**：Worker A 执行 `curl` 失败 → B 用 `search_worker_traces("401")` 命中该步 →
  `get_worker_trace(step_ids=[…])` 取到完整输出 → 该输出与 Artifact sha256 一致；
  越权（他人 mission / 已结束 delegation）返回 `available=false` 而非空结果。
- **依赖注意**：不引入全文索引；`visible_events` 截断（>8192 存 preview）会让部分关键词搜不到，
  必须在返回里标 `search_scope` 并引导去 `artifact`。

### 7.2 动作分级 + 爆炸半径预算 + 死循环熔断（最高优先）

- **B 位置**：`guard/action_tier.go:13-99, 132-146`、`guard/action_budget.go:16-75`、`guard/loop_detector.go:10-61`、`guard/guard.go:144-221`。
- **R 现状**：`CommandGuardMiddleware` 只做控制指令/租约/版本；范围控制是 URL 级（`domain/scope.py`），最终在 Executor。
- **缺口**：模型在 Kali 上执行 `rm -rf`、`DROP TABLE`、`nc -e`、大规模扫描时，只有"在不在范围"这一道。
- **推荐设计**：

  ```
  agent/middleware/action_policy.py（建议，挂在 ToolDispatchMiddleware 之前）
    1. 分级（确定性正则，就高不就低，不看模型自评）
       A0 只读查询 / A1 低影响探测 / A2 写入或中等影响 / A3 破坏性 / A4 不可逆
    2. 预算（每 Run）：A2 ≤ N、A3 ≤ 1、A4 = 0；耗尽即拒，不追加
    3. 循环指纹 = (tool, 主目标, 参数归一)；窗口内重复 ≥3 次 → 熔断并写事件
    4. 拒绝文案标注"平台管控·非目标防御"，明确不是目标方 WAF（防模型绕过）
  ```

  与现有机制的关系（重要）：**这是策略层，不是沙箱**；不替代 ScopePolicy，不替代 Executor 的 capability 检查，
  也不改变 Operation 身份。命中 A3/A4 时可以走现有“需要用户确认”的路径，而不是直接硬拒。
- **涉及模块**：`agent/middleware/action_policy.py`（新）、`agent/factory.py`（装配顺序）、
  `contracts/events.py`（新事件类型）、`web` 活动流（显示拦截原因）。
- **复杂度**：中低（纯函数 + 一个 middleware，无迁移）。
- **收益**：自主性提高后的安全底线；避免"模型一次失误毁掉整场"。
- **最小验收**：给定 20 条命令样本（含 `rm -rf /tmp/x`、`mysqldump --all-databases`、`nmap -p-`、
  `curl`、`dig`），分级结果与预期表一致；A4 在预算 0 下必拒；同一命令 3 次触发熔断且事件可查；
  正常 `curl` 不受影响（不产生误拒）。
- **依赖注意**：正则分级必然有漏判，必须保留"用户 deny 规则 + 需要确认"作为第二道；不要把分级当成完备防护。

### 7.3 延迟工具装配（工具目录）

- **B 位置**：`N:tool/deferred.go:14-272`、`B:server/assembly.go:213-266`、`B:db/tools.go:12-23`。
- **R 现状**：全部工具 schema 静态装配（S）；先前测得 Main 77 工具约 82.9KB 序列化体积（D，来自既有评审，非本轮重测）。
- **缺口**：冷门工具长期占上下文；未来接 MCP 后目录会爆炸。
- **推荐设计**：两个常驻访问工具 + 一个会话级解锁集合：

  ```
  search_tools(query)      → 返回匹配工具的 name + description + params schema
  call_deferred(tool,args) → 校验 schema 后调用；未解锁则拒绝并提示"先加载提供它的技能"
  ```

  注意：B 的实现里 `UnlockSet` 把"扣留 schema"与"允许调用"**分离**，这是关键——名字可以一直可见，
  但调用权由技能/配置决定。R 应直接采用这个分离。
- **涉及模块**：`tools/registry.py`（导出 descriptor）、`agent/middleware/tool_catalog.py`（新）、
  `agent/factory.py`、`contracts/tool_catalog.py`（新）。
- **复杂度**：中（要确认锁定的 langchain 版本能否在 middleware 里动态改可见工具集；
  若不能，则保留 handler 预注册、只改模型可见 schema，并在 dispatch 校验"当前可见集"）。
- **收益**：为 MCP 与大目录铺路；降低每轮固定成本。
- **最小验收**：把 10 个冷门工具设为 deferred 后，序列化体积下降且核心工具不受影响；
  `search_tools("binary")` 能找回；未解锁时 `call_deferred` 被拒；错误信息可指导下一步。
- **依赖注意**：**不要**另写 agent loop；必须用官方 middleware 扩展点（AGENTS.md 硬约束 1）。

### 7.4 Skill 加载解锁工具（与 7.3 配套）

- **B 位置**：`N:skill/skill.go:35-38, 152-156`；`B:server/assembly.go:213-244`；恢复重放 `B:agent/deferred.go:29-51`。
- **R 现状**：Skill 只提供正文与脚本，不改变工具可见性。
- **推荐设计**：`rexak.yaml` 增 `tools: [{server_id, names}]`；加载时把交集加入会话可见集；
   checkpoint 记录 `active_skills[].unlocked_tools`，续跑时按引用重放（不重放执行闭包）。
- **复杂度**：低（依赖 7.3 先落地）。
- **收益**：大技能库可以带自己的专用工具而不污染主工具表。
- **最小验收**：加载技能 A 后其工具可调用；卸载后不可调用；续跑后解锁集恢复；越权技能不能解锁未授权工具。
- **依赖注意**：只做交集，绝不提升 allowlist；技能文件不能授予新能力。

### 7.5 证据三档 + 报告版本一致性

- **B 位置**：`db/findings.go:85-127`、`db/finding_retests.go:256-259`、`server/orchestration.go:497`、`report/findings.go:205`。
- **R 现状**：candidate/confirmed + verification_id（S，更强的是有 DB CHECK 兜底）。
- **推荐设计**：
  1. 在现有枚举里插入 `local_effect` 档（“执行端本地可复现，非远端独立验证”），
     模型可升到这一档，但**只能由验证记录**升到 confirmed。保持 DB CHECK。
  2. 报告记录 `evidence_revision`；证据/绑定变化时把旧报告标 `stale`（不删除、不静默重生成）。
- **复杂度**：低-中（枚举 + 迁移 + 报告字段）。
- **收益**：报告可信度可解释；减少"报告写着已验证、其实只是本地跑通"的失真。
- **最小验收**：插入 local_effect 后报告渲染区分三档；证据变更后旧报告标 stale；
  模型无法直接写 confirmed。
- **依赖注意**：不要顺手扩展语义维度（用户已冻结六维），这只是在既有 verdict 上加档。

### 7.6 图冷热折叠（中期）

- **B 位置**：`agent/coldgraph.go:45-285`、`agent/compaction.go:68-71`、`db/digest.go:122-201`、`agent/tools_digest.go:121`。
- **R 现状**：上下文级压缩；图本身不折叠。
- **推荐设计**：以"最后一次被引用的证据时间 + 内容修订号"为冷判据（**不用轮次**），
  把冷子图折成 digest 节点 + `covers` 边，保留成员可展开；digest 只作**派生读视图**，不改图的权威归属。
- **复杂度**：中高（算法 + 读路径 + 展开工具）。
- **收益**：100 轮以上的任务，图概览不会线性膨胀。
- **最小验收**：构造 200 节点/50 轮场景，折叠后 overview 体积降到阈值内且 `expand_digest` 能还原全部成员；
  折叠不改变任何 finding/evidence 的权威记录。
- **依赖注意**：digest 必须是可重建派生数据，不能成为第二份事实来源。

### 7.7 被动 HTTP 流量录制 + 重放（中期，成本最高）

- **B 位置**：`traffic/traffic.go:40-98, 480-570`；`server/repeater.go:60`。
- **R 现状**：靠工具调用时抓 artifact，无被动录制、无重放。
- **推荐设计**：分两步。第一步只在执行端做**有界录制**（URL/状态码/headers/响应体哈希 + 超过阈值溢出到 Artifact），
  第二步再做重放（复用 Operation 身份，不新造执行通道）。
- **复杂度**：高（跨控制端/执行端、存储增长、隐私与清理策略）。
- **收益**：证据链完整度显著提升；"看过但没记"的损失消失。
- **最小验收**：一次扫描后能按 URL 检索到请求/响应摘要；重放走同一 Operation 身份且可取消。
- **依赖注意**：必须先有保留期与配额策略，否则磁盘会被流量吃光。**不建议本轮就做**。

---

## 8. 当前不应采用的设计及原因

| BaiZe 的设计 | 为什么不要照搬 |
|---|---|
| **固定 Planner 每轮造 intent** | 把"何时结束/何时转向"从模型手里拿走，与 0030/0031 的自主 Main 直接冲突。R 的 Main 已经在做同样的事，且不需要每轮全量图注入 |
| **`activity` 存全量 `detail`** | 与 AGENTS.md 硬约束 8（长正文不塞 checkpoint/events）冲突。R 已有 Artifact + 操作台账，正确做法是**引用**而非复制正文 |
| **技能正文排除在不可信围栏外** | B 自己也承认只靠正则+规则。R 的 Worker 上报已经带 `trust: untrusted_worker_context_not_instructions`，这个方向是对的，不要退 |
| **用 `m.Name` 同时当命名空间与 owner** | 同名不同配置的 server 会互相放行。R 若做 MCP，用稳定 `server_id` |
| **每次装配即连 MCP、用完即关** | 对大 MCP 服务是连接风暴；R 应在 Run 作用域内复用连接，并在断开时只对"只读操作"重试 |
| **技能目录 8000 字符全量列出** | R 有 `search_skills` 分页，更适合大库。不要退化成"全列" |
| **无版本的技能发布** | R 的不可变版本 + `package_hash` 是优势，保留 |
| **复测/去重靠人工触发** | B 的去重是"打分 + 人工否决"，自动化程度低。R 若做，应先用只读"疑似重复"提示，不自动合并 |
| **报告模板硬编码在代码里** | B 的 MD/HTML 模板写在 Go 字符串里。R 已有报告工件与版本，模板应可配置，不要硬编码 |

---

## 9. 实际测试证据与限制

### 9.1 本轮真正跑过的

| 项目 | 命令 | 结果 |
|---|---|---|
| R 单元 | `pytest test_graph_read / test_external_skill_assembly / test_skill_packages` | **57 passed** |
| R 集成（隔离库） | `pytest test_ultra_collaboration + test_graph_read` | **41 passed / 75.61s** |
| B 编译 | `go build ./...` | **exit 0**（源码树自洽） |
| B 协作包 | `go test ./agent/group/ ./agent/delegation/ ./agent/a2a/` | **3 包全 ok** |
| B 图算法 | `go test ./agent/ -run 'TestCold\|TestHot\|TestDigest\|TestGroup'` | **ok / 7.426s** |

R 的集成测试使用 `workbench_test_<uuid>` 随机库 + 临时数据根，结束即 DROP，**未触碰日常工作库**（`tests/conftest.py:45-105`）。

### 9.2 引用而非重跑的

`reports/consistency-20261128/acceptance.md`：Python 完整隔离回归 **1424 passed / 3 skipped / 6 deselected**，
专项 16 passed，Worker 72 passed，真实 Node/A2A/Kali 两项通过。这是**既有证据**，用于确认机制地位，
不是本轮结论。

### 9.3 明确没做的

- 没有真实模型、真实靶场、真实赛事环境；**所有"任务完成率提升"的表述都是预期，不是测量**。
- 没有运行 BaiZe 的端到端流程（需 PG + LLM + 目标），因此其"实际渗透效果"未验证。
- 没有在真实 PG 上验证 B 的 `activity` ILIKE 性能与分页。
- 没有做浏览器层面的前端交互验证。

### 9.4 一个方法论收获

上一轮评审标注"norma SDK 不在本地，无法确认 Skill 内部实现"。本轮只需跑一次 `go build`，
SDK 就落盘可读，Skill 的预算/注入/解析、`SearchExtraTools` 的真实实现、`ValidateInput` 的真实校验
全部变成源码证据。**"依赖不在本地"应当先被当作待办，而不是结论。**

---

## 10. 未来可落地的功能改进方案（优先级）

### 优先级 1：跨 Worker 过程检索（§7.1）
- 纯读投影，无迁移、无调度改动，风险最低、直接减少重复劳动。
- 先做 `list_worker_traces` + `search_worker_traces`，`get_worker_trace` 详情下钻作为第二步。

### 优先级 2：动作分级 + 预算 + 熔断（§7.2）
- 一个 middleware + 一张规则表，能把"自主性提高后的误伤面"压住。
- 与现有 ScopePolicy / Executor capability 是叠加关系，不是替代。

### 优先级 3：MCP Client 最小通道（§4）
- 这是延迟装配与"技能带工具"的前置。先只做 stdio + Streamable HTTP、tools/list（含分页）、tools/call。
- 严格区分"可重连"与"副作用不可重放"。

### 优先级 4：延迟工具装配 + 技能解锁工具（§7.3 / §7.4）
- 依赖 3 的目录能力，但可以先对**内置冷门工具**做延迟验证机制可行性，不等 MCP。
- 必须先确认锁定版本的 middleware 是否支持动态可见集；不支持则退化为"预注册 + 只改可见 schema"。

### 优先级 5：证据三档 + 报告版本一致性（§7.5）
- 纯领域层改动，收益是报告可信度，工作量可控。

> 不建议本轮做：被动流量录制与重放（§7.7，成本高、需保留策略）、图冷热折叠（§7.6，等长任务真实压测后再做）。

### 一个额外的低成本建议（不在 5 项之内）

给 Worker 一个**低信任的假设发布**入口（§5.2 Q3）：`publish_observation(hypothesis|refutation, evidence_refs)`，
写入即标 `unverified_candidate` + 来源 delegation。它把"Worker 之间的假设交换"从"必须经 Main"变成"写共享图"，
成本远低于做 Worker 群聊，也符合既有的候选/确认边界。

---

## 附：本报告的自我限制

- 我没有推翻任何既有决策。0030/0031 的生命周期、Work Item 语义、锁顺序、unknown 语义均按现状接受。
- 我也没有为了"多借鉴"而堆功能。上表 9 项"不应采用"里，有 4 项是 BaiZe 明确更弱或更危险的地方。
- 所有"收益"都是基于机制的推断（U），需要未来用真实任务对照（如同题双跑、重复命令率、上下文 token 曲线）来证伪。
