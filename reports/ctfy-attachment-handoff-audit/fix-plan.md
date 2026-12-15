# 最小修复与部署边界

实现位于独立工作树：C:/Users/HP/.codex/worktrees/ctfy-attachment-handoff/rexak-agent。未提交 Git，未部署源码到 VPS。

1. 保留 MCP 响应 Artifact；成功下载的 structuredContent 按明确 UTF-8/base64 解码，核对文件名、声明大小、可选 SHA、截断及配额。
2. 写入既有 CAS，创建 source=ctfy_mcp、status=bound 的 Session 附件，保留 response_artifact_id/operation 引用。附件身份由既有 operation UUID 派生，不在传输工具里随机生成操作身份。
3. 工具结果返回 attachment_refs 及 materialize_attachment/attachment_ids 用法；不返回文件正文作传输载体。交付路径、授权、大小/哈希校验及幂等仍由原链负责。
4. 旧 Artifact 不自动改比赛 DB。历史恢复可在比赛停止后经审阅的受控转换完成；本轮不对旧 Run 补行、补文件。
5. 单独修复 Worker 把 HISTORY_LIMIT（存档字节上限）误用为请求 token 上限的问题。请求预算取模型窗口减实际输出额度和安全余量；历史存档限制保留，不改为无限上下文。

无新增跨容器读权限、无新 Executor action、无扩大任务委派、无共享整库挂载。未知格式明确拒绝，原响应可追溯。没有重启 API、Runner、Worker 或比赛 Kali。

用户后续明确授权模型配置更新，因此仅已保存 VPS models.json：默认 tpctf-gateway/deepseek-v4.1-flash-1017；上下文/输入 1000000，输出/请求 393216；Main/Worker 配置函数读回一致。百炼相关现有 provider 目录补齐同名档案，不删除旧模型、凭据或改动在途绑定。
官方参考：https://www.alibabacloud.com/help/en/model-studio/deepseek-api 。1M 是总上下文；393216 是输出上限，不能在同一次请求中同时占满 1M 输入和 384K 输出。当前保留输出后输入预算 606784；10% 余量为 546105。
