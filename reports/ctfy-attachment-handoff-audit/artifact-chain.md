# MCP → Artifact 字节链

download_instance_attachment → CtfyMcpClient.call_tool → ctfy_call_tool → _save_response → ArtifactStore.write_bytes → app.artifacts。
MCP 返回 content[text] 与 structuredContent；文件字段 filename/size/encoding/content/note。两份内容经 JSON 解析完全相同。不是二进制 HTTP 文件体，UTF-8 文本被 JSON 转义并重复表达。

Artifact ID：5eeca6bf-57a4-410c-9599-7fdde1c64f88。
相对键：00/007d8982faa1a8351a0c7eb5d4ce026ac3e1921d72f9c7762e9aca500a368341。
JSON：194003 字节，SHA-256 007d8982faa1a8351a0c7eb5d4ce026ac3e1921d72f9c7762e9aca500a368341，实际读取哈希等于 DB，truncated=false。
JSON structuredContent.content 以 UTF-8 编码：77768 字节，SHA-256 adf77ea68dc66a3e4741cde31e8ea378dba7cb2cda8b3bbdd8ea2c46d2127324。平台 size=77768；XML 根为 project，完整解析成功。只做通用 XML 完整性检查，没有分析题目逻辑。

194003 是保存的 MCP 工具响应 JSON 大小，77768 是其中附件内容长度。没有用模型重新输出文件，没有对原数据做换行修正或 unicode_escape 再解码。尚无独立的远端附件校验和可对照。

Main 返回 content_preview 至多 6000 字符及完整 artifact_refs；预览 truncated=true 不表示原 Artifact 截断。read_artifact 与 Worker read_evidence 读取的是脱敏视图，不是文件传输机制。现有响应层还会替换平台 token；本附件两个表示相同且解码长度匹配，但不能把这一响应存档策略当作所有二进制附件的原件保证。

修复保留响应 Artifact，同时将验证后的文件内容写入同一 CAS 并绑定 Session AttachmentRow，返回 attachment_refs；不另建存储。UTF-8 严格编码，base64 严格解码，拒绝未知编码、大小/哈希不一致、截断、路径型文件名。来源 operation 和 response_artifact_id 留在附件 metadata。
