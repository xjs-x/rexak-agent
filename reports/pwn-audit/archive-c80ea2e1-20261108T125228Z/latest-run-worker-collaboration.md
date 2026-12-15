# 最新真实 Pwn Run：Main / Pi Worker 协作专项取证

审计日期：2026-11-08；本文时间统一为北京时间 UTC+8，精确原始 UTC 时间保留在证据快照。严格只读：仅查询本题 PostgreSQL（`default_transaction_read_only=on`）、本题 checkpoint/CAS、Kali SQLite（`mode=ro`）、已有 Job 文件、部署记录及只读 health/capabilities。没有连接题目服务、运行附件/Exploit、调用模型、安装/构建/重启、修改源码/Prompt/数据库/配置或 commit/push。仅新增报告与 `work/latest-run-audit-*` 离线证据副本。

- Run：`c80ea2e1-055e-489f-9a8a-2f40a4b56d8d`；Session：`ea11502f-c3fb-429b-82d0-ada49b95316f`；LangGraph thread：`session-8b7520bf284c4cbd9c1618ead00a2802`。
- 最新 Run 列表只读取最近 6 条身份元数据用于定位，随后全部详细查询限定本 Run/Session/Delegation；没有重审旧题日志。最新两次提示词相同，前一次 paused 不纳入本报告。
- 题目：附件标签 pwn5复测，二进制 `easytl`；原文题目描述“一个正常的服务器，快来试试吧。”，无更权威的平台题名。虽然提示词写 Web CTF，ELF 附件、TLS 自定义协议和实际研究共同确定本次属于 Pwn。
- 创建：`18:44:12.629`；最终更新：`18:57:32.327`；墙钟 **799.698 秒（13 分 19.698 秒）**。Runner acquired 18:44:13.131，组装激活 18:44:15.306；墙钟按 Run 创建至终态更新，不能累加 Worker 并发时长。
- 最终状态：`completed`，`completion_reason=model_finished`，`stop_reason=NULL`；表示模型自然交付最终回答，**不表示攻破题目**。最终回答工件 `38eed149-9aa3-5c13-8279-7f8b4058c5ad`，对应 model_call `44c96475-25dd-4e19-8e45-8dcc4c9e0b45`，原始回复归档 `9cf245bc-7f56-4da3-96cb-3ecf75b693ff`。
- 没有取得真实 Flag。`flag{test}` 是测试脚本主动 add 后 get 的回显；没有平台提交/成功验证证据。`app.findings` 本 Session 为 0，不能将普通协议回显升级为漏洞或 Flag。

证据分级：**事实**指现存台账/消息/输出；**Agent 判断**指当时普通可见文字或工具参数；**审计推断**指基于上述材料的解释，不能冒充动态验证或供应商隐藏推理。原始模型回复部分含 think 标签；本报告不恢复或引用其中推理正文，技术判断优先使用普通可见回复、实际调用参数与执行输出。


## 核心结论

新版Ultra本次已经**真实启动Worker、持续保存可见历史、把进度和工件索引提供给Main，并消费一条Main→Worker补充消息**。这些不是仅凭表/源码推断。但没有证据形成Worker→Main技术成果闭环：Main没有历史分页、没有read_artifact，Worker没有report_finding，且Worker在形成最终技术总结前认证失败。**能看见进度与实际利用研究成果是两回事。** 本次不能证实Worker带来有效解题时间收益或新攻击方向。

## 1. 唯一Worker的完整任务身份

- Delegation / request_id：`c1701699-1388-56b0-99f7-8953789de79b`。
- Worker：`1f76abfc-5b35-458a-af81-bd0a4ebea500`；A2A task：`65eaa5f4-5ff1-4e06-a76c-b3aef92d5389`；context：`5f5f0d4f-e422-5338-afd0-fab599a28d0f`。
- 委派18:45:01.101；首个模型开始18:45:01.303；首个可见assistant18:45:03.315附近；首个Executor Job 18:45:10.912创建。Worker任务终态18:51:27.875，控制端18:51:29.789刷新failed。接受至远端终态约386.574秒；不是把模型duration_ms=142731当全部墙钟。
- 终态failed / TASK_STATE_FAILED；summary provider_authentication_error；cancel_requested=false。18次模型调用中17次完成，第18次失败；24次bash实际运行，无未派发bash意图缺口。
- 最终结果Artifact `d05a1ebc-9194-5c52-a47b-717925264451`，含失败摘要与部分输出引用，output_refs_truncated=true；没有完成要求中的notes.md或正常技术总结。该结果被控制端保存，不代表Main读取了正文。

委派任务原文：

```text
逆向分析 /tmp/pwn5/extract/easytl（静态链接 OpenSSL、stripped、无 PIE、无 canary、NX）这个 CTF pwn 二进制，找出：1) main 流程与启动方式（argv/端口/证书文件读取）；2) 应用层自定义协议与逻辑（收发包格式、校验点）；3) 明确的内存破坏漏洞（栈/堆溢出、格式化字符串、越界读写等）及其可控长度、可控偏移、可到达路径；4) 可用的 ROP gadget 与系统调用/execve 链思路（静态链接通常有 syscall gadget），以及漏洞触发所需的协议交互序列。把结论写成 /tmp/pwn5/notes.md 并给出关键函数地址。
```

完成条件原文：

|序号|条件|
|---|---|
|1|给出漏洞类型与精确触发条件（字节级格式）|
|2|给出可利用原语与建议利用链（含 gadget 地址）|
|3|给出本地复现/调试方法|


背景文字描述附件解压路径、证书主题、HTTP回error及工具可用性；`context_refs=[]`、`attachment_ids=[]`、`input_files=[]`。Main给的是`/tmp/pwn5/extract/easytl`，实际这是目录；最终二进制是其内的`easytl`文件。没有正式交付附件或工件证据引用，不能将“读到了同机/tmp”当作新版跨Worker附件协议已通过。

Main初始任务把“无canary”作为背景事实，后续主线程发现canary但首条补充没有明确修正这一点。任务同时要求启动/协议/所有漏洞/gadget/完整交互，范围接近整题研究；有明确对象和完成条件，但并非完全独立的小子问题。Main并未因此停工，持续做动态与随后大量静态分析。

## 2. Worker可见研究轨迹

下列sequence均为本委派`ultra_worker.visible_events`顺序，不是供应商隐藏推理。每条bash的Operation/Job/完整输出Artifact见附录。

|时间 / sequence|实际行为与中间成果|Main接收/影响|
|---|---|---|
|18:45:03–34 / 2–6|两次初探把目录当ELF，file/checksec/readelf报错；ls确认多一层easytl；也看到旧/tmp/pwn5/easytl目录|Main第一次query收到聚合Operation与工件ID，没有正文；没有证据其获知路径纠正细节|
|18:45:36–18:46:22 / 7–12|checksec/readelf、证书及strings；checksec Job以-15结束，另有后续readelf成功|Main第二次query索引里failed Operation真实可见，但未read_artifact诊断|
|18:46:26–50 / 13–16|广范围反汇编、字符串引用；dump过长产生预览截断；随后Python扫描rodata与全二进制objdump写/tmp/pwn5/dis.txt|有中间工件与本机文件，Main没读取Worker工件|
|18:47:00–36 / 17–21|rodata0x825038与三段hex已出现；grep得0x402e29/0x402e5e引用；dis.txt共1,094,329行|比Main18:56:54注意三段hex早约9分54秒，但只证明发现时间领先，**不证明时间收益**。没有上报，也没有Main接收|
|18:47:38–18:48:29 / 22–29|重新定位入口、dump0x402d55..0x403600与main；保存TLS相关比较/回调线索|Main当时已独立定位main与dispatcher；未读取这里的TLS线索|
|18:48:28.628 / message31f10fca…；sequence29|Main发来分发器与add布局，要求集中剩余handler和三个变换函数；delivery_status=consumed|这是**Main→Worker**明确有效闭环，不是Worker成果返回Main|
|18:48:32–18:49:11 / 30–35|Worker普通可见回复“Main已确认分发器，我聚焦剩余handler与三个变换函数”；继续读helper、add、加密与get/update|可证明补充改变Worker目标；同时Main仍在读高度相同handler，重叠未完全消除|
|18:49:30–18:50:31 / 36–41|dump PLT/常量、MD5/变换函数、delete|有输出、无结构化阶段结论；Main自身同时读MD5与handler|
|18:51:16–26 / 42–43|标准库hashlib检查常见字符串/文件内容MD5，不命中C1/C2，Artifact a90830e9…|Main先前18:51:00已做类似常见MD5测试；没有证据将Worker结果用于下一步|
|18:51:27 / 44|assistant content=[]、stopReason=error；第18次模型authentication failed|失败前44条历史仍保留。不是可见历史缺失；也不是成功总结遗失|

工件统计：该Worker工具来源共72份CAS工件（24份聚合bash结果、24份stdout、24份stderr），另有1份终态结果工件；不把引用清单长度当工件总数。

生成文件：确认`/tmp/pwn5/dis.txt`（Job1148acfa…，输出1,094,329行）；其他为工具输出工件。未见写notes.md命令或完成回执，不能把目标路径算成已交付产物。没有Worker Exploit、远端连接或gadget链成果。

## 3. visible_events真实验收

|检查点|本题证据与判定|
|---|---|
|持续保存|44条，sequence1–44连续无缺号，created_at非递减；最后失败assistant也在。不是仅有终态histories|
|角色覆盖|user2、assistant18、toolResult24；包含普通assistant文字（sequence2、30）和完整工具名/参数/结果状态/来源引用|
|顺序正确|逐序验证每个toolCall先于对应toolResult，24个调用ID可配对；9个content超长限幅，但顺序没有异常|
|摘要完整性|直接读取数据库原始message，按canonical JSON重算44个sha256全部相同；避免对脱敏副本误验|
|失败保留|本题真实failed后仍有44条；histories表0条符合旧续接仅成功保存的区别；取消/进程硬中断**本题未触发**|
|限长与缺口|9条toolResult.content是truncated预览（seq15/17/26/28/31/33/35/39/41）；底层对应stdout Artifact仍完整，Executor dropped_bytes=0，不应说底层输出丢失|
|脱敏边界|命令/结果中可能含题目私钥片段；现有history.ts主要去HTTP/API凭据，不能认为所有敏感材料都被覆盖。本报告与审计副本不复述其内容；不因此判定攻击信息全部缺失|
|Main按Session/Delegation读取|本题两次get返回visible_history.available=true，证明所属委派历史存在可提供；本次没有history_cursor请求，**真实分页返回正文路径未验证**，不调用额外查询工具补测|

实现位置：`worker/src/pi-runtime.ts:116`（message_end保存）、`history.ts:37`（可见投影）、`store.ts:125`（写入）、`store.ts:137`（按Session读）、`src/agent_workbench/domain/worker_progress.py:50`（历史存在索引）、`:55`（分页查询）。源码解释数据语义，不能代替上述真实写入证据。

## 4. get_delegated_task逐次消费核对

本次只有以下两次，均未传history_cursor；只传history_limit不会进入历史分页分支（worker_progress.py:50）。

|查询时间 / event seq / ToolCall|当时状态与返回|Main后续行为与归因|
|---|---|---|
|18:45:14.710 / 108 / call_6d960b84aa0f402094b00704|working，elapsed13；recent_operation88c9f433-f733-4738-b334-bf12510fa0a2 succeeded；Artifact daa474c4-a594-58e6-b4b7-858d8b344102；history available=true,next_cursor=0,has_more=true；limit5|Main继续查本地参数/工具；无read_artifact、无cursor；仅能证明索引已提供，无法证明结果改变技术决策|
|18:46:21.986 / 247 / call_02dbd9b7eac64d439154973d|working，elapsed80；5个operation：eaa333ca… running，b90e8704…/218e9a71…/a58a7f54… succeeded，15b2eea1… failed；5个artifact与history available同上；limit6|Main继续独立反汇编main并调整1443；仍无正文消费或下一页。该查询早于Worker重要TLS/RODATA线索，后续再无主动query|

第二次返回的5个完整Artifact ID：`44ec3f07-53ac-5b5a-9a95-3e8d670f47cc`、`4dfc801e-bf7a-52d8-999c-1073a2153f5c`、`9c3256b5-294b-5322-bf80-7d9e6c87727a`、`c2e22faa-609f-556e-bc72-99558027af80`、`be70f404-ff93-5169-8b80-1847190b1f28`。最新操作只是持久化tool名称/状态索引，不是分析结论摘要。

没有Main read_artifact、read_evidence或历史分页ToolCall，delegation_evidence_reads为0。模型消息中出现自动投影的工件ID，不计作正文已读。Worker失败被控制端刷新保存终态结果，不等于Main通过read_artifact获得24次研究的内容。

## 5. report_finding与成果归因

本题Worker24个工具调用全部bash；visible_events没有report_finding的调用/错误；`app.delegation_collaboration`仅1条direction=message（Main→Worker），没有finding。Main middleware没有可注入的成功finding。因此既不能说finding接口坏了，也不能说它真实端到端验证正常。

普通可见消息没有形成完整漏洞结论，但Worker已有值得阶段性共享的事实：RODATA出现地址、TLS相关引用、路径纠正、保护输出、hash候选阴性结果。这些**可作为未验证候选/研究进展**，不必等“已确认漏洞”；本题没有上报该类进展的证据。认证失败发生在最后一轮，不能解释之前几分钟为何都没有阶段上报。

|成果|Worker发现→保存|Main接收→行动|归因|
|---|---|---|---|
|目录少一层纠正|seq3/4反证、seq5/6确认|进度只给ID，Main已用正确cwd|已产生但未证实Main获取；不能说Worker纠正了Main|
|RODATA与TLS引用|seq17/21/26；Artifacts6710ba20…/71481a06…/68bdc57b…|无read/cursor/finding；Main晚期另查RODATA|已产生但未被Main获取；存在先发信息优势，未转化为收益|
|dispatcher/add映射|Main先独立得到，经消息31f10fca…交给Worker|seq29收到，seq30可见回复聚焦|有直接证据的共享，但方向为Main→Worker|
|剩余handler/MD5|seq31–43的工具输出保存|Main自己同步分析，没有读取证据|时间相关/重叠研究，不能把Main结论归功Worker|
|最终失败结果|d05a1ebc…有部分输出引用，summary认证错误|控制端failed状态可用；无Main读正文|状态共享成立，技术成果消费未闭合|

## 6. 委派粒度、重复与等待

- 委派发生在确认附件为大体积stripped二进制、本地启动未明时，Main仍有动态路线可做，**没有“无事可做才委派”证据**。仅1个Worker，不存在多个Worker重复同向委派，也没有取消有价值Worker的行为。
- 对象/完成条件明确，但要求覆盖main、协议、所有漏洞、gadget和整条交互，接近完整解题任务。Main在动态受阻后转向同一静态研究，导致与Worker重叠。
- 可证实重叠：main0x40445a Main18:46:21–23、Worker18:48:21–29；handler0x4036f1 Main18:47:45/18:48:16、Worker18:48:42–51；其余handler Main18:48:54–18:49:25、Worker18:49:03–11；MD5/常量 Main18:50:58–18:51:00、Worker18:49:59–18:51:26。具体Job附录可查。独立复核可有价值，**没有证据把重叠时间全部扣作浪费**。
- 首条补充在18:48:28缩小Worker重点，Worker明确响应；它减少重复的意图可证，但Main随后仍读相同函数，因此不能说重复已消除。第二条补充发于Worker终态后，失败，不归因Worker不服从。
- 无wait_delegated_task；两个进度query之间Main持续运行。只有普通Job等待/轮询，不存在已证实长时间等Worker。无法可靠量化无效等待秒数，报告记未知。
- Worker增加了18次模型调用和24个实际Job；尚无可归因的新增利用原语或有效时间收益。这个Run不足以比较新版相对旧版效果，也不能因题目难度/环境不同给版本升级做因果归因。

## 7. 旧工程问题在本Run的对照

只读旧报告相关结论，不重查旧Run日志；状态严格使用指定四类。

|旧问题|本次状态|本题证据与限定|
|---|---|---|
|Worker附件交付/任务包协议失败|本次没有触发，无法验证|真实Worker无附件ID/input_files；A2A启动成功仅证明无附件包，不证明严格ZIP交付已修复|
|独立工作区找不到文件|本次没有触发，无法验证|Worker实际读取共享/tmp；目录误当文件复现且恢复，但不是隔离附件路径测试|
|Worker可见历史缺失|已在本次真实运行中验证正常|44条连续真实事件，failed后保留；取消/硬中断另属未触发|
|Main无法读取中间成果|证据不足|进度/工件ID/历史存在索引实际提供正常；Main未调用read/cursor，无法验证正文消费路径；不能判工具坏|
|重要发现未结构化上报|本次仍复现问题|有阶段性事实输出而0次report_finding；不等于已确认漏洞被隐瞒，也不等于接口故障|
|重复委派同方向|本次没有触发，无法验证|仅1次委派；Main/Worker静态研究重叠单独记录|
|Executor控制拒绝/Job异常|本次仍复现问题|没有stale_control/授权拒绝，但有HTTP unknown和2个-15 Job；后者强关联模型宽泛pkill，不能归成控制fence旧缺陷复现|
|Pwn工具缺失/环境不一致|本次仍复现问题|checksec/GDB统一入口正常，旧PATH缺失未复现；strace/ltrace仍无，本地目标SIGFPE。是此项部分问题，不是旧GDB缺失复现|

参考：`environment-capability.md`结论/三题表，`worker-collaboration-trace.md`§1，`report-finding-audit.md`调用链与历史结论，`p0-engineering-fixes.md`P0-1/2/3，`worker-progress-query-implementation.md`默认索引/显式cursor规则，`ultra-unified-toolchain.md`与随后`final-deployment-acceptance.md`生产更新。不能将这次未报错等同缺陷全局消除。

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


## 附录：Worker全部24次bash及对应输出

命令过长处为预览，全文在visible_events的toolCall参数/Job spec中；本表不抄录私钥内容。

|Assistant seq|保存时间|ToolCall ID|命令预览|Operation ID|Job ID|stdout Artifact|
|---|---|---|---|---|---|---|
|2|18:45:03.316|call_40d4e7a92efc414590c47490|ls -la /tmp/pwn5/extract/ 2>/dev/null; echo "---"; file /tmp/pwn5/extract/easytl; echo "---"; ls -la /tmp/pwn5/|d4dac225-d1f2-4bb7-9956-4fa8f9ea9a48|8a38a760-f0ff-4088-81fa-04a5d7863fb5|bbb2f77e-c33d-5091-aafe-5dc97d6b1ad2|
|2|18:45:03.316|call_8498727ba21040e68268e702|cd /tmp/pwn5/extract && checksec --file=easytl 2>/dev/null \|\| (readelf -h easytl \| head -20)|1b38adfe-965f-4135-bc3b-fe293f1c144d|86a0b1f6-806c-4a7c-add4-b1a3b8240fdf|1b6307ff-12cd-5e8e-a403-712db6d5e35b|
|5|18:45:25.269|call_6936ef936b474b279f1b38a5|ls -la /tmp/pwn5/extract/easytl/ /tmp/pwn5/easytl/; echo "==="; file /tmp/pwn5/extract/easytl/* /tmp/pwn5/easytl/* 2>/dev/null|84e5d0bd-bdc2-4b7b-8e4c-a1e615c41b89|41e3ccdb-ec89-4ccd-8b2c-d323fbb6b182|7cac1d0b-1ff7-5d9e-b802-b64bc3947954|
|7|18:45:36.270|call_a4561f97cb6e4e5da8b4b159|cd /tmp/pwn5/extract/easytl && checksec --file=easytl; echo "==="; readelf -hlS easytl \| head -60|19cc8c3b-b0b0-4455-9527-e4f85cb1eba8|81422a4d-db4c-47ba-a584-eec70f84d8e8|b356388f-493f-5aa0-ae62-b2d616f3a1cb|
|7|18:45:36.270|call_25cc52b8e7cc4ee79e8d94fd|读取题目key/crt头部（内容省略）并查看证书主题/日期|ebe40696-42d3-4670-be04-023682471082|73c9842d-14e6-440b-9623-1e2711df9116|8e891e45-dfef-5478-8fec-5c45d517f5d9|
|10|18:46:02.270|call_a7536794f78b4b6aa270af97|cd /tmp/pwn5/extract/easytl && readelf -hlS easytl 2>&1 \| head -80|fceb2040-8e7d-4580-a2d9-7b5aeea293bd|2d34f6f4-285d-4c9b-b6c3-943dc2690de9|30bb5aad-cad4-5558-8880-d016017dfc33|
|10|18:46:02.270|call_aea6702ef38745b798275fac|cd /tmp/pwn5/extract/easytl && strings -a -n 5 easytl \| grep -n -iE "key exp\|secret\|error\|verify\|listen\|bind\|accept\|port\|argv\|usage\|Usage\|SSL_\|handshake" \| head -60|41d103a9-0b47-4575-b25c-da89716c52d9|3759ef09-0262-4b18-bac3-0957d34a7a6c|329dd884-bb2c-506c-ae8f-b4f43e5c9be7|
|13|18:46:26.711|call_289476a582e6427091737c40|cd /tmp/pwn5/extract/easytl && strings -a -t x -n 4 easytl \| grep -E "key exp\|secret\|%s error\|Verify error\|server.key\|\.crt\|hello\|Hi\|world" \| head -40|68b585aa-d3e9-4b31-b504-d82569f3ffc7|760d1d27-f1af-41ac-a2f9-1ae81901322f|16a24e81-6d4a-5cde-bc1b-8e823d7bb31d|
|13|18:46:26.711|call_7666772707f14413911dbca9|cd /tmp/pwn5/extract/easytl && objdump -d --start-address=0x402000 --stop-address=0x403400 easytl \| head -200|5c93493a-e0f7-45f5-b19f-57aeb323d232|529c52f2-dbe9-43be-b171-f3023b6d2510|8d8f0ac5-4725-5d95-ae59-d7c33a64db13|
|16|18:46:50.648|call_5bc8a23631d146d3b701b1fc|cd /tmp/pwn5/extract/easytl && python3 - <<'EOF' ; data=open('easytl','rb').read() ; base_off=0x425000; vbase=0x825000 ; seg=data[base_off:0x425000+0x2200] ; # print printable runs ; import re ; for m in re.finditer(rb'[ -~]{4,}', seg): ;     print(hex(vbase+m.start()), m.group().decode()) ; EOF|d2df378e-e71a-48fa-bda3-2153acb90c93|7cde401d-b09a-4317-84f2-33274782d4b9|6710ba20-e14d-510c-ae55-46da65d0c324|
|16|18:46:50.648|call_3293432e603047d1a8d37837|cd /tmp/pwn5/extract/easytl && objdump -d easytl > /tmp/pwn5/dis.txt 2>&1; wc -l /tmp/pwn5/dis.txt|7fc992c2-8902-41e6-b9e4-0e987d1ae610|1148acfa-91e1-4311-9c69-6919b2b237f3|d2f19058-0608-54ea-85ef-d3762cfcd7c7|
|19|18:47:17.299|call_f7e12f080d6740e69cf44bb7|cd /tmp/pwn5 && grep -n "0x8250\(c1\\|cc\\|dc\\|f3\\|fe\)" dis.txt \| head -40|6163cf5d-a5f5-48f3-8ec7-8f87ef343226|590904d8-62c1-44c3-a810-10c6476a200e|379a8b56-776a-5436-895c-10f9dfa83ba8|
|19|18:47:17.299|call_73398fd3c2674e9c8e53a221|cd /tmp/pwn5 && grep -n "0x825038\\|0x825060" dis.txt \| head|ad33ed2a-745a-4625-9b33-07e6573bff80|93a52276-c702-469c-8d24-29c83b1bcafb|71481a06-9b1d-52a8-b19e-3b7febd380bd|
|22|18:47:38.307|call_8647b6277fa542afaecf2aa9|cd /tmp/pwn5 && sed -n '/^0000000000402c30/,/^0000000000402d/p' dis.txt \| head -60|28e9ca71-d31a-4eb6-b9a1-5b81beb01b7f|9d71ebda-a81a-45a0-bb2a-96de98f4bfba|26a3fd1a-a35f-5918-9e5f-db892396ab03|
|22|18:47:38.307|call_b4f96e44294e45c39db8b80d|cd /tmp/pwn5 && awk '/^0000000000402b\|^0000000000402a/{p=0} /^  402[a-f][0-9a-f][0-9a-f]:/{print}' dis.txt \| tail -0; objdump -d --start-address=0x402c00 --stop-address=0x402e00 /tmp/pwn5/extract/easytl/easytl \| head -120|f839ea3d-6c25-4210-ac9a-209780b66b6d|8718d9fa-3334-406c-a6c1-9fe1721f44de|f0b25619-4833-546e-ac16-42a391a35511|
|25|18:48:02.135|call_624f9541e8e84619a155ebb6|cd /tmp/pwn5 && objdump -d --start-address=0x402d55 --stop-address=0x403600 extract/easytl/easytl \| sed -n '1,400p'|7b8dcf15-ceaf-4de7-ba5b-0eb32a7a5b84|ba68e568-ec46-495e-bfd4-4cd161dfce25|68bdc57b-01dd-5c2b-a99c-6c6a4c81f255|
|27|18:48:21.295|call_1d9d6de0c53943b1a260d23c|cd /tmp/pwn5 && objdump -d --start-address=0x40445a --stop-address=0x404700 extract/easytl/easytl \| sed -n '1,300p'|707cb729-e702-4851-848e-14cf2fe79973|11ea8cfd-3427-4868-91b6-25c571c4a902|d2d34d24-4d27-5e9a-a96f-74c5c904786e|
|30|18:48:32.245|call_c66b8933382f48da8b08d76f|cd /tmp/pwn5 && objdump -d --start-address=0x4033ab --stop-address=0x4036f5 extract/easytl/easytl \| sed -n '5,400p'|3881018f-5b88-423d-b293-facbe713f464|09123052-a8a8-4d47-b0b4-487377023204|bce420ee-aed7-53dc-9cc4-43c60417edb1|
|32|18:48:42.306|call_95dc64828e294ad89dc27675|cd /tmp/pwn5 && objdump -d --start-address=0x4036f1 --stop-address=0x403b3f extract/easytl/easytl \| sed -n '5,999p'|1f8fc1e3-1335-407d-8aec-4b51899cdd4e|411b3fca-ab85-4cf2-9788-18f4d460fcb1|b9fbdbf3-466c-58a2-b1cc-e79ddcc14eaa|
|34|18:49:03.034|call_202f17c6921a4960a0776090|cd /tmp/pwn5 && objdump -d --start-address=0x403b3f --stop-address=0x404190 extract/easytl/easytl \| sed -n '5,999p'|ce93adc7-de54-4c2d-9968-83bc3c475b6b|9fc3badd-c7d8-4cbb-b049-0b372a9a4530|677ac898-35da-51e4-ac59-068211b56fd1|
|36|18:49:30.153|call_f2b6b235dec94c208f359bf2|cd /tmp/pwn5 && objdump -d --start-address=0x401020 --stop-address=0x401210 extract/easytl/easytl \| sed -n '5,200p'; echo "=== consts ==="; python3 - <<'EOF' ; d=open('/tmp/pwn5/extract/easytl/easytl','rb').read() ; v=0x8250f0 ; seg=d[v-0x400000:v-0x400000+0x60] ; print(seg.hex()) ; for i in range(0,0x60,16): ;     print(hex(v+i), seg[i:i|76c711ea-27b3-4bf5-9de9-9c3b85f20a44|56b770d2-c0db-484a-94c7-13528cedc403|3e0545de-7afe-5d2a-ac0e-ec0ef270cecd|
|38|18:49:59.405|call_6aaf77cb200b4189a5828f31|cd /tmp/pwn5 && for a in 4e9f90:4e9fe0 4e9bf0:4e9cb0 4e9e00:4e9ea0 45b730:45b7a0 45dac0:45db40; do s=${a%%:*}; e=${a##*:}; echo "=== $s ==="; objdump -d --start-address=0x$s --stop-address=0x$e extract/easytl/easytl \| sed -n '8,80p'; done|3f76095c-7d53-4fad-8351-122745b6fe8f|a0852cb8-dbc1-4b8f-9b9d-85c4bbd15151|11e292b3-520c-5e9a-9ea0-99a165e425d0|
|40|18:50:21.913|call_21d5004a00814021a69d11c9|cd /tmp/pwn5 && objdump -d --start-address=0x40418f --stop-address=0x40445a extract/easytl/easytl \| sed -n '5,300p'|9da27bc8-3e1e-4fb6-b05a-50f2ab0a7daa|f59bd87a-3b48-4bf2-b0c9-6a5fdec3c805|fda76991-f98b-5c4a-b3ab-95b82ecfb447|
|42|18:51:16.934|call_01c4139b5e8a458e9724999c|cd /tmp/pwn5/extract/easytl && python3 - <<'EOF' ; import hashlib ; t1=b"1401518dc5d7641ccd41593a5d812410" ; t2=b"c8ad2a35c51b87a466e22bc337696f0807ff73500ee154ee71bee86d0b6bc358422a0e90fca2ac1be5929a7be06fd428" ; c1=bytes.fromhex("66558c3de56c1d3eddb3e8c3ec59e6d1") ; c2=bytes.fromhex("66448c3de56c4d3e11b3e8c4ec59e6d1") ; cands={} ; cands|692976f0-8412-40fb-bc46-34e5e7750a51|ca3f91f4-186a-4053-a1fd-9fe997ed6cfb|a90830e9-cb69-5981-9d87-e46e46d9e41b|
