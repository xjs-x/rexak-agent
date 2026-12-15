# Web / API / 认证 / 授权 / 业务逻辑研究能力专项

日期：2026-11-29 · 只读审计。

---

## 1. 一次 HTTP 请求的真实生命周期

```
Main: http_request(url, method, identity, headers_json, ..., csrf_*)
 └─ tools/http.py:686 run_http_request
     ├─ 范围预检（控制端）        toolbox.scope.check_execution_url    http.py:327-348
     ├─ 请求体形态互斥校验         classify_body_mode                  http.py:351-368
     ├─ 能力预检（form/multipart） executor.capabilities().body_modes  http.py:375-398
     ├─ 控制版本复核               assert_control_current               http.py:401
     ├─ 资源锁（origin + identity） toolbox.locks.acquire(keys, 90s)     http.py:404-408
     ├─ 准入 Operation（幂等）     prepare_operation                    tools/operation.py
     └─ 派发 Executor /jobs        executor HTTP job
         └─ HttpSessionRegistry.request                             http_sessions.py:202-343
             ├─ 逐跳 resolve_mapping + policy.check                  :396-399
             ├─ 跨 origin 剥离 authorization/cookie/host             :413-425
             ├─ 301/302/303 改 GET 并剥离实体头                      :447-453
             ├─ CSRF 预取 + 注入（form/json/header）                 :267-326
             └─ 响应流式读入，超 max_body_bytes 截断                 :458-466
     └─ 落盘 response.body / response.meta.json                    executor/.../api.py:1007-1044
     └─ 控制端存为不可变工件（哈希核对）                            tools/http.py:92-122
     └─ 模型只看到摘要 + 预览 + artifact_refs
```

设计上做对的地方（S）：
- **范围门在执行端**，控制端只做提前解释；`policy.check` 在同一跳的**映射后**地址上执行，避免「映射绕过」。
- **跨 origin 不转发显式凭据**，避免把 A 站的 Cookie 送到 B 站。
- **301/302/303 改 GET 时剥离 Content-Type/Length**，避免把带实体的 GET 发给目标。
- **CSRF token 不进模型上下文**，只在执行端内存里出现。
- **原始字节与解析视图分离**，模型看到的是脱敏预览。

---

## 2. 缺口一：请求原件没有留存

### 现状（S）

`response.meta.json` 的字段（`executor/.../api.py:1007-1044`）：

```
url, final_url, status_code, reason_phrase, http_version,
headers(响应头), protocol_hops(每跳: method/url/status_code/请求Cookie/响应Cookie/响应头),
content_type, redirect_chain, body_bytes, body_sha256, truncated, elapsed_ms,
tls_verified, tls_verification_enabled,
request_encoding, request_body_bytes, request_body_sha256, request_body_note
```

**没有请求头（as sent），没有请求体字节，没有最终生效的 URL 变换过程。**

### 影响

| 场景 | 后果 |
|---|---|
| 写 SRC 报告 | 无法给出「复制即复现」的请求；只能让读者按文字重写 |
| 精确 diff（基线 vs 变异） | 只能比较响应；请求侧的差异（多了一个头、少了一个参数）不可核对 |
| 争议复现 | 用户质疑「你真的发了这个请求吗」，唯一证据是 checkpoint 里的 tool_call 参数（可被压缩、不在工件层） |
| 证据链 | `request_digest` 是哈希，不可反推 |

### 建议（P0-2a）

在执行端 `run_http_job` 增加两份落盘，复用现有工件通道：

| 文件 | 内容 | 脱敏 |
|---|---|---|
| `request.meta.json` | `method, url(原始), mapped_url(每跳实际), headers_as_sent, params, identity_label, body_sha256, body_bytes, auth_kind` | `authorization/cookie/x-api-key/csrf` → `<redacted:{sha256前8}>` |
| `request.body` | 实际发送的字节（仅当 ≤ 256 KiB；超过则只存 sha256 + 类型） | 文本按现有 `redact_text`；二进制原样 |

控制端在 `_store_response_artifacts`（`tools/http.py:92-122`）旁增加同名工件，`ArtifactRef` 里注明 `role="request"`。

**关键约束（必须写进实现）**：
- 请求体中的密码/token 必须脱敏后再落盘，但**脱敏不能破坏复现**——因此同时保留「结构（字段名、顺序、长度）」与「值与密码字段的映射说明」，而不是简单删除。
- 不能因为「怕泄漏」而只存哈希：那就等于没存。
- 与 `operation_id` 一对一绑定，重放复用。

---

## 3. 缺口二：非表单型认证无法注入

### 现状（S）

| 认证方式 | 是否支持 | 实现 |
|---|---|---|
| HTML 表单登录（username/password + selectors） | ✅ | `browser_login` → `executor/.../browser.py:490-536` |
| Cookie 复用（浏览器 → HTTP） | ✅ | `executor/.../api.py:1686-1699` |
| HTTP Basic | ❌ | `basic_auth_header()` 定义在 `http_sessions.py:564`，**无调用者** |
| Bearer token | ❌ | 只能由模型把 token 写进 `headers_json` → 违反「凭据不进模型」 |
| API Key（自定义头） | ❌ | 同上 |
| JSON 登录（`POST /login` → token） | ❌ | 无「登录动作 + 提取字段」的机制 |
| OAuth2 / OIDC | ❌ | 无 |
| MFA/OTP | ❌ | 无（可人工预先登录后用 storage_state，但无该入口） |

### 为什么这是 P0

SRC 目标里 API 占比越来越高。纯 API 目标的多角色对照需要：两个账号各自一个 Bearer token，交替请求同一对象。

现在的唯一路径是：
1. 用户在 UI 里为每个身份配 `secret_ref`（`identities` 表）→ 但注入只支持表单。
2. 或者用户把 token 贴进对话 → 违反 `system.py:38`「凭据由服务端注入，不索要」。

**结果：纯 API 目标无法做身份对照。** 这不是效率问题，是能力缺失。

### 建议（P0-2b）

在既有 `identities` 表上扩展 `secret_ref` 的 JSON 结构（不新增表）：

```jsonc
// 现有
{"username": "...", "password": "..."}

// 扩展（向后兼容）
{
  "kind": "bearer",                       // form | basic | bearer | api_key | json_login
  "token": "...",                          // bearer / api_key
  "header": "X-API-Key",                   // api_key 用
  "login": {                               // json_login 用
    "url": "https://target/api/login",
    "method": "POST",
    "body": {"username": "...", "password": "..."},
    "token_path": "$.data.access_token",   // 简化的 JSONPath
    "header": "Authorization",
    "prefix": "Bearer "
  }
}
```

新增**一个**工具 `prepare_identity_session(identity_id, ...)`：
- `form` → 复用 `browser_login`；
- `basic/bearer/api_key` → 直接让执行端在该身份的 HTTP 会话里设置默认头（`IdentitySession.default_headers`）；
- `json_login` → 执行端发一次登录请求，按 `token_path` 取 token，写入默认头并保留 Cookie；
- 返回 `{authenticated: bool, probe: {...}, expires_hint: ...}`，**不回显 token**。

配套：
- `http_request` 在使用某 identity 时，自动带上该身份的默认头；
- 探针（probe_url + 期望条件）必须存在，否则不算登录成功（沿用 `browser_login` 的 `logged_in_selector` 思路，HTTP 版用 `probe_status` + `probe_contains`）。

**影响面**：executor `http_sessions.py`（+default_headers/+login）、控制端 `tools/browser.py` 或新 `tools/identity.py`、`identities.secret_ref` 语义。**不动** agent 框架。

---

## 4. 缺口三：`identity` 参数是自由文本

### 现状（S）

`tools/runtime.py:196-206`：

```python
def execution_identity(toolbox, label="anonymous"):
    normalized = label.strip() or "anonymous"
    if normalized == "anonymous": ...
    if toolbox.identity_id is not None and normalized == str(toolbox.identity_id): ...
    digest = sha256(normalized)[:16]
    return f"session-{session_id}-{digest}"
```

任何字符串 → 一个新的会话键。不校验存在性、不校验登录状态。

`list_test_identities` 返回的是 UUID（`tools/browser.py:379-395`），`browser_*` 用的是 `identity_id`（UUID），`http_request` 用的是任意标签。**三处语义不一致。**

### 建议（低成本，高收益）

`run_http_request` 派发前增加一次校验（约 15 行）：

```python
known = await identities_for_session(toolbox)      # {uuid_str, display_name, role_label}
if args.identity not in {"anonymous"} | {i.id for i in known} | {i.display_name for i in known}:
    return _failed(..., ErrorCode.VALIDATION_FAILED,
        "未知身份标签；可用：anonymous、<uuid>、<display_name>",
        recovery_hint="先用 list_test_identities 查看身份，再用 browser_login 或 prepare_identity_session 建立会话。")
```

同时在返回里带上 `identity: {label, authenticated: bool, last_login_at}`，让模型能判断「我是不是真的登录了」。

---

## 5. 缺口四：没有「基线—变异」的结构化对照

### 现状

模型做对照的方式：发两次请求 → 读两个 `read_artifact` → 自己在脑子里 diff。

问题：
- 响应可能 500 KB，`read_artifact` 单次 128 KiB，需要分页拼；
- 模型容易只比较「有没有报错」，忽略长度/字段/顺序差异；
- 无法把「这次差异说明了什么」记录下来（没有载体）。

### 建议（P1，不是 P0）

新增 `compare_artifacts(a_id, b_id, mode)`：
- `mode=text`：统一 diff（行级），返回有界的 hunk 列表；
- `mode=json`：结构化 diff（新增/删除/值变化 的 JSON Pointer 列表），带 `max_items`；
- `mode=http`：解析两份 `response.meta.json`，比较状态码/头/长度/跳转链，并输出「哪些请求字段不同」（需要 §2 的 request 工件）。

输出必须是有界摘要 + `artifact_id`（完整 diff 落工件），沿用现有「长正文落工件」约定。

**为什么不是 P0**：模型可以写 Python 脚本做 diff（执行岛有 python3），只是效率低、易出错。相比之下，没有请求原件是**不可能**，没有 diff 只是**不方便**。

---

## 6. 缺口五：资产/端点没有接线

### 现状（S）

`persistence/tables.py` `AssetRow` 已经设计得很好：

```
session_id, scheme, host, port, path, method, query_keys[], 
source_artifact_id, first_seen_at, last_seen_at, identity_refs[], notes
唯一约束：(session_id, scheme, host, port, path, method, identity_key)  -- 含身份
```

`domain/assets.py:28 record_asset` 是原子 upsert（`ON CONFLICT DO UPDATE`），**只有 `tests/integration/test_asset_concurrency.py` 调用**。

### 影响

- 模型没有「这个站我见过哪些接口」的清单，只能靠自由文本图。
- 重复请求同一接口无法自知（`search_evidence` 按 URL 子串能查，但模型不知道要查什么）。
- 报告无法自动列出「受影响接口」。

### 建议（P1，与 P0-1 同一个 PR 更划算）

在 `http_request` / `browser_navigate` 成功后**旁路**写入 `record_asset`（失败不影响主流程，异步/同事务均可，但必须不阻塞响应）。然后暴露两个只读工具：

- `list_assets(query, method, identity, cursor)` — 端点清单（host/path/method/次数/首末次/涉及身份）。
- `get_asset(asset_id)` — 该端点的历史请求（关联 operation/artifact）。

**不要**新建资产管理平台；这张表 + 两个只读工具就够。

---

## 7. 浏览器能力的真实边界

### 已有（S）

导航、结构化快照（`data-wb-idx` 选择器）、可见文本、点击、表单填写、按键、截图、下载、表单登录、按身份隔离 context、逐请求范围门、Cookie 同步到 HTTP。

### 缺的三件，按重要性

1. **网络观测**。SPA 的接口全部在 XHR/fetch 里，页面快照只有渲染后的 DOM。当前模型只能从「页面文本里出现过的 URL」猜接口。建议：`browser_network(action=list|get, since_action)` — 返回本次动作期间捕获的请求（method/url/status/size/耗时），并可把某条的请求/响应存为工件（复用 §2 的 request 工件格式）。Playwright 的 `page.on("request"/"response")` 即可，范围检查已经由 `route` 守卫覆盖。
2. **JS 求值**。`page.evaluate` 是浏览器测试的通用手术刀（读 `localStorage`、取 `window.__DATA__`、触发前端路由）。风险是它能绕过 UI 直接发请求——但 `route("**/*")` 会拦住越界请求，所以风险可控。建议加 `browser_evaluate(expression)`，只读语义（禁止 `fetch`/`XMLHttpRequest` 的返回值直接当证据）。
3. **多标签/弹窗**。`context.route` 覆盖了弹窗的首个请求（`browser.py:360-362`），但没有「列出标签、切换标签、读取新标签内容」的工具。OAuth 流程、`target=_blank` 的下载、管理后台的新窗口都会卡住。

### 不建议做

- 不要做「自动爬虫」或「自动填表机器人」：SRC 的价值在于理解业务，不在于覆盖率。
- 不要把 `nuclei`/`ffuf` 包装成工具：它们可以在 bash 里跑（若装了），包装只会增加 Schema 负担。真正缺的是**词表**（镜像里没有任何 wordlist），这属于部署问题，不是工具问题。

---

## 8. 业务逻辑与状态验证：现有能力够不够

### 够的部分（S）

- 多步流程：同一身份 Cookie jar 连续请求，天然保持状态。
- 顺序依赖：模型自己控制调用顺序（同批工具无序，`system.py:82` 已说明）。
- 并发差异：`origin_max_concurrent=2` + 身份写锁 → 可以构造并发，但**不能精确同步**（无 barrier）。对「并发导致的重复兑换/超额」类漏洞，只能靠脚本（bash + python）自造并发。
- 前后对照：模型可以读两个 artifact。
- 前端/后端规则不一致：需要浏览器 + HTTP 对照，两者都有，但**没有把「页面显示的」和「接口返回的」并列的工具**。

### 不够的部分

| 需求 | 现状 | 最小补法 |
|---|---|---|
| 精确并发（同一毫秒两个请求） | ❌ | 不必做工具：写 python 脚本（asyncio）即可；但要能拿到身份 Cookie → 需要 §3 的会话导出（只读、脱敏） |
| 状态快照对比（下单前/后） | ⚠️ 靠模型记忆 | `compare_artifacts`（§5） |
| 「预期行为」的记录 | ❌ 无字段 | `record_finding` 的 `expected` / `observed` 字段（P0-1） |
| 业务对象归属追踪 | ❌ | 依赖模型的图；建议在 `record_finding` 里要求填 `object_ref`（如 `order:12345`） |

---

## 9. 与 BaiZe 的对照（可借鉴 / 不该照搬）

| BaiZe 机制 | 位置 | 对 rexak 的启示 |
|---|---|---|
| `traffic_refs` 带 role（baseline/proof/verification/supporting） | `agent/finding_workflow.go:47-58`、`HintTrafficSchema` | **直接借鉴**：证据不是一堆 ID，而是「谁证明什么」 |
| `evidence_grade`（self_claim / local_effect / remote_verified） | `db/findings.go:98-100`、`report/findings.go:32-40` | **直接借鉴**：影响证明的分级，避免把本地效果写成远端确认 |
| 报告前由报告 Agent 核对并绑定流量 | `agent/finding_workflow.go:75-84` | 借鉴思路：报告生成前做一次「证据完整性检查」，但 rexak 应在**领域层**做，不要新增 Agent 角色 |
| `MergeFindingCase` 合并重复发现 | `db/finding_cases.go:201` | 借鉴：SRC 里同一漏洞的多个表现需要归并，否则报告重复 |
| `RecordFindingRetestResult`（fixed/reproduced/different） | `db/finding_retests.go:183` | 借鉴：复测状态是报告必备字段 |
| `TriageTier(severity, grade, harm, asset_tier, status)` | `db/evidence_triage.go:276` | 借鉴：严重度不是拍脑袋，是「危害原语 × 证据等级 × 资产等级」 |
| HTTP 流量代理存档 | `traffic/` | **不照搬**：rexak 已有 Operation/Artifact，不需要再建一个流量库 |
| 全量 Skill 内容 | `skills/` | **不导入**（用户已明确本轮不做） |

---

## 10. 结论

Web/API 执行能力**已经过了「能不能发请求」的阶段**，现在的问题集中在三处：

1. **证据保真**：请求原件不存、身份不校验 → 结论可复现性不足。
2. **认证覆盖**：只支持表单登录 → API 目标的多角色对照缺失。
3. **结构化积累**：资产表没接线、无差异对照 → 长期研究靠模型记忆。

这三处都不需要改 Agent 框架，也不需要在执行岛加新依赖。它们属于「同一层管道的三个接头」。
