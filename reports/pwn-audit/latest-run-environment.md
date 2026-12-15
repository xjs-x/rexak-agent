# 最近一次真实 Pwn 测试：运行环境与版本落地审计

审计对象：Run `a9cdf8a8-a246-4598-8a52-fc067afc6528`（RUN-a9cdf8）
Session `720c95ba-70a7-42f0-abcd-86c3bbf23103` · Thread `session-59756431d68a48d196354323ec5b183e`
项目「pwn复测」`7a5fdf1c-5a75-4528-8820-2fd388af4543` · 模式 `ultra`
审计时间：2026-11-08 21:0x（北京时间）。只读取证：数据库、checkpoint、既有日志/证据文件、本机源码哈希、离线二进制检查。**未重跑题目、未连远端、未重启任何服务、未修改源码/Prompt/数据库/配置、未调用模型、未 commit。**

## 核心结论

1. 本次 Run 是**用户主动暂停**，不是模型崩溃、工具链故障或 Executor 掉线：`status=paused`，`completion_reason=null`，暂停命令 `a206258f-e40c-41f6-b1be-c876022af04a` 于北京时间 20:51:06.741 创建、20:51:06.788 受理；当时唯一在飞的模型调用 `836cb3c2-…` 于 20:51:07.785 以 `CancelledError` 结束。全程 35 分 18.8 秒，**0 flag、0 finding、0 verification、无最终答复**。
2. 四层版本链可以闭合，但**版本字符串本身不是全量证明**：`code_version` 的 scope 明确写着 `loaded_entrypoints_and_history_assistance_v2_not_entire_process`，只覆盖入口与历史辅助相关函数，不含本次 19:38–19:43 修改的 API 路由/Worker 模型配置。真正可靠的证据是**文件 mtime < 进程启动时间**，以及 Executor 27 个文件哈希逐项一致。
3. 统一 Pwn 工具链**确已在本次运行前落到生产并实际生效**：Executor 15:20:13 重启后 27 个 Python 文件哈希与本机一致（含新文件 `builtin_commands.py`），生产 Job 的 PATH 末项为 `/home/kali/rexak-agent-data/tools/bin`，本次 Worker 的 `which gdb` 直接解析到 `…/tools/bin/gdb`，Main 的 `checksec` 也返回真实保护信息。但六个入口里只有 `gdb`/`checksec` 被真正用到，`pwn-python`、`ROPgadget`、`patchelf`、`gef` **本次未被任何一方调用**，不能据此宣称六项全部验收。
4. 环境层面真实阻碍不在"工具没装"，而在三处：**目标不是 HTTP 服务**导致 2 个 HTTP Job 终态仍是 `unknown`；**静态 easytl 在 Kali 上直接启动即 SIGFPE**（exit 136），Main 的 gdb `set $r8=16` 未成功，Worker 用 `OPENSSL_MODULES=/nonexistent` 才启动；**Kali 缺 `strace`、缺 tlslite、系统 Python 的 ssl 无 `set_ciphersuites`**。这些都被记录为环境事实，而不是工具链回归。
5. 8 个历史工程问题中，本次可判定"验证正常"的有 2 项（③可见历史、④Main 读取中间成果），仍复现的有 3 项（⑤结构化上报、⑦Executor Job 异常、⑧Pwn 工具/环境边界），因本次条件未触发而无法验证的有 3 项（①附件交付、②独立工作区、⑥重复委派）。

---

## 1. 身份、输入与生命周期

|项目|实测值|来源|
|---|---|---|
|Run|`a9cdf8a8-a246-4598-8a52-fc067afc6528`，`mode=ultra`，`status=paused`|`app.runs`|
|创建 / 暂停|2026-11-08T12:15:49.060Z（20:15:49）/ 12:51:07.894Z（20:51:07）|`app.runs`、事件|
|墙钟|35 分 18.8 秒|创建→`status=paused`|
|首条用户指令|12:15:53.581Z；`目标地址： node5.anna.nssnode.cn:26959/`；`题目描述：“一个正常的服务器，快来试试吧。”`|checkpoint messages|
|附件|`复盘复盘.zip`，id `0b07cad4-57ce-48e8-96bb-fd322a3843af`，sha256 `34e18871…a55793`，2,277,207 字节，`parse_status=unsupported`|`app.attachments`|
|附件真实内容|仅 3 个成员：`easytl/easytl`（5,708,848 B）、`server.crt`、`server.key`。**不含任何 txt/复盘笔记**|离线读取原件|
|停止原因|`stop_reason="已停止当前模型等待；发送新指令或点击继续即可恢复"`；`completion_reason=null`|`app.runs`|
|最终消息|最后一条 assistant 在 20:51:04 发出畸形 XML 风格工具调用，随后模型调用被取消；无总结、无 flag 声明|checkpoint messages|

**审计判断**：本次不是"跑完但没做出来"，而是"做到一半被暂停"。任何"失败/未完成"的归因都必须先扣除这一点；反过来，也不能因为暂停就推断"再给几分钟就能拿 flag"——暂停前 1.6 秒 Worker 刚被控制面以 409 拒绝，最关键的本地溢出验证并未执行（见攻击链报告）。

## 2. 四层版本链：源码 → 构建 → 加载 → 本次实际使用

### 2.1 Windows 控制端（API / Runner / Pi Worker）

|层|证据|结论|
|---|---|---|
|源码|HEAD `21237789a762f92bd374ae58f3d90990e5f450b3`；工作树脏；source fingerprint `source_tree=88cbfd29…` ≠ committed `fad0cd60…`；`working_tree_consistency=non_atomic_file_reads`|是"未提交工作树"在跑，不是干净 HEAD|
|关键修改时间|`api/app.py`、`api/routes.py` 19:38:01；`config/worker_model.py` 19:39:33；`worker/src/executor.ts` 19:38:41、`server.ts` 19:43:31、`shared-model.ts` 19:38:01；`worker/dist/*` 19:43:58；`docs/implementation-status.md` 19:53:59|共享模型改造在 19:38–19:44 完成并构建|
|构建|`worker/dist/*.js` 全部 19:43:58，晚于 `worker/src` 最后修改；共享模型验收记录 `worker_health.model_source=controller_shared`|构建晚于源码，未出现"源码比 dist 新"|
|加载|API pid 30816 启动 19:52:55.237；Worker pid 34948 启动 19:53:08.891（`node worker/dist/server.js`）；Runner pid 39152 启动 19:53:19.159|三者均晚于 19:43:58 的构建|
|本次使用|Run 的 `loaded_runtime_activations[*].process_start.pid=39152`、`captured_at=12:15:53.506Z`、`capture_stage=runner_initialization`；Worker 请求由唯一在跑的 34948 服务（20:15–20:51 期间无重启，进程至今仍在）|Run 确实用的是 19:53 这批进程|
|版本串|`code_version=loaded-runtime-v2:5d73ebd5d1d6f6c3807c1dec26e9b5318e15c06e`，`prompt_version=20`，`control_version=2`，`system_prompt_sha256=d72055e30375af07…`|可作同一性索引，**不能**证明全部模块|

**必须区分的一点**：`code_version` 与 15:21 那批进程完全相同（都是 `5d73…`），但 19:38 明明改过 `api/app.py`、`api/routes.py`、`config/worker_model.py`。原因是该指纹 scope 只覆盖 `open_agent_runtime`、middleware、history_assistance、graph_sync 等入口函数，**不覆盖**这些路由/模型配置文件。所以"A 版本串没变"不能推出"B 文件没换"；本次真正的加载证明是进程启动时间晚于文件 mtime，加上共享模型验收里的 `main_and_worker_config_equal=true`、`same_shared_key=true`、`worker_health.model_source=controller_shared`。

### 2.2 Kali Executor

|层|证据|结论|
|---|---|---|
|源码|27 个 Python 文件；本机 `builtin_commands.py` sha256 `69d6d2f33aa9ca57…`、`api.py` `9fdb27ea…`、`command_runtime.py` `d99941c1…`、`execution_environment.py` `40f445a6…`|与本机逐项一致|
|安装|生产 site-packages 27 文件哈希表（含 `builtin_commands.py`）与本机 4 个抽查文件完全一致；`executor_comparison.match=true`、`differences=[]`|安装即当前源码|
|加载|`executor_id=kali-01`、`service_version=0.1.0`、`protocol_version=1`、`boot_id=3485002-2470199d96ea`、`started_at=2026-11-08T07:20:13.659509Z`（15:20:13）；`capabilities_version="2"`|15:20:13 起加载至今|
|运行期未漂移|19:43:10 只读快照仍为同一 `boot_id`、`executor_hashes_match=true`、`executor_file_count=27`；Run 内全部 Executor 操作均 `executor_id=kali-01`，无重启/身份变化证据|本次用的就是这一实例|
|本次使用|本次 117 个实际 Executor Job 全部经该实例；Worker `which gdb` → `/home/kali/rexak-agent-data/tools/bin/gdb`；Main `checksec --file=easytl` 返回真实 `Partial RELRO / No canary found / NX enabled / No PIE / No Symbols`|工具链入口真实生效|

生产 `service_processes[0].PATH` 仍是系统 PATH（`/usr/local/sbin:…:/usr/games`），**不含** tools/bin；统一 PATH 是执行每个 Job 时在子 shell 注入的（部署验收记录：生产 Job 实际 PATH 末项为 `…/tools/bin`，且本次 Worker `which` 结果吻合）。不要把它误读成"服务进程 PATH 已改"。

### 2.3 数据库与工具链

- Alembic 版本 `f2d91a4c8b77`（`worker_visible_events`），Run 创建时已应用；本次 `ultra_worker.visible_events` 有 80 条本请求记录，证明迁移生效。
- 统一工具链六入口（`gdb`、`gef`、`checksec`、`ROPgadget`、`patchelf`、`pwn-python`）在生产数据根全部存在且非符号链接；本次**实际调用**仅 `gdb` 与 `checksec`，`objdump/readelf/strings/openssl/python3` 为系统命令。`pwn-python`、`ROPgadget`、`patchelf`、`gef` 未调用（不能标记"已验证可用"）。

## 3. 本次实际工具环境与能力

|能力|本次实测|证据|
|---|---|---|
|Executor 命令执行|77 个 Main Job + 40 个 Worker Job；`strict_shell=true`（`set -euo pipefail` 语义）|`app.tool_operations`、tool result 的 `execution_context`|
|HTTP 工具|`http://…:26959` → `status=unknown`、`ReadError`；`https://…:26959` → `status=starting` 后 `http_timeout/ReadTimeout`，终态 `unknown`|op `d4d1550e…`、`fb114798…`；get_job `2c55346e…`、`a48b23c3…`|
|附件物化|`materialize_attachment` 成功，路径 `…/workspaces/720c95ba…/inputs/attachments/0b07cad4…/____.zip`|op `0fcaf552…`|
|解压/静态分析|`unzip`、`file`、`checksec`、`strings`、`objdump`、`readelf`、`grep`、`sed`、`md5sum` 均可用|ops `96e8208b…`、`3cef7d0b…`、`30f8b6ca…` 等|
|本地动态|直接 `./easytl` → SIGFPE（exit 136，`div r8,r8=0`）；Main 用 gdb catch + `set $r8=16` 尝试，进程仍二次 SIGFPE 终止；**Worker 用 `OPENSSL_MODULES=/nonexistent ./easytl` 成功启动并监听 0.0.0.0:1443，完成 TLSv1.3 握手**|exit 136 ops；Worker 事件 37/38/50|
|TLS 客户端|`openssl s_client` 握手成功；`python3 ssl` 可用，但 `SSLContext` 无 `set_ciphersuites`（OpenSSL 3.6.2），PSK 客户端只能走 `set_psk_client_callback`|op 结果；Worker 事件 44/73|
|缺失/受限|`strace` 不存在（`未找到命令`）；`tlslite` ModuleNotFoundError；`pyOpenSSL 26.2.0` 可用；无 `ltrace` 证据|Worker 事件 22/46；Main 早期 strace 被 strict_shell 短路|
|网络可达|目标 26959/TLS 可连；域名解析到 `118.195.175.220`（Main 从 s_client 输出读到）|s1/s2/s3.err 内容、`openssl s_client` 输出|

## 4. 本次异常逐项（只列有证据的）

|#|现象|证据|性质判断|
|---|---|---|---|
|1|明文 HTTP 请求 `status=unknown`，`ReadError`|op `d4d1550e…`；get_job 返回 `state=unknown, error=http_transport_error`|**目标不是 HTTP**，工具如实报"无法确认"；不是 HTTP 工具崩溃，但"终态仍 unknown"是状态语义缺口|
|2|HTTPS 请求 `ReadTimeout`，终态 `unknown`|job `a48b23c3…`，`error=http_timeout`，12:16:41Z 结束|同上：非 HTTP 服务；Main 只用 get_job 复查、未盲目重试（正确）|
|3|`checksec` 报 `No canary found`，但 `main` 0x40445a 明明有 `fs:0x28`|checksec 输出 vs Main 反汇编；交接背景里 Main 自己写了"无 canary?（注意：实测有 fs:0x28）"|**工具输出与二进制实际不一致**（静态 stripped 二进制的 checksec 假阴性）；Main 没有盲信，判断正确|
|4|3 次 `./easytl` 直接运行 exit 136（浮点异常）|ops `ddcc07d0…`（20:17:02/10/17）与 20:44 复现；Worker 20:45 用 `OPENSSL_MODULES=/nonexistent` 才启动成功|**本地目标在 Kali 上不可直接启动**（静态 glibc/OpenSSL 初始化除零）；存在 env 绕过，Main 未采用|
|5|`strings … \| head` 退出 141（SIGPIPE）|ops `3cef7d0b…`、`a4037ad8…`、`4ccc71cb…`、`e9462e85…` 等 5 处|`strict_shell` 下管道截断的正常结果，输出已拿到；Main 一次明确识别为 head SIGPIPE|
|6|两个 capstone `run_script` 挂起，被 Main 取消|20:19:42 `cancel_job` 两次，`cancelled` 2|模型脚本选择问题（4 MB `skipdata+detail` 太慢），非执行器故障；浪费约 2.5 分钟与 2 个模型回合|
|7|`run_script` `CS_ERR_DETAIL`、`TypeError: bytes // int`|20:18:59、20:23:54 两次 failed|模型脚本自身错误，工具如实返回 traceback|
|8|`update_graph` 失败 3 次|20:34:48 字段校验；20:50:56、20:51:04 `expected_revision=15` + 重复 `temp_id=add_sem`|20:50 后两次是模型未读最新 revision/重复 temp_id；最后一次模型还输出了 XML 文本而非工具调用|
|9|`run_command` exit 124 两次|20:17:47 两个 openssl 探测等待 stdin|命令写法问题（缺 `</dev/null`），非工具故障|
|10|Worker 最后一条 `Worker controller rejected begin (409)`|Worker 事件 79，20:51:05.14；`execution_revoked=true`|**暂停导致授权撤销**，控制面正确拒绝，不是 A2A 故障|
|11|`get_delegated_task` 5 次均未返回历史正文|每次结果 `visible_history={available:true,next_cursor:0,has_more:true}`，无 items|Main 从未传 `history_cursor`（工具 docstring 要求"指定 history_cursor 后分页读取"）；能力存在、用法未用上|
|12|委派 `input_files`/`attachment_ids` 为空|`app.agent_delegations` 行|Worker 未走附件交付，直接读共享 `/tmp/review`；本次无法验收 P0-1/P0-3|

## 5. 综合指标（单 Run，分层去重）

|指标|Main|Worker|合计/口径|
|---|---|---|---|
|模型调用|135（agent 105 / graph_review 27 / compaction 3）|37|172；Worker 1 次 cancelled|
|输入 tokens|22,589,440|1,006,422|23,595,862（供应商上报）|
|输出 tokens|239,149|27,335|266,484|
|缓存读 tokens|19,368,704|943,360|20,312,064|
|费用|未知（134 次 `unpriced` + 1 次 `unknown`，`price_snapshot` 只有模型名/目录版本，无单价）|未知（metric 无 cost 字段）|**不能给出金额**；只能报 token|
|工具调用|140 次工具调用 / 121 条带工具调用的 AI 消息|41 个 tool result|—|
|Executor Job|77|40|117（`pi.bash` 外层 40 条无 Job，另计 80 条 op 行）|
|操作结果|53 succeeded / 21 failed / 2 cancelled / 1 unknown / 1 starting / 2 accepted|36 succeeded / 4 failed + 1 个 409|—|
|委派|1 次，20:38:48→20:51:08（12 分 20 秒）|—|state=failed, `provider_cancelled`|
|构图|18 次 update_graph，15 成功 / 3 失败|0|—|
|压缩|3 次（20:28:53 / 20:39:38 / 20:46:35）|—|最终 checkpoint 状态 439 条消息（ai 294 / tool 140 / human 4），含 3 段压缩摘要|
|成果|0 finding、0 verification、0 flag、无最终答复|同左|—|

> 口径说明：`app.tool_operations` 共 160 行，其中 Worker 的每次 bash 同时落一条 `pi.bash`（无 Job 的外层）和一条 `pi.bash.bash`（真实 Job），故 160 ≠ 实际调用数；去重后 117 个 Job。费用字段全部为空，不能把 token 数折算成金额。

## 6. 对照 8 个历史工程问题（严格四类状态）

|旧问题|本次状态|本题证据与限定|
|---|---|---|
|Worker 附件交付/任务包协议失败|本次没有触发，无法验证|委派 `input_files=[]`、`attachment_ids=[]`，A2A 启动成功只证明"无附件包"，不证明严格 ZIP 交付已修复|
|独立工作区找不到文件|本次没有触发，无法验证|Worker `.home` 为空，实际读的是 Main 的 `/tmp/review`（共享 /tmp）；隔离路径未被检验|
|Worker 可见历史缺失|已在本次真实运行中验证正常|80 条事件（37 assistant / 41 toolResult / 2 user），seq 1–80 连续，含失败、409 与 `aborted`，暂停后仍可读|
|Main 无法读取中间成果|已在本次真实运行中验证正常|3 次 `read_artifact` 成功（`fff468a1`、`50a3a1ec`、`09232735`）；5 次进度查询返回 operations/artifacts 索引。限定：`visible_history` 正文从未分页读取|
|重要发现未结构化上报|本次仍复现问题|0 次 `report_finding`、0 条 finding；Main 20:47:41 明确要求上报，Worker 3 分 25 秒后被暂停。**不能**据此判定接口故障，但"上报→落库→Main 消费"链路本次未闭环|
|重复委派同方向|本次没有触发，无法验证|仅 1 次委派；但 Worker 大量复用 Main 已生成的 `disasm.txt`/`app.txt`，并重做 0x40304d/PSK 分析，属研究重叠而非重复委派|
|Executor 控制拒绝/Job 异常|本次仍复现问题|无 `scope_denied`、无 fence/`expected_seq` 拒绝；但 2 个 HTTP Job 终态 `unknown`，21 个 Main 操作 failed（多为 141/124/136/1/2 退出码），2 个 run_script 被主动取消|
|Pwn 工具缺失/环境不一致|本次仍复现问题|统一入口 `gdb`/`checksec` 实际可用（旧 PATH 缺失未复现）；`strace` 缺失、`tlslite` 缺失、系统 ssl 无 `set_ciphersuites`、本地 easytl SIGFPE 仍在。属"环境能力边界"而非"工具未装"|

> 另：`ultra-unified-toolchain.md` 写作时"生产尚未加载"的结论已被 15:20 的生产部署取代；本次运行确实加载并使用（见 §2.2/§2.3）。不能再用旧报告的"未加载"描述当前状态。

## 7. 未验证范围

- Executor 19:43 之后、运行结束后的健康/哈希：只读 SSH 因私钥 ACL 被本机 ssh 拒绝，未做；结论依赖 19:43 快照 + Run 内 117 个 Job 无异常身份变化。
- 六入口中 `pwn-python`/`ROPgadget`/`patchelf`/`gef` 的本次可用性：未调用，未验证。
- 费用：`price_snapshot` 无单价，无法估算金额。
- 远端是否与附件为同一二进制：只有证书一致与协议行为一致，**不是**二进制哈希证明。
- 暂停后 Kali 上是否残留本地 easytl/监听端口：未连接 Kali 核查，**未验证**。

## 8. 证据索引

- 数据库快照：`work/pwn-audit-a9cdf8/raw/db.json`（run/session/events 2425/tool_operations 160/model_calls 135/artifacts 394/delegations 1/findings 0/execution_resources 115/ultra_worker 全表）。
- 消息重建：`work/pwn-audit-a9cdf8/raw/messages_full.json`（439 条，含 3 次压缩摘要），`digest/main-actions.md`、`digest/main-timeline.md`。
- 部署证据：`work/final-deployment-evidence.json`（API/Executor/27 文件哈希/Worker dist/PATH）、`work/latest-pwn-live-state.json`（19:43 同 boot）、`reports/pwn-audit/final-deployment-acceptance.md`（15:20 生产部署与六命令注册）。
- 共享模型：`work/shared-model-live-acceptance.json`、`reports/shared-model-settings-20261108.md`。
- Run 版本/配置：`work/pwn-audit-a9cdf8/digest/config-snapshot.json`（`loaded_runtime_activations`、prompt 20、control 2）。
- 离线二进制核验：`work/pwn-audit-a9cdf8/bincheck.py` 输出（身份串 `1401518d…` 唯一出现、96-hex/48B 种子、6 个魔数均在 .text、无 `flag{`/`NSSCTF`）。