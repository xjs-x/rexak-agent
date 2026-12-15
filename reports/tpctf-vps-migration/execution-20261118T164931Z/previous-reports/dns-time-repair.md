# DNS 与时钟复查

采样时间为 2026-11-19 00:41:58 +08:00。DNS 和时钟都未修复。

## DNS

- `systemd-resolved` 为 active。`/etc/resolv.conf` 指向 `/run/systemd/resolve/stub-resolv.conf`，stub nameserver 为 `127.0.0.53`。
- `resolvectl status` 显示 eth0 当前上游 DNS 为 `10.0.10.238`。接口 UP，有 DHCP 安装的 IPv4 默认路由。检查未返回 IPv6 默认路由。`docker0` 无载波。
- 四个域名的 `getent ahostsv4` 均退出 2，`curl -4 -sSI` 均退出 6（`Could not resolve host`）。

| 探测 | DNS | TCP、TLS、HTTP |
| --- | --- | --- |
| Ubuntu 软件源 `archive.ubuntu.com` | 失败 | 未建立连接 |
| Docker Hub `registry-1.docker.io` | 失败 | 未建立连接 |
| PyPI `pypi.org` | 失败 | 未建立连接 |
| npm `registry.npmjs.org` | 失败 | 未建立连接 |
| 模型 API、CTFy MCP | 未探测 | 未验证 |

`HTTP=000 TLS=0` 是失败情况下的输出，证书校验未发生。当前结果无法区分上游解析服务故障、VPS 到解析器不可达或赛事侧策略，也无法判断已知 IP 的 HTTPS 出站能力。

## 时间

VPS 时区为 Asia/Shanghai，采样对应 UTC 2026-11-18 16:41:58。`timedatectl` 显示 NTP active 和 `System clock synchronized: no`。`chronyc tracking` 为 stratum 0、`Leap status: Not synchronised`。`chronyc activity` 显示 0 online、14 sources with unknown address，`chronyc -n sources -v` 无有效来源行。配置中可见阿里云服务器和 Ubuntu NTP pool。采样无法确认 UDP 123 的实际通断，需在已批准的来源地址能够解析后复核。

保留现有 resolver、路由和 Chrony 配置。赛事方需确认下发的解析器、批准的依赖源及时间源。修复后的验收需要至少一个有效 Chrony 来源、系统显示同步，以及批准的软件源通过 DNS 与 TLS 校验。
