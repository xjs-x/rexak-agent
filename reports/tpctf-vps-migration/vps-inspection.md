# VPS 只读检查

2026-11-19，Asia/Shanghai。连接参数以组委会截图为准，两次登录均使用 `root@59.110.22.46:22`。Windows OpenSSH 9.5p2 使用严格主机密钥校验。远端 ED25519 指纹 `SHA256:MFYtWM0c9DEiRCMAw0/iySe7b4sLol/KPjsufxSgOgM` 与本机 `known_hosts` 现有记录一致。初次批处理公钥认证返回 `Permission denied (publickey,password)`、退出码 255。用户随后在 OpenSSH 提示符输入密码，两批远程命令分别于 00:19:51 与 00:21:47 开始，SSH 退出码均为 0。以下按每条检查的实际结果记载。

| 项目 | 实测 | 命令 |
| --- | --- | --- |
| 系统 | Ubuntu 26.04.1 LTS，Linux 7.0.0-31-generic，x86_64，PID 1 为 systemd | `cat /etc/os-release`、`uname -srmo`、`ps -p 1 -o comm=` |
| CPU 与虚拟化 | Intel Xeon Platinum，4 vCPU，全虚拟化 KVM guest。无 `/dev/kvm`，CPU 未暴露 vmx/svm，未读到嵌套模块参数。当前 guest 缺少可用的 KVM 设备，云宿主能力未知。存在 `/dev/net/tun`，仅确认设备节点 | `lscpu`、`nproc`、`systemd-detect-virt`、`stat`、`/proc/cpuinfo` |
| 主存与负载 | 7.3 GiB 总内存，6.7 GiB available，0 Swap。采样负载 0.19 / 0.34 / 0.21 | `free -h`、`swapon --show`、`uptime` |
| 文件系统 | `/dev/vda3` 的 ext4 挂载到 `/`，99 GiB 总量，5.0 GiB 已用，89 GiB 可用，inode 使用率 3%。`/var` 同一文件系统 | `df -hT / /var`、`df -ih /`、`findmnt` |
| 权限与限制 | UID/GID 0。SSH shell 软限制为 65,535 个文件描述符、24,627 个进程、8 MiB locked memory、0 core dump。该会话和所查上级未设置 CPU/内存上限，`user-0.slice` 的 `pids.max=16253`。独立服务配额需另验 | `id`、`ulimit -Sa`、`/proc/self/cgroup`、对应 cgroup v2 文件 |
| 时钟 | Asia/Shanghai，RTC 用 UTC。NTP active，但 `System clock synchronized: no`。chrony active，stratum 0，`Leap status: Not synchronised` | `timedatectl status`、`chronyc tracking` |
| Docker | docker.service 与 containerd.service 均 active/enabled。客户端及服务端均为 29.7.2，服务端 API 1.55，containerd 2.3.3，runc 1.4.3。Compose 5.5.0，`docker compose ls --all --format json` 返回 `[]` | `systemctl is-active/is-enabled`、`docker version`、`docker compose version`、`docker compose ls` |
| Docker 存储与隔离 | overlay2，`/var/lib/docker`，cgroup v2，daemon 报告 AppArmor、内建 seccomp 与 cgroup namespace。socket 为 `srw-rw---- root:docker`。日志驱动 `json-file`，轮转参数未确认 | `docker info --format …`、`stat` |
| Docker 占用 | 4 个镜像共 1.53 GB，容器、卷和 build cache 各 0，网络仅 bridge、host、none。无容器可检查映射、capability、memory/CPU/PID 上限或日志覆盖配置 | `docker ps -a`、`docker network ls`、`docker system df`、`docker stats --all --no-stream` |
| 入站 | TCP 非回环监听仅 SSH 22，绑定 IPv4、IPv6 通配地址，Windows 到 IPv4 22 已成功。另有本地 DNS、NTP 监听及 DHCP。UFW inactive。nft 存在 IPv4/IPv6 的 filter、nat 表，IPv4 iptables 默认 INPUT/OUTPUT ACCEPT、FORWARD DROP。当前规则明细和云安全组需独立确认 | `ss -lntup`、`ufw status`、`nft list tables`、`iptables -S` |
| SSH | ssh.service 与 ssh.socket 均 active/enabled。全局有效配置显示 `PermitRootLogin yes`、`PasswordAuthentication yes`、`PubkeyAuthentication yes` | `sshd -T` |

## 出站 DNS 与 HTTPS

`resolvectl status` 显示 stub 模式，默认路由接口 eth0 的 DNS 为 `10.0.10.238`。对 `archive.ubuntu.com`、`registry-1.docker.io`、`pypi.org`、`registry.npmjs.org`，`getent ahostsv4` 全部退出 2，未输出地址。对应 `curl -4 -sSI` 全部返回 `(6) Could not resolve host`、HTTP 000。连接在解析阶段结束，TLS 校验未发生。此结果覆盖四个公网依赖域名，原因仍可能是赛事 DNS、出站策略或解析服务配置。未检查模型 API、CTFy API/MCP 和赛事靶标，云侧限制须向赛事方核对。

VPS 本轮仅执行了只读检查和无凭据 HTTPS 探测。宿主运行环境的证据来自上述命令输出，未进行拉取镜像、运行容器或重启验证。
