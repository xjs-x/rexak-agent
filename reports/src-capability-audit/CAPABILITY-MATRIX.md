# SRC 专业能力矩阵

日期：2026-11-29。等级：**S** 源码证明 / **T** 测试证明 / **E** 本轮隔离实验 / **R** 历史真实运行 / **D** 文档声明 / **U** 未验证推断。

> 「可用」的判定标准不是「接口存在」，而是：模型能在一次真实任务中**发现它、正确使用它、并把结果变成可核对的事实**。仅有代码而无调用路径的，一律记为「已实现未接通」。

---

## 1. 总览

| 能力域 | 覆盖率（本域内） | 判断 |
|---|---|---|
| 执行底座（命令/文件/终端/作业） | 9/10 | 生产可用 |
| HTTP 协议操作 | 7/10 | 可用，缺原件与凭据注入 |
| 浏览器自动化 | 8/10 | 可用，缺 JS/网络观测 |
| 身份与会话 | 4/10 | 仅表单登录 + Cookie 同步 |
| 授权范围 | 5/10 | 主机粒度可用，SRC 形态不可表达 |
| 资产与长期记忆 | 3/10 | 表具备，未接线；注入几乎为空 |
| 漏洞假设与验证 | 2/10 | 无候选写入口，验证器单点且默认关闭 |
| 误报控制 | 3/10 | 约束正确但无对象 |
| 报告与交付 | 2/10 | 过程留痕，非漏洞报告 |
| 多智能体协作 | 7/10 | 骨架成立，反向信息流弱 |
| Skill 专业知识 | 6/10 | 基础设施够，检索与组织不足 |

---

## 2. 逐项矩阵

### 2.1 执行底座

| 能力 | 现状 | 证据 | 等级 |
|---|---|---|---|
| 隔离 Kali 执行 | ✅ 常驻 Executor，SSH 隧道，`/execution/v1` 子协议 | `executor/src/workbench_executor/execution_api.py:269-294` | S |
| 长命令/作业分离 | ✅ 超过交互阈值返回 `accepted + job_id`，`get_job/read_job_output` 跟进 | `tools/http.py:743-744`、`tools/jobs.py` | S |
| PTY 终端 | ✅ 6 个 `shell_*` 工具，仅 Linux 岛 | `tools/terminals.py`、`executor/.../terminals.py` | S |
| 输出分页与工件 | ✅ 原始字节落 CAS，未落 Node 临时文件 | `worker/src/remote-tools.ts:136-141` | S |
| 并发与锁 | ✅ 同 origin 2 并发、同身份写锁、工具 4 并发 | `config/settings.py:147-149` | S |
| 命令出站隔离 | ⚠️ **无**。`network_isolation=unavailable`，靠提示词 | `executor/.../policy.py:93-99`、`api.py:602` | S |
| 工具预装面 | ⚠️ 窄：nmap/sqlmap/chromium/curl/git/gcc/pwntools；无 ffuf/nuclei/wordlist | `deploy/kali/Dockerfile:8-12` | S |

### 2.2 HTTP

| 能力 | 现状 | 证据 | 等级 |
|---|---|---|---|
| 任意方法/头/参数 | ✅ | `tools/http.py:686-768` | S |
| 四种请求体互斥 | ✅ raw / json / form（保序可重复字段）/ multipart（执行端编码） | `contracts/http.py`、`executor/.../http_encoding.py` | S |
| 重定向逐跳范围检查 | ✅ 跨 origin 剥离凭据与 Host | `executor/.../http_sessions.py:413-425` | S |
| TLS 自签名 | ✅ `verify_tls=false`，仅本次生效并标注 | `tools/http.py:730-731` | S |
| CSRF token 自动刷新 | ✅ form/json/header 三种注入，token 不进上下文 | `executor/.../http_sessions.py:252-326` | S |
| 身份隔离 Cookie jar | ✅ 每身份独立 AsyncClient | `http_sessions.py:125-181` | S |
| 响应原始字节工件 | ✅ `response.body` + `response.meta.json`，哈希核对 | `tools/http.py:92-122` | S |
| **请求原件** | ❌ **只存 `request_body_sha256`，无请求头与请求体字节** | `executor/.../api.py:1027-1035` | S |
| **任意身份凭据注入** | ❌ 仅浏览器表单登录后同步 Cookie；`basic_auth_header` 是死代码 | `http_sessions.py:564`、`tools/browser.py:403-468` | S |
| 请求/响应差异对照 | ❌ 无结构化 diff，靠模型读两个 artifact | — | S |
| 工件正文检索 | ❌ `search_evidence` 仅 URL/媒体类型 | `tools/evidence.py:168-200` | S |
| 限速/礼貌 | ❌ 只有并发上限 | `config/settings.py:149` | S |
| WebSocket | ❌ 无客户端；浏览器守卫可拦不可发 | `executor/.../browser.py:364-387` | S |

### 2.3 浏览器

| 能力 | 现状 | 证据 | 等级 |
|---|---|---|---|
| 导航/快照/点击/填写/按键/截图/下载 | ✅ 快照给 `data-wb-idx` 选择器，模型不必猜 CSS | `tools/browser.py:471-660`、`executor/.../browser.py:56-84` | S |
| 表单登录 + 登录探针 | ✅ 凭据服务端解析，不返回模型 | `browser.py:403-468`、`executor/.../browser.py:490-536` | S |
| 逐请求范围门 | ✅ `context.route("**/*")`，越界 abort 并记录 | `executor/.../browser.py:302-362` | S |
| 登录态持久化 | ✅ 每身份 `storage_state` 独立目录 | `executor/.../browser.py:219-290` | S |
| Cookie → HTTP 同步 | ✅ 同身份同目标导入 | `executor/.../api.py:1686-1699` | S |
| JS 执行 | ❌ 无 `evaluate`，只能靠快照/文本 | — | S |
| 网络请求观测（XHR/HAR） | ❌ 无；页面里的 API 调用不可见，只能从快照文本推断 | — | S |
| SPA 接口发现 | ❌ 无 bundle/sourcemap 解析 | — | S |
| 多标签/新窗口跟随 | ⚠️ context 级守卫覆盖弹窗首个请求，但无标签管理 | `browser.py:360-362` | S |

### 2.4 身份与授权（业务侧）

| 能力 | 现状 | 证据 | 等级 |
|---|---|---|---|
| 会话身份表 | ✅ `identities` 表 + `secret_ref`，`list_test_identities` 返回别名/角色 | `tools/browser.py:359-400` | S |
| 多角色对照（表单登录型） | ✅ 两身份各自 browser_login → 各自 Cookie jar → `http_request(identity=...)` | 同上 + `http_sessions.py` | S |
| 多角色对照（API token 型） | ❌ 无法注入 Bearer/Basic/自定义头 | 见 2.2 | S |
| `identity` 参数校验 | ❌ 自由文本，任意标签生成新 jar，不校验是否真实登录 | `tools/runtime.py:196-206` | S |
| 浏览器与 HTTP 的身份参数一致 | ❌ 一个要 UUID，一个要任意标签 | `browser.py:404` vs `http.py:691` | S |
| 对象级/功能级权限对照 | ⚠️ 机制可用（换身份重放同一请求），但无「基线—变异」结构，也无断言记录 | — | U |
| 多租户隔离 | ⚠️ 同上 | — | U |

### 2.5 授权范围

| 能力 | 现状 | 证据 | 等级 |
|---|---|---|---|
| 主机/scheme/端口规则 | ✅ 双端检查（控制端预检 + 执行端强制） | `domain/scope.py`、`executor/.../policy.py` | S |
| 子域 | ⚠️ `include_subdomains` 存在，指令模式从不置真 | `contracts/identity.py:56` | S |
| 通配符 | ❌ 显式拒绝 | `domain/scope.py:192-193` | S |
| 裸域（`example.com`） | ❌ 正则不匹配 → 空范围 | `domain/instruction_scope.py:26-31` + E 实验 | E |
| 排除资产 | ❌ 仅靠否定词前缀，无规则字段 | `instruction_scope.py:32` | S |
| 路径级排除 | ❌ | — | S |
| 禁止的测试行为 | ❌ 无字段 | `contracts/identity.py:84-95` | S |
| 频率/资源约束 | ⚠️ 仅并发数，无速率 | `PolicySnapshot` | S |
| 项目报告要求 | ❌ | — | S |
| 授权来源/文档 | ❌ | — | S |
| 范围编辑 UI | ❌ 只读渲染；API 存在但前端不用 | `web/src/pages/Settings.tsx:17-60` | S |

### 2.6 资产与长期记忆

| 能力 | 现状 | 证据 | 等级 |
|---|---|---|---|
| 端点/资产表 | ⚠️ 表结构完备，`record_asset` 仅测试调用 | `domain/assets.py:28`、`tests/integration/test_asset_concurrency.py` | S |
| 双图（信息/攻击） | ✅ 4 种节点/边，来源校验，1–4 跳查询 | `contracts/session_graph.py`、`domain/graph_read.py:93-175` | S |
| 图节点类型化 | ❌ Entity 只有 label 字符串 | `contracts/session_graph.py:23-30` | S |
| 跨 Run 资产聚合 | ❌ 无视图/无查询 | — | S |
| 每轮工作上下文注入 | ⚠️ 只有 4 leads + 4 findings + 20 jobs；前两者恒空 | `agent/working_context.py:628-680` | S |
| 弱点消费/复查注入 | ❌ 仅在迁移路径调用 | `agent/state_migration.py:290` | S |
| 历史检索 | ✅ operation/artifact/conversation/report/plan/message | `tools/history.py:36-45` | S |
| 跨 Worker 过程检索 | ✅ 含工件正文有界扫描 | `domain/worker_traces.py:161-175,227-251` | S |
| 长期记忆 Store | ❌ `blind_test=True` → knowledge 工具不注册 | `tools/registry.py:158` | S |

### 2.7 假设、验证与误报控制

| 能力 | 现状 | 证据 | 等级 |
|---|---|---|---|
| 候选漏洞登记 | ❌ **无工具** | 79 工具枚举（E） | E |
| 假设/反证记录 | ⚠️ Worker 可 `publish_observation`（4 类），落协作日志；Main 侧无对应工具 | `worker/src/collaboration.ts:41` | S |
| 验证记录 | ❌ 唯一 verifier 默认不注册，且需已存在 finding | `tools/registry.py:197,246` | S |
| confirmed 硬约束 | ✅ DB CHECK + 报告期校验 | `persistence/tables.py` FindingRow | S |
| 影响证明分层 | ❌ `impact` 自由文本 | `domain/reports.py:195` | S |
| 前置条件/适用性 | ⚠️ `applicability` JSON 存在，无写入方 | FindingRow | S |
| 多次验证/结论修正 | ⚠️ `revision` 存在，无推进方 | FindingRow | S |
| 重复发现合并 | ❌ | — | S |
| Coverage | ❌ 表与服务在，无写入；报告仍渲染计数 | `domain/reports.py:1008-1020` | S |

### 2.8 报告与交付

| 能力 | 现状 | 证据 | 等级 |
|---|---|---|---|
| 版本化快照 | ✅ 不可变版本 + 证据哈希校验 + 失败即拒发 | `domain/reports.py:657-745` | S |
| Markdown/HTML 导出 | ✅ 附件下载 | `api/routes.py:2557` | S |
| 模型可生成报告 | ❌ 只能用户点按钮 | `api/routes.py:2488` | S |
| 漏洞基本信息（资产/类型/位置/功能） | ❌ | §2.4 | S |
| 复现步骤与请求响应 | ❌ | §§2.4 | S |
| 影响证明范围 | ❌ | — | S |
| 修复建议/复测 | ❌ | — | S |
| 平台字段适配 | ❌ | — | S |
| 前端预览/核对/导出 | ✅ 版本列表 + 打开 + 导出 | `web/src/pages/Reports.tsx` | S |

### 2.9 多智能体协作

| 能力 | 现状 | 证据 | 等级 |
|---|---|---|---|
| 长期 Main + 独立 Worker | ✅ | `agent/factory.py`、`execution/a2a_worker.py` | S/R |
| 并行委派 | ✅ 两 Worker 真实并行 | `reports/architecture-upgrade/FINAL.md`（R） | R |
| Worker 自主创建/承接任务 | ✅ `work_item` create/claim/activate/finish | `worker/src/work-items.ts:47-119` | S |
| 接力（历史前缀复用） | ✅ `resume_from_delegation_id` | `tools/delegation.py:41` | S/T |
| Worker→Main 重要事件 | ✅ 仅 important/finding | `domain/collaboration.py:155-172` | S |
| Main→Worker 定向消息 | ✅ 持久 inbox + 消费回执 | `tools/delegation.py:120-139` | S/R |
| Worker→Worker 定向消息 | ✅ 需先知道 delegation_id | `domain/collaboration.py:233` | S |
| Worker→Worker 反证推送 | ❌ 只能拉取 | 同上 | S |
| 共享结构化发现 | ❌ findings 表不可写 | §2.1 | S |
| 同账号多 Worker 并行 | ⚠️ 会话互踢风险（U） | 独立 Executor 会话 | U |
| Work Item 操作额度 | ⚠️ 32 次/项，2 次尝试 | `config/settings.py:94` | S |

### 2.10 Skill

| 能力 | 现状 | 证据 | 等级 |
|---|---|---|---|
| 不可变版本 + run 固定目录 | ✅ | `skills/service.py`、`tools/skills.py:60-85` | S |
| 按需加载正文 | ✅ 下一轮生效 | `middleware/skills.py:116` | S |
| 资源分页读取 | ✅ 相对路径，不读主机文件 | `tools/skills.py:87-102` | S |
| 脚本经 Executor 执行 | ✅ 校验包哈希与入口 | `tools/skills.py:104-140` | S |
| 工具依赖与授权交集 | ✅ 缺失项诊断 | `middleware/skills.py:126-135` | S |
| Worker 对等使用 | ✅ search/load/resource/unload/script | `worker/src/skills.ts:37-115` | S |
| 正文检索 | ❌ 仅 name+description 子串 | `tools/skills.py:52-56` | S |
| 触发条件/tags | ❌ metadata 只能 string→string | `skills/parser.py:51-52` | S |
| 目录容量 | ⚠️ 4000 字节截断，按目录序 | `middleware/skills.py:82` | S |
| 技能推荐 | ❌ 全靠模型主动搜 | — | S |

---

## 3. 覆盖缺口清单（按对 SRC 结果的影响排序）

1. 候选漏洞写入与证据角色绑定（阻断全部成果交付）
2. 请求原件持久化（阻断可复现 PoC）
3. 非表单型凭据注入（阻断 API 目标的多角色对照）
4. 通配符/子域/排除范围（阻断真实项目启动）
5. 资产/端点接线（阻断长期研究的结构化积累）
6. 结构化请求差异对照（降低验证效率与准确率）
7. Worker 与 Main 的 HTTP 能力对齐（阻断 Worker 侧证据质量）
8. 反证定向推送（阻断跨 Worker 及时纠偏）
9. Main 侧工件正文检索（重复调查成本）
10. 报告字段与模板（阻断提交）
11. Skill 正文检索与触发条件（专业库规模化的前提）
12. 覆盖/验证/记忆的空转层的收敛（工程可维护性）

> 前四项之外，其余都应在 P0-1～P0-3 落地后再做，否则会在没有成果层的情况下优化中间环节。
