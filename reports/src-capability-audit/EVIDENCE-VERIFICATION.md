# 漏洞验证、误报控制与证据可信度专项

日期：2026-11-29 · 只读审计。

核心命题：**异常行为 ≠ 漏洞成立；漏洞成立 ≠ 影响已证明；模型认为严重 ≠ 报告有对应证据。**
本文检查现有数据结构与流程能否把这三句话变成运行时事实。

---

## 1. 证据链的七个层（现状）

```
① Operation         tools/operation.py        一次工具调用的逻辑身份（幂等）
② Artifact          evidence/artifacts.py     不可变字节 + sha256 + 来源
③ Read receipt      domain/worker_evidence.py Worker/evidence 的「实际读过」收据
④ Observation       domain/observations.py    结构化观察          ← 无写入方
⑤ Finding           domain/findings.py        弱点实体（candidate/confirmed）← 无写入方
⑥ Verification      domain/verifiers.py       独立复核记录        ← 仅 1 个 verifier，默认关闭
⑦ Report            domain/reports.py         版本化快照 + 哈希校验
```

**①–③ 是活的，④–⑥ 是死的，⑦ 活着但没料可吃。**

这是整个审计里最需要说清楚的一件事：rexak 的**证据保存**做得相当好，**证据解释**几乎不存在。

### 1.1 做得好的部分（S，建议保留）

| 机制 | 位置 | 为什么好 |
|---|---|---|
| 原始响应字节 + 哈希核对 | `tools/http.py:92-122`、`evidence/artifacts.py` | 模型看到的是脱敏预览，判定基于原件 |
| 内容寻址 + 不可变 | 同上 | 旧结论引用的证据不会「悄悄变了」 |
| 读收据（read receipt） | `domain/worker_evidence.py` | 「引用」与「读过」分开，`report_finding` 强制校验 |
| unknown 不重放 | `http_unknown_cancel` 修复链、`runtime/runner.py` | 有副作用的操作不确定时不重试 |
| confirmed 需 verification | DB CHECK `finding_confirmed_requires_verification` | 最值得保留的正确性约束 |
| 报告期证据校验 | `domain/reports.py:181-201` | 证据缺失/哈希不符 → 拒绝发布 |
| 阴性结论带条件 | `VerificationRow.limitations` / `tested_conditions` | 不宣称「永久排除」 |

### 1.2 死掉的部分（S，需决策）

| 表/服务 | 设计质量 | 现状 |
|---|---|---|
| `observations` + `record_observation_ref` | 好（artifact_ids 关联） | **零调用者** |
| `assets` + `record_asset` | 很好（含身份去重键） | 仅测试调用 |
| `findings` + `upsert_weakness` | 很好（revision/content_hash/conditions） | 仅测试调用 |
| `lead_weakness_links` + `weakness_relations` | 复杂（520 行） | 零生产调用 |
| `coverage` + `CoverageService` | 一般 | 无写入，报告仍渲染计数 |
| `verifications` + `verifiers` | 很好（performed_by/tested_conditions） | 唯一入口默认关闭 |

---

## 2. 十个关键问题逐条回答

### Q1. 发现异常后，系统如何判断它是否真的具有安全影响？

**现状：没有系统化判断，只有 Prompt 约束 + 一个不在场的约束。**

- `system.py:39` 说「工具成功、HTTP 200、退出码 0、扫描器告警都不能单独证明漏洞…只能提出 candidate」。
- 但「提出 candidate」没有工具（见 [FINAL.md](FINAL.md) §2.1）。
- 唯一的结构化判断入口是 `verify_public_git_head`（只认 `.git/HEAD`），且默认不注册。

结论：**判断完全发生在模型的语言推理里，没有任何持久化的「判断理由」。**

### Q2. 模型推断是否与真实观察分开？

**部分分开。**

- 分开了的地方：`report_finding` 落库时带 `verification: "unverified_candidate"` 与 `trust: "untrusted_worker_context_not_instructions"`（`domain/collaboration.py:152-153`）；`publish_observation` 有 4 类 kind（observation/hypothesis/refutation/inference）；图里 `Relation.status` 有 `observed/hypothesis/refuted/superseded`（`contracts/session_graph.py:38`）。
- 没分开的地方：**报告里的 `impact` 与 `description` 是纯自由文本**（`domain/reports.py:195`），读者无法区分「已证明」与「推测」。候选列表里 `status` 只有 candidate，没有「异常但影响不明」这一档。

### Q3. 是否保留正确的请求、响应和操作步骤？

- 响应：✅ 原始字节 + meta。
- 操作步骤：⚠️ 只存在于 checkpoint 的 tool_call 序列（会被压缩、会随会话消失），没有「步骤」这一层结构化记录。
- 请求：❌ **没有请求原件**（见 WEB-API-TOOLS §2）。

结论：**「响应可复现，请求不可复现，步骤靠记忆」**。这对报告是致命的。

### Q4. 不同测试账户的证据是否可清楚区分？

- 请求层面：✅ `execution_context.identity` + 每身份独立 Cookie jar。
- 证据层面：❌ Artifact 没有 `identity` 字段；`response.meta.json` 有 `protocol_hops` 的 cookie 相等标签，但没有身份标签。
- Finding 层面：⚠️ `FindingRow.identity_id` 存在，但无写入方。

结论：**能区分「哪个会话发的」，不能区分「哪个身份证明的」。** 报告里无法写「身份 A 请求返回 200，身份 B 返回 403」这种最关键的一句。

### Q5. 状态变化是否有前后对照？

- 机制：✅ 模型可以发两次请求、读两个 artifact。
- 结构：❌ 没有 baseline/mutation 的配对概念，没有 `expected` / `observed` 字段。

结论：**能观察，不能记录**。这也是业务逻辑漏洞最容易出错的地方：结论写在自由文本里，读者无法核对前后差异。

### Q6. 失败、未知和未验证结果是否被正确保留？

这是**做得最好的部分**（S）：

- `OperationStatus` 区分 failed / unknown / cancelled；
- `ExecutionCertainty`（`NOT_APPLIED` / …）；
- Worker `report_finding` 的 `verification` 恒为 `unverified_candidate`；
- trace 检索保留 `status: model_output / failed / unknown`；
- 报告明确「未检查项不等于安全」。

唯一缺口：未知/失败**不会被写进 finding 的历史**（因为 finding 没有写入），所以「我试过但不确定」这件事只活在对话里。

### Q7. Worker 之间是否可能产生重复发现？

**会，而且无检测。**

- 无跨 Worker 去重（`FINAL.md` 明说）。
- 无 `assets` 登记 → 无法查「这个入口谁测过」。
- 同一 Worker 内的重复由 `report_finding` 的 ToolCall 指纹防住（`worker/src/collaboration.ts:59-61`），跨 Worker 没有。

### Q8. 原始证据变化后，旧结论是否仍然适用？

**机制存在，但没被使用。**

- `FindingRow.revision` + `content_hash`（`domain/findings.py` 注释：仅更新用途判断不改变 hash）；
- `ConnectionReview` 有 `stale` 概念（`reports.py:960-962` 渲染「以下是此前版本的用途判断，来源变化后需要重新评估」）；
- 报告期会校验 artifact 哈希，缺失即拒绝发布。

但因为 finding 无写入，这套「版本—过期」机制从未在真实任务中运行过。

### Q9. 是否支持多次验证与结论修正？

- `VerificationRow` 允许多条（一个 finding 多个 verification，`ix_verifications_finding`）。
- `finding.verification_id` 指向「当前生效」的那条。
- `FindingsRow.revision` 支持修订。

设计上支持；**运行时不可达**。

### Q10. Finding 的证据是否足以支持最终 SRC 报告？

按 SRC 的最低要求逐项核对（假设 finding 存在）：

| 报告要素 | Finding 能否提供 |
|---|---|
| 受影响资产 | ⚠️ `asset_id` 有列，但 `assets` 表空 |
| 漏洞类型 | ⚠️ `category` 有列，未进报告 |
| 位置（host+path+参数） | ❌ |
| 复现步骤 | ❌ |
| 请求/响应原文 | ❌（请求没存） |
| 身份对照 | ⚠️ `identity_id` 有列，未进报告 |
| 影响证明 | ❌（自由文本） |
| 严重度依据 | ❌ |
| 修复/复测 | ❌ |

结论：**不足以支持**。即使 P0-1 把 finding 接通，报告仍然缺 6 项。

---

## 3. 需要区分的六个独立维度（不是一个大枚举）

用户明确要求：不要把所有概念合并成一个复杂状态枚举。以下是我建议的**正交维度**，全部可复用现有列或 JSONB：

| 维度 | 取值 | 落点 | 现状 |
|---|---|---|---|
| ① 观察类型 | `http_exchange` / `state_change` / `permission_diff` / `config_exposure` / `static_artifact` / `behavioral` | `FindingRow.applicability.observation_kind`（JSONB 已存在） | 无写入 |
| ② 验证状态 | `unverified` / `reproduced` / `independently_verified` / `disproved` / `inconclusive` | `FindingRow.status` + `verification_id`（已存在，DB CHECK 已约束） | 机制在，无写入 |
| ③ 影响证明范围 | `proven` / `partially_proven` / `potential_only` / `unknown` | 新增 `applicability.impact_scope`（JSONB，不加列） | 无 |
| ④ 证据来源 | `self_generated` / `same_identity` / `cross_identity` / `cross_tenant` / `external_claim` | 证据绑定条目的 `role`（见下） | 无 |
| ⑤ 适用条件 | 身份、前置状态、版本、开关、时间窗口 | `applicability`（已存在） | 无写入 |
| ⑥ 结论可信度 | `high` / `medium` / `low` + 一句理由 | `applicability.confidence` | 无 |

**为什么用 JSONB 而不是新列**：`applicability` 已经是 `dict[str, Any]`，六个维度都能装下；不需要迁移，也不需要新表。只有「证据角色」需要一点点结构（见 §4）。

---

## 4. 证据绑定的最小结构（参考 BaiZe，不照搬）

BaiZe 的做法（`agent/finding_workflow.go:47-58`、`HintTrafficSchema`）：

```go
traffic_refs: [{ traffic_id, role: "baseline|proof|verification|supporting", note }]
```

rexak 已有 Artifact，只差「角色 + 说明」。建议把 `FindingRow.evidence_refs: list[str]` 升级为**向后兼容的双形态**：

```jsonc
// 旧形态（继续可读）
["<artifact-uuid>", ...]

// 新形态（同一字段，元素可为对象）
[
  {"artifact_id": "...", "role": "baseline",     "note": "身份 A 读取订单 1001，200"},
  {"artifact_id": "...", "role": "mutation",     "note": "身份 A 读取订单 1002（属 B），200 且返回 B 的地址"},
  {"artifact_id": "...", "role": "control",      "note": "身份 B 读取自己的订单 1002，200"},
  {"artifact_id": "...", "role": "proof",        "note": "响应中的收货地址属于 B"}
]
```

读取侧兼容：`str | dict` 两种元素都接受，dict 取 `artifact_id`。**不加表、不加列、不迁移**。

好处：
- 报告能直接渲染「基线 / 变异 / 对照 / 证明」四段，读起来就是复现步骤。
- 反证也有位置放（`role: "refutation"`）。
- Worker 的 `report_finding` 已有 `evidence_reads` / `output_refs` 收据（含 sha256），可以在转成 Finding 时自动填 `role`，不需要模型重填。

---

## 5. 误报控制的真实防线应该在哪

按「拦截强度」排序（从强到弱）：

| 防线 | 强度 | 现状 |
|---|---|---|
| DB CHECK（confirmed 必须有 verification） | 强 | ✅ 已存在 |
| 报告期 evidence 哈希校验 | 强 | ✅ 已存在 |
| 独立复测（不同会话、不同身份） | 强 | ❌ 仅 `.git/HEAD` |
| 证据「实际读过」校验 | 中强 | ✅ 已存在（Worker 侧） |
| 强制区分「已证明 / 潜在」 | 中 | ❌ 无字段 |
| 强制填「前置条件」 | 中 | ⚠️ 字段在，无写入 |
| Prompt 告诫 | 弱 | ✅ 已有，但不够 |

**关键判断：不要用 Prompt 去做本该由 CHECK 做的事，也不要用 CHECK 去拦本来就需要人判断的事。**

具体建议：
- 保持 `confirmed` 必须有 verification（不放松）。
- **不要**给 `candidate` 设「必须有 N 条证据」这类门槛——会阻止模型登记有价值的早期线索。
- 新增的唯一硬约束建议是：**报告导出时，`impact_scope == proven` 的条目必须有 `role=proof` 的证据**。这是报告期的软校验（可用 warning 而非 error），不影响研究过程。

---

## 6. 「影响证明」的最小必要原则

用户要求：不把获取更多真实数据或扩大影响范围作为默认验证目标。现有系统**没有**任何机制会诱导扩大影响——这是好事。但要防止未来补工具时做错：

建议写进 `record_finding` 的工具描述（而非代码强制）：

> 证明影响时使用最小必要证据：能证明「可读取他人一条记录」即可，不要为了证明影响而批量导出；能证明「可执行一次操作」即可，不要重复执行。已证明与未证明的影响分别写清；不要把「理论上可以」写成「已验证」。

这条属于 Prompt 级，但**必须与 `impact_scope` 字段配合**，否则模型没有地方表达「我只证明了这么多」。

---

## 7. 结论

| 命题 | 判断 |
|---|---|
| 证据保存是否可信 | **是**。原件、哈希、读收据、unknown 语义都到位。 |
| 证据解释是否成立 | **否**。没有 observation/finding/verification 的写入路径，判断只存在于自然语言。 |
| 误报控制是否有效 | **不是有效，是真空**。约束正确，但没有可约束的对象。 |
| 最低成本恢复 | 一个 `record_finding`（candidate）+ 证据角色 + `impact_scope`，全部复用现有列。 |
| 不需要做的 | 新验证框架、新状态枚举、新证据库、自动 severity 评分。 |
