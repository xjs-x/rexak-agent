# 最近一次真实 Pwn 测试：Main / Pi Worker 协作审计

Run `a9cdf8a8-a246-4598-8a52-fc067afc6528` · Session `720c95ba-70a7-42f0-abcd-86c3bbf23103`
委派 `6cf92af1-3fc0-5e2c-9e08-6220dadddfaf` · A2A Task `30dfebf1-3897-437a-8dde-9ca1b6f136e5` · Worker `f388ad2a-ed59-4b36-98ee-43cf9bedccad`
时间：2026-11-08 20:38:48 – 20:51:08（北京时间，UTC+8）。

## 核心结论

1. **这是新架构下第一次可以完整取证的 Ultra 委派**。Worker 存活 12 分 20 秒，37 次模型调用、40 个 bash Job、80 条 `visible_events`，从 `seq 1` 到 `80` 连续无缺口，包含中间失败、消息注入、409 与 `aborted`。可见历史（旧问题③）本次**真实验证正常**，不是"机制存在"而是"本次运行真的按条落库并可读"。
2. **Main 的消费方式仍然是"看索引 + 读工件"，不是"读可见历史"**。5 次 `get_delegated_task` 全部只传 `history_limit`，从未传 `history_cursor`，因此每次返回的 `visible_history` 都只有 `{available:true, next_cursor:0, has_more:true}` 而**没有任何事件正文**。Main 对 Worker 的实质了解来自 3 个 `read_artifact` 和进度里的 operations 列表。
3. **`report_finding` 一次都没调用**（全 Run 0 条 finding）。Main 在 20:47:41 明确要求"如已得到确定结论，请用 report_finding 立即回报"，Worker 收到后 3 分 25 秒被暂停；它在这段时间里只做了 `grep 0x96faa8`、`awk 0x40304d`、常量 dump、`ssl` 能力探测和写 `pskcli.py`，**没有先落一条中间 finding**。这是旧问题⑤在本次的真实复现，但必须注明"被暂停打断"，不能证明"接口坏了"。
4. **Worker 的最终结果工件是空的**：`3ed5cb84-1a2a-5311-8efa-52faf0399e8b`（14,207 B JSON）`status=failed`、`summary=provider_cancelled`、`observations=[]`、`evidence_refs=[]`。也就是说，即便 Main 在暂停后去读结果工件，也拿不到 Worker 这 12 分钟的任何结论摘要——只有 `output_refs` 里一串原始 stdout/stderr 工件 id。
5. **委派策略"方向对、分工粗"**：Worker 确实产出了 Main 做不到的东西（本地 TLS 握手成功、INFOCB 插桩、`add -> b''` 复现），但 objective 是"独立深挖或明确否定"这种大包，没有把 Main 已确认的 10 条事实之外的**唯一缺口**（PSK HMAC 派生 / 0x96faa8 写入点）指定为交付物；Worker 大量重读 Main 已经生成的 `disasm.txt`/`app.txt`，12 分钟里有一半花在重复静态确认上。

---

## 1. 委派身份与输入

|项目|实测值|
|---|---|
|创建 / 启动 / 失败|20:37:53.653（`delegate_task`）/ 20:38:48.068（request 建立）/ 20:51:08.562（`TASK_STATE_FAILED`）|
|状态|`state=failed`，`summary=provider_cancelled`，`cancel_requested=true`，`execution_revoked=true`|
|最终结果工件|`3ed5cb84-…`，`status=failed`，`observations=[]`，`evidence_refs=[]`|
|objective（原文）|「对 easytl（TLS 自研服务端）独立深挖可导致读取服务器 flag 的漏洞/利用链，并给出可执行的远程利用方案或明确否定」|
|background|目标信息；附件与证书；10 条已确认事实（TLS 协议、KV 结构、魔数、add/get 边界、PSK 回调、0x40304d 疑点、本地 SIGFPE）；任务 A–E|
|任务包|要求 A 判定 0x40304d 可达性；B–E 为反向验证/绕过 canary/利用链/明确否定（原文较长，见 `raw/db.json`）|
|交付要求|3 条：给出可利用链或可信否定；标注证据；如无结论说明阻碍|
|附件|`input_files=[]`、`attachment_ids=[]`、`context_refs=[]`|
|授权|`executor_access=true`；`tool_allowlist=[read, bash, edit, write, grep, find, list_evidence, read_evidence, report_finding]`|
|模型|`bailian/deepseek-v4.1-flash`（与 Main 同一共享配置，`controller_shared`）|

**审计判断**：这是一次"无附件、纯文本交接"的委派。Worker 拿到的不是文件，而是 Main 的事实清单 + 文件路径；它实际读的是 `/tmp/review`（Main 的解压目录）——同一 session 的共享 `/tmp`。所以旧问题①（附件交付）与②（独立工作区）本次**都没有被检验**，不能记"已修复"。

## 2. Worker 逐事件轨迹（80 条，按阶段）

|阶段|事件 seq / 时间|做了什么|真实结果|
|---|---|---|---|
|接收任务包|1–2（20:38:48–49）|读取委派包；决定先看工作目录与二进制|—|
|环境与共享目录侦察|3–6（20:39:01–20:39:20）|`ls`、`which objdump readelf gdb python3 openssl`、列 `/tmp/review`|`gdb` 解析到 `/home/kali/rexak-agent-data/tools/bin/gdb`；找到 Main 的 `easytl`、`app.txt`、`disasm.txt`、`main.txt`、`main2.txt`、`strings.txt`、`g.gdb`、`s1–s3.err`|
|长任务空档|6→7（20:39:20→20:42:02）|并行的 `find`/大范围扫描|2 分 42 秒无事件；Main 在此期间看到 Worker "working"|
|深挖静态|7–18（20:42:02–20:43:24）|读自产文件、`file`、`readelf -d`、`objdump` 大段、gdb catch SIGFPE|确认静态链接 stripped、无动态段；SIGFPE 在 `0x7ffff776e357`（`div r8`，r8=0）|
|本地启动尝试|19–24（20:43:28–20:43:59）|起本地 easytl（pid 3652970）；`strace`|`strace: 未找到命令`；本地进程能起来但应用层行为待测|
|定位崩溃点|25–29（20:44:01–20:44:39）|`/proc/<pid>/maps`、反汇编 libc early init、gdb 多次 catch|确认崩溃在静态 glibc 的 CPU/特性检测，不是 easytl 逻辑|
|哈希与协议对照|30–32（20:44:44–20:45:02）|`md5sum` 三处 easytl|`0bae9e43af8dd4878c3bc4b16842fe86`，`/tmp/review`、`/tmp/pwn5`、`~/work/pwn5` 完全相同|
|依赖与运行脚本|33–38（20:45:24–20:45:48）|`ldd`（无动态段）、复制 `easytl`/`server.crt`/`server.key` 到 `/tmp/et`、`openssl x509` 核对证书|**发现 `OPENSSL_MODULES=/nonexistent ./easytl` 可绕过 SIGFPE**，`ss -ltnp` 显示监听 `0.0.0.0:1443`（pid 3656037）|
|本地协议复现（部分成功）|39–52（20:46–20:47:29）|写 `cli.py`（握手 + add + get）；`ssl` 无 `set_ciphersuites` 后加 `try/except`；`run.sh` 起本地服务再跑 cli|**TLSv1.3 握手成功**；`add -> b''`，但该 add 帧只有 `4+5=9` 字节（add 处理器要求 >0x24），服务端随即关闭连接，随后 `get` 得到 `SSLEOFError`。**因此这不是一次有效 add 的复现**|
|读 Main 注入消息|55（20:47:41）|Main 要求回答 `0x96faa8` 归属并用 `report_finding` 收尾|Worker 未回复文字，直接继续 `grep 0x96faa8`|
|0x96faa8 与 0x40304d|56–70（20:47:43–20:49:53）|`grep 96faa8`（3 处引用，均为 `mov rdi/rax`）、`awk 40304d` 全函数、`awk 402dbb` 空区间、常量 dump|拿到 `0x825038` identity、`0x825060` 96-hex/48B 种子、`myserver.c` 等；**没有定位 0x96faa8 的写入点**|
|PSK 客户端准备|71–75（20:50:03–20:50:39）|`ssl` 能力探测；写 `pskcli.py`（`set_psk_client_callback`、SNI 1024、可选 `set_ciphersuites`）与 `log.gdb`（断 0x4030d5/0x402dbb/0x40304d）|`python3 ssl` 有 `set_psk_client_callback`、无 `set_ciphersuites`；OpenSSL 3.6.2；脚本 built|
|首次跑 PSK 客户端|76–77（20:50:40–20:50:51）|`SNILEN=1024 ./run.sh python3 pskcli.py`|`handshake FAILED: UnicodeEncodeError 'idna' codec can't encode character`（1024 字节 SNI 需要 IDNA，纯 ASCII 超长串仍被判非法）|
|最后一搏|78–79（20:51:05–20:51:07）|准备改 SNI 写法重跑|`Worker controller rejected begin (409)`|
|终止|80（20:51:07）|—|assistant `{"content": [], "stopReason": "aborted"}`|

补充事实（审计核对）：
- Worker 的 41 个 toolResult 全部是 `bash`；最后一个（seq 79）内容是 409 拒绝、`isError=true`。没有 `read`/`edit`/`write` 调用，全部用 bash 完成。
- Worker 的 assistant 文本极短，多为一句过渡语（"I'll start by examining…"），**没有任何中间结论段落**；它的判断只存在于命令与输出里，这也是为什么"不调 `report_finding`"等于"没有可消费的结论"。
- Worker 本地确实完成了 TLS1.3 握手（`handshake ok TLSv1.3 ('TLS_AES_256_GCM_SHA384')`），并且发现了 `OPENSSL_MODULES=/nonexistent` 这个绕过 SIGFPE 的启动方式——**这是本次委派最有价值的技术增量**，因为 Main 的 gdb `set $r8=16` 方案仍二次 SIGFPE 终止，本地动态一直没跑起来。
- 但 Worker 把 `add -> b''` 当成了"add 成功"：它发的是 9 字节短帧，低于 add 处理器要求的 `>0x24`，服务端随后关闭连接，`get` 才出现 `SSLEOFError`。**这条工件证明的是"握手成功 + 短帧被拒"，不是"KV 协议本地跑通"**。
- 插桩结果：0x4030d5 只见到 INFOCB type `0x10`/`0x2001`/`0x4008`，**从未出现 `0x2002`（ACCEPT_EXIT）或 `0x4004`（ALERT）**；`0x970f40/48`（PSK identity）在普通握手中始终为 0。这正是 0x40304d 不可达的直接原因，但 Worker 没来得及把这句写成 finding。

## 3. `visible_events` 验收（旧问题③）

|检查项|实测|判定|
|---|---|---|
|存储|`ultra_worker.visible_events`，本 request 80 行，seq 1..80 连续无重复|通过|
|角色分布|assistant 37 / toolResult 41 / user 2|与 37 次模型调用、41 次工具结果完全对齐|
|内容|assistant 含文本 + toolCall（name/args/id）；toolResult 含 `toolName`、`toolCallId`、文本预览、`isError`|可还原完整过程|
|失败保留|`isError=true` 的 409、`bash: strace: 未找到命令`、`UnicodeEncodeError`、空输出、被杀的 gdb 均保留|通过|
|终止保留|`seq 80` 的 `aborted` 空内容仍在|通过|
|`histories` 表|本 request **0 行**（全表仅 4 行，属 11-04 与 11-08 早间的 mock/其他请求）|新链路已改用 `visible_events`，`histories` 是旧路径|
|分页|`next_cursor=0`、`has_more=true` 表示"还有"，但 Main 从未取|机制可用、消费未发生|

**结论**：旧问题③"Worker 可见历史缺失"在本次**真实运行中验证正常**——不仅写入，而且在 abort 后仍可读、可排序、可按角色区分。这是一个可以正式关闭的项（限定：分页路径未被 Main 实际使用）。

## 4. Main ↔ Worker 交互逐次核对

|时间|Main 动作|参数|返回/结果|Main 是否据此行动|
|---|---|---|---|---|
|20:37:53|`delegate_task`|objective + 背景 + 3 条交付要求；无附件|20:38:48 建立|继续自己的本地动态|
|20:39:32|`get_delegated_task`|`history_limit=6`|working；4 条 recent_operations；3 个 artifact；`visible_history` 仅元数据|否（继续本地）|
|20:42:53|`get_delegated_task` + `read_artifact 50a3a1ec`|`history_limit=4`|Worker 正在反汇编 `main`；工件是 `0x404430/0x40445a` 反汇编|是（读到了 Worker 的 main 分析）|
|20:45:28|`get_delegated_task`|`history_limit=6`|Worker 已到 `0x4030d5`；无正文|否|
|20:47:10|`get_delegated_task`|无 limit（默认）|working；artifact 列表更新|是（决定读最新工件）|
|20:47:14|`read_artifact 09232735`|—|Worker 本地握手成功 + `add -> b''` + `SSLEOFError`|**是**（这是 Main 没有的本地复现）|
|20:47:14|`send_delegated_message`|要求回答 `0x96faa8` 归属 + 用 `report_finding` 收尾|20:47:41 送达（Worker seq 55）|Worker 继续 grep，未回复|
|20:47:53|`get_delegated_task`|`history_limit=6`|working；Worker 在读 `disasm.txt`|否|
|20:49:00|`wait_delegated_task`|20 s|超时仍未完成|继续自己的反汇编|
|20:49:36|`read_artifact 75e92285` + `wait_delegated_task`|20 s|图工件；仍未完成|—|
|20:50:09|`read_artifact 8babeebe`|—|图工件|—|
|20:50:56 / 20:51:04|`update_graph` ×2|过期 revision / 畸形参数|失败|—|
|20:51:05|（Worker 侧）|—|409|执行授权已被撤销|
|20:51:06.7|用户 `pause`|—|—|Run 暂停|

**关键事实**：
- 5 次查询，参数分别是 `6 / 4 / 6 / 默认 / 6`，**没有一次带 `history_cursor`**。工具返回的 `visible_history` 字段结构完整（`available/next_cursor/has_more`），但 items 为空。所以"Main 能读 Worker 可见历史"这条链路**在代码层可用、在本次行为层未使用**；Main 实际消费的是 `operations` 索引与 `artifact` 正文。
- 3 次 `read_artifact` 中，`fff468a1` 是 Worker 的 HOME/tmp 列表（信息量低），`50a3a1ec` 是重复的 `main` 反汇编，只有 `09232735` 是新增信息（本地握手 + add/get 行为）。**Main 的委派收益主要来自这 1 个工件。**
- `wait_delegated_task` 只用了 2 次、每次 20 秒，没有空转轮询；20:49 之后 Main 改用并行自研，节奏合理。

## 5. `report_finding` 与成果归属

|检查项|结果|
|---|---|
|Worker 调用 `report_finding`|**0 次**（全表 `findings=0`，`report_finding` 不在 41 个 toolResult 里）|
|Main 是否要求|是，20:47:41 明确"如你已得到任一确定结论，请用 report_finding 立即回报"|
|Worker 是否收到|是（seq 55，`sequence=1`，`trust=untrusted_task_context_no_authority_change`）|
|收到后做了什么|`grep 0x96faa8` → `awk 0x40304d` → 常量 dump → `ssl` 探测 → 写 `pskcli.py`/`log.gdb` → 跑一次失败 → 409|
|结果工件|`3ed5cb84`：`failed/provider_cancelled`、`observations=[]`、`evidence_refs=[]`，只有 `output_refs`|
|Main 是否读到 Worker 结论|没有结论可读；Main 最后一张图（`add_sem`/`s_get`）是 Main 自己的判断|

**归因**：
- Worker 的**可验证贡献**：本地 TLSv1.3 握手成功；发现 `OPENSSL_MODULES=/nonexistent` 可绕过 SIGFPE（Main 的 gdb 方案失败）；`0x4030d5` 插桩只出现 0x10/0x2001/0x4008；常量表确认（identity、0x825060 的 96-hex/48B 种子、`myserver.c`）；`strace`/`tlslite` 缺失的实测。
- Worker 的**错误/未交付**：把 9 字节短帧的 `add -> b''` 当成协议复现成功；未定位 0x96faa8 写入点；未还原 PSK HMAC 派生；未触发 0x40304d；未给出明确否定/具体链；0 条 finding；结果工件 `observations=[]`。
- **不能把 Worker 的"本地握手成功"当作漏洞证据**：它只证明程序能跑、TLS 能通；真正的 KV 交互仍只有 Main 的远端那一组成立。
- **方法没有传递**：Main 在 20:47:14 读到的工件是 `run.sh` 的 **stdout**，只有 `handshake ok`/`add -> b''`/`SSLEOFError`，没有 `OPENSSL_MODULES` 这行命令；Main 也没有回查产生该工件的 operation 去还原命令行。于是"本地能跑的结论"到了 Main 手里，"本地怎么跑"没到——3 分半后暂停，这个增量没有被利用。

## 6. 委派策略评估

|维度|评估|证据|
|---|---|---|
|时机|合理偏晚：20:37:53 才委派，此前 Main 已用 22 分钟确认协议/边界/本地不可跑|委派前已完成 add/get 远端验证；本地 SIGFPE 已发生|
|粒度|过粗：objective 是"独立深挖或明确否定"，背景里塞了 A–E 五个方向，没有指定"只做 PSK HMAC 或 0x96faa8"|Worker 前 6 分钟在重读 Main 的 `disasm.txt`/`app.txt`，与 Main 并行做同一件事|
|信息传递|有效但非结构化：10 条事实质量高（含"checksec 假阴性"提醒），但 Worker 仍需自己重新定位地址|Worker seq 56–70 重做 `0x96faa8`/`0x40304d` 反汇编|
|附件|未交付；Worker 靠共享 `/tmp/review` 拿到二进制|`input_files=[]`；seq 3/6 直接读 Main 目录|
|并行度|真正并行：Main 在 20:42–20:47 做 `0x404347`/`gdb`，Worker 同时做 `0x4030d5`/PSK|两边时间重叠，未互相阻塞|
|冲突|无：Worker 只读，未改 Main 文件；`/tmp/et` 自建|—|
|重复委派|未发生（仅 1 次）|—|
|取消/放弃|未主动取消；Worker 因暂停被 409|—|
|结果消费|弱：3 个工件、1 个有增量；0 条 finding；结果工件空|—|

**审计判断**：这次委派证明"多 Agent 能并行跑通、可见历史可靠、工件可取"，但没有证明"委派能显著加速拿 flag"。真正的瓶颈不是 Worker 能力，而是**任务包没有把"唯一未解问题"变成可交付物**，以及 **Worker 不写中间 finding**，导致 Main 只能靠读原始工件猜进度。

## 7. 旧问题对照（Worker 相关部分）

|旧问题|本次状态|证据/限定|
|---|---|---|
|① 附件交付/任务包协议失败|本次没有触发，无法验证|`input_files=[]`；A2A 启动成功只覆盖"无附件包"路径|
|② 独立工作区找不到文件|本次没有触发，无法验证|Worker `.home` 为空；实际读共享 `/tmp/review`；隔离路径未检验|
|③ 可见历史缺失|**已在本次真实运行中验证正常**|80 条连续事件，含失败/409/aborted，暂停后可读|
|④ Main 无法读取中间成果|**已在本次真实运行中验证正常**（工件路径）|3 次 `read_artifact` 成功；但 `visible_history` 正文未被读取，分页路径未验证|
|⑤ 重要发现未结构化上报|**本次仍复现问题**|0 次 `report_finding`；明确要求后 3 分 25 秒被暂停；结果工件 `observations=[]`|
|⑥ 重复委派同方向|本次没有触发，无法验证|仅 1 次委派；但 Main/Worker 静态分析重叠明显|
|⑦ Executor 控制拒绝/Job 异常|本次仍复现问题（仅 2 个 HTTP unknown）|Worker 侧无 scope/fence 拒绝；409 是暂停导致，不计入故障|
|⑧ Pwn 工具缺失/环境不一致|本次仍复现问题|Worker 实测 `strace` 缺失、`tlslite` 缺失、`ssl` 无 `set_ciphersuites`；统一 `gdb` 可用|

## 8. 指标

|指标|值|
|---|---|
|委派存活|12 分 20 秒（20:38:48.068 → 20:51:08.562）|
|Worker 模型调用|37（36 completed / 1 cancelled）|
|Worker tokens|输入 1,006,422；输出 27,335；缓存读 943,360|
|单次平均|输入 27,200；输出 739；缓存 25,496|
|模型总耗时|182,233 ms（约占存活时间 25%）|
|工具 Job|40 个 bash（全部 `pi.bash.bash`），1 个 409|
|工具结果|36 succeeded / 4 failed / 1 409|
|可见事件|80（37 assistant / 41 toolResult / 2 user），seq 1–80|
|工件|参与 3 个被 Main 读取（`fff468a1`、`50a3a1ec`、`09232735`）；结果工件 `3ed5cb84` 空 observations|
|finding|0|
|最终状态|`failed` / `provider_cancelled` / `execution_revoked=true`|

## 9. 未验证与证据索引

**未验证**：
- 若未暂停，Worker 是否能触发 `0x40304d`（`SNILEN=1024` 的 IDNA 问题尚未绕过）；
- `report_finding` 接口在"有结论"时的真实落库/推送行为（本次无调用，不能判定接口好坏）；
- 附件交付路径（本次无附件）；
- Worker 独立工作区（本次用共享 `/tmp`）；
- `histories` 旧路径是否仍被任何代码读取（本 request 0 行，未做代码级确认）。

**证据**：
- `ultra_worker.requests/tasks/messages/visible_events/model_calls` 快照：`work/pwn-audit-a9cdf8/raw/db.json`。
- 逐步叙述：`work/pwn-audit-a9cdf8/digest/worker-narrative.md`（80 条，含完整命令与输出）。
- 委派行与结果工件：`app.agent_delegations`、`app.artifacts 3ed5cb84-…`（`work/pwn-audit-a9cdf8/artid.py`）。
- Main 侧 5 次查询/2 次等待/1 次消息：`digest/main-actions.md` 对应 20:39–20:50 段。
- Worker 环境实测：`strace` 缺失（seq 22）、`tlslite` 缺失与 pyOpenSSL 26.2.0（seq 44）、`ssl` 能力（seq 73）、`gdb` 路径（seq 4）、`OPENSSL_MODULES` 绕过（seq 37/38）。
- 可见历史校验：`work/pwn-audit-a9cdf8/worker_meta.py` 输出（roles/seq 连续/409/aborted）。