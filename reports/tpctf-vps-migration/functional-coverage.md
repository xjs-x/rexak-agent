# 功能保留与验收矩阵

2026-11-19。源码、配置、服务、无害测试与真实比赛分开记录。“通过”仅限指定证据，真实赛事和真实模型效果均未验证。

| 模块 | 源码/依赖 | 配置加载 | 服务/承载状态 | 无害验收 | 真实赛事 |
| --- | --- | --- | --- | --- | --- |
| Ultra Main | 完整 | 原 create_agent/绑定加载 | Runner active | 确定性模型→原 Main→实际 Kali，1 passed | 未验证 |
| Pi Worker | 完整，Pi 1.5.0 | controller_shared 已配置 | Node active | 60 pass、1 skip | 未验证 |
| A2A | 原 1.0 契约 | 回环/token 加载 | 鉴权接口正常 | 真 Pi+假 Provider 的图/证据往返通过 | 未验证 |
| Kali | 原镜像/依赖/接口 | 独立 token/严格 SSH | healthy，普通执行用户 | 文件、取消、PTY、本地 HTTP、Chromium、子进程 GDB及哈希通过 | 未验证 |
| PostgreSQL | 16.4 完整 | 独立库/角色 | healthy，SQL 读写 | 迁移/恢复/权限通过 | 未验证 |
| Session/Run/Job | 原表/协议 | app 48 表 | API/Runner/台账 | 隔离回归通过；正式 Run=0 | 未验证 |
| Checkpoint/Store | 原框架 | 4/2 张框架表 | PostgreSQL 正常 | 读写、重启、恢复通过 | 未验证 |
| Artifact | 原 CAS/引用 | 独立数据根 | API/文件正常 | SHA-256、引用、损坏检测与恢复通过 | 未验证 |
| 附件/文件 | 原模块完整 | 临时目录/限制加载 | 能力接口 200 | 附件回归、Kali 合成上传读回通过 | 未验证 |
| Skill | 原外部 Skill 系统 | 新目录，干净库无安装项 | API/页面正常 | 隔离安装/读取回归通过 | 未验证 |
| WorkingContext | 完整 | 原 middleware 加载 | Main 承载 | 隔离回归通过 | 未验证 |
| P1 双图 | 原权威/协议 | 原开关加载 | API/Runner/Worker 正常 | 真 A2A/Pi 合成读取、revision、8/400/2000 规模通过 | 未验证 |
| GraphReview | 完整 | 原配置加载 | 原 Runner/领域层承载 | 合成审核回归通过 | 未验证 |
| 模型 Provider | 三项完整 | Key 加载，默认百炼 | DNS/TLS 阻塞 | 配置通过，连接/认证/推理未通过 | 未验证 |
| CTFy MCP | 完整 | 独立 token 文件 | HTTPS/initialize 正常 | tools/list 99；tools/call=0 | 未验证 |
| Web UI | React 完整 | /console/ 正确 | API 静态文件 200 | 实页/模型设置、会话/CSRF、70 项测试通过 | 未验证 |
| 日志/恢复 | 原语义保留 | journal/卷/轮转 | systemd 托管 | 空闲服务/整机重启，台账/身份一致 | 活动任务故障未实测 |

Windows 历史 Session、Checkpoint、Artifact、Skill 未迁入干净比赛库，也未删除。界面仍使用原回环 Cookie 签发机制，远程管理通过 SSH 认证；API token 是可选接口凭据。

Main→实际 Kali 与 A2A/Pi 合成测试分别通过，不将两者合并成“真实模型完整攻防链路通过”。新对话既有附件不可用提示保留，但能力接口/附件回归通过；本轮没有重写部署范围之外的 UI。未执行真实比赛、扫描、漏洞利用或提交。
