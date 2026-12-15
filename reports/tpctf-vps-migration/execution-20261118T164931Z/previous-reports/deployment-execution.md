# 本轮实际操作

2026-11-19，Asia/Shanghai。VPS 主机基础检查已完成。未进行 Rexak 正式部署，未创建管理入口。

| 时间或阶段 | 操作 | 实际结果 |
| --- | --- | --- |
| SSH 批处理 | Windows OpenSSH，`BatchMode=yes`、`StrictHostKeyChecking=yes`、`UpdateHostKeys=no`，仅公钥认证 | VPS 指纹与旧记录匹配。现有默认 ED25519 公钥被拒，返回 255 |
| 00:41:58 | 用户在 OpenSSH 窗口交互输入密码后运行主机检查 | SSH 退出 0，获得 DNS、Chrony、Docker、监听端口与资源原始输出 |
| 主机诊断 | `resolvectl status`、`getent`、`curl`、`chronyc`、`ss`、`vmstat` | DNS 和时钟故障复现。赛方批准的网络配置和修复路径仍待确认 |
| Windows 验证 | 检查 Git HEAD、跟踪文件状态，执行隔离单测和合成工件测试 | HEAD 为 `94bd7317210ebeb62276554e7d2cafb268adaee2`，10 项单测通过，合成文件回读与 SHA-256 检验通过 |

本轮可执行范围为主机诊断及独立的本地存储验证。保留原有模块完整性的整套部署会使自主攻防链路具备运行条件，因此未进行代码传输、Linux 应用适配、镜像构建、凭据设置、服务启动或链路联调。VPS 系统配置、Windows 业务数据和已跟踪文件均未修改。详见 [DNS 与时钟](dns-time-repair.md)、[服务状态](service-status.md) 和 [验证结果](validation-results.md)。
