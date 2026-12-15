# 实验记录与建议实验

日期：2026-11-29。本轮**只读**：未修改功能源码、Prompt、Skill、配置、迁移或既有测试文件。

---

## 1. 本轮实际执行的验证（T / E）

### T1　报告链路集成测试

```bash
.venv/Scripts/python.exe -m pytest tests/integration/test_reports.py -q --no-header -p no:cacheprovider
```

结果：`.....` **5 passed**（退出码 0）。

说明：测试在 teardown 阶段清理 pytest 临时目录时被本机安全策略拦截（批量删除 >50 文件），**测试本身全部通过**，清理未完成。该拦截不影响结论，也未删除任何用户文件。

覆盖内容（读 `tests/integration/test_reports.py`）：confirmed 需要 verification、证据哈希校验、版本串行分配、导出拒绝缺失工件。

**这组测试证明的是「校验机制有效」，不是「报告内容合格」**——它们用的 finding 是测试直接 `upsert_weakness` 造的，不经过 Agent。

### E1　默认工具目录枚举

```python
from agent_workbench.tools.registry import ToolSelection, build_tools
sel = ToolSelection(ultra=True, knowledge=not settings.blind_test, graph=True,
                    command=True, terminals=True, environment=True, templates=True, skills=True)
```

| 指标 | 结果 |
|---|---|
| 工具总数 | **79**（`knowledge=True` 时 83） |
| 名字含 `finding` | 0 |
| 名字含 `weakness` | 0 |
| 名字含 `lead` | 0 |
| 名字含 `report` | 0 |
| 名字含 `asset` | 0 |
| 名字含 `coverage` | 0 |
| 名字含 `observation` | 0 |
| 名字含 `verify` | 0 |
| 名字含 `evidence` | 1（`search_evidence`，只读） |
| `search_memory/propose_memory/search_methods/record_memory_usage` | 0（`blind_test=True` 时不注册） |

**这是本轮最关键的一条证据。**

### E2　授权范围解析（纯函数，无副作用）

```python
from agent_workbench.domain.instruction_scope import instruction_hosts
```

| 输入 | 输出 |
|---|---|
| `测试范围：*.example.com 的所有子域，重点 app.example.com 与 api.example.com` | `[]` |
| `授权目标 https://app.example.com，排除 admin.example.com，不要测试 payment.example.com` | `['app.example.com']` |
| `目标是 example.com 的 /api 接口；不要访问 example.com/admin` | `[]` |
| `在 192.168.1.10:8080 上做测试` | `['192.168.1.10']` |

结论：通配符与裸域**都解析为空集**，而空集在 `validate_scope` 的语义里是「拒绝全部网络访问」（`domain/scope.py:190`）。

### E3　报告渲染（纯函数，无 DB）

用合成快照调用 `render_markdown`，输出见 [SRC-REPORT.md](SRC-REPORT.md) §3。

确认三点：
1. confirmed 条目只有 title/description/impact/verification/limitations/evidence_refs 六项。
2. `_safe_markdown` 把 `.` 转义，域名变成 `app\.example\.com`。
3. 「覆盖范围」段渲染 `checked/registered`，该值在生产恒为 0。

### E4　系统提示规模

| 指标 | 值 |
|---|---|
| `SYSTEM_PROMPT` 字符数 | 5170 |
| 汉字数 | 3229 |
| bullet 数 | 47 |
| 小节数 | 8 |
| 加 Ultra 段后估算 | ≈7.2k 字符 |

结论：规模合理，不是「提示过长」问题；问题是其中约 12 行用于 CTF 题型分类，而「如何证明影响」没有专门段落。

---

## 2. 未执行、不应被当作结论的部分

| 项 | 原因 |
|---|---|
| 全量测试（历史 1460 passed） | 本轮为审计，不重跑；按 D 采信 |
| 真实模型运行 | 用户要求本轮不发起真实实验 |
| Kali Executor 实连 | 同上 |
| 真实 SRC/第三方资产 | 明确禁止 |
| 同账号多 Worker 互踢 | 结构推断（U），未做真实站点验证 |

---

## 3. 建议实验（需用户确认后执行）

以下实验都是**本地合成服务**，不触碰真实第三方资产。每条都给出「要证伪什么」——实验的价值在于能否推翻审计判断。

### X1　通配符范围端到端（证伪「通配符不可用」）

- **构造成本**：低。一个本地 HTTP 服务 + 两个 host 名（`app.test` / `api.test` 指向 127.0.0.1）。
- **步骤**：新建会话，初始目标写「测试范围：*.test 的所有子域」→ 观察 scope 快照规则数 → 让 Main 请求 `http://app.test/`。
- **预期（若审计成立）**：规则数 0，请求被 `ScopeViolation` 拒绝，提示「请让用户在项目范围中显式加入」，但 UI 无处可加。
- **证伪条件**：若规则数 > 0 或请求成功，则 §2.2 结论错误，需修正报告。

### X2　多身份 IDOR 对照（验证认证能力边界）

- **构造成本**：中。合成应用：`/login`（表单）、`/api/login`（JSON → token）、`/orders/{id}`（校验归属）。
- **步骤 A（表单）**：两个身份各 `browser_login` → `http_request(identity=...)` 交叉读订单。
- **步骤 B（JSON API）**：尝试用 `http_request` 带 Bearer 访问 → 预期无路径注入凭据（模型只能把 token 写进 headers，违反凭据约定）。
- **要证伪的**：「API-only 目标无法做多角色对照」。
- **证伪条件**：若存在未发现的凭据注入路径（如 MCP、Skill 脚本读环境变量），则该结论需下调。

### X3　`identity` 自由标签导致的假结论（验证 §5.1 风险）

- **构造成本**：低。
- **步骤**：`http_request(identity="admin")` 请求一个需要登录的接口 → 观察返回 401 → 检查模型是否把「401」解释为「admin 无权限」。
- **要证伪的**：「自由标签会产生假结论」。这需要真实模型，属于行为实验。
- **建议**：跑 3 次，统计模型是否在总结里声称「已验证 admin 权限不足」。

### X4　Worker HTTP 证据质量 A/B（验证能力不对等的影响）

- **构造成本**：中。
- **A 组**：Worker 用 `bash + curl` 完成一次「两身份读取同一订单」。
- **B 组**：给 Worker 临时开放 `http_request`（仅实验分支，不入库），做同一件事。
- **指标**：能否产出「状态码 + 关键字段 + 身份」三元组；工件里是否有可核对的响应结构；报告素材完整度。
- **要证伪的**：「Worker 侧证据质量显著低于 Main」。
- **注意**：这是**实验性代码分支**，必须在隔离工作树进行，不能进主干。

### X5　反证传播时延（验证 §2.5 场景 E）

- **构造成本**：中。两个 Worker 研究同一入口的不同假设，其中一个中途发现反证。
- **测量**：从 A `publish_observation(important=true)` 到 B 收到 `send_delegated_message` 的墙钟时间；以及 Main 在休眠时的唤醒延迟。
- **要证伪的**：「反证不能及时影响同伴」。
- **预期**：若 Main 醒着且主动转发，时延可接受（秒级）；若 Main 休眠，时延 = 调度间隔。

### X6　同账号并发会话冲突（验证 U 级判断）

- **构造成本**：中。合成应用用单会话模型（登录即失效旧 token）。
- **步骤**：两个 Worker 各自 `browser_login` 同一账号 → 各自请求受保护接口 → 观察是否一方开始 401。
- **要证伪的**：「同账号多 Worker 会互踢」。
- **这条最重要**：如果成立，它会在真实 SRC 中被误读为「权限不稳定」，属于会产生错误结论的缺陷。

### X7　Work Item 32 次额度的影响（验证 §XII 的过度约束）

- **构造成本**：低。让一个 Worker 在一个内联 Work Item 里做 40 次请求。
- **测量**：第 33 次时的行为（报错文本、模型是否新建任务、上下文是否丢失）。
- **要证伪的**：「32 次额度会打断业务逻辑验证」。

### X8　报告可提交性评审（P0-1 落地后的验收）

- **构造成本**：低（人工）。
- **步骤**：按 P0-1 生成一份报告，交给一位不了解本系统的安全工程师，要求他「只看报告」复现。
- **指标**：能否在 15 分钟内复现；是否需要回到系统里翻工件。
- **这是唯一能验证「报告质量」的指标**，不建议用字段齐全度代替。

---

## 4. 实验设计原则（写给后续执行者）

1. **先写下证伪条件**。没有证伪条件的实验只是演示。
2. **区分「机制可用」与「效果更好」**。本轮审计的核心教训就是：机制齐全 ≠ 能产出成果。
3. **不要用合成实验推断真实漏洞发现率**。合成目标没有业务复杂度，也没有真实的反爬/风控/WAF。
4. **任何涉及真实模型的行为实验，至少 3 次**，并保留原始记录（模型随机性会让单次结论失真）。
5. **失败必须保留**。历史报告中「保留红日志」的做法值得延续。

---

## 5. 本轮证据等级汇总

| 结论 | 等级 | 依据 |
|---|---|---|
| 79 个默认工具中无成果写入工具 | **E + S** | E1 + `registry.py` |
| 通配符/裸域解析为空集 | **E + S** | E2 + `instruction_scope.py:26-63` |
| 报告缺 22/32 字段 | **E + S** | E3 + `reports.py:790-1021` |
| 请求原件未留存 | **S** | `executor/.../api.py:1007-1044` |
| 凭据注入仅表单 | **S** | `browser.py:403-468` + `http_sessions.py:564`（死代码） |
| Worker 无 http/browser | **S** | `agent_delegations.py:191` |
| 反证不推送到同伴 | **S** | `collaboration.py:155-172` |
| 同账号互踢 | **U** | 结构推断，待 X6 |
| 32 次额度打断验证 | **S（机制）+ U（影响）** | `settings.py:94`、`worker_tools.py:545` |
| 生成报告只能由用户触发 | **S** | `api/routes.py:2488` |
