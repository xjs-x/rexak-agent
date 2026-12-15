# 后续开发方案（3 项 P0 + 2 项 P1）

日期：2026-11-29。本文只给方案，**本轮不实施**。

排序原则：**先让研究成果有地方落，再让证据能带走，最后让入口能开。**
复杂度用 S / M / L 表示（S ≈ 单文件或等价改动，M ≈ 跨 3–5 个模块，L ≈ 跨层含迁移）。

---

## 优先级总表

| # | 方案 | 缺口性质 | 复杂度 | 是否改 Prompt | 参考 BaiZe |
|---|---|---|---|---|---|
| P0-1 | `record_finding` + 证据角色 + 报告字段 | 成果层断链 | M | 是（必须） | ✅ traffic_refs / evidence_grade |
| P0-2 | 请求原件 + 非表单凭据注入 | 证据保真 / 认证覆盖 | M | 否（只改工具说明） | ⚠️ 思路可参考，实现不照搬 |
| P0-3 | 范围表达力（通配符/子域/排除/UI） | 入口不可用 | M | 否 | ❌ |
| P1-4 | Worker 获得 `http_request` | 能力不对等 | M | 是（小幅） | ❌ |
| P1-5 | 反证定向推送 + 对等发现 | 协作单向 | S | 是（小幅） | ❌ |

依赖关系：**P0-1 独立可做；P0-2 独立可做；P0-3 独立可做；P1-4 依赖 P0-2（否则 Worker 拿到的 http 仍无请求原件）；P1-5 依赖 P0-1（否则反证仍无结构化落点）。**

---

# P0-1　接通成果层：`record_finding` + 证据角色 + 报告字段

### 1. 真实能力缺口

模型的 79 个默认工具里没有任何一个能把「我观察到的异常」变成持久化、可验证、可导出的漏洞记录。所有判断只存在于自然语言与 checkpoint。Worker 的 `report_finding` 落在协作日志，不会进入 `findings` 表。因此：

- `verifications` 表永远为空（没有 finding 可验证）。
- `report_versions` 永远只有「模型最终回复 + 空确认列表」。
- V3 的弱点链、连接复查、覆盖统计全部空转。

### 2. 源码及测试依据

| 事实 | 位置 |
|---|---|
| 工具装配不含任何成果写入 | `tools/registry.py:200-257`；E1 实测 79 项，0 命中 |
| `verification` 默认关闭 | `tools/registry.py:197`（`ToolSelection.verification=False`）、`:246` |
| 唯一 finding 写入仅测试调用 | `domain/findings.py:127` `upsert_weakness` |
| Worker 上报只落协作日志 | `domain/collaboration.py:125-172` |
| 报告只读 `FindingRow.status == confirmed` | `domain/reports.py:171-201` |
| 表结构已足够 | `persistence/tables.py` FindingRow（含 `applicability` JSONB / `content_hash` / `revision`） |
| DB 已强制 confirmed 需 verification | FindingRow `CheckConstraint` |
| 校验逻辑已存在可复用 | `domain/reports.py:541-573` `_validated_verification` / `_validated_artifact` |

### 3. 对 SRC 漏洞研究的实际影响

- 直接决定「有没有交付物」。当前所有研究最终只能变成一段聊天文字。
- 让「误报控制」从真空变成有效：candidate 有记录、有证据、有影响范围标注。
- 让 Worker 的发现第一次能被复用、被合并、被报告引用。

### 4. 推荐设计

**只新增一个工具**，两种来源：

```python
@tool("record_finding")
async def record_finding(
    runtime, *,
    title: str,                                    # ≤200
    category: Literal["authz_object","authz_function","authn","injection",
                      "ssrf","info_disclosure","business_logic","config","other"],
    entry: dict,                                   # {"method","url","parameter"?,"asset_name"?}
    expected: str,                                 # 预期行为
    observed: str,                                 # 实际观察
    impact: str,                                   # 影响描述
    impact_scope: Literal["proven","partially_proven","potential_only","unknown"],
    evidence: list[dict],                          # [{"artifact_id","role","note"}]
    identity_ids: list[str] | None = None,         # 使用的测试身份（uuid）
    preconditions: list[str] | None = None,
    steps: list[dict] | None = None,               # [{"action","expected"?,"observed"?}]
    severity: Literal["critical","high","medium","low","unassessed"] = "unassessed",
    severity_basis: str = "",
    remediation: str | None = None,
    source_event_id: str | None = None,            # 从 Worker 候选转正时填
    related_finding_ids: list[str] | None = None,
) -> str
```

**行为约束（必须写进实现）**：

1. **只能写 `candidate`**。`confirmed` 仍只能由 verification 记录推进（DB CHECK 已保证）。工具描述必须明说。
2. **证据校验**：每个 `artifact_id` 必须属于当前 Session、`availability=available`；若来自 Worker，必须存在该 Worker 的 read receipt 或 output_ref（复用 `validate_result_evidence` 的逻辑）。
3. **角色白名单**：`baseline | mutation | control | proof | supporting | refutation`。`impact_scope=proven` 时**要求至少一条 `proof`**，否则拒绝并给出原因（这是唯一新增的软硬约束，防止「已证明」无证据）。
4. **幂等**：`(session_id, content_hash)` 相同 → 复用原 finding，不新建；`content_hash` 复用 `contracts/weaknesses.py:content_revision_payload` 的口径（实质内容变化才推进 revision）。
5. **来源绑定**：`source_event_id` 存在时，校验该 event 属于本 Session/Mission 且 direction=finding，并把 `delegation_id` / `work_item_id` 写入 `applicability.provenance`。
6. **不写长正文**：`steps` 单条 ≤300 字、总数 ≤20；超长内容要求落工件后引用。

**落库映射（不加列、不迁移）**：

| 参数 | 落点 |
|---|---|
| title | `FindingRow.title` |
| category | `FindingRow.category` |
| entry | `applicability.entry` |
| expected / observed | `applicability.expected` / `.observed` |
| impact_scope | `applicability.impact_scope` |
| preconditions | `applicability.preconditions` |
| steps | `applicability.steps` |
| severity / basis | `applicability.severity` / `.severity_basis` |
| remediation | `applicability.remediation` |
| evidence | `evidence_refs`（`list[str | dict]`，向后兼容双形态） |
| identity_ids | `FindingRow.identity_id`（单值取首个）+ `applicability.identity_ids` |
| related | 复用 `lead_weakness_links`（`role=basis`）或 `applicability.related_findings` |
| status | `candidate` |

**报告渲染扩展**（同一 PR，改 `render_markdown` / `render_html`）：

- 每条 confirmed/candidate 按 `applicability` 渲染「资产 / 类型 / 位置 / 预期 / 实际 / 步骤 / 影响（已证明 vs 潜在）/ 证据表 / 严重度 / 修复」。
- 证据表按 `role` 分组，渲染 artifact id（后续可点）。
- 无 `steps` 时显式输出「未记录复现步骤」，**不得模板补全**。
- 移除「覆盖范围」段或改为「未启用」的显式说明（当前用空数据陈述覆盖率）。
- 修 `_safe_markdown`：从 `_MARKDOWN_META` 中去掉 `.` 与 `-`，只保留真正会破坏 Markdown 结构的字符。

### 5. 涉及文件与模块

| 层 | 文件 |
|---|---|
| 契约 | `contracts/findings.py`（新增输入/输出模型） |
| 工具 | `tools/findings.py`（新文件）+ `tools/registry.py`（注册） |
| 领域 | `domain/findings.py`（新增 `record_candidate`，复用 `upsert_weakness` 的幂等与 revision 逻辑） |
| 报告 | `domain/reports.py`（capture 读新字段、render 扩展） |
| 前端 | `web/src/pages/TaskResults.tsx`（「转为候选」按钮）、Finding 详情 modal（补字段展示） |
| 测试 | `tests/integration/test_record_finding.py`（新）、`test_reports.py`（扩展） |

### 6. 对 Main / Worker / MCP / Skill / Executor 的影响

- **Main**：新增 1 个工具；系统提示新增「结束时登记」的要求。
- **Worker**：**不新增工具**。Worker 继续用 `report_finding`；Main 用 `source_event_id` 转正。这样避免给 Worker 加一个新的内部 HTTP 端点与身份校验面。
- **MCP**：`/mcp/` 门面可后续增加 `list_findings` 只读工具；本期不做。
- **Skill**：无影响。
- **Executor**：**无影响**（纯控制端）。

### 7. 是否需要修改 Prompt

**必须**。否则模型不会用新工具。改动点（见 PROMPT-AUDIT §2.9）：

- `system.py:86-96` 「最终结果」段：把「直接输出自然语言最终报告」改为「先登记候选，再总结」。
- `system.py:84` 删除「Verification 暂不启用」。
- Worker prompt 不变（它已经有 `report_finding`）。

### 8. 是否可参考 BaiZe

✅ **证据角色**：`agent/finding_workflow.go:47-58` 的 `traffic_refs[{traffic_id, role, note}]`，role 取 `baseline/proof/verification/supporting`。我们加 `mutation/control/refutation` 以覆盖 SRC 的对照需求。
✅ **证据等级**：`db/findings.go:98-100` 的 `self_claim / local_effect / remote_verified`，对应我们的 `impact_scope`。
✅ **重复合并**：`db/finding_cases.go:201` `MergeFindingCase` 的思路（合并但保留原始 ID）。
❌ **不照搬**：BaiZe 的 finding_node_id 与 finding_id 双编号（`agent/finding_workflow.go:9`）——rexak 的图 Entity 与 Finding 已经是两层，不需要第三套编号。

### 9. 实现复杂度

**M**。领域逻辑可复用（`upsert_weakness` 已有幂等/revision/条件），主要工作量在：契约、证据校验、报告渲染、前端一个按钮。

### 10. 兼容性与正确性约束

- `evidence_refs` 双形态（`str` 与 `dict`）必须同时可读，旧报告不重算。
- 旧 finding（测试造的历史数据）没有 `applicability` 新键 → 渲染时全部降级为「未记录」。
- 不允许 `record_finding` 写 `confirmed`（代码层直接拒绝，不只靠 DB）。
- 不允许在没有 `proof` 证据时写 `impact_scope=proven`。
- 不新增枚举表；`category` 用字符串 + 代码侧白名单（与现有 `category` 列一致）。
- 报告版本语义不变：每次仍是完整快照，不做增量。

### 11. 最小验收测试

| 测试 | 断言 |
|---|---|
| `test_record_finding_creates_candidate` | 写入后 `status=candidate`、`revision=1`、`applicability` 字段完整 |
| `test_record_finding_rejects_confirmed` | 无 verification 时任何路径都不能产生 `confirmed` |
| `test_impact_proven_requires_proof_role` | `impact_scope=proven` 但无 `proof` 证据 → 拒绝且原因明确 |
| `test_evidence_must_belong_to_session` | 跨 session artifact → 拒绝 |
| `test_worker_event_promotion_validates_receipt` | `source_event_id` 指向未读证据 → 拒绝 |
| `test_content_hash_idempotent` | 同内容二次写入不新建、不推进 revision |
| `test_content_change_bumps_revision` | 改 `observed` → revision+1 |
| `test_report_renders_steps_and_evidence_roles` | 渲染包含四类角色与步骤；无步骤时输出「未记录复现步骤」 |
| `test_report_no_coverage_fabrication` | 无 coverage 记录时报告不输出「已检查 X/Y」 |

### 12. 真实 SRC 任务中的效果评估方式

- **主指标**：一份报告交给不了解系统的人，能否在 15 分钟内仅凭报告复现（X8）。
- **辅指标**：每次任务产生的 `candidate` 数量与其中「有 proof 证据」的比例；报告导出后被人工修改的比例（越低越好）。
- **反指标**：`impact_scope=proven` 但复现失败的比例（应接近 0）。
- **不要**用「报告字数」「字段齐全度」当效果指标。

### 13. 优先级与理由

**最高。** 它是唯一一项「不做则其余全部无效」的改进：范围再宽、工具再强、协作再好，没有成果落点就无法交付。

---

# P0-2　请求原件 + 非表单凭据注入

### 1. 真实能力缺口

- 请求侧只存 `request_body_sha256`，没有请求头、没有请求体字节、没有逐跳实际 URL（`executor/.../api.py:1007-1044`）。
- 凭据只能通过浏览器表单登录注入；`basic_auth_header` 是死代码（`http_sessions.py:564`）。纯 API 目标无法做多角色对照。

### 2. 源码及测试依据

见 [WEB-API-TOOLS.md](WEB-API-TOOLS.md) §2、§3。关键行：
`http_sessions.py:58-76`（RawResponse 无请求字段）、`:138-165`（protocol_hops 只有响应头与 Cookie 标签）、`api.py:1027-1035`（meta 字段清单）、`browser.py:441-452`（唯一凭据解析点）。

### 3. 对 SRC 的研究影响

- 没有请求原件 → 报告无法给「复制即复现」的 PoC，争议时无法自证。
- 没有凭据注入 → API 类目标（占现代 SRC 大头）无法验证 IDOR/BOLA/租户隔离，而这正是最高价值的漏洞类型。

### 4. 推荐设计

**(a) 请求工件**

Executor 在 HTTP job 完成时额外落盘：

```
request.meta.json  { method, url, mapped_url[], headers_as_sent[[k,v]], 
                     params, identity_label, auth_kind, body_sha256, body_bytes, truncated }
request.body       实际发送字节（≤256 KiB；超出只存 sha256+前缀 4 KiB）
```

- 控制端在 `_store_response_artifacts` 旁增加 `request.meta.json` / `request.body` 两个 ArtifactRef，`role="request"`。
- 脱敏：`authorization / cookie / x-api-key / x-csrf-token` 等头的值替换为 `<redacted:{sha8}>`，但**保留头名与长度**，便于复现时判断「发了哪个头」。
- 请求体若是表单/JSON，保留字段名与结构，敏感值按现有 `redact_text` 规则处理；同时写 `body_shape`（字段名 + 类型 + 长度），保证脱敏后仍可复现结构。

**(b) 身份认证扩展**

`identities.secret_ref` 的 JSON 扩展（向后兼容）：

```jsonc
{"kind":"bearer","token":"...","header":"Authorization","prefix":"Bearer "}
{"kind":"basic","username":"...","password":"..."}
{"kind":"api_key","header":"X-API-Key","token":"..."}
{"kind":"json_login","login":{"url":"...","method":"POST","body":{...},
   "token_path":"$.data.access_token","header":"Authorization","prefix":"Bearer "},
 "probe":{"url":"...","expect_status":200,"expect_contains":"..."}}
```

新增一个工具 `prepare_identity_session(identity_id)`：

- `form` → 直接调 `browser_login`（已有）；
- 其余四种 → 执行端在该身份的 `IdentitySession` 上设置 `default_headers`，或执行一次 `json_login` 后设置；
- 必须做探针；探针失败返回 `authenticated=false` 并说明原因；
- 返回 `{authenticated, probe:{status, matched}, expires_hint}`，**永不回显凭据**。

`http_request(identity=X)` 自动带上该身份的 `default_headers`。

### 5. 涉及文件

| 层 | 文件 |
|---|---|
| Executor | `http_sessions.py`（RawResponse + request 字段、default_headers、json_login）、`api.py`（落盘、capabilities 增加 `request_artifact: true`） |
| 控制端 | `tools/http.py`（存请求工件、identity 校验）、`tools/identity.py`（新，或并入 `browser.py`）、`contracts/http.py` |
| 契约 | `contracts/identity.py`（secret_ref 语义文档化，不改表） |
| 测试 | `executor/tests/test_http_request_artifact.py`、`tests/integration/test_identity_login.py` |

### 6. 对 Main / Worker / MCP / Skill / Executor 的影响

- **Executor**：需要升级并重启。按项目约定「先执行端、后控制端」，capabilities 要先声明 `request_artifact`，控制端据此判断可用性（不可用时降级为现在的行为，不报错）。
- **Main**：`http_request` 返回多两个 artifact_refs；`prepare_identity_session` 新工具。
- **Worker**：见 P1-4。
- **MCP**：无影响。
- **Skill**：无影响。

### 7. 是否需要修改 Prompt

**否**，只改工具说明：
- `http_request` 的 Returns 增加「request.meta.json / request.body 工件」。
- `identity` 说明补「标签≠已认证」。
- `prepare_identity_session` 描述说明「凭据服务端解析，模型不接触」。

### 8. BaiZe 参考

⚠️ 思路可参考：BaiZe 把请求/响应成对存档（`traffic/archive.go`），并在报告里引用流量 ID。但 rexak 已有 Artifact 体系，**不要**引入第二套流量库。只借「成对 + 角色」的思想。

### 9. 复杂度

**M**。Executor 与工具各一处改动，但涉及跨端能力协商与脱敏正确性，测试面较大。

### 10. 兼容性与正确性约束

- 请求体超过阈值时不存全量，但要存 sha256 + 形状，**不能假装存了**。
- 脱敏不得改变字节长度以外的语义：`Content-Length` 必须按原始字节记录，不能按脱敏后记录（否则复现会错）。
- 请求工件与 `operation_id` 一一绑定，重放复用同一份。
- `json_login` 的 token 提取失败必须显式失败，不能带空 token 继续。
- 探针必须独立于业务请求（避免用「业务请求成功」反推登录成功）。

### 11. 最小验收测试

| 测试 | 断言 |
|---|---|
| `test_request_artifact_written` | 工件存在、含 method/headers/body_sha256，`Content-Length` 与原始一致 |
| `test_request_artifact_redacts_secrets` | `Authorization` 值被替换，但头名保留 |
| `test_request_artifact_absent_degrades` | capability 未声明时控制端不报错，退回旧行为 |
| `test_bearer_login_and_probe` | token 注入成功、探针通过、返回值不含 token |
| `test_json_login_extracts_token` | `token_path` 正确提取；错误路径显式失败 |
| `test_identity_session_isolation` | 两个身份默认头互不影响 |
| `test_unknown_identity_rejected` | 未登记标签被拒并列出可用身份 |

### 12. 效果评估

- 用一份真实（合成）IDOR 报告，检查「复制请求 → 重放 → 得到同样响应」的成功率（目标 100%）。
- 用纯 API 目标做两身份对照，检查模型能否独立完成（当前预期失败，改进后预期成功）。

### 13. 优先级与理由

**高。** 它同时补上「报告可复现」与「API 目标可测」两个 P0 缺口，且不需要改 Agent 框架。

---

# P0-3　范围表达力

### 1. 缺口

| 现象 | 证据 |
|---|---|
| `*.example.com` → 空范围 | E2；`domain/scope.py:192-193` |
| `example.com`（裸域）→ 空范围 | E2；`instruction_scope.py:26-31` |
| 无排除规则 | `contracts/identity.py:41-60` |
| 无路径级排除 | 同上 |
| 无「禁止行为」「频率」「报告要求」 | `PolicySnapshot`（`:84-95`）只有并发与可选费用上限 |
| UI 只读 | `web/src/pages/Settings.tsx:17-60`；client 无 `updateScope` |

### 2. 影响

真实 SRC 项目几乎都是「`*.corp.com` 全子域，除 `payment.corp.com` 与 `/admin/*`」。当前无法表达，第一步就被拒；而拒绝提示指向一个不存在的 UI 入口，用户无从修复。

### 3. 方案

**契约**（`ScopeRule` 增加两个可选字段，均默认关闭）：

```python
exclude: bool = False           # 该规则是排除项
path_prefix: str | None = None  # 仅对匹配前缀生效（"/admin"），与 host 规则组合
```

**解析**：
- `*.host` → `host` + `include_subdomains=True`（去掉通配符后必须仍有 ≥1 个点）。
- 裸域 `example.com` → 直接作为 host 规则（不再要求 `:port`）。
- 排除规则优先级高于允许规则；路径排除只对同 host 生效。

**执行端**：`NetworkPolicy.check` 需要在允许集合命中后，再检查排除集合；`path_prefix` 用 `url.path.startswith()`。这是执行端的安全语义变更，必须**先执行端、后控制端**，并保留 `scope_revision` 以拒绝旧端。

**UI**：把 Settings 的范围卡片改为可编辑（host + 子域勾选 + 排除 + 路径前缀），复用已有 `PUT /sessions/{id}/scope`（`api/routes.py:2818`）。保存时 bump `control_version`（现有机制）。

### 4. 涉及文件

`contracts/identity.py`、`domain/scope.py`、`domain/instruction_scope.py`、`executor/.../policy.py`、`api/routes.py`（已有 PUT，补校验）、`web/src/pages/Settings.tsx`、`web/src/api/client.ts`。

### 5. 影响

- **Executor 必须升级**（新语义）。
- Main/Worker 无接口变化（只是规则更丰富）。
- Prompt 无需修改（范围已经由 `_build_context_block` 注入）。

### 6. BaiZe 参考

❌ 无对应机制（BaiZe 走平台任务，不面向用户自declared 范围）。

### 7. 复杂度

**M**（契约 + 双端 + UI）。

### 8. 正确性约束

- 排除规则不得被「更宽的允许规则」覆盖；判定顺序必须固定（先 allow 后 exclude，exclude 命中即拒）。
- `path_prefix` 只做前缀匹配，不做通配；避免 `*` 带来的绕过。
- 指令模式仍**不**接受「无主机的通配」（如 `*`、`*.*`）。
- 旧快照（无新字段）必须继续可读。

### 9. 最小验收

| 测试 | 断言 |
|---|---|
| `test_wildcard_instruction_scope` | `*.example.com` → 一条 `include_subdomains` 规则 |
| `test_bare_domain_instruction_scope` | `example.com` → 一条精确规则 |
| `test_exclude_beats_allow` | allow `*.example.com` + exclude `pay.example.com` → pay 被拒 |
| `test_path_prefix_exclude` | exclude `example.com/admin` → `/admin/x` 拒、`/api` 允 |
| `test_old_snapshot_compatible` | 无 `exclude/path_prefix` 的旧快照行为不变 |
| `test_executor_rejects_before_control_upgrade` | 旧执行端收到新字段时显式拒绝（不静默忽略） |

### 10. 效果评估

用 X1 实验：通配符项目从「第一条请求即被拒」变为「可正常开展」，且排除项确实被拒。

### 11. 优先级

**高，但可排在 P0-1/P0-2 之后**：它决定「能不能开始」，而前两项决定「有没有结果」。若用户手上的第一个真实项目就是通配符范围，则应把它提到第一位。

---

# P1-4　Worker 获得 `http_request`

### 1. 缺口

`domain/agent_delegations.py:191` 的 allowlist 不含 `http_request`/`browser_*`。Worker 只能 `bash + curl`，丢失身份会话、结构化体、响应元数据、原始字节工件。

### 2. 影响

Worker 是并行研究的主力，却用最弱的证据通道。这会让「Worker 的结论」在报告里天然低一等。

### 3. 方案

- 在 `tool_allowlist` 增加 `http_request`（不含 browser，browser 的会话隔离与截图归 Main 更合适）。
- Worker 端新增一个远程工具适配（`worker/src/http-tool.ts`），转发到控制端内部端点，复用 `domain/worker_tools.py` 的 Operation 归属与额度扣减。
- 身份：Worker 使用 `authorization_snapshot.identity_id`（父会话当前身份），**不允许**自行切换到其他身份（避免与 P0-2 的凭据注入冲突）；如需多身份，由 Main 委派时指定。
- 依赖 P0-2：否则 Worker 拿到的 http 也没有请求原件。

### 4. 影响

- 不新增表/迁移；不改变 Main 的接口。
- Worker 证据质量与 Main 对齐；`evidence_reads`/`output_refs` 机制直接复用。

### 5. 复杂度 / Prompt / BaiZe

**M**；Prompt 需小幅修改（Worker 说明「HTTP 用 http_request，不要用 curl 手拼」）；BaiZe 无对应（其 Worker 是同一进程内的工具集）。

### 6. 正确性约束

- Worker 的 http 调用必须计入 Work Item 额度（与 bash 同口径）。
- 不得让 Worker 通过 `identity` 参数越过父会话身份（否则等于绕过身份隔离）。
- unknown 语义与 Main 一致：不重放。

### 7. 最小验收

`test_worker_http_uses_parent_identity`、`test_worker_http_counts_quota`、`test_worker_http_unknown_no_replay`、`test_worker_http_artifact_visible_to_main`。

### 8. 效果评估

X4 的 A/B：同一任务下，B 组（有 http_request）产出的证据完整度与报告可用性。

### 9. 优先级

**中高**。排在 P0-2 之后；如果 Worker 主要做源码/二进制分析，优先级可降。

---

# P1-5　反证定向推送 + 对等发现

### 1. 缺口

反证只能到 Main；同伴要么主动查，要么等 Main 转发。`list_peer_workers` 不存在，Worker 连「找谁」都要猜。

### 2. 方案（最小）

1. 新增只读工具 `list_peer_workers()`：返回同 Mission 内其他活跃 Worker 的 `{delegation_id, objective(摘要), state, work_items[]}`。**只读，不含证据内容。**
2. `publish_observation` 增加可选 `notify_peers: [delegation_id]`（≤3）。服务端复用现有 `send_worker_message` 的投递路径（持久 inbox + steer），并在 payload 标注 `source="peer_observation"` 与 `observation_id`。
3. `report_finding` 增加可选 `contradicts: [finding_id]`，写入 payload；`get_mission_changes` 增加「被反证的判断」小节。

**不做**：自动广播、自动选择接收者、自动改其他 Worker 的任务状态。

### 3. 影响

Main 少一次转发；Worker 能在分钟内知道同伴的反证。风险是消息噪声，用「≤3 个接收者 + 必须给 observation_id」约束。

### 4. 复杂度 / Prompt / BaiZe

**S**；Prompt 小幅（说明何时该直接通知同伴）；BaiZe 无对应（其 Planner 集中调度）。

### 5. 正确性约束

- `notify_peers` 只能指向同 Mission 的**执行中** Worker；否则 409（现有消息通道已有此语义）。
- 反证消息不携带凭据、不扩大权限（复用现有 trust 标签）。
- `contradicts` 只能是本 Session 的 finding id。

### 6. 最小验收

`test_peer_observation_delivery`（真实 inbox consumed）、`test_peer_observation_rejects_dead_worker`、`test_contradicts_surfaces_in_mission_changes`。

### 7. 优先级

**中**。它是「协作质量」的最后一块，但必须等 P0-1 让反证有结构化落点。

---

# 实施顺序建议

```
阶段 1（可并行）
  P0-1  record_finding + 证据角色 + 报告字段
  P0-2  请求原件 + 凭据注入        ← 若 Executor 升级窗口合适
  P0-3  范围表达力                 ← 若首个真实项目是通配符范围，提前

阶段 2（依赖阶段 1）
  P1-4  Worker http_request        ← 依赖 P0-2
  P1-5  反证推送                   ← 依赖 P0-1

阶段 3（本报告未列为 P0，但值得排期）
  - assets 接线 + list_assets/get_asset
  - compare_artifacts
  - Skill 检索面（正文标题 + metadata 列表 + 空结果主题分布）
  - 报告平台字段映射
  - 收敛三套记忆投影与 Coverage 段落
```

**每个阶段的验收都必须包含「真实模型跑一次」**，不能只有单测。历史教训（`reports/architecture-p1-fixes/FINAL.md`）已经证明：机制正确 ≠ 模型会用。

---

# 风险登记

| 风险 | 触发条件 | 缓解 |
|---|---|---|
| `record_finding` 被模型滥用（大量低质 candidate） | 无数量约束 | 报告只渲染 `impact_scope != unknown` 的条目；UI 分组；不设硬上限（会阻止早期线索登记） |
| 请求原件泄露凭据 | 脱敏不完整 | 头名白名单 + 值替换 + 测试断言；保留现有 `contains_secret_marker` |
| 范围排除语义执行端/控制端不一致 | 先后升级顺序错误 | capabilities 声明版本；旧端显式拒绝新字段 |
| Worker http 绕过身份隔离 | `identity` 参数透传 | Worker 侧禁止该参数；服务端忽略并记录 |
| 反证推送造成噪声 | 无限制 | ≤3 接收者 + 必须有 observation_id |
| 报告字段扩展破坏旧报告 | 渲染直接读新键 | 全部 `getattr`/`.get` 降级；旧快照不重算 |

---

# 明确不做

1. 不新建 Agent 角色（不引入 Planner / Reporter / Verifier agent）。报告由**领域层**从数据生成。
2. 不新建漏洞主表、证据库、资产平台、图数据库。
3. 不引入自动 severity 评分模型（用 `severity + severity_basis` 让模型写理由，人可核）。
4. 不做自动化扫描流水线（nuclei/ffuf 包装）。
5. 不做跨平台报告模板矩阵（先 generic，按真实提交反馈补）。
6. 不为了「看起来完整」而给报告补模板段落。
