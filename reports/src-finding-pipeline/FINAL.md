# SRC 成果写入、复核与报告链路交付

日期：2026-11-30。实施目录：C:/xjs/rexak-agent。保留原有未提交修改；未 commit/push、reset/clean。未访问 BaiZe 或赛事 VPS，未恢复历史 Mission，未停止既有 Kali 任务。

核心链路已经通过真实 Main/Pi Worker、本地合成程序、PostgreSQL、Operation、Artifact 和 ReportService 验收：**Worker 候选 → Main 回读与登记 → 查询/修订 → 原件证据复查 → confirmed / 保留 candidate → 不可变报告与导出**。

## 逐项回答

| # | 问题 | 实际结果 |
|---|---|---|
| 1 | Main 是否有实际 Finding 写入工具 | 有。record_finding 默认装配，调用 FindingService.upsert_weakness；只创建/修订 candidate。工具回执与领域变更同事务保存，重放复用 Operation。 |
| 2 | Worker 候选能否转为正式 Finding | 能。query_findings 的 worker_candidates / worker_candidate 分页发现并回读不可变 report_finding；Main 用 source_event_ids 整理为正式成果。真实模型两轮均实际转化两条候选。 |
| 3 | Worker / Work Item / Attempt / Artifact 来源 | 服务端核验历史 read receipt 和 output_ref，保存 Worker、宿主 Delegation、真实执行 Delegation/Attempt、Work Item、Context、原事件及工件。内联工作由真实领域集成测试覆盖；直接委派的 work_item_id=null，未虚构。原协作记录不被修改。 |
| 4 | 查询、修订、补证据 | query_findings 支持 Session/当前 Mission、关键词、状态、分页和详情；record_finding 使用 Finding ID / expected_revision 更新候选、累加证据角色、步骤和前提，并校验相关 Finding 所属。不同事件不因标题相同被自动合并；同一事件重复转化复用已有成果。 |
| 5 | Verification 是否进入生产链路 | 是。review_finding_evidence 默认可用，调用既有 VerificationService；从完整原件计算 JSON/text 断言，核对哈希、成功 Operation/Job、Worker 和工作身份，保存实际来源、模型解释、声明条件、结果和限制。 |
| 6 | 未有效复核的候选能否直接确认 | 模型不能传 status=confirmed、performed_by=code 或 verified=true；proof 标签和影响等级不能单独确认。未知/失败执行、写文件伪证、截断、跨 Session、篡改原件、身份不符和不满足断言均被拒绝或保留 candidate。重复贴两个角色的同一断言不能当作对照证明。确认仍不是任意业务主张的自动语义判定，结论必须限定在可核对事实与影响范围。 |
| 7 | ReportService 是否有真实专业内容 | 有。原服务捕获并渲染资产/入口、类别、预期/观察、前提/步骤、角色与来源、实际支持/潜在影响、严重度依据、修复、验证和限制。确认项与候选分区；引用工件哈希校验；缺失请求/步骤保持缺失。 |
| 8 | Main 能否自主生成报告 | 能。generate_report 复用 create_report_snapshot，返回版本、状态、Artifact 和 Markdown/HTML 导出引用。相同 ToolCall 复用 stage_key；未增加结束硬门槛。真实模型两轮均主动生成 v1。 |
| 9 | 前端展示与导出 | TaskResults 区分 confirmed/candidate；Finding 详情显示结构化内容、角色、Worker/Attempt/事件和 Verification；Worker 原候选可跳到正式 Finding。原生 Edge 验收报告正文及导出；用户确认导出正常。点击前端生成 v2 后，v1 明确为历史版本。 |
| 10 | 历史兼容 | evidence_refs 仍是 Artifact ID 字符串数组，角色与 SRC 内容放 applicability.src；无新增表/列/迁移。旧 Finding、读取 API、Artifact 与旧报告文件保留；旧快照字段缺失按未记录渲染。旧 ReportVersion 不重算。 |
| 11 | 无效流程精简 | 移除 Finding/Verification 停用的过时说明，空 Coverage 不再输出伪统计，无实际条件/关系时不渲染空弱点链。旧关系与 Coverage 读取仍有历史调用，保留而未作大规模清理；没有恢复 Assessment/Coverage/FinishGate。 |
| 12 | 四项 P1 与通用架构 | 保持。没有改主循环、调度、A2A、Work Item、MCP、Skill、图或 Executor/HTTP。四项 P1 定向回归通过，并包含在完整 Python 套件中；原生 Worker 回归通过。 |
| 13 | 回归和真实模型结果 | **最终 Python 1475 passed / 3 skipped / 6 deselected / 0 failed（945.80s）**；恢复测试 46 passed；Worker 原生数据库全组 78 passed / 0 skipped；Web 85 passed、构建通过；Pyright、范围 Ruff、编码检查通过。真实模型 live-final passed=true，Mission completed，1 条 confirmed + 1 条 candidate、报告 v1。 |
| 14 | 本轮未开发部分导致的限制 | 没有新增完整 HTTP 请求原件、认证/凭据管理或 Worker HTTP/浏览器能力。报告会明确缺失请求，不能提供凭空构造的可复制 HTTP PoC，也不证明真实账号或线上跨租户效果；不承诺所有 SRC 平台提交格式。Worker 继续沿用原 bash/curl。 |

## 真实性与确认边界

通用复核不是“模型认为 verified”。模型提出短断言，代码从同 Session 的完整原件计算是否满足，并核对执行来源；被引用的模型归档、协作消息或普通文件写入不能冒充测试。tested_conditions 将模型解释/条件说明与实际 Operation、Job、执行身份和断言结果分开。

已有证据复查明确记为 evidence_review，不声称新请求或独立测试已经发生。independent_retest 须引用不同的实际 Operation；这本身不证明不同身份或跨环境独立。信息不充分时生成 inconclusive Verification，Finding 仍是 candidate，报告列出 gaps。

confirmed 的新修订必须仍对应有效复核。ReportService 检查 SRC Verification 的断言、确认请求、Finding 修订与内容哈希；已复核内容发生实质变化，旧确认不能用于新报告。历史报告字节保持不变。

本版通用断言支持 UTF-8 文本和 JSON 的可重复比对；图片、二进制、纯静态推断及更复杂的业务主张可作为候选/支持证据，但不能靠自由文本自动完成语义确认。研究者仍须选择能够说明安全边界的事实、限制主张；没有宣称消除所有误报。

## 真实实验与可复查成果

- 最终实验：live-final/result.json、audit.json、main-tool-activity.json；88 个 Artifact 全部重新校验。程序原件 832 字节，实际执行输出的 source_sha256 与原件一致。
- Main 的实际工具记录：delegate_task 1、query_findings 6、read_artifact 5、record_finding 4、review_finding_evidence 3、generate_report 1；这些调用不是效果或成本改善指标。
- 一条订单跨身份读取有成功执行原件、基线/变异/对照与有限影响，经代码复核确认；批量导出没有执行证据，保留 candidate。两条均保留 Worker 原事件与来源。
- 首轮 live-001 的验收器曾把带标签终端输出当作单个 JSON，保留 result-initial.json；按哈希正确的原件逐行核对后通过，未改写领域数据。最终实验已修正验收器并直接 passed=true。
- 原始合成报告：live-final/report-v1.md、report-v1.html。前端版本验证的 v1/v2 位于 desktop/。这些是本地合成研究材料，不是第三方漏洞或平台接受证明。

模型最终自由文本仍可能混入过程草稿；它与结构化 Finding、Verification 是不同证据等级，报告也将模型回复标注为非独立验证。本轮未扩大模型响应处理架构。导出包含有界脱敏证据节选与原件引用，不是完整证据包。

## 运行落地与工程边界

原 Rexak Agent.lnk 仍指向 start-workbench.cmd。使用原入口在隔离端口、合成数据库、api-only / no-recover 下验收，退出码 0；没有启动日常 Runner 或恢复历史任务。日常 8770 API 检查时未运行；不声称热更新了其他既有进程。

Kali capabilities 实际身份 kali-docker-01；27 个 Executor Python 文件 SHA256 与本机一致，boot 11-301985a39e65 保留，原有 1 个活动 Job 仍在。执行端源码和协议未改，不需要同步或重启。环境证据见 environment-final.json、executor-capabilities.json。

实现文件的字节指纹见 source-manifest.json；实施前已有工作树副本保存在 baseline/（.before 后缀），没有覆盖用户原有修改。详细测试、失败和跳过理由见 TESTS.md。

最终完整回归完成后，功能代码与冻结指纹一致；未再更改实现。941 个文件通过编码检查。两次真实合成实验及桌面验收所用数据库/工件保留用于复查，普通和故障 DDL Worker 测试库已清理；没有清理日常数据。
