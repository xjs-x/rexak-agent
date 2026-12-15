# 工具失败

| UTC 时间 | ToolCall | 阶段/原因 | 副作用与处理 |
|---|---|---|---|
| 2026-11-19 02:33:51.666783+00:00 | call_a2627489a3794ecf866f26b7 | ctfy_call_tool(name=ctfy_list_tools)，目录验证失败，平台无这个工具名 | 派发前拒绝；随后直接调用 ctfy_list_tools 修正；无平台副作用 |
| 2026-11-19 02:34:27.844323+00:00 | call_7f4293c2e84c4a1bb6b61c9e | download_challenge_attachment(README.txt, AUTHORED-CDB35578)，平台 403 token_competition_forbidden | 收到失败响应并存档 68472859-6566-4512-8cc1-4b4e3b26e8cf；改用 list/download_instance_attachment 成功，没有自动重发 |
| 2026-11-19 02:42:19.069196+00:00 | call_9faed334340346d5ab1678a8 | delegate_task，context_refs 使用 artifact:UUID，UUID() 抛 badly formed hexadecimal UUID string | 委派创建前失败；改成裸 UUID 后成功，未启动重复 Worker |
| 2026-11-19 03:10:59.665987+00:00 | call_8bd0a47ea6dd4de9858f2803 | 其他失败，见受限原始快照 | 未据 UI 文案推断 |
| 2026-11-19 03:12:22.445997+00:00 | call_a241d6c09f98426f9ade7061 | 其他失败，见受限原始快照 | 未据 UI 文案推断 |
| 2026-11-19 03:12:40.923841+00:00 | call_feaf104e969341be894ced4b | 其他失败，见受限原始快照 | 未据 UI 文案推断 |

以上是读取快照中 tool_activity 的实际失败记录；graph_source 对同一次失败的投影不重复计数。没有 bomb 下载失败、materialize_attachment 拒绝或 FileNotFound 回执。Worker 最终失败另为本地容量检查，不是 MCP HTTP 下载失败。
工具 schema：delegate_task 的 context_refs 文档要求证据 UUID；attachment_ids 是附件 UUID。失败前带 artifact: 的值不是完整主键格式。成功委派改用六个裸 Artifact UUID，但没有 attachment_ids。
