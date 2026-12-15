# SRC 成果链路实施计划

日期：2026-11-29。基于当前工作树实施，保留既有未提交修改；不提交或推送。

1. A：扩展已有 applicability 契约，接通 Main candidate 写入、稳定去重、版本修订和 Session 来源校验。
2. B：查询并读取不可变 Worker 候选，复用 read receipt / output_ref 校验，保存 Worker、Delegation、Work Item、Attempt、事件及 Artifact 来源。
3. C：以真实执行工件和可重复计算的断言进行通用证据复核。模型解释与代码核验结果分别记录；不充分的结果保留 candidate。
4. D：使用原 ReportService 捕获完整 Finding、Verification 和证据元数据；保留版本、哈希、旧快照及导出机制。
5. E：最小前端及提示词适配、定向测试、完整回归、隔离本地合成 SRC 的真实 Main/Pi Worker 验收及桌面入口验收。

边界：不修改 Executor/HTTP 执行、凭据、授权解析、协作架构、MCP/Skill/图；不访问第三方目标、赛事 VPS 或历史 Mission。测试仅使用隔离数据库及工件。

证据以 TESTS.md 和 FINAL.md 的实际运行结果为准；本计划不声明能力已验证。

## 阶段验收状态（2026-11-30）

A–D 已通过领域服务、生产工具、PostgreSQL/CAS 和真实 Main/Pi Worker 验收；E 已通过 Web/Worker 原生测试、原桌面入口和 Edge 实际操作。最终合成任务形成 1 confirmed + 1 candidate 和报告 v1；前端另行生成 v2 并保留 v1。最终 Python 1475 通过、Worker PostgreSQL 78 通过、Web 85 通过；详细结果见 TESTS.md。
