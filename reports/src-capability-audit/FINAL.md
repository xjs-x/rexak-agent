# rexak-agent 面向授权 SRC 漏洞研究的能力审计

日期：2026-11-29 · 对象：`C:/xjs/rexak-agent`（`master` · HEAD `94bd7317`，工作树含大量未提交修改，审计以**磁盘实际字节**为准）
参考：`D:/baize/BaiZe`（`main` · `db6dc2c8`，全程只读）

**本轮严格只读**：未修改任何功能源码、Prompt、Skill、配置、迁移或既有测试文件；仅新增本报告目录。

---

## 0. 一页结论

| 判断 | 结论 |
|---|---|
| 执行底座是否够用 | **够用**。HTTP/浏览器/命令三条执行通道都有范围门、幂等台账、不可变工件与恢复语义。 |
| 成果层是否闭环 | **不闭环**。Main 的 79 个默认工具中，**没有任何一个**能写入 finding / weakness / asset / coverage / report（实测见 §2.1）。 |
| 报告是否可提交 | **不可提交**。现有报告只有目标、模型最终回复、已确认发现（标题+描述+影响+验证ID）、弱点链、候选、覆盖计数几个段落，无复现步骤、无请求响应、无漏洞类型与位置、无严重度、无修复建议。 |
| 范围表达力 | **不足**。通配符被显式拒绝，子域只能逐条列举；`*.example.com` 这类真实 SRC 范围解析结果为**空集**（实测见 §2.2）。 |
| 多智能体协作 | **骨架成立，信息流单向**。Worker→Main 有事件，Main→Worker 有定向消息，Worker→Worker 只有拉取；反证不会自动改变同伴方向。 |
| 最大瓶颈 | **不是模型、不是工具数量，是「研究」与「成果」之间没有管道**，其次是「认证注入」与「范围表达」。 |

一句话：**rexak-agent 现在是一台合格的自主测试执行器，还不是一台 SRC 漏洞研究系统。** 差距不在执行能力，在「把观察变成可验证、可提交的漏洞」这一段。

---

## 1. 审计方法与证据等级

| 等级 | 含义 | 本轮使用 |
|---|---|---|
| S | 源码证明（含行号） | 主要依据 |
| T | 测试证明（本轮实际执行） | `tests/integration/test_reports.py` 5 项通过 |
| E | 本轮隔离小实验（纯函数/只读枚举，不改代码） | 3 项，见 [EXPERIMENTS.md](EXPERIMENTS.md) |
| R | 历史真实模型运行（引用既有报告，**非本轮**） | 3 Run/2 Worker、休眠修复后 13 次 Main 调用 |
| D | 文档声明 | `docs/decisions/0014`、`reports/architecture-upgrade/FINAL.md` |
| U | 尚未验证的推断 | 已逐条标注 |

历史验收数字（1460 passed / 65 worker / 84 web / 真实 3 Run）**按 D 采信**，本轮未重跑全量，不冒充复验。

---

## 2. 五个结构性发现

### 2.1 发现一：成果层断链——模型无法把任何东西登记为漏洞

**S 级证据（实测枚举）：**

```
build_tools(默认 Main 选择, ultra=True) -> 79 个工具
名字含 finding / weakness / lead / asset / coverage / observation / verify 的：0 个
名字含 evidence 的：仅 search_evidence（只读）
```

- 工具装配：`src/agent_workbench/tools/registry.py:200-257`。`verification` 分支存在但 `default_selection()` 从不置真（`:140-197`），默认关闭。
- 唯一 verifier：`src/agent_workbench/tools/verification.py:58-106` `verify_public_git_head`，只认 `/.git/HEAD` 一种泄漏，且需要一个**已存在**的 `finding_id`。
- 唯一 finding 写入实现：`domain/findings.py:127` `FindingService.upsert_weakness`，**生产代码零调用者**，只有 `tests/integration/*` 调用。
- 唯一资产登记实现：`domain/assets.py:28` `record_asset`，同样**只有测试调用**（`tests/integration/test_asset_concurrency.py`）。
- 唯一观察写入实现：`domain/observations.py:19` `record_observation_ref`，**全仓库无 import**。
- Worker 的 `report_finding` 落到 `DelegationCollaborationRow` + `MissionEventRow`（`domain/collaboration.py:125-172`），`verification: "unverified_candidate"`，**不会**写入 `findings` 表。
- 前端只在「待确认的发现」里展示这 50 条上报（`api/delegations.py:166-203`），点击只能打开详情，没有「转为 Finding」。

**结论（S）：** 从「模型观察到异常」到「报告里出现一条已确认漏洞」之间，**没有任何一步是可执行的**。这不是配置问题，是设计断代：`docs/decisions/0014-minimal-autonomous-loop.md` 明确停用了 Assessment/Coverage/Verification 写入路径，后续恢复了 Skill、双图、协作，**唯独没有恢复成果写入**。

**对 SRC 的实际影响：** 最终交付永远是「一段自然语言回答 + 一堆工件」。用户要交 SRC，必须自己重读对话、手工整理成报告。无论模型多强，这一层不补，发现率提高也不会转化为交付物。

---

### 2.2 发现二：授权范围表达不了真实 SRC 项目

**S 级证据：**

- 范围模型：`contracts/identity.py:41-83`，只有 `scheme/host/port/include_subdomains/allow_private`；**没有排除规则、没有路径规则、没有禁止行为、没有频率约束、没有报告要求**。
- 指令模式拒绝通配符：`domain/scope.py:192-193`。
- 主机抽取只用正则：`domain/instruction_scope.py:26-63`。

**E 级实测（纯函数，无副作用）：**

| 用户原话 | 解析出的授权主机 |
|---|---|
| `测试范围：*.example.com 的所有子域，重点 app.example.com 与 api.example.com` | **`[]`** |
| `授权目标 https://app.example.com，排除 admin.example.com，不要测试 payment.example.com` | `['app.example.com']` |
| `目标是 example.com 的 /api 接口；不要访问 example.com/admin` | **`[]`** |
| `在 192.168.1.10:8080 上做测试` | `['192.168.1.10']` |

解读：
1. **通配符项目直接归零**。`*.example.com` 一条规则都不产生，此后所有请求被 `ScopeViolation` 拒绝。
2. **裸域也归零**。正则要求带 `://` 或带 `:port`，最常见的「目标 example.com」不匹配。
3. 排除靠「不要/排除」等否定词前缀，不支持「除 /admin 外」这类路径级排除。
4. 子域只能逐条列举，`include_subdomains` 在指令模式下从不置真。
5. `scoped` 严格模式可以表达 scheme+port，但**前端没有编辑入口**（`web/src/pages/Settings.tsx:17-60` 只读渲染；`web/src/api/client.ts` 无 `updateScope`）。
6. 工具在拒绝时会提示「请让用户在项目范围中显式加入」（`tools/http.py:346`），但用户**没有可点的入口**，只能重发一条包含 `https://` 的消息。

**另一处范围缺口（S）：** 命令通道不受 URL 级范围检查。
- `executor/src/workbench_executor/policy.py:93-99` `generic_command_allowed` 恒为 `False`（旧 job 接口因此永久拒绝命令）。
- 实际命令走 `/execution/v1`（`execution_api.py:269-294`）→ `command_runtime.accept`，该路径**没有**逐 URL 检查。
- 执行端如实报告 `network_isolation="unavailable"`（`api.py:602`），部署 `data/kali-docker/executor.env:5` 设 `EXECUTOR_EXECUTION_MODE=trusted`。
- 结论：`http_request`/`browser` 有真范围门；`bash`/`curl`/`nmap`/`sqlmap` **只有提示词约束**。这是已知并如实披露的设计取舍，但对 SRC「授权边界」而言是真实风险，尤其当 Worker 只能拿到 `bash` 时（见 2.3）。

---

### 2.3 发现三：Worker 与 Main 的 Web 能力不对等，证据质量不一致

**S 级证据：**

- Worker 工具清单（`domain/agent_delegations.py:191`）：`read, bash, edit, write, grep, find, skill_script` + `list_evidence, read_evidence, report_finding, publish_observation, send_worker_message, mcp_client, work_item` + traces + graph 3 项。
- **没有** `http_request`、**没有** `browser_*`、**没有** `list_test_identities`、**没有** `browser_login`。
- Worker 的六个基础工具来自 Pi 原生实现（`worker/src/remote-tools.ts:8-9`），执行落到 Executor 的 `bash`/文件动作。

这意味着 Worker 做 Web 测试时：
| 能力 | Main | Worker |
|---|---|---|
| 身份隔离 Cookie jar | ✅ `identity` 参数 | ❌ 只能自己管 cookie 文件 |
| 表单 CSRF 自动刷新 | ✅ `csrf_source_url` | ❌ 手工 |
| 结构化 multipart | ✅ `multipart_parts_json` | ❌ 手拼 boundary |
| 响应元数据（状态/头/跳转链） | ✅ `response.meta.json` | ❌ 只有 stdout 文本 |
| 原始响应字节工件 | ✅ 哈希校验 | ⚠️ 终端输出工件（文本视图） |
| 逐跳范围检查 | ✅ | ⚠️ 仅提示词 |

**结论（S）：** 「Bash 能 curl」不等于「具备 HTTP 研究能力」。当前把最需要证据保真的工作（多角色对照、状态变化）交给了证据最弱的通道。

**附带 S 级缺陷：** `http_request` 的 `identity` 是**自由文本标签**（`tools/runtime.py:196-206` 直接哈希），不与会话身份表校验；而 `browser_*` 用的是 `identity_id`（UUID）。模型写 `identity="admin"` 会得到一个**空 cookie jar**，却可能误以为自己是管理员会话。这是多角色对照里最容易产生假结论的地方。

---

### 2.4 发现四：报告是「过程留痕」，不是「漏洞报告」

**S 级证据：** `domain/reports.py:790-1021` `render_markdown`。字段全集为：
`title / version / generated_at / objectives / final_responses / stage / observations / confirmed(title,description,impact,verification_id,method,limitations,evidence_refs) / weakness_breakdown / weaknesses / exploration_chains / candidates / open_leads / open_items / coverage(checked,registered,blocked,not_checked,note)`。

**E 级实测（合成快照渲染）：** 一条 IDOR 的 confirmed 记录输出为

```
### 订单越权读取
用户 A 可读取用户 B 的订单详情
影响：可读取他人订单
验证：`v-1`（manual_http_v1）
限制：仅测试了一个订单 ID
证据工件：`a-1`
```

同时 `_safe_markdown`（`:747-749`）会转义 `.`，把 `app.example.com` 渲染成 `app\.example\.com`，URL 与域名在报告里不可读、不可复制。

缺失项对照（用户要求的 6 块）：
| 应有 | 现状 |
|---|---|
| 受影响资产 / 类型 / 位置 / 功能 | ❌（`FindingsRow.category` 有列，未进报告） |
| 预期行为 vs 实际行为 / 成因 / 业务背景 | ❌ |
| 复现步骤 / 账号 / 请求响应 / 前后对照 | ❌ |
| 已证明影响 vs 潜在影响 / 前置条件 / 严重度依据 | ❌（`impact` 为自由文本） |
| 原始证据内容 | ⚠️ 只有 artifact id，导出后不可携带 |
| 修复建议 / 复测状态 / 历史报告关系 | ❌ |

**并且：** 报告只能由用户在 UI 点「生成新版本」（`api/routes.py:2488`）触发，模型没有生成报告的入口，也就无法在收尾时自检「我的结论能否支撑报告」。

---

### 2.5 发现五：协作是「可查询」，不是「会传染」

**S 级证据：**

| 通道 | 方向 | 机制 | 局限 |
|---|---|---|---|
| `MissionEvent` | Worker → Main | `domain/collaboration.py:155-172`，仅 `important=true` 或正式 finding | 只唤醒 Main，`claim_for_running_run` 只认 Main 的 Run |
| `send_worker_message` | 任意 → 指定 Worker | `tools/delegation.py:120-139` + 持久 inbox | Main 手工转发；Worker 之间需先知道对方 delegation_id |
| `query_worker_traces` | Worker ← 任意 | `domain/worker_traces.py`，**含工件正文有界扫描** | 拉取式，不主动通知 |
| `publish_observation` | Worker → 共享日志 | `worker/src/collaboration.ts:41` | 非 important 不唤醒任何人 |

三个真实场景的判断：

- **场景 A 不同资产并行**：成立。隔离 Kali 工作区、独立 Operation 台账、独立证据读取，真实模型已验证两 Worker 并行（R）。
- **场景 B 同一业务不同假设**：**有结构性冲突**。每个 Worker 有独立 Executor 会话与独立 cookie jar；两个 Worker 同时登录同一测试账号，会在真实系统上互相顶掉会话（单会话失效是绝大多数业务系统的默认行为）。系统没有「身份会话共享/转让」语义，也没有提示模型这个风险。
- **场景 C 跨业务关联**：机制存在但不及时。A 的产物是 Artifact，B 必须主动 `query_worker_traces` 才看得到；若 Main 在休眠，要等事件唤醒、再经 Main 转发，链路是两个 Run 的延迟。
- **场景 D 接力**：成立且验证过（Work Item + `resume_from_delegation_id` + context_refs）。
- **场景 E 反证纠正**：**半成立**。反证能到 Main，但不会到其他 Worker；「及时改变其他 Worker 方向」依赖 Main 醒着且愿意转发。

**结论（S）：** 不缺接口，缺两样东西——**结构化的共享发现板**（现在 findings 表不可写，worker 发现是日志）和**关键反证的定向推送**（现在全靠 Main 手工转）。

---

## 3. 逐问结论（A–L）

### A. 是否已具备真实 SRC 漏洞研究所需的基本能力？

**部分具备：执行层合格，研究闭环不合格。**

- 具备（S/T/R）：长期 Main + 独立 Worker + 并行 + 显式休眠/唤醒；HTTP（身份会话、结构化体、CSRF、逐跳范围、原始响应工件）；浏览器（导航/快照/点击/填表/截图/下载/登录 + 逐请求范围门 + cookie 同步）；Kali 执行；技能版本化与按需加载；工件不可变与哈希校验；unknown 不重放的取消/恢复语义。
- 不具备（S）：候选→Finding→Verification→Report 的任何一环；通配符/子域/排除范围；API 凭据注入；请求原件留存；报告字段。

### B. 最大瓶颈是工具、Prompt、Skill、模型决策还是协作？

**都不是第一位。第一位是成果层缺失，第二位是认证注入，第三位是范围表达。**

推理：
- 工具：HTTP/浏览器/命令已足够覆盖大量 Web 测试；缺的是窄而关键的两项（凭据注入、请求原件），不是数量。
- Prompt：有 CTF 语料偏置，但它**已经在讲候选/验证**，只是没有工具兑现——先补工具，再改措辞，否则改 Prompt 只是让模型描述一个不存在的动作。
- Skill：基础设施够，内容为空，检索弱；属于第二阶段。
- 模型决策：模型看不到结构化事实（没有 finding 列表、没有资产清单、工作上下文注入几乎为空），决策质量被系统形态限制，不能归因于模型。
- 协作：骨架合格，缺反证推送与共享发现板——而这两项都依赖成果层先存在。

### C. Prompt 是否仍存在 CTF 式目标导向？

**是，明确存在，但形态是「语料偏置」而非「硬编码流程」。**

证据：
- `prompts/system.py:20-31` 用整节讲「题型识别」，列 Web/Reverse/Pwn/Crypto/Misc/AI 六类，并要求「如果用户提供了 CTF 题目类型，以该信息作为初始参考」。
- `prompts/system.py:46` 「CTF 附件可能包含核心源码、二进制程序…」。
- `agent/factory.py:346` 「对 CTF 或指定目标…**Worker 报告的 Flag** 可以作为重要候选线索」。
- `worker/src/pi-runtime.ts:17,38` 「具备高级安全研究与 **CTF 解题能力**」「**利用链突破**」。
- `middleware/compaction.py:443,447` 摘要模板反复用「漏洞利用链」「Payload」。
- 反向证据（公平起见）：`system.py:31` 已声明「题型只是参考…普通授权安全测试不必强行归入 CTF 类型」；`:55` 明确「不需要预建 Plan/Lead/Assessment/Coverage」。所以不是流程僵化，是**每次请求都在暗示「这是一道题」**。

后果：模型倾向于「找单点突破/找 flag」，而不是「建立预期行为基线 → 找业务偏差 → 证明影响」。SRC 的价值恰恰在后者。

### D. Web/API/认证/授权/业务逻辑最重要的工具缺口？

按影响排序（详见 [WEB-API-TOOLS.md](WEB-API-TOOLS.md)）：

1. **凭据注入到 HTTP 通道**（Bearer / Basic / JSON 登录取 token / 自定义头）。现在只有「浏览器表单登录 + cookie 同步」，纯 API 目标无法做多角色对照，而 Prompt 又禁止向用户索要凭据 → 死路。
2. **请求原件落工件**（as-sent headers + body + 最终 URL + 身份）。现在只存 `response.body` 与 `response.meta.json`（`executor/.../api.py:1007-1044`），请求只有 `request_body_sha256`，没有字节、没有请求头。
3. **结构化差异对照**（baseline vs mutated：状态码/长度/关键字段/权限断言）。现在靠模型肉眼读两个 artifact。
4. **资产/端点清单**：`assets` 表已设计好（scheme/host/port/path/method/query_keys/identity_refs），`record_asset` **只被测试调用**。
5. **Main 侧工件正文检索**：`search_evidence` 只按 URL/media type（`tools/evidence.py:168-200`）；讽刺的是 Worker 侧的 `search_worker_traces` 反而能扫工件正文（`domain/worker_traces.py:161-175`）。
6. SPA/接口发现：无 JS bundle 解析、无 sourcemap 提取，只能让模型读文本。
7. WebSocket 客户端缺失（浏览器守卫支持 WS 范围检查，但没有发送能力）。
8. 限速/礼貌：只有 `origin_max_concurrent=2`，没有请求速率概念。

已具备、不必重造：multipart 上传、文件下载、重定向链、CSRF token 注入、TLS 自签名、身份隔离 Cookie、截图、页面文本/快照。

### E. 多 Worker 能否围绕不同资产/接口/假设形成有效协作？

**分场景：A 成立；B 有冲突；C 慢；D 成立；E 半成立。** 见 §2.5。

补充两个实测不到、但可从源码确定的限制：
- **同账号并发会互踢**：Worker 各自独立 Executor 会话（`domain/worker_tools.py:188` 用委派快照建独立 `Toolbox`），cookie 不共享。
- **Work Item 额度 32 次操作**（`config/settings.py:94`，`domain/worker_tools.py:545-549`）。一次业务逻辑验证常常超过 32 个请求，额度耗尽后 Worker 只能新建任务，上下文与归属都被切断。

### F. 双图 + 历史查询 + 记忆是否足以支撑长期资产与漏洞研究？

**结构够，内容不够，注入几乎没有。**

- 图：`contracts/session_graph.py` 支持 Entity/Relation/AttackState/Attempt，`graph_query` 支持 ID/关键词/状态/结果过滤 + 1–4 跳 + 分页（`domain/graph_read.py:93-175`）。**够用。**
- 但 Entity 只有 `label`（≤240 字）+ `source_refs`，无类型、无属性、无去重 → 同一 host 的三种写法会变成三个节点，「资产—接口—参数—身份」的层次只能靠标签文字表达。
- 工作上下文：`assemble_basic_context`（`agent/working_context.py:628-680`）只注入 4 条 leads + 4 条 findings + 20 个 pending job。leads/findings 在生产恒空 → **实际只注入 pending jobs**。
- 更完整的 `assemble_working_context`（弱点消费、关系召回、复查游标，691 行）**只被 `state_migration.py` 和测试调用**，不在每轮请求路径上。
- `knowledge` 工具（`search_memory/propose_memory`）默认因 `blind_test=True` 不注册（`tools/registry.py:158`）。
- 历史：`search_history` 覆盖 operation/artifact/conversation/report/plan/message，可用；lead/weakness/relation/observation 四类恒空。

**结论：** 不缺图数据库，缺三样：结构化资产表接线、跨 Run 的「资产—发现」聚合视图、以及把已有的图/历史真正注入到每轮请求。

### G. Skill 基础设施是否足以承载未来 SRC 知识库？

**能承载内容，不能承载「发现」。**

具备（S）：不可变版本、run 级固定目录（恢复后版本一致）、按需加载正文、资源分页、脚本经 Executor 执行、工具依赖与授权交集、Main/Worker 对等（`worker/src/skills.ts:37-115`）。

不足：
1. 检索只匹配 `name + description` 子串（`tools/skills.py:52-56`；Worker 同构 `worker/src/skills.ts:44-52`）。**正文不参与检索。**
2. `name` 必须英文小写 slug（`skills/parser.py:43`），中文技能名不可用。
3. frontmatter 的 `metadata` 只能是 string→string（`parser.py:51-52`），放不了 tags / applies_to；产品专用字段直接给「尚未支持」诊断（`:53-54`）。
4. 目录展示上限 4000 **字节**（`middleware/skills.py:82`），按目录顺序截断而非相关性；Worker 端只注入前 30 条（`pi-runtime.ts:316`）。
5. 没有「按当前资产/技术栈推荐技能」的能力，全靠模型主动 `search_skills`。
6. 加载即整篇注入（上限 12k token 当量），无「摘要→章节」分层。

结论：**基础设施够（不建议重建 SkillService）**，缺的是内容组织规范（when_to_use/tags）与检索面（正文标题、别名）。

### H. 现有 Finding / Verification 能否控制误报并支持真实影响证明？

**数据层设计是合格的，运行时是真空的。**

合格之处（S）：
- `findings` 表有 DB CHECK：`status <> 'confirmed' OR verification_id IS NOT NULL`（`persistence/tables.py` FindingRow `__table_args__`）。
- `revision` + `content_hash` 让「旧结论是否仍适用」可判定。
- `report_finding` 强制证据「实际读过或产生过」（`worker/src/collaboration.ts:59-64`），并标 `verification: unverified_candidate`。
- 报告生成时对每个 confirmed 校验 verification 与 artifact 哈希（`domain/reports.py:181-201`，`_validated_verification` / `_validated_artifact`）。

真空之处（S）：
- 没有写入路径 → 所有校验都在保护一张空表。
- 唯一 verifier 只认 `.git/HEAD`，默认不注册。
- `impact` 是自由文本，没有「已证明 / 潜在」的结构化区分；没有前置条件字段（`applicability` JSON 存在但无写入方）；没有严重度。
- 没有「多次验证 / 结论修正」的入口（`revision` 存在但无人推进）。

一句话：**误报控制现在不是「有效」，是「不存在可误报的对象」。**

### I. 报告体系距离可提交 SRC 报告还缺什么？

见 §2.4 与 [SRC-REPORT.md](SRC-REPORT.md)。核心是三层：**字段（数据模型）→ 证据可携带性（请求/响应原文）→ 平台适配（模板/导出）**。渲染技术（md/html）已经够。

另外两个具体缺陷：
- `_safe_markdown` 转义 `.`，域名/URL 在报告里变成 `app\.example\.com`。
- 报告里的「覆盖范围」段落引用 `CoverageRow`，生产恒为 0，等于用空数据陈述覆盖率——违背「没有分母不得称覆盖率」的既有约定。

### J. 哪些只需改 Prompt / 工具说明？

可以只改文字、**且不会说谎**的（详见 [PROMPT-AUDIT.md](PROMPT-AUDIT.md) §5）：

1. 删除「题型识别」CTF 六分类，替换为目标形态判断（Web 应用 / API / 企业系统 / 移动后端）。
2. `factory.py:346` 的「Flag 作为候选线索」→「候选漏洞与证据」。
3. Worker prompt 的「利用链突破」→「可利用条件」；`pi-runtime.ts:17` 的「CTF 解题能力」→「授权安全研究」。
4. 摘要模板的「利用链 / Payload」→「攻击路径 / 请求载荷」。
5. `http_request.identity` 的说明补一句「这是会话标签，不是认证；真实身份须先 browser_login 或用 record_identity 建立」。
6. `search_evidence` 说明补「只按 URL/媒体类型过滤，正文请用 read_artifact 或 search_history」。
7. `report_finding` 与 `publish_observation` 的描述高度重叠，需明确分界（正式候选 vs 中间观察）。
8. 明确「报告由用户在报告页生成；模型不得声称已提交报告」。
9. `search_history` 说明标注「lead/weakness/relation/observation 四类当前通常为空」。

**不能只改 Prompt 的：** 「登记候选漏洞」「生成报告」「按身份对照」——这些必须先把工具补上，否则 Prompt 只是让模型表演。

### K. 哪些现有代码/流程过度复杂，值得简化？

先划清界限——**以下是必要工程，不建议动**：控制版本/租约、operation 幂等、unknown 不重放、范围双端检查、工件哈希、checkpoint 唯一权威、ToolDispatch 异常分类、压缩完整性校验。

真正值得收敛的：

| 项 | 位置 | 问题 | 建议 |
|---|---|---|---|
| V3 弱点链全套 | `domain/weakness_relations.py`(520) + `exploration_review.py`(761) + `working_context.py`(691) + `findings.py` upsert 部分 | 生产路径无写入口，仅迁移与测试使用；约 3.2k 行「不通电」 | 接回（首选，见 P0-1）或显式标 legacy 并把 `history` 的 weakness/relation 分支标注为迁移兼容 |
| 三套记忆投影 | `HistoryAssistanceMiddleware`（memory bundle）+ `WorkingContextMiddleware.session_memory`（图上下文）+ `ContextBuilder.inject_graph`（自适应图） | 同一请求可能同时注入图/历史的多个副本；token 与一致性双重成本 | 默认只保留一套；其余用显式开关（当前三者的开关语义互相耦合） |
| 两个正交记忆开关 | `settings.py:75,77` `decision_memory_mode` × `history_assistance_mode` | 组合出 4 种模式，其中 blackboard 仅在 assistance=off 时生效（`context_builder.py:59-63`），语义反直觉 | 收敛为单一枚举 |
| Coverage 协议 | `coverage` 表 + 报告「覆盖范围」段 + prompt「暂不启用」 | 三处说法不一致；报告用空数据陈述覆盖 | 接回或从报告移除该段 |
| 单点 verifier | `tools/verification.py` | 一种漏洞类型的硬编码验证，默认不注册 | 保留为实验能力，不要作为「验证体系」代表 |
| Work Item 额度 | `settings.py:94` 32 次 / `max_attempts=2` | 对业务逻辑验证偏紧，且属「固定行动次数」 | 改为 Mission 级预算或可配置的更高默认 |
| 两套 HTTP 语义 | Main `http_request` vs Worker `bash` | 证据质量不一致 | 让 Worker 共用 `http_request`（见 P0-4） |

不建议删除：`domain/assets.py` 与 `domain/observations.py`——它们是正确的表结构，只是没接线；删掉会丢掉正好需要的东西。

### L. 只能做三项，选哪些？

见 §4。**排序依据是「能否把已有研究转化为可提交成果」**，不是「功能数量」。

---

## 4. 最值得优先实施的 3（+2）项

完整方案（含 13 项要素）见 [IMPLEMENTATION-PLAN.md](IMPLEMENTATION-PLAN.md)。

### P0-1　接通成果层：`record_finding` + 证据角色 + 报告字段

- **缺口**：模型无法登记候选漏洞（§2.1），报告无内容可写（§2.4）。
- **方案**：新增**一个**工具 `record_finding`（只写 candidate），复用 `FindingRow` 已有列（`title/category/asset_id/identity_id/description/impact/evidence_refs/applicability`），证据以「角色 + artifact_id」绑定（baseline / proof / verification / supporting，参考 BaiZe `traffic_refs`）。`confirmed` 仍只能由 verification 记录推进（DB CHECK 已存在）。报告只增不改：把 category/asset/severity/复现/修复/复测补进快照与模板。
- **影响面**：tools + contracts + domain/findings + reports + web 详情页。**不改** Main/Worker/Executor 框架。
- **杠杆**：没有它，其余改进都不产生交付物。

### P0-2　请求原件 + 凭据注入（同一处改动，两件事）

- **缺口**：报告无法携带可复现请求；纯 API 目标无法做身份对照（§2.3、§2.4）。
- **方案**：
  (a) Executor 在 `http_request` 落盘 `request.meta.json`（as-sent method/URL/headers，脱敏）+ `request.body`，控制端按现有 `store_remote_artifact` 存为不可变工件并在结果里回引用；
  (b) `identity` 与会话身份表校验（UUID 或别名映射），新增服务端凭据注入（`Authorization: Bearer/Basic`、`X-API-Key`、JSON 登录取 token 后注入），凭据永不进模型上下文。
- **影响面**：executor http + 控制端 http tool + identity 契约。不改调度。
- **杠杆**：直接决定「验证质量」与「报告可提交性」。

### P0-3　范围表达力：通配符/子域/排除 + 可编辑入口

- **缺口**：`*.example.com` 解析为空集，裸域解析为空集，路径级排除不支持，UI 只读（§2.2）。
- **方案**：`ScopeRule` 增加 `exclude: bool` 与可选 `path_prefix`；指令模式允许 `*.host`（转为 `host + include_subdomains=true`）与裸域；`instruction_hosts` 接受裸域；新增范围编辑 UI（复用已有 `PUT /sessions/{id}/scope`）。
- **影响面**：contracts/identity + domain/scope + instruction_scope + executor policy（需同步 exclude 语义）+ web Settings。
- **杠杆**：不解决，真实 SRC 项目第一步就被拒，其它改进都用不上。

### P1-4　Worker 获得 `http_request`（能力对齐）

让 Worker 与 Main 共用同一个 HTTP 工具（同一身份会话键、同一证据通道），消除 `bash+curl` 的证据质量落差；同时解决「同账号多 Worker 互踢」需要显式的会话归属声明（同一 identity 同一时刻只允许一个活跃执行者，或提供「会话只读复用」）。

### P1-5　反证定向推送 + 共享发现板

把 `publish_observation(refutation, important)` 从「只唤醒 Main」扩展为「可显式投递到同 Mission 的相关 Worker inbox」，并在 `get_mission_changes` 里暴露「哪些假设已被反证」。不做广播，不做自动调度。

---

## 5. 明确不建议做的事

1. **不要**为 SRC 新建第二套 Agent 框架、第二套任务状态机或第二套证据库——现有骨架够用。
2. **不要**引入图数据库或资产管理平台：`assets` 表 + 双图已经够，缺的是接线。
3. **不要**用「增加规则」弥补判断力：Prompt 已经 47 条 bullet，继续加只会稀释。
4. **不要**建立固定的 SRC 测试流程（侦察→枚举→验证→报告）。真实项目里最有价值的发现常常来自跳过前三步。
5. **不要**把 `confirm` 做成模型可自证的：DB CHECK 是这套系统最值得保留的正确性约束之一。
6. **不要**在没有请求原件的前提下，让报告模板「描述」复现步骤——那会直接制造编造。

---

## 6. 本轮的证据局限

- 未重跑全量测试（历史 1460 passed 按 D 采信）；仅执行 `tests/integration/test_reports.py`（5 passed，T）。
- 未启动真实模型、未连接 Kali、未访问任何真实 SRC 资产（按用户要求）。
- 三项隔离实验为纯函数/只读枚举（E），不代表真实任务效果。
- `docs/implementation-status.md` 与 `reports/architecture-upgrade/*` 的结论按 D 采信；与源码冲突处以源码为准，冲突点已在正文标出。
- 关于「同账号多 Worker 互踢」为 S 级结构推断（独立 cookie jar + 独立 Executor 会话），未做真实站点实验，标注 U 的实践影响。
