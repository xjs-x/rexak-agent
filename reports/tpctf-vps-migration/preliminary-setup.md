# 初赛答题配置与剩余前置条件

2026-11-19。依据用户提供的规则 v2.7 与接口文档 v1.0，并核对现有 VPS。附件是配置依据；后续真实实例与答题测试依据用户在聊天中的明确授权。

## 文件带来的关键修正

- 初选赛为北京时间 11 月 20 日 10:00–20:00；本轮只准备解题，不创建出题流水线。
- 初赛模型必须经过平台网关，平台保存队伍的厂商 Key；VPS 使用“本地 Agent 会话”给出的完整 OpenAI 地址与 pk_ 凭据。不能把厂商 sk- Key 或供应商白名单 URL 前缀当成该会话。
- 用户截图证明百炼 Key 的平台连接检查为 HTTP 200，并列出 184 个可用模型。这证明平台侧厂商连接可用，不等于 VPS 已拥有会话凭据。VPS 对该百炼官方地址的额外无害目录请求为 ConnectTimeout；不判定厂商 Key 无效，不关闭 TLS 或绕过网关。
- 交互题需要官方 WireGuard 配置；初赛实例上限为每队 3 个，具体以平台字段为准。这不是 Worker 数量上限，不改原 Agent 并发/决策逻辑。
- 答案提交应使用实际实例 ID 和 question_id；保留原题目问题依赖、次数限制及不确定写操作不重放语义。用户随后授权在测试赛 AUTHORED-CDB35578 上进行自主解题及提交验收。

## 已实际完成

1. 检查 VPS：原 API、Worker、Runner、PostgreSQL、Kali 健康；正式库没有 Run。
2. 检查原 MCP 解题目录：比赛/题目/实例读取、启动、停止、submit_answer 等契约存在。最初仅做读取；后续授权的真实测试见下文，不能混同目录存在和真实提交成功。
3. 发现普通 Runner 无 Docker 权限会阻塞原自动 VPN 配置。新增固定的 root socket broker，只接受 apply 和 latest-handshake；不提供任意 Docker 命令入口。socket 为 0600、owner rexak，API/Runner 保持非 root，NoNewPrivileges=yes，没有添加 Docker 组。
4. Broker 复用原 profile 检查、活动作业保护、锁、保留旧配置、失败回退和身份固定；仅将部署文件改为 Linux 比赛 Compose，防止误用开发数据库默认值。基础设施启动脚本在已有 profile 时保留 VPN overlay。
5. 实测普通用户查询成功，无隧道时返回 latest=0；非法操作、非法 profile 均拒绝。临时隔离容器 network=none 下创建/删除 WireGuard 接口成功；Compose 校验通过。没有使用伪造 profile 建立真实隧道。
6. Windows 与 Linux 各 37 项现有 CTFy/VPN 单测通过；新增路径 Ruff/Pyright 及编码检查通过。服务已加载修改，健康正常。
7. 新增 deploy/linux/configure_gateway.py，读取受限 JSON/dotenv 文件中的 OPENAI_BASE_URL、OPENAI_API_KEY、MODEL_ID（或 OPENAI_MODEL）；校验 pk_、不拼接网关路径，备份旧偏好/凭据后使用原 Provider 系统切换 Main/Worker 共用模型。隔离假凭据导入和拒绝厂商 Key 的检查通过，不发网络请求。

## 后续授权的真实网关与 VPN 联调

- 在测试赛启动一次 cve_stage 人工网络探针实例：4228a637-6e03-4fb7-9b82-f1cb5202eb96，202 后轮询至 ready。普通 rexak 用户通过原控制面下载官方配置、调用 root broker 并确认 WireGuard 握手。原 SSH Executor 访问返回服务，内部 DNS 解析为 172.16.27.2，HTTP 200、响应 1812 bytes，Executor 身份验证成功。没有解题或提交。记录在 VPS validation/vpn-live.json。这只证明人工部署联调连通性，不代表 Agent 自主完成。
- 经用户逐次确认，在 CTFy 测试赛页面创建“Rexak VPS 测试赛联调”本地 Agent 会话；平台实际返回 OPENAI_BASE_URL=https://dashscope.llm-next.ctfy.io/v1。一次性 pk_ 凭据仅保存到用户受限目录及 VPS secrets，未写入报告、源码或命令参数。有效至 2026-11-19 22:26（北京时间）。
- VPS 使用该会话读取 /models 成功，存在 deepseek-v4.1-flash-1017；随后真实 /chat/completions HTTP 200，非空回复、prompt 35/completion 14 tokens。不能据此宣称最大上下文或工具解题有效。
- 原 Provider 系统导入 tpctf-gateway，Main/Worker 使用同一模型，旧配置及凭据备份保留。沿用原 bailian22 的同一精确模型容量设置，作为本次显式部署覆盖；不是网关最大容量实测。
- 已通过原 API 创建独立 Ultra Session b22157a2-9100-452f-acc6-17734401c63d，使用固定消息幂等键启动 Run ddf758eb-49ff-4fca-825a-ca136326c0ed。任务原文见 preliminary/autonomous-cdb-task.txt，要求自主获取附件、官方 .conf、VPN 接入、解题和 submit_answer。没有第二套主循环或人工提供解法。截至本段写入时 Run 正在执行；最终验收需以平台与 Run 留存回执补充。
- Windows 原模型配置、历史 Run、桌面代理未修改。
- 已在原 Skill 库创建并启用用户外部规范 tpctf-answering：skill_id=ff587875-7523-4ed0-aacd-90ec701d9b21，version_id=8c365dda-e828-4626-9a5b-ae0744966281，package_hash=81c80f62d7336ad65745101d03457565751b200fa432611073b28e0678fd3fd0。原文 deploy/linux/skills/tpctf-answering/SKILL.md。启用表示可用目录项，不代表所有会话已加载；新 Run 使用 initial_skill_refs 显式加载，既有 CDB Run 使用启动任务内的同版规范，不篡改其目录快照。
- CDB 的真实平台响应是 services=[]、surface.vpn=null，属于附件题，不能用它证明 VPN 自主接入。Agent 已创建实例 aa6d8b31-53af-4c21-98b7-dad781361a83，自行调用 download_instance_attachment 获取七个附件，并写入 Kali；真实 Worker 已开始执行，提交结果仍待验收。人工网络探针实例已 DELETE 202 后查询为 404，释放容量；原探针证据保留。
- 用户随后明确“让 agent 自己做，你不要参与解题”。保留现有 Run 自主执行；没有发送 pause/cancel，没有向其追加解法或人工代为提交，也未另启 VPN 测试 Run。autonomous-vpn-task.txt 仅为未执行的配置验收草稿。
- 恢复本机查看通道，并修复 open_tpctf_console.ps1 的回环健康检查：仅该请求不使用系统代理，不修改桌面代理设置。Windows PowerShell 启动器实际运行成功，原生 Chrome 已显示 VPS 控制台和本次 Session，可见“对话”“运行台”“图谱”“查看 Worker 轨迹”。内嵌浏览器的回环页面读取失败；原生 Chrome 入口已验证。

## 尚未完成，不能报告为初赛全部就绪

- 测试赛实际网关现已导入并通过真实请求；明天初赛开放后仍需在对应比赛创建或绑定有效会话，今天的会话今晚到期，不能当作明天的永久凭据。
- 平台当前可见的 VPS Access 场为 11 月 19 日 10:00–15:00 的接入联调场，ID 1de3339befe549b2b740cdcf92994451，authoring_enabled=false、容量 3。它不是 11 月 20 日初赛，不自动绑定为正式初赛。账户关联的另一个 ID 查询为 404，不能据此猜测初赛 ID。
- 正式初赛 ID/访问权限需平台开放后确认。测试赛启动权限与真实 VPN 已验证，提交权限和自主答题结果仍待本次 Run 的真实回执；不要用其他接口成功证明提交正确。
- NTP 仍沿用上一轮未同步状态，未擅自更换时间源。

凭据文件需 owner-only 权限，禁止写入此报告、源码或命令参数。导入器在应用服务环境下以 rexak 用户运行；不会新建平台会话，也不会启动 Run。Windows 历史数据库、暂停/恢复任务和模型设置未修改。没有 Git 提交或推送。
