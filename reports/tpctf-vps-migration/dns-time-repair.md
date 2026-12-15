# DNS 与时间的实际处理

2026-11-19，最终复查北京时间 01:43。**依赖安装已完成，但 DNS 未变成全网可达，NTP 没有同步。**

eth0 现有 DNS 为 `10.0.10.238`，netplan 明确关闭 DHCP DNS 使用；虽然租约包含云平台解析器，本轮没有切换。resolv.conf 仍使用 systemd-resolved stub，接口和默认路由正常。

已执行 flush-caches、reset-server-features、restart systemd-resolved。对现有 DNS 的 UDP/TCP 53 查询均有响应，PyPI 返回 RCODE 3/NXDOMAIN，因此不是简单的 resolver 失活、端口不通或缓存故障。选择性行为与网络策略相符，但没有组织方策略文档，根因未最终确认。

| 检查对象 | 实际阶段与结果 |
| --- | --- |
| 清华 Ubuntu、Python 源 | DNS 正常，TLS 验证通过，HTTP 200；锁定依赖安装成功 |
| archive.ubuntu.com、pypi.org、files.pythonhosted.org、npm、Docker Hub | DNS 返回 NXDOMAIN；未进入 TCP/TLS 阶段 |
| 默认及备用百炼 workspace 域名 | DNS 失败；认证/推理未验证 |
| api.xiaomimimo.com | DNS 可解析；TLS 证书域名不匹配，curl 错误 60；未关闭验证，不视为供应商认证失败 |
| CTFy | DNS/TLS 正常；MCP initialize、tools/list 通过；直接 GET 的 405 不代表初始化失败 |
| 现有 Aliyun NTP、所查清华 NTP | 域名解析失败；没有配置其它未确认的时间源 |

时区 Asia/Shanghai，RTC 为 UTC。timedatectl 仍为 `NTPSynchronized=no`，Chrony 为 `Not synchronised`，没有有效来源；显示时间接近当前时间不能算同步通过。

原配置保存在 `/var/backups/rexak-deployment/20261119/`。持久 DNS/NTP 配置没有修改，没有第三方 DNS、hosts 固定 IP、代理或绕过赛事策略的来源。用户表示官方未提供额外来源，后确认清华软件源可用；缺失依赖使用经校验离线产物继续安装。

仍需组织方/提供方确认模型域名、正确 TLS 证书及允许的 NTP 源。[最终逐项网络证据](execution-20261118T164931Z/remote/network-final.json)。
