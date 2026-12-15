# 尚未完成与交付边界

2026-11-19。组件已真实部署和启动，管理页面可访问；以下未解决，不能称为正式赛事全部就绪。

1. **模型连接阻塞。** 默认百炼域名 ws-dlbo10ttwg3cx1r0.cn-beijing.maas.aliyuncs.com、备用 ws-2oebqe7a84ui9n5l.cn-beijing.maas.aliyuncs.com 被现有 DNS 返回 NXDOMAIN。小米能解析但 TLS 证书域名不匹配。需组织方/提供方确认允许的解析和正确证书/端点；未替换 Provider 或绕过。Key 加载通过不代表认证、推理成功。
2. **NTP 未同步。** 现有 Aliyun 来源及所查清华 NTP 不能解析。需允许的时间源，时区正确不等于同步。
3. **初始 root 密码未轮换。** 专用密钥可免密管理；未获组织方轮换流程，保留其管理与审计访问。
4. **真实比赛未测。** 正式库 Run=0，无真实目标、扫描、利用、Flag 或提交。MCP 只初始化/读工具目录，平台实例生命周期、VPN、目标网段及提交未验收。真实模型与 Main→Pi→Kali 比赛效果由用户后续测试。
5. **并发/长期压力未测。** 有启动峰值、空闲采样和本地无害测试，不保证大量 Worker 或长时间重负载；未新增 Swap。
6. **Windows 原桌面运行验收未启动。** 本机 25 个 paused、4 个 recovering Run 被保留；原入口、.env、模型偏好哈希一致，Kali 源码一致。未为交付触发原环境恢复。
7. **原有资料/界面边界。** 干净库不迁入 Windows 历史 Skill/Session/Artifact，模块与导入界面已部署。新对话既有附件不可用提示仍在，但能力接口和附件回归通过。全仓 Ruff 的 458 项在保留的历史/未跟踪资料中，活动源码通过，未改写这些资料。

已完成 Linux 安装/构建、PostgreSQL 全量初始化、Web/API/Main Runner/Pi Worker/Kali 启动、P1/WorkingContext/GraphReview 合成回归、MCP 只读初始化、数据持久化、独立备份恢复、整机重启自启动及私有管理入口。详见功能矩阵和实际验证结果。
