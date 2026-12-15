# 0033 · 恢复结构化 SRC 成果链路

日期：2026-11-30。验证证据与适用限制见 [交付报告](../../reports/src-finding-pipeline/FINAL.md)。

本决策取代 0014 中对成果写入和 Verification 的暂停声明，不恢复 Assessment、固定 Coverage 或结束门禁。0030–0032 的生命周期、Work Item、协作事件、官方 Agent 循环和执行归属保持不变。

- Main 默认装配 record_finding、query_findings、review_finding_evidence、generate_report。仅通过 FindingService.upsert_weakness 写候选，不增加成果主表或迁移。
- evidence_refs 继续使用 Artifact ID 字符串数组；SRC 字段、角色说明及已核对来源位于 applicability.src。既有内容哈希、revision、Artifact 原件和不可变 ReportVersion 保留。
- Worker report_finding 保持原协议。Main 回读不可变协作事件，验证 read receipt / output_ref，保存宿主 Delegation、真实执行 Attempt、Work Item、Worker、事件和证据归属。不同事件不会因标题相同被自动合并；明确指定已有 Finding 才关联其他候选。
- 早期 candidate 可不完整。未记录的资产、步骤、条件、请求、影响及修复建议均保持未知；证据角色与模型宣称的影响等级不构成确认事实。
- 通用复核从完整的、哈希正确的实际执行原件计算短字面量断言，核对 Operation / Job 和 Worker 执行身份；模型解释和声明的测试条件单独保存。代码断言均满足、确认资料完整且具有可核对的证明与基线/对照时，才由 VerificationService 产生 code 确认记录；不充分时保留 candidate 和 inconclusive Verification。
- 证据复查不声称发生新测试；独立复测模式还须引用不同的实际 Operation。不同 Operation 不自动证明身份隔离或跨环境独立，实际来源与限制须保留。
- 确认仅约束列出的证据断言和有限影响，不是任意业务安全主张的语义判定器。ReportService 校验确认对应的修订/哈希，并区分已确认与待验证内容。旧报告文件不重算。
- 没有 Coverage 数据或弱点链时不显示空统计/空链模板；报告缺少完整请求原件时明确说明，不从模型文字补造。报告生成不成为 Mission 完成的必经步骤。

本轮不修改 Executor / HTTP / 凭据 / 范围解析 / A2A / Work Item / MCP / Skill / 图；不自动运行真实靶场测试。
