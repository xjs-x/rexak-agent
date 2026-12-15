# 多智能体漏洞研究协作专项

日期：2026-11-29 · 只读审计。

本文只讨论一个标准：**多个自主 Worker 是否真的在同一个研究问题上互相推进，而不是各扫一遍再汇总。**

---

## 1. 协作机制的真实形态（S）

| 机制 | 实现 | 真实语义 |
|---|---|---|
| `delegate_task` | `tools/delegation.py:29-72` | 创建独立 Pi Worker，任务包 + 可选附件交付 + 可选历史前缀复用 |
| `send_delegated_message` | `tools/delegation.py:120-139` | Main → Worker，**实时 steer 进运行中的模型上下文** |
| `wait_delegated_task` | `:99-110` | 有界等待（≤20s），阶段性发现可提前返回 |
| `get_delegated_task` | `:75-96` | 目标/状态/候选上报/内联工作/结果入口，分页读历史 |
| Work Item | `worker/src/work-items.ts:47-119` | Worker 自主 create/claim/activate/finish，独立执行归属与额度 |
| `query_worker_traces` | `domain/worker_traces.py:91-263` | 拉取式检索：目标/步骤/失败/反证/**工件正文有界扫描** |
| `publish_observation` | `worker/src/collaboration.ts:41-80` | 4 类（observation/hypothesis/refutation/inference），important 才通知 Main |
| `report_finding` | 同上 | 正式候选上报，强制「证据必须实际读过或产生过」 |
| `send_worker_message` | `domain/collaboration.py:230-260` | Worker ↔ Worker 点对点，需知道对方 delegation_id |
| MissionEvent | `domain/collaboration.py:155-172` | 只进 Main 的 Run，`claim_for_running_run` 领取 |
| 共享双图 | `tools/session_graph.py` | 同一 Session 共享，Worker 只读 + 可写（`update_graph` 仅 Main） |

### 1.1 消息是「steer」而不是「排队等下一轮」

`worker/src/executor.ts:210-236`：

```ts
// No await between live-handle check and native steer. Never interrupt a running tool.
handle.steer(message);
```

这条注释说明了设计意图：**消息进入运行中的模型上下文，但不打断正在执行的工具**。上限 3000 字符 / 16 KiB / 8 个 context_sources，trust 标签固定为 `untrusted_task_context_no_authority_change`。

这是全套协作里最实用的一条通道——它让「Main 发现新线索 → Worker 立刻调整」成为真实可能，而不是等 Worker 跑完。

### 1.2 反证的路由是单向的

```
Worker A --publish_observation(refutation, important=true)--> MissionEvent --> Main（下次唤醒）
Worker A --publish_observation(refutation, important=false)--> 协作日志（没人被通知）
Worker A --send_worker_message--> Worker B（需要 A 知道 B 的 delegation_id）
Worker B --query_worker_traces--> 拉到 A 的反证（需要 B 主动查）
```

**没有**「refutation 自动投递给正在研究同一资产的其他 Worker」。这不是实现遗漏，是刻意的：`domain/collaboration.py` 只对 `report` 做 MissionEvent 登记，对 peer message 只做点对点。

代价见场景 E。

---

## 2. 五个场景逐条判定

### 场景 A：不同资产的并行研究 —— **成立**

- Main 可以一次派多个 Worker（真实模型已验证两 Worker 并行，R）。
- 每个 Worker 有独立 Kali 工作区（`relative_path` 隔离）、独立 Operation 台账（`work_item_id`/`delegation_id` 归属）、独立证据读取权限（`domain/worker_evidence.py`）。
- 结果通过 `get_delegated_task` / `report_finding` / 结果工件回到 Main。

**为什么成立**：资产之间本来就不需要共享状态，隔离正是优势。

**唯一风险**：如果两个 Worker 的资产其实共享同一后端（例如 `a.example.com` 与 `b.example.com` 同一套 API），它们会各自发现同一个漏洞，而系统没有跨 Worker 的重复检测。当前只靠 Main 在 `get_mission_changes` 里看到两条相似 finding 后自行判断。

### 场景 B：同一业务的不同假设 —— **有结构性冲突**

这是最需要认真对待的场景。

**设计上的支持**：
- 两个 Worker 可以研究同一入口的不同假设（如「越权」vs「状态机绕过」）。
- 都能 `read_evidence` 同一批工件（`context_refs` 或自行 list）。
- 都能 `publish_observation`，Main 汇总。

**结构上的冲突（S + U）**：

每个 Worker 有独立的 Executor 会话与独立的 Cookie jar（`domain/worker_tools.py:188` 用委派快照建独立 Toolbox；`executor/.../http_sessions.py:125` 按 identity 隔离）。这意味着：

- 两个 Worker 用**同一个测试账号**登录同一目标 → 后登录者使前者会话失效（单会话系统默认行为）。前者后续请求全部 302/401，可能得出「权限被收回」「账号被封」的错误结论。
- 系统没有「身份会话共享」语义，也没有在 Prompt 里警告这个风险。
- `browser_login` 的登录探针只在登录瞬间验证一次，之后不复查（`executor/.../browser.py:527-535`）。

**U 级判断**：真实目标上这会表现为「间歇性 401」，模型很可能归因为「目标不稳定」而不是「自己把会话顶掉了」。这是协作质量里最隐蔽的失真源。

**建议**：
1. 在 `identity` 上引入「会话归属」：同一 Session 内同一 identity 同时只允许一个活跃执行者（或显式声明「只读复用」）。
2. 或者在 `browser_login` 后周期性/每次 `http_request` 前做轻量探针（一次 HEAD/GET 期望状态），失败时明确报「会话已失效，可能是同账号并发登录」。
3. Prompt 层加一句警告（成本最低，但不能替代机制）。

### 场景 C：跨业务关联 —— **机制在，链路长**

Worker A 发现「订单导出接口不校验租户」，这对 Worker B 正在研究的「报表模块越权」是决定性线索。

实际路径：
1. A `publish_observation(important=true)` → MissionEvent。
2. Main 被唤醒（若在休眠，等调度；`domain/missions.py:574`）。
3. Main `get_mission_changes` 看到，判断与 B 相关。
4. Main `send_delegated_message(B, "A 发现 …，证据 artifact …")` → steer 进 B。
5. B 用 `read_evidence` 读 A 的工件。

**延迟 = 调度间隔 + Main 一次模型调用 + steer**。对多数 SRC 任务可接受；对「时间窗口很短的验证」不够快。

**缺口**：A 无法直接告诉 B。因为：
- A 不知道 B 的存在（没有「列出同 Mission 其他 Worker」的工具，只能通过 `query_worker_traces` 从 trace 里反推 delegation_id）；
- 即使知道，`send_worker_message` 也要求「确有必要」的自我判断，Prompt 里没有给出「何时该直接找同伴」的标准。

**建议**：给 Worker 一个 `list_peer_workers()`（只返回 delegation_id + objective 摘要 + 状态），让「找到对的人」从「猜」变成「查」。这是只读工具，10 行级别，风险极低。

### 场景 D：工作接力 —— **成立，且是设计得最好的部分**

三种接力方式：

| 方式 | 机制 | 适用 |
|---|---|---|
| Work Item 转交 | Worker create（不带 `start_inline`）→ 后台调度新 Worker 认领 | 新问题与原任务独立 |
| `resume_from_delegation_id` | 复用已终结 Worker 的**经校验历史前缀**，新身份、新上下文 | 同一方向继续深挖 |
| `context_refs` + 证据读取 | 新 Worker 拿到 artifact ID，自行 `read_evidence` | 跨方向共享依据 |

`resume_from_delegation_id` 的约束很严谨（`domain/agent_delegations.py:139-158`）：必须同 Session/Mission、必须已终结、必须保存了可恢复历史前缀，否则拒绝。这避免了「接力变成幽灵上下文」。

**缺口**：接力时**没有强制的交付模板**。`WorkItemRow.result` 是 summary + 结果工件（`work_item_inline`），但不要求「哪些假设已排除、哪些证据可复用、下一步建议」。接手者要从 trace 里自己捞。

### 场景 E：错误假设的纠正 —— **半成立**

**能纠正的路径**：
- Worker 找到反证 → `report_finding`（描述里明确「对现有假设的关键反证」）→ MissionEvent → Main。
- Main 在下一轮看到，可 `cancel_delegated_task` 其他 Worker 或 `send_delegated_message` 改方向。

**不能纠正的三种情况**：

1. **Main 在休眠且事件不 important**。`publish_observation(important=false)` 只进日志，不唤醒。如果 Worker 认为「这只是个普通反证」，Main 可能几小时后才知道。
2. **其他 Worker 已经在错误方向上跑完**。反证到达时，B 可能已经提交了「未发现越权」的结论。系统不会自动重开 B 的任务，也不会标记 B 的结论「已被反证」。
3. **Main 自己就是错误假设的来源**。Main 在 `background` 里写了「我怀疑 X 存在越权」，Worker 找到反证但用词含糊（「未观察到差异」），Main 可能读成「需要更多测试」。

**建议**（低成本）：
- `report_finding` 增加 `contradicts: [finding_id | hypothesis_ref]` 字段（可为空）。有了它，Main 的 `get_mission_changes` 能显示「哪条既有判断被反证」，而不是靠模型在长文本里自己发现。
- 这条不需要新表：`DelegationCollaborationRow.payload` 是 JSONB。

---

## 3. 重复劳动：现状与判断

### 系统**不做**的事

- 不做语义去重（`reports/architecture-upgrade/FINAL.md` 已明说）。
- 不做「同一接口已被测试」的登记（`assets` 表未接线）。
- 不做「同一假设已被排除」的共享（反证不进结构化存储）。

### 系统**能做**的事

- Worker 主动 `query_worker_traces(query=接口路径)` → 命中同伴的 operation/artifact（含正文扫描）。
- Main 主动 `list_work_items` / `get_delegated_task` 看分工。
- `work_item` 创建前 Prompt 要求「先查询相关工作以减少语义重复」（`pi-runtime.ts:26`）。

### 判断

**重复是「可发现但不会自动发现」**。在 2–3 个 Worker 的规模下，Main 的注意力够用；到 6+ 个 Worker 时，重复率会随分工细度上升。

**最小改进**（不建议做「自动去重器」）：
- 把 `assets` 表接线（见 WEB-API-TOOLS §6）后，给 Worker 一个 `list_assets`，让它开工前能看「这个入口谁测过」。
- 在 Work Item 创建时，把命中的相似 work item 数量作为提示返回（不做阻止）。

---

## 4. 协作质量的三个「隐形成本」

1. **上下文复制**。`background` + `context_refs` 让 Main 可以传很多，但每个 Worker 都是从零开始读。历史 AB 实验已经显示：加了检索/消息后，源 Worker 与接收 Worker 的调用次数**都上升**（7→9、15→13），总输入从 198k 涨到 223k/340k（R，引自 `reports/architecture-upgrade/FINAL.md` §J）。协作不是免费的。
2. **身份冲突**（见场景 B）。这是唯一会**产生错误结论**的成本，其余只是效率成本。
3. **额度摩擦**。`work_item_max_operations=32`（`config/settings.py:94`）在业务逻辑验证中很容易触顶；触顶后 Worker 要么新建任务（丢归属与上下文），要么停下（浪费已建立的会话）。

---

## 5. 结论与优先级

| 判断 | 结论 |
|---|---|
| 骨架是否成立 | **成立**。委派、接力、实时 steer、过程检索、点对点消息、休眠唤醒都有真实实现。 |
| 是否形成「有效协作」 | **在 A/C/D 成立，在 B/E 不足**。核心缺口是「共享结构化发现」与「反证定向传播」。 |
| 最该补的一件事 | **把 finding 变成可共享的结构化对象**（P0-1）。它同时解决：反证无处落、重复无法查、报告无内容、Main 靠读长文判断。 |
| 第二件 | 身份会话归属（避免同账号互踢导致的假结论）。 |
| 第三件 | `list_peer_workers`（让「找对人」从猜变成查）。 |
| 不该做 | 自动广播、自动语义去重、固定协作流水线、每任务强制发消息。 |
