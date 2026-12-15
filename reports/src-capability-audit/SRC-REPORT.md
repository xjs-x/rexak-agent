# SRC 专业报告体系专项

日期：2026-11-29 · 只读审计。**本轮未修改任何报告模板或生成代码。**

---

## 1. 现有报告是怎么生成的

```
用户点击「生成新版本」
 └─ POST /sessions/{id}/reports                        api/routes.py:2488-2511
     └─ create_report_snapshot                        domain/reports.py:628-655
         ├─ 会话行加锁（串行分配版本号）                :78-121
         ├─ ReportService.capture                     :75-403
         │   ├─ 读 runs / findings / coverage / leads / observations / links
         │   ├─ confirmed 必须过 _validated_verification + _validated_artifact
         │   └─ 收集 final_responses（模型最终回答的工件）
         ├─ 校验所有引用工件的 sha256                   :678-687
         ├─ render_markdown / render_html               :790-1021 / 1024+
         └─ publish（不可变版本 + 工件 ID）             :404-540
 └─ GET /sessions/{id}/reports/{v}/export?format=markdown|html   :2557-2600
```

**架构是好的**：版本化、证据哈希校验、失败即拒发、导出走附件、快照不可变（`captured_snapshot` JSONB，扩展字段不需要迁移）。

问题全在**内容**。

---

## 2. 字段对照：现有 vs 可提交 SRC 报告

| # | SRC 报告应有 | 现有快照字段 | 结论 |
|---|---|---|---|
| 1.1 | 漏洞标题 | `confirmed[].title` | ✅ |
| 1.2 | 受影响资产（域名/应用/接口） | — | ❌ |
| 1.3 | 漏洞类型 | `FindingsRow.category`（未进快照） | ⚠️ 有列无输出 |
| 1.4 | 漏洞位置（host+path+参数） | — | ❌ |
| 1.5 | 受影响功能 | — | ❌ |
| 1.6 | 测试环境与必要前提 | — | ❌ |
| 2.1 | 正常预期行为 | — | ❌ |
| 2.2 | 实际观察行为 | `description`（自由文本） | ⚠️ 无结构 |
| 2.3 | 形成原因 | — | ❌ |
| 2.4 | 业务背景 | — | ❌ |
| 2.5 | 安全边界如何被突破 | `impact`（自由文本） | ⚠️ 无结构 |
| 3.1 | 测试账户/角色 | `FindingsRow.identity_id`（未进快照） | ⚠️ |
| 3.2 | 关键操作步骤 | — | ❌ |
| 3.3 | 请求与响应 | — | ❌ |
| 3.4 | 参数与业务状态 | — | ❌ |
| 3.5 | 前后对照 | — | ❌ |
| 3.6 | 最小复现材料 | `evidence_refs`（仅 ID） | ⚠️ |
| 4.1 | 已证明影响 | `impact` | ⚠️ 与潜在影响混在一起 |
| 4.2 | 尚未验证的潜在影响 | — | ❌ |
| 4.3 | 影响成立的前置条件 | — | ❌ |
| 4.4 | 严重程度依据 | — | ❌ |
| 4.5 | 证据不足之处 | `limitations` | ✅（来自 Verification） |
| 5.1 | 对应 Operation | — | ❌ |
| 5.2 | Artifact 原件内容 | 仅 ID + 哈希 | ❌ 导出后不可携带 |
| 5.3 | 截图 | `browser_screenshot` 有工件，报告不引用 | ⚠️ |
| 5.4 | 证据时间与来源 | — | ❌ |
| 6.1 | 修复建议 | — | ❌ |
| 6.2 | 复测方法 | — | ❌ |
| 6.3 | 复测状态 | — | ❌ |
| 6.4 | 与历史报告的关系 | `version` 有，`is_historical` 有 | ⚠️ 无内容级 diff |

**统计：32 项中 ✅ 2 项、⚠️ 8 项、❌ 22 项。**

---

## 3. 当前报告长什么样（E 级实测）

用合成快照渲染（`render_markdown`，纯函数，无 DB）得到：

```markdown
# SRC 项目 A · 报告 v1

生成时间：2026-11-29T12:00:00Z

本报告仅陈述已登记范围内的测试事实；未检查项不等于安全。

## 目标与阶段

- 测试 app\.example\.com 的订单接口是否存在越权

## 已确认发现

### 订单越权读取

用户 A 可读取用户 B 的订单详情

影响：可读取他人订单

验证：`v-1`（manual\_http\_v1）

限制：仅测试了一个订单 ID

证据工件：`a-1`

## 弱点与后续链条

尚未登记弱点记录。

组合限制：两个弱点分别成立**不代表**它们的组合已成立…

## 候选与未决事项

- [candidate] 疑似 IDOR：订单 ID 可枚举
- 未决线索：/api/v2/orders 是否存在批量导出

## 覆盖范围与限制

已检查 3 / 已登记 5；受阻 0；未检查 2。

未检查项不等于安全
```

三个即时可修的问题：

1. **`_safe_markdown` 把 `.` 转义了**（`reports.py:747-749` 的 `_MARKDOWN_META` 含 `.`），`app.example.com` → `app\.example\.com`。域名和 URL 在报告里不可读、不可复制。
2. **「覆盖范围」段落引用 `CoverageRow`**，生产恒为 0（无写入方），等于用空数据陈述覆盖率——违反系统自己「没有分母不得称覆盖率」的约定。
3. **「弱点与后续链条」恒为空**，却仍渲染一段「组合限制」的免责说明——读者会以为系统做了链分析。

---

## 4. 建议的报告模型（不改表、不加枚举）

### 4.1 数据落点

| 报告需要 | 落点 | 是否需迁移 |
|---|---|---|
| 资产、位置、类型 | `FindingsRow.asset_id` + `category` + `applicability.entry`（JSONB） | 否 |
| 预期/实际/成因 | `applicability.expected` / `observed` / `root_cause` | 否 |
| 影响分层 | `applicability.impact_scope` + `impact` | 否 |
| 前置条件 | `applicability.preconditions[]` | 否 |
| 严重度 | `applicability.severity` + `severity_basis` | 否 |
| 复现步骤 | `applicability.steps[]`（有序，每步含 action/expected/observed） | 否 |
| 请求/响应 | `evidence_refs[{artifact_id, role, note}]` + 请求原件工件 | 否（需 P0-2 补请求工件） |
| 修复建议/复测 | `applicability.remediation` / `retest` | 否 |
| 报告平台字段 | `ReportVersionRow.input_data_revision.report_profile`（如 `butian` / `hackerone` / `generic`） | 否 |

**全部落在已存在的 JSONB 字段里。** 不需要新表、不需要 Alembic 迁移、不需要新枚举。

### 4.2 一个可提交的条目应该长这样

```markdown
## 1. 订单详情接口存在水平越权（IDOR）

**资产**：https://app.example.com（生产环境，SRC 授权范围 A-2026-11）
**类型**：CWE-639 授权绕过 / 对象级访问控制缺失
**位置**：`GET /api/v2/orders/{order_id}`，参数 `order_id`
**受影响功能**：订单中心 → 订单详情
**前提**：需要两个已注册的普通用户账号（A、B），各有一条订单

### 1.1 预期行为
订单详情接口应校验 `order_id` 与当前登录用户的归属关系；用户 A 请求用户 B 的订单应返回 403 或 404。

### 1.2 实际行为
用户 A 携带自身会话请求 B 的订单，返回 200 与完整订单详情（含收货人、手机号、地址）。

### 1.3 复现步骤
1. 用账号 A 登录，打开订单列表，记录自己的订单 ID `1001`。
2. `GET /api/v2/orders/1001` → 200（基线）。
3. 用账号 B 登录，记录其订单 ID `1002`。
4. 回到账号 A 的会话，`GET /api/v2/orders/1002` → 200，响应体中的 `receiver_phone` 为 B 的手机号（证明）。
5. 对照：账号 A 请求不存在的 `999999` → 404（排除「接口不校验任何 ID」的解释）。

**证据**：
| 角色 | 工件 | 说明 |
|---|---|---|
| baseline | `art_a1` | A 读自己的订单 1001，200 |
| mutation | `art_a2` | A 读 B 的订单 1002，200，含 B 的手机号 |
| control | `art_b1` | B 读自己的订单 1002，200 |
| control | `art_a3` | A 读不存在的 999999，404 |

### 1.4 影响
**已证明**：任意登录用户可通过遍历订单 ID 读取他人订单的收货人姓名、手机号、地址（PII）。
**未证明**：是否能修改他人订单（未测试写接口）；是否存在批量导出。

### 1.5 严重程度
高危。依据：跨用户 PII 泄露 + 无需特殊权限 + 可批量遍历（ID 为自增）。
证据等级：`cross_identity` 实测（两个独立账号、两个独立会话）。

### 1.6 修复建议
在服务端按 `order.user_id == session.user_id` 校验；对列表/详情/导出接口统一走同一授权中间件。

### 1.7 复测
未复测（提交时状态：`reported`）。
```

这份报告与现有报告的区别不在排版，而在**每一句都有来源**：基线、变异、对照、证明四类工件各自可点开。

---

## 5. 多来源证据如何合成一个漏洞

这是 SRC 的高频场景：Worker A 发现越权读，Worker B 发现同一接口还能越权改，Worker C 发现导出接口也受影响。

**现有能力**：三条上报都在 `DelegationCollaborationRow`，Main 能看到，但**没有「合并」动作**。

**建议（不新建实体）**：
- 一个 Finding = 一个「可提交的漏洞」。
- `evidence_refs` 允许来自不同 delegation / 不同 identity（现有 `report_finding` 已有 `execution_delegation_id` 与 `work_item_id` 归属）。
- 新增 `record_finding(..., related_finding_ids: [...], relation: "same_root_cause" | "same_endpoint" | "variant")`，把「同一漏洞的不同表现」记成关系而不是新漏洞。
- 参考 BaiZe 的 `MergeFindingCase`（`db/finding_cases.go:201`）：它把多条 finding 合并成一个 case，并保留原始 ID。rexak 可以用 `lead_weakness_links` 的现成结构（`role=basis|result`）表达「同源」。

**不建议**：自动合并（模型容易把两个不同漏洞合成一个，导致报告缺项）。

---

## 6. 重复发现与「同一漏洞不同表现」的判断

| 情形 | 判断 | 处理 |
|---|---|---|
| 同一接口、同一身份、同一参数，重复测 | 重复 | 不新建，追加 evidence role=`supporting` |
| 同一根因，不同接口（列表/详情/导出） | 同一漏洞的不同表现 | 一个 Finding，多个 `affected_entries[]` |
| 不同根因，同一接口（越权读 + SQLi） | 两个漏洞 | 两个 Finding |
| 同一根因，不同权限层级（普通用户 vs 管理员） | 同一漏洞，影响更大 | 一个 Finding，`impact_scope` 提升，补证据 |

判断权在模型，但**必须有地方记录判断**。建议 `applicability.dedup` 写一句：「与 finding X 同源，理由是 …」。这比自动去重可靠。

---

## 7. 报告版本、证据更新与复测

现有：`report_versions` 每次生成新 `version`，快照不可变，`is_historical` 标记历史。

缺的三件：

1. **内容级 diff**。现在只能比较两个版本的整份文本。建议在发布时把 `finding_revisions`（代码里已经在收集，`reports.py:66,170,202`）写进快照，生成「相对上一版：新增 1 条、修订 2 条、移除 0 条」。
2. **证据更新后的复查**。`FindingRow.revision` + `content_hash` 已支持；需要 `record_finding` 更新时推进 revision，报告侧对比 revision 判断「是否过期」。
3. **复测状态**。建议 `applicability.retest = {status: "not_retested"|"reproduced"|"fixed"|"changed", at, method, evidence_refs}`。参考 BaiZe `RecordFindingRetestResult`（`db/finding_retests.go:183`）的 verdict 取值。

---

## 8. 平台字段适配

不同 SRC 平台要求的字段名与粒度不同（补天/漏洞盒子/HackerOne/企业自建）。

**不建议**为每个平台写一套模板。建议：
- 快照增加 `report_profile: "generic" | "butian" | "hackerone" | ...`（放 `input_data_revision`，不迁移）。
- `render_markdown(profile=...)` 只做**字段映射与顺序调整**，内容全部来自同一份 finding 数据。
- 导出仍是 md/html；平台专用格式（如 CSV 批量）作为后续。

**判断依据**：平台差异主要在「字段名」和「必填项」，不在「内容结构」。先做 generic，等真实提交遇到字段不匹配再补映射，比预先做 5 套模板更省。

---

## 9. 前端

`web/src/pages/TaskResults.tsx` + `Reports.tsx` 已有：成果分组（已确认/待确认）、证据跳转、报告版本列表、生成、打开、导出。

缺的：
1. **Finding 详情页没有「编辑/补证据/改状态」**。现在只能看（`App.tsx:508` 的 `onFinding` 打开只读 modal）。
2. **没有「把 Worker 上报转成 Finding」的按钮**。这是最影响效率的一步：用户看到 10 条候选，需要逐条判断。
3. **报告预览里不能点证据**（md 导出后是纯文本）。

建议（按性价比）：
- 先做 2：在「待确认的发现」每条上加「登记为候选」，预填 title/description/evidence_refs，用户确认即可。这是把 `record_finding` 的能力开放给用户，不需要模型。
- 再做 1：Finding 详情支持补 `impact_scope` / `steps` / `remediation`。
- 最后做 3：报告 HTML 里把 artifact id 渲染成可点链接（打开证据面板）。

---

## 10. 三个必须守住的底线

1. **不得生成没有证据的复现步骤**。如果 `steps` 为空，报告应显示「未记录复现步骤」，而不是用模板补一段。
2. **不得把候选写成已确认**。现有 DB CHECK 已经保证；报告模板也不得为 candidate 渲染「影响」段落。
3. **不得用「影响」文本替代证据**。`impact_scope` 为 `potential_only` 时，报告必须显式标注「未验证」。

---

## 11. 结论

| 层次 | 现状 | 差距性质 |
|---|---|---|
| 渲染与版本 | ✅ 合格 | 无 |
| 数据模型 | ⚠️ 表结构够，字段没填 | 需要写入路径（P0-1） |
| 证据可携带性 | ❌ 请求无原件、证据只有 ID | 需要 P0-2 |
| 字段完整性 | ❌ 22/32 缺失 | 需要报告模板升级（P0-1 的一部分） |
| 平台适配 | ❌ | 第二阶段 |

**最小可提交路径**：P0-1（finding 写入 + 角色化证据 + 字段）+ P0-2（请求原件）→ 报告模板按 §4.2 渲染。三步之内能让 rexak 产出「人和平台都能核对」的报告。
