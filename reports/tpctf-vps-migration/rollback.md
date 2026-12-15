# 备份、恢复与回退

2026-11-19。已实际演练恢复，未删除/覆盖原数据库、卷或 Windows 数据。

| 对象 | 真实位置 |
| --- | --- |
| 原 CLI 备份及校验清单 | `/var/backups/rexak-agent/20261118T173500391760Z` |
| 设置/Skill、Kali 数据辅助备份 | `/var/backups/rexak-agent-aux/20261118T173458Z` |
| 凭据、角色、Kali host keys 独立受限备份 | `/var/backups/rexak-agent-credentials/20261118T173458Z` |
| 恢复演练新库 | `rexak_restore_20261118t173458z` |
| 恢复演练新目录 | `/var/lib/rexak-restore-20261118T173458Z` |
| DNS/Chrony 原配置 | /var/backups/rexak-deployment/20261119/ |
| 校验后的代码/镜像包 | /var/tmp/rexak-deploy/；Windows 来源和清单保留 |

database.sql 已恢复到新库、Artifact 到新目录，引用、哈希、Checkpoint、Store 通过。对恢复副本做合成损坏检测后还原并复核。演练副本保留供复核，未覆盖正式库。恢复新主机时先受限恢复角色/配置，再恢复业务数据；凭据和数据分开存放。

停止前先核对 Run、Worker 请求、Executor 活动及未知进程，本轮停机前均为 0。下列操作保留数据卷：

```bash
sudo systemctl stop rexak-runner rexak-worker rexak-api
sudo systemctl stop rexak-infrastructure
```

不要执行 docker compose down -v 或删除目录。恢复始终创建新库/新目录，先原 verify-backup 与 deploy/linux/validate_storage.py --verify-only 校验，再在维护期间明确切换受限 env；不能覆盖唯一原库。

```bash
sudo systemctl start rexak-infrastructure
sudo systemctl start rexak-api rexak-worker rexak-runner
```

Windows 回退仍使用原 start-workbench.cmd；25 个 paused、4 个 recovering Run 保留，本轮不启动恢复。切回时由用户决定恢复范围，避免重复推进不确定操作。DNS/NTP 持久配置没变，不需要切换回退；SSH 新公钥没有替换旧条目，不用覆盖 authorized_keys 的方式回退。

[备份/恢复证据](execution-20261118T164931Z/remote/backup-drill.json)、[系统重启](execution-20261118T164931Z/remote/post-reboot.json)。
