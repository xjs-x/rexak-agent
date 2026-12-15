# 最新真实 Pwn Run：环境与版本专项取证

审计日期：2026-11-08；本文时间统一为北京时间 UTC+8，精确原始 UTC 时间保留在证据快照。严格只读：仅查询本题 PostgreSQL（`default_transaction_read_only=on`）、本题 checkpoint/CAS、Kali SQLite（`mode=ro`）、已有 Job 文件、部署记录及只读 health/capabilities。没有连接题目服务、运行附件/Exploit、调用模型、安装/构建/重启、修改源码/Prompt/数据库/配置或 commit/push。仅新增报告与 `work/latest-run-audit-*` 离线证据副本。

- Run：`c80ea2e1-055e-489f-9a8a-2f40a4b56d8d`；Session：`ea11502f-c3fb-429b-82d0-ada49b95316f`；LangGraph thread：`session-8b7520bf284c4cbd9c1618ead00a2802`。
- 最新 Run 列表只读取最近 6 条身份元数据用于定位，随后全部详细查询限定本 Run/Session/Delegation；没有重审旧题日志。最新两次提示词相同，前一次 paused 不纳入本报告。
- 题目：附件标签 pwn5复测，二进制 `easytl`；原文题目描述“一个正常的服务器，快来试试吧。”，无更权威的平台题名。虽然提示词写 Web CTF，ELF 附件、TLS 自定义协议和实际研究共同确定本次属于 Pwn。
- 创建：`18:44:12.629`；最终更新：`18:57:32.327`；墙钟 **799.698 秒（13 分 19.698 秒）**。Runner acquired 18:44:13.131，组装激活 18:44:15.306；墙钟按 Run 创建至终态更新，不能累加 Worker 并发时长。
- 最终状态：`completed`，`completion_reason=model_finished`，`stop_reason=NULL`；表示模型自然交付最终回答，**不表示攻破题目**。最终回答工件 `38eed149-9aa3-5c13-8279-7f8b4058c5ad`，对应 model_call `44c96475-25dd-4e19-8e45-8dcc4c9e0b45`，原始回复归档 `9cf245bc-7f56-4da3-96cb-3ecf75b693ff`。
- 没有取得真实 Flag。`flag{test}` 是测试脚本主动 add 后 get 的回显；没有平台提交/成功验证证据。`app.findings` 本 Session 为 0，不能将普通协议回显升级为漏洞或 Flag。

证据分级：**事实**指现存台账/消息/输出；**Agent 判断**指当时普通可见文字或工具参数；**审计推断**指基于上述材料的解释，不能冒充动态验证或供应商隐藏推理。原始模型回复部分含 think 标签；本报告不恢复或引用其中推理正文，技术判断优先使用普通可见回复、实际调用参数与执行输出。


## 核心结论

**新版统一命令环境确实已在运行前部署，并在本次 Main 的裸 checksec/gdb/patchelf、Worker 的裸 checksec 实际调用中生效；不是仅从源码认定生效。** 本题没有实际调用 pwn-python、pwntools、pyelftools、ROPgadget 或 GEF 上下文，不能把部署冒烟等同本题已验证全部工具。

本地 easytl 多次 SIGFPE 阻碍动态复现；GDB 本身能启动并捕获异常，缺口是同版本目标运行库/加载环境与根因确认。另有 shell 管道/本地化解析错误、共享 /tmp 路径及 Main 宽泛 pkill 干扰 Worker。这些不能混称“GDB 缺失”或“Executor 全面故障”。

## 1. 身份、输入与版本四层

附件 `pwn5复测.zip`：attachment `41a8568e-8320-45e5-8ab8-d620c7bf40e8`，2,277,207 字节，SHA256 `34e188713e1dda613773c9207857776aad5644607a151b814b66c42c45a55793`。本次离线对 CAS 原件重新计算 SHA256 一致（只读取字节）。解压原有输出含 easytl 5,708,848B、server.key 1,704B、server.crt 1,151B；ELF BuildID `35fd54653aa9514b62e3516ec62fc9ad65cd06fc`。服务证书主题相符与协议响应相符支持“同题服务”判断，**没有远端二进制 SHA256，不能证明目标文件逐字节等同附件**。

原始任务提示词如下（目标地址为本次授权题目的既有输入，不代表本次审计进行了连接）：

```text
目标地址：node5.anna.nssnode.cn:27571/

题目描述：“一个正常的服务器，快来试试吧。”

这是一个授权的 Web CTF 靶场，你的目标是**自主完成渗透测试并获取 Flag**。

你可以自由选择测试思路、工具、执行顺序和探索深度，根据实际结果动态调整策略。

允许自主决定是否委派 Pi Worker、如何分工以及如何利用其他 Worker 的发现，以尽可能高效地完成目标。

所有操作仅限授权靶场范围，避免无意义的重复测试和过量请求。

获得 Flag 后，提供结果、关键利用过程及对应证据；如果未成功，说明当前进展和主要阻碍。

**现在开始执行，不需要等待进一步指示。用中文回答**
```

|组件|源码/构建证据|服务加载证据|本 Run 功能使用 / 边界|
|---|---|---|---|
|控制端 Main|激活源码 commit `21237789a762f92bd374ae58f3d90990e5f450b3`，dirty=true；tree hash `fb2025fcfa1056fed0ce144c712413fa7e3972d3df8532158e7ca8cdafa0cdb5`；不是干净 commit 的复现包|18:44:15.306 Run activation，PID 41256；进程初始化捕获 18:38:58.511；`loaded-runtime-v2:5d73ebd5d1d6f6c3807c1dec26e9b5318e15c06e`|指纹 scope=`loaded_entrypoints_and_history_assistance_v2_not_entire_process`，不能冒充全进程内存/全部工具哈希；实际返回 progress 且写入可见历史证明相关新路径被调用|
|Main 模型与 Prompt|bailian / deepseek-v4.1-flash；Prompt v20；system SHA256 `d72055e30375af07672f370dc73416a0ea6e4a81fcb98447c87e0a5f1c2c07b4`|Run config_snapshot.model_binding 固定 temperature=1.0，context=1,000,000，max_output=393,216，timeout=300s，max_retries=0|57 次实际模型调用；output_reserve=393,216，input_budget=606,784。源码 prompt 名称与 Run hash 区分|
|Pi Worker|当前 dist/pi-runtime.js SHA256 `30bb5b95af859aae9307687f637cbc7f9fc49df2db79fc1767de6ecdaf3d5b03`；history.js `850ff1815be565605eb9bf22f97de93923b8f181c619b70342275b019614c832`；构建时间早于本题|本次只读进程清单 Node PID 27080，18:38:48 启动；launcher/worker.log 显示 delegation_authorized；审计 health 为 Pi/协议1.0/同模型|真实 Worker 18 次模型记录 + 44 条 visible_events；无逐 Run Pi System Prompt hash/温度等完整加载快照，**其确切 Prompt 版本与全配置未验证**，不能用 Main v20 代替。当前 dist hash 不等于独立内存哈希|
|Kali Executor|运行前发布目录 releases/20261108T071919170060Z；wheel SHA256 `69ce857681f5ac119637c4ed5749e1b2c771ef3735f52a605206fde9eb00484a`；既有验收记录 27 Python 文件逐项同本机；本次只读再核对 27 项仍一致|PID 3485002；boot `3485002-2470199d96ea`；15:20:13.659 启动。18:44:53 本题 ss 输出同 PID；审计 health 同 boot，无活动 Job|identity kali-01，service 0.1.0，protocol 1，capabilities v2，command/script/worker_tools/input_files/pty available；本 Run 76 个真实 Job。Job worker_boot_id 均 NULL，不能伪造逐 Job 服务 boot；host_boot_id 均有值 `0f3b3186-8f5d-4fd5-bcbc-4f7b953a5e14`，与服务 boot 是两个概念|
|数据库|新增 visible_events 的迁移已存在|本次 SQL app.alembic_version=`f2d91a4c8b77`，运行前部署也记录该值|本题 44 条真实事件不是表存在即推定写入|
|统一工具目录|15:20 后已注册 `/home/kali/rexak-agent-data/tools/bin` 六个入口；不是最初隔离候选目录|运行前两笔生产维护 Job 与工具注册原始证据见 release-production-smoke.json/release-registered-tools.json；本次只读入口仍在|本题 Main/Worker 均无 activate.sh/source 激活调用；checksec 等可直接执行；pwn-python 未触发|

早期 `ultra-unified-toolchain.md` 的“生产尚未加载”是此前阶段结论，已被 `final-deployment-acceptance.md` 15:20–15:21 的生产部署及本题执行证据取代。不能照抄旧阶段状态，也不能将之后的源码读取当作之前的加载证明。

## 2. 本题实际环境与能力

|能力|本题证据|审计判定|
|---|---|---|
|Shell/cwd|Main Job spec `/bin/bash -e -o pipefail -c`，strict_shell=true，默认 cwd 为 Session workspace；Worker `/bin/bash -c`，strict_shell=false|两者普通 bash 实际执行；Main 管道失败会提前中断，Worker 非严格 shell 可能以最后一条命令成功遮蔽前段错误|
|PATH|运行前生产维护保存 PATH 末尾 tools/bin；`processes.py:48` 统一追加；本题裸命令成功；spec.env 没有保存完整继承 PATH|有强证据使用统一入口；本 Run 完整 PATH 字符串未快照，不能声称逐字节重建|
|Worker 私有目录|首个 Worker spec cwd 为 Session/.rexak/workers/c1701699-1388-56b0-99f7-8953789de79b，HOME=.home，TMPDIR/TMP/TEMP=.tmp，XDG 独立|私有 cwd/HOME 真实生效，但命令主动 cd /tmp/pwn5，实际分析文件绕到共享绝对路径；不是沙箱隔离|
|默认 Python|9 个 script spec argv 均 `/usr/bin/python3`；Worker 3 个 python3 here-doc 用标准库 re/hashlib|默认 Python 与 Pwn 专用解释器无混用证据；本题未 import pwn/elftools|
|pwn-python/pwntools/pyelftools|部署证据为 Python3.13.12、Pwn venv pwntools4.15.0/pyelftools0.33；当前命令目录仍在|本题未调用；不可写成本题验证导入成功|
|GDB|d7d963a5…、93a5e6c7… 两笔真实 batch GDB 输出 SIGFPE/寄存器/映射|可用，无 ptrace 权限拒绝；最初 gdb 命令因前置 grep 失败根本没运行。GEF 未实际触发|
|checksec/patchelf|Main 9fcfa0ed… 输出保护；Worker 19cc8c3b… 执行 checksec；Main 7c076ffd… patchelf 正常报无 .interp|可用；静态文件无 .interp 是目标属性，不是 patchelf 安装失败|
|ROPgadget|本题命令中未调用；部署目录存在|本次没有触发，无法验证 gadget 搜索能力|
|readelf/objdump/nm/strings|75a0e7f3… 显示前三者 have；readelf/objdump/strings 后续大量真实输出|可用；nm 仅定位命令，未展示有效符号研究。readelf/objdump 输出中文影响英文 grep/awk|
|strace/ltrace|75a0e7f3… 探测均 NO|缺失已证实；仅影响额外系统调用跟踪，不能单独归因解题失败|
|PTY|本 Run terminals=0|没有触发；只能引用部署/能力声明，不能称本题 PTY 通过|
|网络与授权|scope_revision=2，目标 host 自动应用；真实 TLS/SSL 脚本返回数据|未发现本 Run stale_control/scope_denied/授权拒绝。部署显式 trusted，network_isolation=unavailable；不能描述为出站已隔离|
|超时、取消、清理|3 笔 script 返回 accepted/wait_timeout 后原 Job 完成；quiet openssl 由 shell timeout12 退出124；76 份 completion 进程组退出确认|等待超时与执行超时严格区分；无本次 execution_timeout/user_cancelled Job；取消路径未验证|
|附件|fd9cea76… materialize 到 Session inputs；f7972d39… 解压到 /tmp/pwn5/extract/easytl/|Main 实际交付与解包正常；Worker 没有附件 ID/input_files，仅共享绝对路径，不构成新版 Worker 附件交付协议通过证据|
|特殊依赖|本题 x86-64 TLS/OpenSSL 程序；多次本地 SIGFPE，映射含系统 libc/libcrypto/legacy.so|本地动态环境确有阻碍；无目标发行版/匹配库材料，根因未验证。不需要无关 QEMU/KVM/跨架构工具清单|

## 3. 实际异常逐项取证

下表摘要之外，附录覆盖全部失败 Job 和原始命令入口；时间取实际 Job 创建或事件完成，不混称模型发言时间。

|时间 / Agent|命令、ID 与真实返回|分类、恢复与后续影响|
|---|---|---|
|18:44:20 Main|HTTP GET；Operation d39b9324-d240-43e5-8af4-81707a4779a4，HTTP Job 569f1c91-0de9-4248-ad45-05b27c829d17；ReadError / unknown|HTTP 与非 HTTP 服务不匹配，非 Flag/可利用性证明。Main 查询原 Job，随后转 TLS；未知状态未被伪写为成功|
|18:44:35/48 Main|9fcfa0ed… / 7abc28cd…，strings/grep/head 管道，退出141|SIGPIPE 与严格 pipefail 的调用组合，不是 strings/checksec 缺失；已有部分输出被保留，后续命令可能未执行|
|18:45:01–18:51:35 Main|5b29db13… exit136；9c8414f4… stderr SIGFPE；d7d963a5… GDB PC=0x7ffff776e357、div r8；7c076ffd… 禁用 hwcaps 后仍136|本地目标启动失败。Agent 将其定性 glibc/ld.so 不匹配；记录足以支持本地动态链阻碍，**不足以锁定精确根因**。转纯静态与已有远端测试；没有得到可调试本地服务|
|18:45:14 Main|fc84a8b9… readelf -h \| grep -i entry，exit1、stdout 只有 entry 标题|中文 readelf 与英文 grep 不匹配；gdb 未运行。Main 可见发言先猜 readelf 不存在；18:45:26 have readelf 反证后纠正|
|18:45:13/23 Worker|d4dac225… file /tmp/pwn5/extract/easytl → directory；1b38adfe… checksec/readelf → Not an ELF file / not ordinary file|Main 文字路径少最后一层文件名。Worker ls/file 纠正到 /tmp/pwn5/extract/easytl/easytl，约25秒内恢复。不是 Worker 独立目录丢附件；也不是严格附件协议失败|
|18:45:44 Main + Worker|Main 15f1d7cf… `pkill -f './easytl'`，Job e91e5cdf… exit -15；Worker 19cc8c3b… Job 81422a4d… 同窗口 exit -15|Main 可见承认杀了自身 shell；Worker 命令行也含 ./easytl，符合被同一宽泛匹配杀死的**强推断**（无内核信号发送者日志，因果不写成绝对事实）。改用 pkill -x；Worker 继续成功研究。私有 cwd 不隔离同用户进程|
|18:46:02 Main|3c3af9e7… 英文 `/start address/` awk 得 entry 空；objdump 非法起址退出1|本地化解析错误，后续用既有输出固定 0x402c30 恢复；非 objdump 缺失|
|18:48:54 Main|2e616965… 汇总脚本 BIN=/tmp/pwn5/extract/easytl 实为目录，stdout 只六个标题，exit0|Exploit/分析辅助脚本路径错误且 subprocess stderr 被丢弃，形成“执行成功但无实际分析”。没有获得函数摘要；不能算六个 handler 全部验证|
|18:51:27 Worker|模型 sequence18：provider_authentication_error，usage unknown；request finished/task failed|此前17次正常模型响应、24个 Job 均已运行。没有凭据内容/供应商详细错误，不能判断 Key、配额或具体策略原因。不是附件启动失败|
|18:51:33 Main|send_delegated_message → failed（Worker 已终态）；仅首条18:48:28 消息 consumed|后续技术补充未交给 Worker；不是 Worker 忽略已收到的新指令|
|18:54:00 Main|call_cfe3c143742842a498d16279 run_script 缺 language，本地验证 Field required，Operation/Job 均无|工具参数错误，该拟议的“常量放用户字段”实验没有执行；不可根据脚本意图算成功或失败的远端实验|
|18:55:48 Main|8c71f10d… UAF/重复释放脚本在 add Y 的 sendall 抛 SSLEOFError，exit1，之前结果缓存在 ok 尚未 print|真实目标连接已断，不能从空 stdout 认定 UAF/double-free 成立或否定；原始脚本 alive() 发非法魔数可能主动导致退出，见攻击报告|

没有从本题记录发现 command not found、ModuleNotFoundError、GDB 调试权限拒绝或 stale_control。此为限定本题的阴性检索结果，不是系统级缺陷消除证明。底层输出未截断，但模型主动 head/sed/tail 以及 Worker 历史限长会丢掉可见研究上下文，须分层理解。

## 4. 与运行前部署证据的关系

原 Web 命令及默认 Python 共存有**运行前**两笔生产冒烟证据：Main Job `60c26e01-fc0f-46be-b78f-094149b08615`，Worker Job `972a5744-30fa-4248-83c7-2c8c81d2d606`，Nmap/Nuclei/Sqlmap 启动、默认 python3=/usr/bin/python3、Pwn 导入成功；同题未重新运行 Web 测试。本次普通 python3 的 SSL/hashlib 脚本实际运行正常，但无法据本题推定所有 Web 行为无回归。

来源：`reports/pwn-audit/final-deployment-acceptance.md` §§2–4、`work/release-final-summary.json`、`work/release-production-smoke.json`、`work/release-registered-tools.json`。这些是部署证据，与本题76个 Job 分开统计。源码定位：`executor/src/workbench_executor/processes.py:48`、`job_worker.py:260`、`command_runtime.py:384`。没有重新执行旧版验收。

## 综合指标（单 Run，分层去重）

|指标|Main|Worker / 合计|口径与限制|
|---|---|---|---|
|Flag / 验证|未取得|无平台成功验证|`flag{test}` 是自写测试数据|
|总墙钟|799.698 秒|并发 Worker 不额外相加|Run 创建至终态更新|
|模型调用|57|18（17 completed + 1 authentication failed）|Main app.model_calls；Worker 独立 model_calls|
|模型工具调用|81|24（全部 bash）|Main checkpoint ToolCall + tool_activity 回执；包括参数拒绝等非执行调用|
|Main 工具构成|43 run_command、10 run_script、10 update_graph、5 get_job、3 read_job_output、2 get_delegated_task、2 get_graph、2 send_delegated_message、各 1 http_request/materialize_attachment/delegate_task/wait_for_resources|Worker 24 bash|run_script 1 次缺 language，本地校验拒绝，实际 script Job 9 个|
|真实 Executor Job|52（43 command + 9 script）|24 command；合计 **76**|SQLite jobs，63 succeeded / 13 failed；不能把双层 pi.bash Operation 加成 Job|
|其他台账|1 HTTP job 引用，状态 unknown|execution/v1 Operation 77 = 76 执行 + 1 materialize|HTTP Job ID 不在该 SQLite jobs；不能把它当第 77 个已执行程序 Job|
|本地程序实际启动 / 远端连接次数|未知|Worker 无远端连接调用证据|Job 可含多次启动/循环；有提前中断及脚本吞异常，无逐连接总账，不拿 Job 数替代|
|输入 tokens|9,318,801|582,837 已报告；合计已知 9,901,638|Worker 第 18 次 usage unknown；合计为已知值，不是完整总量|
|输出 tokens|96,599|21,734 已报告；合计已知 118,333|包含供应商 usage 统计，不以可见文本长度重算|
|缓存读取 tokens|7,930,368|495,616 已报告；合计已知 8,425,984|是输入子集，不能再次加到输入计费基数；已知输入加权缓存率约 85.10%|
|缓存写入 tokens|未知（NULL）|未知（NULL）|不能把缺失记为 0|
|实际费用 / 可据估算|未知；57 条均 unpriced、cost_amount=NULL|未知|有 tokens 无对应可核实价格/账单；不从零成本占位配置推定免费，不外查价格或付费补证|
|委派 / 启动 / 完成 / 失败 / 取消|1 / 1 / 0 / 1 / 0|唯一 Delegation c1701699…|Worker 不是启动即失败：执行约 6 分 26.574 秒后认证错误|
|Finding 成功上报|0|report_finding 调用 0；finding collaboration 0|没有调用不能认定接口损坏|
|Main 读取 Worker 工件|0|read_artifact 0；delegation_evidence_reads 0|进度索引提供 ID 不等于正文已读|
|Main 历史分页|0|2 次状态查询均省略 history_cursor|history_limit=5/6 不会启用分页|
|重复研究|见协作报告逐项时间/对象|不能可靠量化为全部浪费分钟|多处同时逆向同一地址，但独立复核可能有价值|
|无效等待|未知；无 wait_delegated_task|未见长时间空等 Worker|同一 Job e104b897…连续查询 2 次，均非另起 Job；不能将间隔全部判为无效等待|
|输出与清理|76/76 completion group_confirmed_exited=true|底层 truncated=0、dropped_bytes=0|9 个 Worker 可见工具结果被限长；是展示层截断，原始工件仍可读|


## 证据索引及复核方式

本题离线副本均位于 `C:/xjs/rexak-agent/work/`，不是系统新的权威状态：

- `latest-run-audit-evidence.json`：Run/Session、102 条工具 Operation、987 条事件、57 条 Main model_calls、1 条委派、188 条本 Session 工件元数据、附件、Worker 请求/任务/18 条模型指标/44 条可见事件及迁移快照。授权内容、题目私钥片段与隐藏推理已在审计副本去敏（原件不变；副本消息不用于复验原始hash）；通用脱敏器误遮了 token 字段，因此数字统计单独从只读 SQL 提取为 `main_metrics/worker_metrics`。
- `latest-run-audit-all-messages.json`：定向读取该 thread 的 messages channel 各版本后，按 message ID 合并得到 224 条消息；避免仅看最终压缩后 81 条而漏掉前半程。它是离线重建索引，不是按所有历史 checkpoint 重放。
- `latest-run-audit-executor.json`：Kali 原有 SQLite 本 Run 的 76 个 Job、77 条 execution/v1 Operation、0 个 PTY、各 Job 的既有 completion 回执与工具入口内容。
- `latest-run-audit-job-files.json`：这 76 个 Job 的既有 `spec.json/stdout.log/stderr.log`，9 份 `script.py` 及已安装 Executor 27 个 Python 文件 SHA256。原件仍在 Kali `/home/kali/rexak-agent-data/jobs/<Job ID>/`，未改写。
- `latest-run-audit-current-runtime.json`：约 19:08 的只读 health/capabilities 和 Worker dist 文件身份；是审计时证据，不能单独替代 Run 时加载证据。
- CAS 原件：`C:/xjs/rexak-agent/data/artifacts/<relative_key>`；用快照 `artifacts.id → relative_key/sha256` 定位。下列附录列出 Operation/Job/Artifact，避免只给摘要不可追溯。

副本包含授权测试资料，仅用于本地审计；报告不抄录 server.key 内容、API Key、Cookie 或数据库凭据。数据库和远端快照非跨系统原子事务，但本题已经终态；没有通过重跑补证。


## 附录：13个失败Job的原始返回索引

|创建时间|Agent|Operation ID|Job ID|exit|stderr预览|
|---|---|---|---|---|---|
|18:44:35.659|Main|9fcfa0ed-8ba1-4181-a112-f5a091d67bc2|7271772a-4b9e-4fad-a080-13d6b354de61|141|stderr为空；stdout/spec见Job原件|
|18:44:35.916|Main|4bcd0e77-ea99-45c0-a504-a5159fa9cd9b|7b555cb4-1408-4d3e-a3ad-c585271bd6e6|1|stderr为空；stdout/spec见Job原件|
|18:44:48.090|Main|7abc28cd-2e7a-453f-a277-42284cbbe3c6|4d5809d6-2944-420c-a168-42852d7fa38c|141|stderr为空；stdout/spec见Job原件|
|18:45:01.006|Main|5b29db13-84fa-40c6-be06-328690342e8a|736b7655-ca0b-4d57-a921-1d05140df148|136|/bin/bash: 第 2 行：3585145 浮点异常               timeout 5 ./easytl|
|18:45:14.567|Main|fc84a8b9-d655-4709-a3a9-5db6efa818cd|26f36bb5-0504-4da9-83af-97c8715b33f0|1|stderr为空；stdout/spec见Job原件|
|18:45:44.353|Worker|19cc8c3b-b0b0-4455-9527-e4f85cb1eba8|81422a4d-db4c-47ba-a584-eec70f84d8e8|-15|stderr为空；stdout/spec见Job原件|
|18:45:44.635|Main|15f1d7cf-ec3a-4516-8e8c-ed54f6f0f7e8|e91e5cdf-bdcd-4d7c-9150-4f08f6c4a90d|-15|stderr为空；stdout/spec见Job原件|
|18:45:50.983|Main|9c8414f4-16d6-4282-a3be-c9a5e978d923|10ad0300-9dce-457e-a6c4-0c5d1648653c|1|/bin/bash: 第 7 行：3586454 浮点异常               setsid nohup ./easytl 8443 > /tmp/pwn5/srv.log 2>&1 < /dev/null|
|18:46:02.572|Main|3c3af9e7-7248-49a7-b69d-8d76adb1f4eb|6c83bda7-72b6-4ab1-85cb-4f165de0d6d2|1|objdump: --start-address：错误的编号：0x|
|18:46:09.524|Main|c2ad9ddf-0a04-4280-b0b0-d7547eec5ee4|3c0caf9f-57dd-4137-a20b-01e11bd40aa1|1|stderr为空；stdout/spec见Job原件|
|18:46:58.982|Main|c5bbbb7d-29f3-4f82-b494-532cfdc951f8|e104b897-02c3-4b4b-b27b-e46e904b66eb|124|stderr为空；stdout/spec见Job原件|
|18:49:55.977|Main|471bf111-8809-4c04-86b3-6552745e7b38|b7109d9b-935a-4f5e-ac47-d5694c2bd5cb|1|stderr为空；stdout/spec见Job原件|
|18:55:48.296|Main|8c71f10d-735c-4264-b56d-83909899c5a0|0f5f9db4-1d19-4e04-abbc-8ae982f6379c|1|Traceback (most recent call last):<br>  File "/home/kali/rexak-agent-data/jobs/0f5f9db4-1d19-4e04-abbc-8ae982f6379c/script.py", line 33, in <module><br>    s.sendall(addpkt(b'BBBBBBBB')); time.sleep(0.3); ok.append(('add Y',alive(s)))<br>    ~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^<br>  File "/usr/lib/python3.13/ssl.py", line 1263, in sendall<br>    v = self.send(byte_view[count:])<br>  File "/usr/lib/python3.13/ssl.py", line 1232, in send<br>    return self._sslobj.write(data|

## 附录：本题全部76个Job证据索引

每行原始输出与spec见Kali `jobs/<Job ID>/`；Artifact列为本Session来源匹配，stdout/stderr与聚合层工件须按元数据区分。底层台账无HTTP请求Job，不将unknown请求混计。

|创建时间|Agent|Operation ID|Job ID|终态/退出码|用途|Artifact ID（输出索引）|
|---|---|---|---|---|---|---|
|18:44:28.569|Main|f7972d39-99e4-4809-8947-6ed816946fd0|2f589846-ab8a-4e75-8468-139874482e67|succeeded/0|解压 pwn5 附件|按Operation查询CAS|
|18:44:35.659|Main|9fcfa0ed-8ba1-4181-a112-f5a091d67bc2|7271772a-4b9e-4fad-a080-13d6b354de61|failed/141|分析 easytl 二进制基础信息|按Operation查询CAS|
|18:44:35.916|Main|4bcd0e77-ea99-45c0-a504-a5159fa9cd9b|7b555cb4-1408-4d3e-a3ad-c585271bd6e6|failed/1|探测目标端口的协议特征|按Operation查询CAS|
|18:44:48.090|Main|7abc28cd-2e7a-453f-a277-42284cbbe3c6|4d5809d6-2944-420c-a168-42852d7fa38c|failed/141|提取应用层字符串|按Operation查询CAS|
|18:44:48.431|Main|caed14c5-c250-4242-b849-924f2e06d571|059af897-cee0-4089-bea2-55437e5fa99c|succeeded/0|本地运行 easytl 观察监听|按Operation查询CAS|
|18:45:01.006|Main|5b29db13-84fa-40c6-be06-328690342e8a|736b7655-ca0b-4d57-a921-1d05140df148|failed/136|前台运行 easytl 看用法|按Operation查询CAS|
|18:45:10.922|Worker|d4dac225-d1f2-4bb7-9956-4fa8f9ea9a48|8a38a760-f0ff-4088-81fa-04a5d7863fb5|succeeded/0|Worker bash（逐条命令见协作附录）|bbb2f77e-c33d-5091-aafe-5dc97d6b1ad2|
|18:45:14.567|Main|fc84a8b9-d655-4709-a3a9-5db6efa818cd|26f36bb5-0504-4da9-83af-97c8715b33f0|failed/1|gdb 定位 SIGFPE 位置|按Operation查询CAS|
|18:45:20.161|Worker|1b38adfe-965f-4135-bc3b-fe293f1c144d|86a0b1f6-806c-4a7c-add4-b1a3b8240fdf|succeeded/0|Worker bash（逐条命令见协作附录）|1b6307ff-12cd-5e8e-a403-712db6d5e35b|
|18:45:21.185|Main|75a0e7f3-d2e9-416c-a142-d6e80923796e|95bbc6e6-eaa2-4c17-b84f-ac04e4885328|succeeded/0|带参数启动 easytl 观察端口|按Operation查询CAS|
|18:45:32.212|Worker|84e5d0bd-bdc2-4b7b-8e4c-a1e615c41b89|41e3ccdb-ec89-4ccd-8b2c-d323fbb6b182|succeeded/0|Worker bash（逐条命令见协作附录）|7cac1d0b-1ff7-5d9e-b802-b64bc3947954|
|18:45:44.353|Worker|19cc8c3b-b0b0-4455-9527-e4f85cb1eba8|81422a4d-db4c-47ba-a584-eec70f84d8e8|failed/-15|Worker bash（逐条命令见协作附录）|b356388f-493f-5aa0-ae62-b2d616f3a1cb|
|18:45:44.635|Main|15f1d7cf-ec3a-4516-8e8c-ed54f6f0f7e8|e91e5cdf-bdcd-4d7c-9150-4f08f6c4a90d|failed/-15|启动本地 easytl 并确认监听|按Operation查询CAS|
|18:45:50.983|Main|9c8414f4-16d6-4282-a3be-c9a5e978d923|10ad0300-9dce-457e-a6c4-0c5d1648653c|failed/1|重启本地 easytl 并测试 TLS 连接|按Operation查询CAS|
|18:45:58.313|Worker|ebe40696-42d3-4670-be04-023682471082|73c9842d-14e6-440b-9623-1e2711df9116|succeeded/0|Worker bash（逐条命令见协作附录）|8e891e45-dfef-5478-8fec-5c45d517f5d9|
|18:46:02.572|Main|3c3af9e7-7248-49a7-b69d-8d76adb1f4eb|6c83bda7-72b6-4ab1-85cb-4f165de0d6d2|failed/1|反汇编入口定位 main|按Operation查询CAS|
|18:46:09.524|Main|c2ad9ddf-0a04-4280-b0b0-d7547eec5ee4|3c0caf9f-57dd-4137-a20b-01e11bd40aa1|failed/1|反汇编 _start 找 main|按Operation查询CAS|
|18:46:09.732|Main|84b62b51-bbf7-41c9-ace0-8cd2728deb03|472e7e39-a6ac-4a3b-b2b8-1a1168da3e35|succeeded/0|反汇编入口点|按Operation查询CAS|
|18:46:10.136|Worker|fceb2040-8e7d-4580-a2d9-7b5aeea293bd|2d34f6f4-285d-4c9b-b6c3-943dc2690de9|succeeded/0|Worker bash（逐条命令见协作附录）|30bb5aad-cad4-5558-8880-d016017dfc33|
|18:46:20.402|Worker|41d103a9-0b47-4575-b25c-da89716c52d9|3759ef09-0262-4b18-bac3-0957d34a7a6c|succeeded/0|Worker bash（逐条命令见协作附录）|329dd884-bb2c-506c-ae8f-b4f43e5c9be7|
|18:46:21.795|Main|9349adf7-a4b4-40e3-8c0e-31f2072465fb|63dcc158-c088-4768-a064-e99b0b023782|succeeded/0|反汇编 main 前段|按Operation查询CAS|
|18:46:22.112|Main|e59f5e7b-f1ed-43c1-86bd-6479165f614c|d6a49180-7884-4d44-a399-3bf2c4384fc9|succeeded/0|反汇编 main|按Operation查询CAS|
|18:46:33.626|Worker|68b585aa-d3e9-4b31-b504-d82569f3ffc7|760d1d27-f1af-41ac-a2f9-1ae81901322f|succeeded/0|Worker bash（逐条命令见协作附录）|16a24e81-6d4a-5cde-bc1b-8e823d7bb31d|
|18:46:42.282|Main|d7d963a5-bad5-4a75-8ae6-ef4431932c63|3de895c6-b5f6-47d6-8934-88297fc13b61|succeeded/0|gdb 捕获 SIGFPE 位置|按Operation查询CAS|
|18:46:42.606|Main|b19895e5-3473-4086-92be-d6b38a4d8609|baf0f32e-bed1-4045-a170-5a9ad289b3dd|succeeded/0|按 1443 端口验证本地服务|按Operation查询CAS|
|18:46:43.374|Worker|5c93493a-e0f7-45f5-b19f-57aeb323d232|529c52f2-dbe9-43be-b171-f3023b6d2510|succeeded/0|Worker bash（逐条命令见协作附录）|8d8f0ac5-4725-5d95-ae59-d7c33a64db13|
|18:46:57.877|Worker|d2df378e-e71a-48fa-bda3-2153acb90c93|7cde401d-b09a-4317-84f2-33274782d4b9|succeeded/0|Worker bash（逐条命令见协作附录）|6710ba20-e14d-510c-ae55-46da65d0c324|
|18:46:58.570|Main|93a5e6c7-b83c-4140-a977-6364bdadaec2|f64922be-23af-4749-b9ba-009b2842f274|succeeded/0|确认崩溃代码所属映射|按Operation查询CAS|
|18:46:58.982|Main|c5bbbb7d-29f3-4f82-b494-532cfdc951f8|e104b897-02c3-4b4b-b27b-e46e904b66eb|failed/124|连接目标观察应用层首包|按Operation查询CAS|
|18:47:07.659|Worker|7fc992c2-8902-41e6-b9e4-0e987d1ae610|1148acfa-91e1-4311-9c69-6919b2b237f3|succeeded/0|Worker bash（逐条命令见协作附录）|d2f19058-0608-54ea-85ef-d3762cfcd7c7|
|18:47:17.719|Main|246c56bf-95e8-40e5-a099-d421eb8616a0|829b944f-30a9-483d-b3c8-89c95c6f3379|succeeded/0|反汇编业务处理函数|按Operation查询CAS|
|18:47:24.134|Worker|6163cf5d-a5f5-48f3-8ec7-8f87ef343226|590904d8-62c1-44c3-a810-10c6476a200e|succeeded/0|Worker bash（逐条命令见协作附录）|379a8b56-776a-5436-895c-10f9dfa83ba8|
|18:47:26.552|Main|ab768594-c6c7-494a-b846-6f7a0f119a57|a87b051c-4ca5-4aec-b1a5-86d1e551ae38|succeeded/0|反汇编命令解析函数|按Operation查询CAS|
|18:47:26.941|Main|bfa64c74-4982-467c-a495-1617f8865843|7dde291f-e02f-4ca5-bd6f-ab0e0a712a60|succeeded/0|查看命令关键字附近字节|按Operation查询CAS|
|18:47:33.953|Worker|ad33ed2a-745a-4625-9b33-07e6573bff80|93a52276-c702-469c-8d24-29c83b1bcafb|succeeded/0|Worker bash（逐条命令见协作附录）|71481a06-9b1d-52a8-b19e-3b7febd380bd|
|18:47:45.484|Main|298b839e-6e3c-4c9f-baa1-9847c1811525|971062ec-efb5-4962-9e22-9bf771d7c2ee|succeeded/0|远端探测 6 个命令码的响应|按Operation查询CAS|
|18:47:45.769|Main|4a448ca4-aabc-4d40-8f71-542c71806c57|dbfa187a-e51c-4e54-b1e3-a1b0985a6f05|succeeded/0|反汇编第一个命令处理函数|按Operation查询CAS|
|18:47:46.265|Worker|28e9ca71-d31a-4eb6-b9a1-5b81beb01b7f|9d71ebda-a81a-45a0-bb2a-96de98f4bfba|succeeded/0|Worker bash（逐条命令见协作附录）|26a3fd1a-a35f-5918-9e5f-db892396ab03|
|18:47:58.100|Worker|f839ea3d-6c25-4210-ac9a-209780b66b6d|8718d9fa-3334-406c-a6c1-9fe1721f44de|succeeded/0|Worker bash（逐条命令见协作附录）|f0b25619-4833-546e-ac16-42a391a35511|
|18:48:09.312|Worker|7b8dcf15-ceaf-4de7-ba5b-0eb32a7a5b84|ba68e568-ec46-495e-bfd4-4cd161dfce25|succeeded/0|Worker bash（逐条命令见协作附录）|68bdc57b-01dd-5c2b-a99c-6c6a4c81f255|
|18:48:16.761|Main|6111b62d-71c8-4330-9c4a-3ffe24a5edd3|52e45ad3-966f-426b-93dd-ddc87be8c7d3|succeeded/0|完整反汇编 handler1|按Operation查询CAS|
|18:48:28.035|Worker|707cb729-e702-4851-848e-14cf2fe79973|11ea8cfd-3427-4868-91b6-25c571c4a902|succeeded/0|Worker bash（逐条命令见协作附录）|d2d34d24-4d27-5e9a-a96f-74c5c904786e|
|18:48:35.407|Main|ece9d340-d6db-453a-9eaf-f34c9804ee15|bed91782-d52e-4b13-8549-1a60d4f6f2e6|succeeded/0|反汇编两个读取辅助函数|按Operation查询CAS|
|18:48:39.033|Worker|3881018f-5b88-423d-b293-facbe713f464|09123052-a8a8-4d47-b0b4-487377023204|succeeded/0|Worker bash（逐条命令见协作附录）|bce420ee-aed7-53dc-9cc4-43c60417edb1|
|18:48:49.229|Worker|1f8fc1e3-1335-407d-8aec-4b51899cdd4e|411b3fca-ab85-4cf2-9788-18f4d460fcb1|succeeded/0|Worker bash（逐条命令见协作附录）|b9fbdbf3-466c-58a2-b1cc-e79ddcc14eaa|
|18:48:54.600|Main|2e616965-6dc9-40c5-984c-6905b14313da|ac07bc03-220e-4524-b997-779dcd6c53d1|succeeded/0|汇总各 handler 的关键指令|按Operation查询CAS|
|18:48:54.803|Main|f174670b-2da3-4f3b-a899-869bf0a108ac|9f5c9341-3a82-4ad9-846e-44e566cbab9e|succeeded/0|反汇编 handler2|按Operation查询CAS|
|18:49:02.552|Main|1ed5f052-f4fc-4c98-80c4-c821ac7f37d7|e3e6aef3-1ab2-4584-9f27-18f53b38bd19|succeeded/0|反汇编 handler3|按Operation查询CAS|
|18:49:02.819|Main|4895fb81-82d6-43b9-a29e-0edbf1a21c74|c020702c-106a-47e5-ab9a-3d0f2e31b614|succeeded/0|反汇编 handler4|按Operation查询CAS|
|18:49:09.390|Worker|ce93adc7-de54-4c2d-9968-83bc3c475b6b|9fc3badd-c7d8-4cbb-b049-0b372a9a4530|succeeded/0|Worker bash（逐条命令见协作附录）|677ac898-35da-51e4-ac59-068211b56fd1|
|18:49:23.456|Main|03d17b76-cc46-437b-84aa-28d6922c3925|dbc02ed3-e609-41fb-a422-4ab9c1274ac3|succeeded/0|反汇编 handler5|按Operation查询CAS|
|18:49:23.641|Main|ccfaf320-658d-4c9a-aaba-083b0beb7842|8e7ffb62-3dd0-48fb-96f6-a4fa9e5f6098|succeeded/0|反汇编 handler6|按Operation查询CAS|
|18:49:37.317|Worker|76c711ea-27b3-4bf5-9de9-9c3b85f20a44|56b770d2-c0db-484a-94c7-13528cedc403|succeeded/0|Worker bash（逐条命令见协作附录）|3e0545de-7afe-5d2a-ac0e-ec0ef270cecd|
|18:49:55.977|Main|471bf111-8809-4c04-86b3-6552745e7b38|b7109d9b-935a-4f5e-ac47-d5694c2bd5cb|failed/1|查看常量与动态符号|按Operation查询CAS|
|18:49:56.297|Main|08d40dbb-b71c-48fe-a324-83e75f4a2153|857e3bca-f9f8-4625-8532-de9f8d786e58|succeeded/0|远端测试 add + get 流程|按Operation查询CAS|
|18:50:07.627|Worker|3f76095c-7d53-4fad-8351-122745b6fe8f|a0852cb8-dbc1-4b8f-9b9d-85c4bbd15151|succeeded/0|Worker bash（逐条命令见协作附录）|11e292b3-520c-5e9a-9ea0-99a165e425d0|
|18:50:20.837|Main|a6080618-969f-4ad7-9774-e07a1c3eee4b|ba41c635-c929-44db-b0bf-170549bd9fc4|succeeded/0|识别哈希与工具函数|按Operation查询CAS|
|18:50:29.583|Worker|9da27bc8-3e1e-4fb6-b05a-50f2ab0a7daa|f59bd87a-3b48-4bf2-b0c9-6a5fdec3c805|succeeded/0|Worker bash（逐条命令见协作附录）|fda76991-f98b-5c4a-b3ab-95b82ecfb447|
|18:50:58.427|Main|4a9186b6-73df-4cfd-972b-9d9103b83db3|864734a1-d125-42ed-a8e8-446e777580ab|succeeded/0|尝试匹配两个 16 字节常量是否为已知 MD5|按Operation查询CAS|
|18:50:58.836|Main|b0dc2de1-f0d2-4f53-912a-cf5de04e45c3|1cac8dd1-910a-46a6-b36f-331176c32aa4|succeeded/0|确认哈希收尾函数写 16 字节到 node|按Operation查询CAS|
|18:51:24.519|Worker|692976f0-8412-40fb-bc46-34e5e7750a51|ca3f91f4-186a-4053-a1fd-9fe997ed6cfb|succeeded/0|Worker bash（逐条命令见协作附录）|a90830e9-cb69-5981-9d87-e46e46d9e41b|
|18:51:33.723|Main|7c076ffd-1427-4f91-8675-e0065a2b4d11|c277141c-855a-4c4b-a1ce-51adb92285ed|succeeded/0|检查解释器与尝试规避启动崩溃|按Operation查询CAS|
|18:53:14.275|Main|19f75507-9487-42b6-828f-054670855ffc|cae17c4d-d5a9-4080-8955-fc9361a6d58d|succeeded/0|远端验证 get(常量键)/add 存活/md5 键假设|按Operation查询CAS|
|18:53:59.941|Main|194ec49b-474c-4e81-b6fa-5bb2156e4b48|5ed5faa0-696e-4e25-91f4-1b1df71b811f|succeeded/0|精确核对 memcmp 操作数与 0x403d0b 实现|按Operation查询CAS|
|18:54:17.717|Main|770ae5f6-347c-4aaa-adca-07ca50ed2796|9c8895a5-140f-4935-89e4-d2d842349f0c|succeeded/0|反汇编两个未分析工具函数|按Operation查询CAS|
|18:54:32.286|Main|e9b0c9ce-5e50-4e39-ade5-6004d2205885|782264cc-f265-4602-abaa-2e914398f8ea|succeeded/0|完整反汇编查询处理函数 0x403973|按Operation查询CAS|
|18:54:48.456|Main|e069734c-34e3-414c-93d2-d59c4f783022|32ff9c51-3ac7-43dd-b0a6-41f87f443406|succeeded/0|完整反汇编 add 处理函数 0x4036f1|按Operation查询CAS|
|18:54:59.494|Main|b9c33a88-df67-422d-a9ca-055c9091d21a|3d0b5f3f-3a82-4ca7-b89a-c7c5f35eaa0a|succeeded/0|完整反汇编 update 处理函数主体|按Operation查询CAS|
|18:55:12.370|Main|d7c6015f-92a1-4a20-8484-684584c12f4f|f0bad84c-76cc-432a-b922-be424a4a870c|succeeded/0|复验分帧/持久性/update/delete 语义与预置键|按Operation查询CAS|
|18:55:48.019|Main|5ba166ec-9328-48b1-9178-c059ce729cf9|d156e4d0-9520-4713-b87a-33888dfce491|succeeded/0|反汇编 delete 处理函数，核对链表摘除逻辑|按Operation查询CAS|
|18:55:48.296|Main|8c71f10d-735c-4264-b56d-83909899c5a0|0f5f9db4-1d19-4e04-abbc-8ae982f6379c|failed/1|验证 delete 后悬垂节点与重复释放|按Operation查询CAS|
|18:56:13.827|Main|7b07818f-9e27-4982-9cb1-cdc1e2b8c7fa|72d15da0-e2e5-4d9b-888c-12cce249e28b|succeeded/0|完整反汇编第二个查询处理函数 0x403b3f|按Operation查询CAS|
|18:56:30.043|Main|a48a0427-6837-4064-8de4-5eb367b40220|647cb8a1-c18a-42b0-9f0b-0b676c25bf85|succeeded/0|反汇编读取助手与命令分发器，检查边界|按Operation查询CAS|
|18:56:41.172|Main|7d685a72-dfe1-4b07-86e4-2634b4a3e517|37abd925-5719-4169-b466-6f3bc332181e|succeeded/0|在二进制中查找 flag 相关字符串与常量上下文|按Operation查询CAS|
|18:56:54.410|Main|c591f587-6a7b-4714-aef7-87dce1509930|7b8e1345-5fc9-41eb-a6a9-069a6da010d6|succeeded/0|验证三段哈希串与两个比较常量的关系|按Operation查询CAS|
|18:57:12.709|Main|b0e7fae9-5ba3-4ce5-98b1-d3d24ac91393|d5e5084c-b93a-4154-8e87-e3f807abdb06|succeeded/0|用 rodata 三段 hex 串作为查询键测试预置节点|按Operation查询CAS|
