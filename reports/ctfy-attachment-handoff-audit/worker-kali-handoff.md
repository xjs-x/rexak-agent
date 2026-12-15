# Worker / Kali 交付与隔离

API PID 202840、Runner PID 202842、Node Worker PID 202886 的真实 cwd 均为 /opt/rexak-agent；前三者宿主 UID/GID=999/982。服务启动于 2026-11-19 10:29:55 CST。API/Runner 分别 python -m agent_workbench.cli api / runner；Worker 父入口 scripts/start_ultra_worker.py，Node 使用 /opt/rexak-agent/worker/dist/server.js。

PostgreSQL：127.0.0.1:55432/rexak_workbench，容器 rexak-tpctf-postgres；只读连接强制 default_transaction_read_only=on。WORKBENCH_DATA_ROOT=/var/lib/rexak-workbench；Artifact=/var/lib/rexak-workbench/artifacts（0700 rexak）；临时目录=/var/lib/rexak-workbench/tmp（0700）。用户上传件也复用此 CAS，不是另一个永久上传目录；业务元数据位于 app.attachments。Run 在本 Session 的附件表查询结果为空。

Kali：workbench-kali / cac6ad0c2828，镜像 rexak-kali-executor:local；Executor PID 38，UID/GID=1000/1000。实际安装路径 /opt/rexak-executor/.venv/lib/python3.13/site-packages/workbench_executor，27 个 Python 文件与本机 Executor 全部 SHA 一致（kali-installed.json）。
Docker 网络 rexak-tpctf_default，容器地址 172.18.0.3；Runner 日志显示通过 SSH direct TCP 到容器 127.0.0.1:8791，经本机转发访问 execution/v1/control，HTTP 200。
持久卷 rexak-tpctf-kali-data → /home/kali/rexak-agent-data；hostkeys 独立卷；authorized_keys、executor.env、WireGuard 配置为只读 bind。没有 /var/lib/rexak-workbench/artifacts 的共享挂载。

真实 Session 工作区 /home/kali/rexak-agent-data/workspaces/b22157a2-9100-452f-acc6-17734401c63d，1000:1000，0755。Artifact 原文件为 999:982、0600。把宿主路径告诉 Worker 无法跨文件系统读取，也不应增加整库挂载。

现有链：attachment_id → load_attachment 检查 Session/owner/bound → CAS 大小与 SHA 校验 → execution_input_file 原字节流 → Executor input-files API → 限定 inputs/attachments/<id>/<sha>/<safe-name> → 校验大小/SHA → 原子不覆盖发布 → 带相对路径回执。Worker 路径另加 .rexak/workers/<delegation_id>。重放复用 operation，现有文件内容冲突明确拒绝。身份和运行授权检查没有放宽。

来源能力：用户上传的已绑定附件支持；普通 Main Artifact、MCP Artifact、Worker 输出 Artifact 均不会自动成为 AttachmentRow；历史同 Session 附件可交付，历史同 Session Artifact 只能读取证据；其他 Session 不可借 Artifact 引用绕过 Session 授权。input_files 是控制端生成的交付回执，不是模型可填写任意宿主路径的参数。

本次 Worker 任务包 input_files=[]、attachment_ids=[]，context_sources 包含 194003 字节 JSON Artifact。02:43:15 的 find 没有 .circ；Worker 02:43:29 / 02:45:58 / 02:47:40 / 02:47:48 分段 read_evidence，02:46:09 list_evidence(query=bomb) 返回空列表但仍提供 recommended_refs。它确实继续执行了 Bash；这不证明收到附件。审计时 docker exec find 整个 Session 目录未找到 bomb.circ。

推荐沿现有 HTTP 流交付，不挂整库，也不向容器发送数据库/模型凭据。不修改已在运行的比赛文件或授权。

实际只读 HTTP 核对（2026-11-19 03:27 UTC）：executor_id=kali-docker-01，boot_id=38-65ffa236e0ea，input_files=available，worker_tools=available；active_jobs=0。见 executor-capabilities.json。此时无活动 Job 不表示可以重启比赛 Agent，仍保留全部服务。
