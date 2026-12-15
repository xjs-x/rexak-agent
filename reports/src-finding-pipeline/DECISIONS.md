# 实施决策

1. 继续使用 FindingRow / FindingService.upsert_weakness；保留 evidence_refs 的 Artifact UUID 字符串列表。SRC 内容和证据角色位于 applicability.src，不增加表或迁移。
2. Worker report_finding 保持原协议及不可变协作记录。Main 转化时重新验证历史收据和 output_ref，不要求重新执行测试；普通观察及反证不能冒充正式候选。
3. 通用复核不接受 verified=true。代码从来源可核对的原始执行工件计算明确断言；测试条件、来源身份、断言结果、模型解释及限制分开保存于 VerificationRow.tested_conditions。证据复查不会伪装成独立复测。
4. candidate 可以不完整；无法判定的字段显示未记录。证据角色和模型宣称的影响范围本身都不能使 Finding confirmed。
5. 复用 OperationRegistry 的稳定调用身份、Finding 修订与 ReportService.stage_key，避免恢复时重复成果或报告版本。逻辑去重不依据标题相似度。
6. 不恢复 Assessment、固定 Coverage 流程或 FinishGate；是否登记成果、补测、生成报告和收尾仍由 Main 决定。

7. 去重采用稳定 ToolCall 回执、完整内容及资产/身份/入口/前提锚点；Worker 事件身份进入内容去重键。未知资产且无证据的早期条目不凭标题自动合并，调用者可明确给 logical_key 或 Finding ID。
8. 模型只提供断言和解释；代码校验来源、执行身份、完整性和字面量匹配。通用断言不能替代任意业务主张的语义判断，报告必须保留实际确认范围。proof 标签、退出码和模型填写的影响等级都不能单独确认。
9. 原始运行输出可以是带标签的终端日志。真实实验初版验收器误按单个 JSON 解码，导致哈希提取失败；保留原失败，使用哈希校验后的原件逐行解析并重新核对领域来源，未重跑或修改原测试记录。
10. V3 历史关系、Coverage 读取 API、Report 快照和旧 Finding 仍有兼容调用，不以删除数量为目标移除。仅精简空报告内容及过时停用声明，未恢复无效固定流程。
