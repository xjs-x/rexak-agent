# 修改清单

代码工作树：C:/Users/HP/.codex/worktrees/ctfy-attachment-handoff/rexak-agent，与原 Windows 用户改动隔离；没有 Git commit/push。

- src/agent_workbench/domain/ctfy_attachments.py：新增严格文件解码与同 Session 来源绑定，复用 CAS/AttachmentRow。
- src/agent_workbench/tools/ctfy.py：成功下载后调用上述适配，返回 attachment_refs；导入失败保留平台回执、显式报告阶段错误。
- tests/unit/test_ctfy_attachment_decode.py：字节/格式/错误覆盖。
- tests/integration/test_attachment_materialization.py：现有交付回归增加 MCP 文件来源、跨 Session 与重复导入。
- worker/src/pi-runtime.ts：去掉请求预算误用的 HISTORY_LIMIT；保持存档上限不变。
- worker/test/graph.test.ts：1M 模型接受旧阈值以上输入，真正超预算仍失败。
- src/agent_workbench/config/catalog.py：新增固定版本 1017 的内置档案，保留历史模型档案。
- src/agent_workbench/config/settings.py、model_settings.py：新建配置默认选择百炼固定版本；已存在偏好不静默覆盖。

VPS 唯一配置写入：/var/lib/rexak-workbench/settings/models.json（用户追加明确授权），备份 models.before-attachment-audit-20261119T031522Z.json；默认仍使用赛事网关，参数统一为 1000000/393216。没有改数据库、checkpoint 或在途 Worker 绑定。代码未部署，防止改变比赛 Run；Worker 本地旧 cap 仍需在允许维护重启时加载修复。

模型回归兼容调整：tests/integration/test_web_model_settings.py 显式指定历史 Xiaomi 场景，目录计数包含新增固定版本；test_model_catalog_settings.py 的固定版本计数包含新增内置档案。未更改这些历史测试的模型行为断言。
