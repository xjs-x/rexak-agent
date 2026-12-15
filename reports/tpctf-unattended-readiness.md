# TPCTF 无人值守就绪审计

审计时间：2026-11-19，北京时间约 13:00–13:04。结论：**当前不能认定一次初始指令可以无人干预完成整场比赛；存在明确程序阻断。** 单题自主执行和正确提交有真实证据，整场等待、切题和故障恢复闭环没有验收证据。

范围：仅以下六项。读取 AGENTS.md、implementation-status、CTFy 接入及 Run/Worker/Executor 相关源码、赛事规则存档和历史日志；SSH 只读查询服务、路由、程序及三个关键文件哈希，MCP 仅 tools/list。没有调用模型、访问靶机、下载附件/VPN、创建/关闭实例、提交 Flag、重启服务或修改配置。唯一新增文件为本报告；原有工作区改动保留，没有 Git 提交。没有重做附件专项或回归测试。

## 六项结论

| 能力 | 当前状态 | 关键源码与真实证据 | 阻断无人值守？ | 最小修复方向 |
|---|---|---|---|---|
| 1. 开赛等待 | 部分实现 | `tools/ctfy.py::ctfy_list_tools/ctfy_call_tool` 可发现并查询比赛；本次真实 Schema 有 `list_competitions(phase,offset,limit,kind)`、`get_competition(competition_id)`。`tools/execution_resources.py::wait_for_resources` 只等待既有执行资源/事件，要求非空资源列表；`runtime/jobs.py::probe_and_wake` 是 Job/等待条件唤醒。`runtime/runner.py::_candidate_runs` 不选 completed/failed，暂停及等待态需待消费命令。未发现赛事时钟唤醒/完成 Run 自动重开机制。 | **是**。模型仍在循环时可查询、执行等待命令后继续；一旦自然 END，无比赛事件保证再次启动。浏览器断连不等于服务停止；MCP/模型断连及主机重启另见第 6 项。 | 程序提供持久化赛事唤醒和截止状态处理，覆盖 Run 自然结束、断线及重启；不能只依赖模型持续轮询或长 sleep Job。 |
| 2. 题目调度 | 部分实现 | 真实 Schema 有 `list_challenges`、`get_challenge(challenge_id,competition_id)`；`tools/session_graph.py`、`domain/session_graph.py` 的既有图可承载题目与候选状态。`latest-test-readonly-review-20261119.md` 证实 Main 自取题/实例并委派；同日志图维护曾 45 轮才首次有效提交，不能视作可靠题目库存。`tools/delegation.py`、`domain/agent_delegations.py` 可委派、查询及取消 Worker。没有查得赛事专用停滞换题保障。 | **是（可靠性）**。具备选题和切换的工具基础，但未验证跨题循环；模型长期无进展或一直等 running Job 可耗尽比赛窗口。 | 先使用既有图/记录存题目 ID、完成依据和受阻原因；程序补每题无进展检测、返回调度及受阻隔离，不能增加任务总时长硬上限。 |
| 3. 实例与 VPN | 部分实现 | 本次真实 MCP Schema 确认 `start_instance(challenge_id,ttl,competition_id)`、`get_instance/get_instance_status/stop_instance(instance_id)`、`list_instances`。VPN 下载不是本次确认的独立 `download_vpn_config` 工具：平台接口存档 `preliminary/api.txt:1069` 给出 `vpn_endpoint.config_url` / `GET /instances/{instance_id}/vpn-config`；`execution/ctfy_vpn.py::ensure_vpn_for_platform_result` 在 start 成功后必要时 get_instance，再认证下载并通过部署 broker 应用。VPS Kali 本次存在 `/usr/bin/wg`、`wg-quick`；未找到 openvpn。当前默认路由走 eth0，`172.16.27.0/24` 走 wg0。历史 `preliminary/vpn-live.json`、迁移验收及真实取附件/执行日志支持部署曾可用。 | **条件性**。WireGuard 程序链已有；新实例的配置、握手及正式赛网络策略仍未验证。自动接续只在 start 路径触发，恢复既有实例不等于自动修复 VPN。 | 保留现有下载/接续，补未知实例与握手失败的只读重核及恢复入口。无需另造 VPN 工具。配置切换可能重建 Kali；活动 Job 会限制切换，须避免多题争用单一 VPN。 |
| 4. 附件交接 | 部分实现 | 依据独立专项 `ctfy-attachment-handoff-audit/root-cause.md`、`artifact-chain.md`、`run-trace.md`：AUTHORED-CDB35578 的 bomb.circ 77768 字节保存在 MCP JSON Artifact；任务包 attachment_ids/input_files 为空，Kali 未找到文件。`tools/ctfy.py::_save_response` 仅存 JSON；`domain/attachments.py::load_attachment` 要 AttachmentRow；`tools/attachment_delivery.py` 与 `executor/src/workbench_executor/input_files.py` 已有受控原字节传输。`changes.md` 的 MCP→附件桥接修复在独立工作树，声明未部署；本次 VPS 检查仍无 `domain/ctfy_attachments.py`。 | **是（附件依赖题）**。当前不能把 MCP JSON Artifact 直接作为附件交付；context_refs 只授权证据读取，不能替代传输。不能以 LLM 读正文重建文件宣称已解决。 | 采用专项已有适配修复并完成部署/字节交付验收；本轮不重复调查或修改。 |
| 5. 提交与切题 | 部分实现 | 真实 MCP `submit_answer(instance_id,answer,question_id="flag")`；`preliminary/session-a255-submission-receipt-20261119.json` 记录 AUTHORED-CDB35578 于 11:49:56 平台 correct=true、ranked=true，随后模型 524 导致 Run failed。11 月 19 日新增 `tools/ctfy_cleanup.py::completed_submission/close_completed_instance` 仅在 correct 且 challenge_fully_solved 时按稳定身份关闭，REST 404/stopped 确认；`runner.py::_poll_delegations` 后台核对。`cleanup-repair-20261119.md` 记录部署与故障注入测试。该真实成功提交早于新增收尾部署，不能证明新收尾真实闭环。 | **是（整链未闭合）**。提交与平台确认真实成功；自动关实例有程序和隔离证据；部分小问成功不会关闭，下一小问及下一题仍靠 Main 决策，没有整场切题验收。 | 使用现成题目/小问查询与提交工具；补收尾失败隔离和返回题目调度。新增自动收尾不应误报为已真实验证“提交→关闭→下一题”。 |
| 6. 无人值守恢复 | 部分实现 | `models/invocation.py:91` 已重试连接、超时及 408/429/500/502/503/504/524，524 至少退避 120 秒；不重放工具。`tools/ctfy.py:204,244,411` 对未知副作用不自动重发；重放前仍需 MCP 发现。`runtime/recovery.py::decide_recovering_runs` 遇未知 Job/uncertain/Executor 不可达保持 recovering 并发 input.required；`runtime/jobs.py:66–69` 明确 unknown 需人工确认。`tools/commands.py` 执行超时可为空；持续 running 不会因时间长自动认定失败。`worker/src/store.ts:231` 重启任务标 `worker_restart_no_pi_resume`；不是 Pi 原地自动续跑。历史 Worker 因 input_budget=98304 失败，但 Main 后续继续执行。`service-status.md` 有整机重启后自启动实测。 | **是**。服务能重启不等于 Run 能恢复；未知副作用会安全停住，永久 running 或无限模型重试可能占住整场。Worker 失败可由 Main 接管，但自动再委派/切题未验证；Pi 独立传输不具备本次 Main 重连修复证据。 | 程序补可查询的副作用结算、持续重核、故障隔离/换题和进展监测；Worker 预算修复采用已有专项成果。无法证明副作用的操作保留未知，隔离该题继续其他安全工作，禁止盲目重放。 |

## 当前 VPS 核对与证据边界

本次 SSH 在 13:00:44 返回：API、Runner、Worker、infrastructure 全部 active；Runner `Restart=on-failure`，命令为 `python -m agent_workbench.cli runner`，本次进程从 12:15:54 启动。本地与 VPS 三个关键文件 SHA-256 相同：

| 文件 | SHA-256 |
|---|---|
| `src/agent_workbench/tools/ctfy.py` | `bbf08cfb618dcc5c6540725f76916414b7d51ec5116865a52ab5dc29b4d6d0ae` |
| `src/agent_workbench/runtime/runner.py` | `c1134244cdfc314043fcb9365192d950a080a32cebe8eb5df9f71ad8b671503f` |
| `worker/dist/pi-runtime.js` | `3228fba8059a079845cf0be44e7585e9ca48d9db1381a81d2d891225f7fd4175` |

这是磁盘关键文件核对，不是整个进程模块指纹或全仓一致证明。MCP 本次 tools/list 成功，实际为 **99** 个工具，不能继续沿用早期 96 个的数目；没有调用这些副作用工具验证其运行结果。首次 Schema 输出遭本地 GBK stdout 编码错误，随后显式 UTF-8 并仅打印所需 Schema 重查成功，没有比赛副作用。

网络判断：当前 Kali 路由是题目网段分流，控制端模型/MCP 在 VPS 宿主运行，因此没有观察到全局 VPN 接管模型/MCP 的证据；本次真实 MCP 握手成功。未调用模型，不能宣称当前模型网关健康。未来配置若含默认路由、冲突网段或 DNS 变化，仍可能影响 Kali 出网/控制连接；没有实测新配置，不保证所有 VPN 均无影响。

规则依据：本地保存的 `tpctf-vps-migration/preliminary/rules.txt`，v2.7（2026-11-17），而非接入文档旧 v2.5。其第 2–4 页规定初选赛 11 月 20 日、正式解题 11 月 22 日 10:00–20:00；解题网络仅允许平台、模型网关及题目入口，依赖需预装；正式赛模型限定智谱及 1B Token。第 7 页要求自主完成、冻结后不得人工注入题目指令。未在线确认是否有更新公告，当前正式赛模型适配/端点和规则配额符合性标 **未验证**，不能以“程序不设任务费用硬上限”替代平台额度约束。按用户六项范围本轮审查解题生命周期，不证明 11 月 21 日出题三轮或赛后材料封存也能自主完成。

## 三个最终问题

1. **能否一次启动后独立完成从开赛等待到结束？不能。** 已有单题平台操作与成功提交；缺少可持续赛事唤醒，未知副作用要求人工恢复，附件桥接未部署，停滞换题无可靠保障。整场无人值守未验证。
2. **P0 按实际阻断风险排序：** ① 未知 MCP/Executor 副作用、重启恢复进入 recovering 后依赖人工；② 自然 END/failed 后无持久化赛事唤醒与继续机制；③ MCP 附件到 AttachmentRow 的字节桥接未部署；④ 长期 running/无进展题与持续模型故障缺乏隔离换题保障；⑤ VPS Worker 仍有已实际触发的 96 KiB 输入预算限制，Pi 故障自动续跑未建立。前四项直接覆盖整场生命周期或常见附件题；第五项有 Main 接管证据，风险低于前四项。
3. **必须程序解决：** 上述唤醒、未知副作用核对与隔离、附件适配部署、停滞检测/Job 恢复，以及 Worker 预算与重启处置。**现有工具只需初始指令明确使用的部分：** 查询赛事及分页题单、选题优先级、用既有图记录完成/受阻状态、调用实例查询/创建、查询新解锁小问、按 question_id 提交并读取平台结果、主动放弃时关闭实例及选下一题。WireGuard 下载/接续和整题答对自动关闭已有程序能力，不需 Prompt 手工搬运凭据；初始指令能要求策略，但不能补上缺失的恢复与传输保证。本轮不设计 Prompt。
