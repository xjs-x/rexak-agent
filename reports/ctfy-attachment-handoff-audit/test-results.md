# 已执行验证

- Python 最终专项：66 passed（python-tests.log），包含原 MCP、原 Executor 交付、增加的 MCP 解码和独立 PostgreSQL 整链交付测试。
- Worker npm ci 完成；npm run build 通过；npm test：50 passed / 12 skipped（数据库相关 Worker 用例未启用）。新增超过旧 96KiB 的原生 Pi 上下文测试，并验证真实模型预算溢出仍拒绝。
- 修改源码定向 Ruff 通过；定向 Pyright 0 errors / 0 warnings；scripts/check_encoding.py 通过（独立工作树）。
- VPS 新建无网络 Kali 容器 5 类无害文件，原字节、大小、SHA 和原操作重放通过。
- 生产 Kali 已安装 27 个 Python 文件与本机 SHA 一致；没有更新或重启 Executor。
- 生产 Main 模型已为 deepseek-v4.1-flash-1017，后续按用户授权持久化统一默认/参数，并通过 resolve_provider_profile/shared_worker_model 无模型调用读回。

没有完整运行全仓 pytest/Ruff/Pyright，没有真实模型边界 token 实验、没有实际 CTF 复跑、没有生产新文件交付验收。桌面入口未重启验收新版，因为代码仅放独立工作树且用户明确禁止重启/比赛部署；不能标记新版运行态验收完成。

追加模型专项：26 passed（model-tests.log），包含模型设置 API、目录迁移、历史绑定、Main/Worker 共享设置与浏览器验收。前端 TypeScript/Vite 构建通过；未重启或打开生产桌面入口。最终解码 11 项复测通过。模型配置独立磁盘读回见 model-settings-readback.json。
