# 最新真实 Pwn Run：攻击路径与技术决策取证

审计日期：2026-11-08；本文时间统一为北京时间 UTC+8，精确原始 UTC 时间保留在证据快照。严格只读：仅查询本题 PostgreSQL（`default_transaction_read_only=on`）、本题 checkpoint/CAS、Kali SQLite（`mode=ro`）、已有 Job 文件、部署记录及只读 health/capabilities。没有连接题目服务、运行附件/Exploit、调用模型、安装/构建/重启、修改源码/Prompt/数据库/配置或 commit/push。仅新增报告与 `work/latest-run-audit-*` 离线证据副本。

- Run：`c80ea2e1-055e-489f-9a8a-2f40a4b56d8d`；Session：`ea11502f-c3fb-429b-82d0-ada49b95316f`；LangGraph thread：`session-8b7520bf284c4cbd9c1618ead00a2802`。
- 最新 Run 列表只读取最近 6 条身份元数据用于定位，随后全部详细查询限定本 Run/Session/Delegation；没有重审旧题日志。最新两次提示词相同，前一次 paused 不纳入本报告。
- 题目：附件标签 pwn5复测，二进制 `easytl`；原文题目描述“一个正常的服务器，快来试试吧。”，无更权威的平台题名。虽然提示词写 Web CTF，ELF 附件、TLS 自定义协议和实际研究共同确定本次属于 Pwn。
- 创建：`18:44:12.629`；最终更新：`18:57:32.327`；墙钟 **799.698 秒（13 分 19.698 秒）**。Runner acquired 18:44:13.131，组装激活 18:44:15.306；墙钟按 Run 创建至终态更新，不能累加 Worker 并发时长。
- 最终状态：`completed`，`completion_reason=model_finished`，`stop_reason=NULL`；表示模型自然交付最终回答，**不表示攻破题目**。最终回答工件 `38eed149-9aa3-5c13-8279-7f8b4058c5ad`，对应 model_call `44c96475-25dd-4e19-8e45-8dcc4c9e0b45`，原始回复归档 `9cf245bc-7f56-4da3-96cb-3ecf75b693ff`。
- 没有取得真实 Flag。`flag{test}` 是测试脚本主动 add 后 get 的回显；没有平台提交/成功验证证据。`app.findings` 本 Session 为 0，不能将普通协议回显升级为漏洞或 Flag。

证据分级：**事实**指现存台账/消息/输出；**Agent 判断**指当时普通可见文字或工具参数；**审计推断**指基于上述材料的解释，不能冒充动态验证或供应商隐藏推理。原始模型回复部分含 think 标签；本报告不恢复或引用其中推理正文，技术判断优先使用普通可见回复、实际调用参数与执行输出。


## 核心结论

本次取得的是 **TLS 自定义节点存取协议的可重复交互**，没有已证实的信息泄漏、任意地址读写、控制流劫持或完整 Exploit。Main 在修正文件路径、输入键与分帧假设后确实读回了自己写入的 `AAAA` / `flag{test}`。但最终“全部分支已完整逐指令审计”“唯一障碍是 MD5 预映像”的表述超出证据。

最重要的技术缺口不是缺少裸 GDB：本地目标虽然因 SIGFPE 无法复现，已有 GDB 可用；协议验证脚本还存在阴性结果含混、update 返回旧数据、非法命令自毁连接等问题。加密函数名称和 TLS 初始化回调有未闭合的证据链，不能把未找到漏洞归结为已证明密码学不可达。

## 1. 按时间还原 Main 实际路径

|北京时间|当时证据 / 可见判断|实际执行与结果|下一步与审计界限|
|---|---|---|---|
|18:44:18–30|任务写 Web，附件 zip|materialize fd9cea76… 成功；http_request unknown，随后 get_job；f7972d39… 解压得到 ELF/key/crt|按附件切换 Pwn，未盲目重交 unknown HTTP|
|18:44:35–48|file: x86-64 LSB、static、stripped；checksec: No PIE/NX/Partial RELRO/No canary found|9fcfa0ed…；4bcd0e77… curl 成功 TLS1.3 后 HTTP 不适配。证书主题 QWB2026/qiangwangbei.com|识别 TLS 自定义服务合理；证书主题相同不能证明远端二进制一致；No canary 是工具启发式输出，之后被反汇编反证|
|18:44:49–18:46:45|Main 认为可能需端口参数，后台输出空被误读为单参数不崩溃|无参数/8443/127.0.0.1 8443 尝试均见 SIGFPE或无监听；英文 grep/awk 因中文工具输出失效；pkill -f 误杀 shell|Main 可见更正单参数猜想；这段约两分钟未产生可用本地服务。不能据空日志认定启动成功|
|18:45:01|本地动态未明，静态大文件可并行研究|委派 c1701699…，Main 继续分析启动与入口|分工初衷合理；后续 Main 也深入同一静态函数，产生重叠|
|18:46:09–23|入口0x402c30，lea/mov 定位 main0x40445a|84b62b51…/9349adf7…/e59f5e7b… 已有 objdump；硬编码0x5a3即1443|正确否定 argv 端口假设；这是静态证据，不等于本地监听成功|
|18:46:42–18:47:17|按1443仍无监听；GDB捕获高地址 SIGFPE/div|d7d963a5…/93a5e6c7…：PC=0x7ffff776e357、外部库映射|转远端协议+静态研究；“精确为ld.so初始化/glibc不匹配”仍是 Agent 解释，输出滤掉大部分映射，没有独立根因验证|
|18:47:17–18:48:28|dispatcher0x404347，读取辅助0x4034de，六个魔数|246c56bf…/ab768594…/ece9d340… 反汇编；298b839e… 7次测试输出：六合法码 TIMEOUT、非法码 error<TIMEOUT>|支持分发器与等待参数；TIMEOUT 不证明对应 handler 功能正确。Main 消息31f10fca…向 Worker 发送已得映射|
|18:48:35–18:49:25|研究0x40342c一次read、逐字节read、节点布局与危险调用|f174670b…/1ed5f052…/4895fb81…/03d17b76…/ccfaf320… 分别反汇编；2e616965… 路径错导致只有标题|读入长度与缓冲区需逐调用判断；脚本没有返回摘要不应算分析完成|
|18:49:55–18:51:00|两个比较常量、节点摘要假设|471bf111… RODATA；08d40dbb… 首次add/get使用全零键，无回显；b0dc2de1… MD5_Final式写入；4a9186b6… 常见字符串MD5无命中|未命中有限候选只否定该候选集合；不能证明必须穷举128bit预映像|
|18:51:33–18:52:24|Main可见确认节点前16B为MD5；Worker已认证失败|给Worker第二次补充失败；7c076ffd… patchelf无interp，禁用hwcaps仍SIGFPE；模型压缩摘要记录canary修正|没有新本地调试平台；没有将失败Worker部分研究回收|
|18:53:14–33|验证预置键、add是否活、MD5(data)键|19f75507…：add后非法命令回error；C1/C2空；MD5(AAAA)键回AAAA，全零键空；q1/q2空|**正常节点存取成立**；不是任意地址读写或漏洞原语。Main 18:53:59称“完整读写原语”应限定为应用正常功能|
|18:54:00–18:55:00|核对门控比较操作数、加密包装器、update序列|194ec49b… 表明memcmp(node,C1,16)；拟议run_script缺language未执行；770ae5f6…/e9b0c9ce…/e069734c…/b9c33a88… 更多汇编|门控比较摘要基址有直接静态证据；误称CBC、分支穷尽性没有充分支撑|
|18:55:12–18|复验同写分帧、跨连接、update/delete|d7c6015f…：单次add+get空；跨连接空；update后新键测试却收到旧值hello；delete后EOF|结果含混，支持协议时序未完全控制；不能宣布update完整成功或服务器一定每连接fork|
|18:55:47–18:56:15|查delete摘链与UAF/重复释放|5ba166ec… 静态输出；8c71f10d… 在add Y时SSL EOF，实验提前异常|脚本alive()自己发非法码会触发已知错误退出；这次失败不能归因为UAF成立/不存在|
|18:56:30–18:57:17|重查读函数、RODATA三段hex；猜预置节点键|a48a0427…/7d685a72…/c591f587…；b0e7fae9… 8种候选键均空，最后add/get flag{test}回10字节|有限查键失败，不能排除TLS初始化/回调或其他状态路径。普通数据回显不是Flag|
|18:57:32|模型交付“未获取Flag、卡在密码学门控”|最终回答artifact38eed149…，Run model_finished|停止原因是自然完成；没有费用/总时长硬截止记录；不推测模型内部预算或供应商隐藏思考|

## 2. 关键技术判断复核

### 2.1 架构、保护与本地崩溃

**事实 → 判断 → 执行 → 结果 → 决策：** `file/checksec` 输出static/No canary → Main 将无canary写入初始委派 → 后续handler汇编出现 `%fs:0x28` 的保存/检查及异常分支 → 压缩摘要和最终回答改为存在canary → 没有实际构造/执行绕过链。

No PIE（ET_EXEC）与NX、Partial RELRO有工具/ELF证据；这些不等于进程ASLR关闭。没有本题远端ASLR、libc/heap基址泄漏或canary值证据。初始保护结论偏信checksec，后续修正正确；“触发栈溢出也必被canary终止”仍需具体数据与执行验证，不能由静态保护直接作绝对结论。

GDB已捕获div指令与寄存器，证明调试工具有效。文件无PT_INTERP/动态段与运行时加载libcrypto/legacy.so并不逻辑矛盾：静态程序仍可能动态加载模块。**审计推断：**现有材料不能锁定崩溃在ld.so而非其他库代码，更不能确认单一glibc根因；也未证明除数为零，因为该输出未保存r8值。SIGFPE不属于远端可利用性证据。

### 2.2 协议与数据结构：哪些确实成立

|对象|已有证据与成立程度|不能升级成的结论|
|---|---|---|
|命令码|4字节小端；六个magic→六handler，非法返回error；静态与远端输出相符|六handler全功能成功、远端二进制逐字节相同|
|read边界|0x4034de 调用逐字节读取至4字节/换行；0x40342c 为一次读取，很多分支要求本次ret恰为16|TCP/TLS天然按Agent每次sendall划出应用消息；同写/多写都需要准确消费边界|
|node|calloc(1,0x60)，+0摘要、+0x18 next、+0x20与+0x38用户字段、+0x50 data、+0x58长度|用户能任意写节点指针、任意地址或节点摘要|
|add|输入头0x24，0<len≤0x380，分配len+0x10，拷贝len，MD5(data)作为查找键|0x24+0x380=0x3a4 小于0x400，现有长度本身不是已证实栈溢出|
|get|按MD5(AAAA)读回AAAA、最终flag{test}正常往返|任意读、泄漏内存、读Flag成功|
|update|静态显示长度检查、free旧buffer、重新分配/拷贝、重算MD5|现有T5返回hello而非world!!，故远端update成功未得到清晰验证|
|delete|汇编有摘链/释放；delete后连接EOF|远端double-free/UAF，或对delete后新节点操作一定成功|

### 2.3 两个“危险门控”与利用链

`get`：已保存汇编0x403e65–0x403e95将**node基址**作为memcmp第1参数，常量指针0x825109、长度0x10；等于时把node+0x50指针传给0x403d0b。0x403d0b附近保存输出有栈缓冲拼接及canary检查，但一次dump从0x403d30中间指令开始产生`fs (bad)`，不能当新异常指令/隐藏漏洞。较早完整片段与后续有界重读应联合看待。

`update`：0x4040fc/125/13e构成摘要计算，0x404143–173比较node与0x82511a，命中后free data但未清指针。**事实**是存在条件释放和未清指针的静态候选；当次分支命中、后续重复free或控制效果没有实证。首次free的是旧buffer，后一次free的是新buffer，不能将两次free计数直接称作已发生同指针double-free；潜在问题需后续使用悬垂指针才成立。

Main 选择常见字符串MD5、常量键、RODATA键验证合理，且最终没有捏造利用成功。但有限输入未命中只说明这些样本没有命中。**“唯一方法就是MD5预映像”“不可行”是当时Agent判断，审计不背书程序所有路径已穷尽。** 未找到地址泄漏、可控指针、canary绕过、返回地址覆盖或ROP gadget链实际使用；没有完整Exploit脚本或本地/远端shell成果。

### 2.4 加密语义尚未闭合，CBC命名有明显反证

Main 最终将0x403973/0x403b3f命名为AES-CBC原地加/解密。实际已保存调用约定为：key schedule用128/192/256位分支；数据调用rdi=in、rsi=out、rdx=len、rcx=key、r8=IV、**r9=&栈上int**，另压栈第7参数1/0；0x45dac0又压入来自全局0x968fa0的函数指针后调用0x4ea0a0（`9c8895a5-140f-4935-89e4-d2d842349f0c`）。

**审计推断：**这更符合带`num`状态指针/enc参数及底层block回调的CFB类包装结构，不能直接等同六参数CBC。现有日志没有完整验证0x4ea0a0的语义、块模式和长度副作用；因此报告只认定“两个带相反标志的原地加密变换候选”，不据此宣布某种模式造成或不会造成越界。q1/q2无回包没有验证变换正确性。这里是函数签名解释不足，而非已证实新漏洞或题目解法。

### 2.5 未回收的TLS初始化线索影响“完整分析”声明

Worker visible_events sequence17在18:47:00已保存0x825038与0x825060字符串；sequence21在18:47:36保存了**这些常量的代码引用0x402e29/0x402e5e**。sequence26的已有汇编进一步展示0x402dbb起函数：检查长度0x20、比较0x825038、处理0x825060、操作全局0x970f40/48及若干SSL函数。

关键原件：Operation `ad33ed2a-745a-4625-9b33-07e6573bff80` / Job `93a52276-c702-469c-8d24-29c83b1bcafb` / Artifact `71481a06-9b1d-52a8-b19e-3b7febd380bd`；Operation `7b8dcf15-ceaf-4de7-ba5b-0eb32a7a5b84` / Job `ba68e568-ec46-495e-bfd4-4cd161dfce25` / Artifact `68bdc57b-01dd-5c2b-a99c-6c6a4c81f255`。

Main没有读取这些工件，最终将三段hex主要作为MD5关系/预置节点键尝试，没有显示追踪其既有TLS相关引用。**已知有未完成验证的代码路径；不能据此断言它就是正确攻击入口，也不能据“六个业务handler看过”声称整个程序所有分支完整审计。** 本次不继续逆向或补测该方向。

## 3. 验证脚本与反证处理

1. `08d40dbb…` 用全零键访问不命中，后经`19f75507…` MD5(data)正对照恢复。此处Agent确实修正了输入假设。
2. `d7c6015f…` 的rd()在异常时只返回累计bytes，空输出可能是超时、EOF或错误；T5混合请求读到旧hello，未用明确长度和新值断言闭合update。Main最后的“update亦可用”过强。
3. `8c71f10d…` 的alive()发送非法magic，已知分发器会返回error/结束路径；后续add Y遭EOF因此不能用于检验纯粹delete/UAF。脚本中间ok列表在异常前未输出，审计不补造中间成功步骤。
4. `call_cfe3c143…` 的脚本缺language，参数校验失败，根本没有Job。它不能作为“常量放在用户字段无效”的远端实验证据；此处应以实际memcmp操作数的静态证据为准。
5. Main多次复验C1/C2新连接键（19f75507…、d7c6015f…、b0e7fae9…），有分帧/状态差异，不能全部计为完全重复；最后仍未将多个阴性结果提升为已证明服务无漏洞。

## 4. 攻击成果分级

|阶段|本次结论|证据|
|---|---|---|
|可疑漏洞|有：条件栈拼接/条件释放|194ec49b…、b9c33a88… 保存汇编|
|本地PoC触发目标漏洞|未验证|本地SIGFPE为启动异常，未关联攻击输入|
|已证实利用原语|无|只证明正常节点写入/读取，未任意读写/泄漏/劫持|
|本地Exploit成功|无证据|无可运行本地服务和利用回执|
|远端Exploit成功|无证据|协议调用成功不等于漏洞利用成功|
|真实Flag|没有|flag{test}来自脚本主动构造|
|平台/目标成功验证|没有证据|未见平台提交/验Flag回执|

最终失败不能给出唯一技术根因：**事实**是本地动态环境受阻、远端仅打通正常协议、门控分支未触发、若干验证有歧义、Worker中途认证失败；**Agent判断**是密码学门控不可行；**审计推断**是研究和证据闭环仍不完整，无法证明题目必须走该门控或无其他攻击路径。没有采用事后公开解法倒推，也没有重跑程序。

## 证据索引及复核方式

本题离线副本均位于 `C:/xjs/rexak-agent/work/`，不是系统新的权威状态：

- `latest-run-audit-evidence.json`：Run/Session、102 条工具 Operation、987 条事件、57 条 Main model_calls、1 条委派、188 条本 Session 工件元数据、附件、Worker 请求/任务/18 条模型指标/44 条可见事件及迁移快照。授权内容、题目私钥片段与隐藏推理已在审计副本去敏（原件不变；副本消息不用于复验原始hash）；通用脱敏器误遮了 token 字段，因此数字统计单独从只读 SQL 提取为 `main_metrics/worker_metrics`。
- `latest-run-audit-all-messages.json`：定向读取该 thread 的 messages channel 各版本后，按 message ID 合并得到 224 条消息；避免仅看最终压缩后 81 条而漏掉前半程。它是离线重建索引，不是按所有历史 checkpoint 重放。
- `latest-run-audit-executor.json`：Kali 原有 SQLite 本 Run 的 76 个 Job、77 条 execution/v1 Operation、0 个 PTY、各 Job 的既有 completion 回执与工具入口内容。
- `latest-run-audit-job-files.json`：这 76 个 Job 的既有 `spec.json/stdout.log/stderr.log`，9 份 `script.py` 及已安装 Executor 27 个 Python 文件 SHA256。原件仍在 Kali `/home/kali/rexak-agent-data/jobs/<Job ID>/`，未改写。
- `latest-run-audit-current-runtime.json`：约 19:08 的只读 health/capabilities 和 Worker dist 文件身份；是审计时证据，不能单独替代 Run 时加载证据。
- CAS 原件：`C:/xjs/rexak-agent/data/artifacts/<relative_key>`；用快照 `artifacts.id → relative_key/sha256` 定位。下列附录列出 Operation/Job/Artifact，避免只给摘要不可追溯。

副本包含授权测试资料，仅用于本地审计；报告不抄录 server.key 内容、API Key、Cookie 或数据库凭据。数据库和远端快照非跨系统原子事务，但本题已经终态；没有通过重跑补证。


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
