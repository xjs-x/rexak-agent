# Ultra Goal Stage 1～5 最终独立审查

**裁决：暂不放行当前工作树进入真实 CTF 效果测试。** 主链已接通，且有真实 Linux 进程参与的合成闭环；问题集中在异常路径，不需要替换架构。未发现 P0。下列五项 P1 分别涉及凭据跨任务流转、任务假性运行、无副作用被判未知、取消遗漏和补充消息乱序。前四个本地探针验证的是具体机制，不代表它们已在用户的历史任务中发生。

审查日期：2026-11-04。对象：`C:\xjs\rexak-agent` 当前磁盘工作树，HEAD `a5520782651ecb5dd95a7b7d238091570fe08645`。先核对 Stage 1～5 实施报告、Stage 3 repair-report、决策 0019～0024、implementation-status，再按调用点审查源码、已安装 Pi 实现、测试及回执。逐文件重算 Stage 5 final-source-manifest.json：**521 项匹配，0 项不符**。这说明列入清单的文件与冻结版相符，不说明所有未提交文件都属于 Ultra。未跟踪的 Worker、控制端模块、迁移和测试均按当前文件读取；历史 experiments、其他图功能测试以及无关前端改动未归为 Ultra 新实现。没有修改产品、接触日常任务或重新部署。

## 一、完整链路：哪些已经成立

| 边界 | 实际行为与判断 |
|---|---|
| Main → 委派 | `agent/factory.py:230,305` 只为 Ultra 装配协作能力；`tools/delegation.py:30` 进入 `domain/agent_delegations.py:63–140`。以父 Run + ToolCall 派生 ID，在父锁内验证控制权、保存授权和 handoff，事务结束才发 A2A。已有调用走查询，不因提交响应丢失重新建 Worker。 |
| A2A → Pi | `execution/a2a_worker.py:77–88` 指定 return_immediately；`worker/src/server.ts:115–128`、`store.ts:89–104,122` 保留 request 映射并只 claim 一次。Main 等首次受理，不等 Worker 做完。Worker 注册活动句柄后才 claim；Pi 持有自己的工具循环，Main 仍为 create_agent。 |
| Pi → Executor | `worker/src/remote-tools.ts:48–75` → `domain/worker_tools.py:84–148,239–272` → `tools/commands.py:142–169`。新工具闭包绑定 request/task/worker/context，控制端检查父租约、控制版本和 allowlist；稳定叶 Operation 随现有 fence 进 Executor。每 Worker 独立工作目录和身份，不是 OS 隔离；同一 Worker 原生工具串行，多个 Worker 与 Main 没有共享一把贯穿任务的执行锁。 |
| Worker → Main | `worker/src/collaboration.ts:50–63` 只从本实例读收据/输出表选引用；`domain/collaboration.py:105–128` 再验来源。无引用允许报线索；有引用也只写 unverified_candidate。事件 ID 稳定，父 Run 锁内分配序号。Middleware 把稳定消息 ID 和游标作为同一图更新提交（`agent/middleware/collaboration.py:27–40`）；不是先在业务表标记已读。 |
| Main → Worker | `tools/delegation.py:66–99`：wait 用已提交游标检查**整个 Run**的新发现；在刷新间隔内返回，不抢占进行中的模型请求或命令。补充消息是绑定存活 Task 的受控扩展；不是第二次 SendMessage 启动新任务。accepted、queued、consumed 不等价，consumed 也不证明模型遵从。正常交付与响应丢失后的有序交付须区别，见 P1-5。 |
| 回收与收尾 | `domain/agent_delegations.py:191–251` 校验结果大小、结构、身份、历史收据和当前输出归属；坏工件不采信，远端已完成仍可保留。Main 摘要有界，可按结果工件复核。取消持久化、本地资源核对和远端 Pi 退出证明分开；Runner 在检查未决执行前保存最终文本。取得候选 Flag、平台接受和资源停止是三件不同的事。 |

表内省略前缀的 Python 产品路径均相对于 `src/agent_workbench/`，行号对应本次工作树。

## 二、必须先修的 P1（按优先级）

**P1-1｜已完成任务的历史会把常见凭据原样交给后继 Worker。已复现。**  
位置：`worker/src/history.ts:11–35,66–72`；`worker/src/store.ts:112–120,143–147`；`worker/src/pi-runtime.ts:60–63`。文件读取、bash 输出、补充消息或工具参数都可能含 HTTP 头。字符串正则只吃掉第一个分号或空白前的值；用合成标记直接跑工作树的 snapshot → restore，得到 `Cookie: [REDACTED]; sid=TEST_COOKIE` 和 `Authorization: [REDACTED] TEST_BASIC`。不需要模型改写秘密。写历史在完成时自动发生，即使当时没决定续用；同 Session 续用又把这些文本放入新模型上下文。没有发现由此跨 Session、获得 Executor 凭据或复制授权；风险是持久留存和跨委派传递。Stage 3 隐藏 Base64 工件并不能保护这条直接投影链。  
**最小修复：** 对文本内完整 Cookie/Set-Cookie、Authorization/Proxy-Authorization 行值做保守处理，覆盖工具参数和嵌套文本；无法可靠投影时只禁用该份历史。对已有 v1 快照在恢复时应用新策略，不能仅修新写入。保留旧记录，不要求破坏性清库。**验收：** 合成多项 Cookie、Basic、Bearer、带引号参数；检查新落库文本与后继模型的物理请求均无标记，旧快照安全投影或显式拒绝，普通 Flag 线索仍可传递。

**P1-2｜合法 UTF-8 工具输出可使完成事务回滚，Worker 已退出而请求仍为 running。已复现。**  
位置：`worker/src/history.ts:23–41`、`store.ts:143–156`、`executor.ts:107–115`。工具读到含 U+0000 的文本，JSON 字节和配对检查均通过，但 PostgreSQL JSONB 不能存该字符；快照的 try/catch 只包内存投影，不包插入。隔离库以真实 WorkerStore reserve/claim，使用原生 Pi 已完成消息，只在一个 toolResult 中加入 NUL，终态 Artifact 本身无异常；complete 返回 SQLSTATE **22P05**，随后 request.phase **running**。生产执行器 finally 会移除句柄；SDK 的终态事件不能代替 complete（`store.ts:63–71`），无句柄也无法证明退出。重启只会转 interrupted，不会恢复这份已完成结果。这不是远端进程真的还活着。  
**最小修复：** 投影时先验证 JSONB 可表示性，对不支持的内容明确标历史不可用，原终态和结果仍提交；不要把真实数据库不可用一律当历史格式错误。**验收：** 同一隔离库输入含 NUL 的工具输出、普通最终摘要，断言 Task completed、request finished、history_available=false；后继任务明确拒绝且无模型/操作；普通 UTF-8 可正常续用。

**P1-3｜在任何执行叶创建前被明确拒绝，也会把 Worker 送进只能按“执行未决”处理的状态。已复现。**  
位置：`worker/src/remote-tools.ts:18–29,62,126–130`、`pi-runtime.ts:104–109`、`executor.ts:86–89,153–158`。begin 接口 403 是明确拒绝；最外层 catch 却对一切错误置 uncertain。离线使用原 createPiWorker、Mock 模型和受控 HTTP 响应：唯一调用阶段是 **begin → settle**，无 step、无叶、settled=true，run 仍抛 `Executor outcome unresolved`，executionUncertain=true。生产执行器据此 interrupt；普通 refresh 不会把它结算成明确失败。暂停/授权变化与工具调用并发是具体触发面。这和 Stage 3 已修的“数据库残留 running 聚合行”不是同一个错误。  
**最小修复：** 区分本地/准入拒绝、明确的未派发和可能受理的 mutation；前者允许明确 failed 或按已有取消意图结束，保留后者的 unknown。**验收：** 403 before-step + settle 成功无叶时不能进入 interrupted；增加对应的 409 取消场景。另用“step 已受理后丢响应、资源无法确认”作反例，仍 unknown，物理 POST 不重发。

**P1-4｜Main 自然结束时，等待 Worker 的资源可能先于 Worker 取消意图落库。源码确认，未做现场时长测量。**  
位置：`runtime/runner.py:1478–1515,1541–1553,2031–2043`、`domain/agent_delegations.py:337–363`。Main 已有最终答案却没显式调用 cancel，另一分支有慢命令或未决叶：Runner 归档答案后返回 waiting_tool/recovering；持久化 Worker 取消意图的分支只认 paused/completed/failed；后台对上述等待态且无取消标志的委派只 refresh。因而“等命令结束”和“要求命令停止”的先后次序倒置。Worker 自己可能在下次回调失败时触发清理，但这并非父端保证，尤其不能依赖已失联的 Worker。合成 Main 在 `tests/integration/test_ultra_stage5.py:58–63` 明确编排了 cancel，所以那条绿色用例不能否定此路径。  
**最小修复：** 在确认是本 Run 的有效最终 END 后，为它尚未结束的 Worker 持久化取消意图，交给已有协调器；不等待网络才发布答案，不把真实 unknown 改为 stopped。不要把普通等待中的父 Run 一概取消。**验收：** 用受控 Main 直接返回最终文本，同时保留 Worker A 的有限长命令；答案只归档一次，取消意图在 waiting/recovering 分支也可见，实际退出才结算；另测普通非 END 等待和其他 Run 的 Worker 不受影响。

**P1-5｜补充消息按序登记，不保证按序进入 Pi。已复现异常窗口。**  
位置：`domain/collaboration.py:178–216`、`worker/src/server.ts:77–81`、`store.ts:25–49`、`executor.ts:127–138`。第一条 POST 已 reserve、尚在 await admit；控制端等回执超时，下一次 GET 能看到 enqueuing，服务端映射为 delivery_unknown。Python 对合法 unknown 回执赋值后不 break，会继续处理第二条。Node 序号只校验 INSERT 顺序，不校验 steer 顺序。隔离 PostgreSQL + 实际 PiExecutor.enqueueMessage，以 barrier 阻住第一条的 admit、用记录器观测 steer 调用：先读到 **enqueuing**，实际 steer 顺序 **[2, 1]**。这是对接收端窗口的确定性注入和对发送端分支的源码核实，没有声称实网发生过乱序。两条相反指令可能按旧指令收尾。  
**最小修复：** 对已经持久登记但尚不知入队结果的前序，停止本轮后续发送；继续按同 ID 查回执，禁止二次 steer。**验收：** 第一条 POST 已受理并超时、第二条已 accepted；第一条未越过 steer 前第二条不得送出，随后 Pi 实收 [1,2] 各一次；在取消或上下文丢失分支验证回执诚实、不会新建 Worker。

## 三、历史续用与 Stage 3/4 的交叉复核

**续用的是材料，不是旧执行。** 父端 `agent_delegations.py:90–117` 核对同 Session、完成、未取消，按新委派生成 context、当前授权快照；Node `store.ts:112–120` 再核对持久 request/Task/Session，并重算规范化哈希。来源可以是同 Session 的上一 Run，这与 decision 0024 一致。缺历史、坏哈希、非完成、过长均无“悄悄当全新任务”的路径；读取拒绝发生在 workerFactory 前（`executor.ts:44–57`）。即便重启，finished 历史可读取；reserved/running 不续跑，未结算模型请求保留未知。旧任务包及已消费的补充消息仍可作为历史 user 文本出现，里面的旧 ID 只是数据；旧 system、tools、details、thinking、流签名、队列和 abort 句柄不应成为新权限。当前 Pi SDK `agent.js:30–35` 会前置本次 system 和工具声明。新 agent.prompt 发新目标，已完成 ToolCall 作为消息进入模型，不调旧工具；模型仍可能自主决定做一次新的相似操作，这不是旧 Operation 重放。

**配对和容量。** 对正规 Pi 消息，按 ID+工具名核对、跨角色前必须收齐、去重、最终 assistant stop，避免半轮恢复。一个可重复的 P2 校验缺口见下表。256 条/96 KiB 作为显式、保守的起点合理，超限不要拆 ToolCall 对。注意 96 KiB 还限制**续用后的每一轮总消息**（`pi-runtime.ts:77–83`），加上新 system、工具、目标或新输出后，单独能落库的历史也可能无法完成下一轮。UTF-8 字节近似不是供应商 tokenizer；小窗口/预留过大时尤为保守。目前没有目标分布、真实续用成功率或收益的测量，先保留界限和“改用新任务＋证据引用”的退路。已安装 OpenAI-compatible 转换器能补空 reasoning_content（`worker/node_modules/@earendil-works/pi-ai/dist/api/openai-completions.js:1039`）；合成 SSE 接受不证明每种真实供应商都接受去掉私有字段后的多轮历史。

| Stage 3 复查点 | 当前代码和证据判断 |
|---|---|
| 取消与并行归属 | `worker_tools.py:412–490` 先撤销子权限，用父控制权、真实 resource_id、稳定取消操作和持久标记；必须观察退出。按 delegation/叶过滤，不是停整个 Session。Stage 3 repairs 测过取消一个、另一个和 Main 仍运行，取消响应丢失后查询不重发。不存在“发取消就已停止”的设计；端到端仍有 P1-3/4。 |
| 无远端资源与响应丢失 | 本地聚合及明确 not_submitted 叶可结算，may_have_submitted 但查无资源保持未知；见 `worker_tools.py:250–254,397–447`。HTTP 客户端 `execution/client.py:193–212` 只对 GET 透明重试。修复测试 `test_ultra_stage3_repairs.py:54,86,225,256` 覆盖这几类路径。不要为了 P1-3 的无叶情形放宽真正失联的叶。 |
| helper 污染、Base64 | `executor/src/workbench_executor/command_runtime.py:303` 使用可信解释器 -I -m；`worker_tools.py:350–367` 将原始文件传输标内部工件，`worker_evidence.py:44–54` 同时按旧叶来源过滤，目录和按 ID 读取共用条件。修复阶段 Linux 有恶意同名包/模块的保留执行回读；不是本轮重新执行。历史文本则有 P1-1 这条不同通路。 |
| 输出截断及来源 | `worker_tools.py:290–306,309–367,383–394,494–510` 先定进程状态，再核对字节范围、哈希、解码、丢弃区间；输出失败不反写为进程未知。校验 Session、Run、delegation、context、Operation、resource、Artifact 和 CAS。读历史要有本委派的实际读取收据（`worker_evidence.py:190–211`），旧历史里的来源文本不自动变成新 output_refs。单次工具文本对 stderr 引用仍有 P2 缺口。 |

**实时事件边界。** 发现按 Run 游标每次最多八条，持续运行时后续页可续读；提交 checkpoint 失败时稳定 ID 避免重复消息。已在模型调用中、最终一轮之后或积压超过本批的发现不保证在最终作答前被看见，数据库持久化不等于模型已看见。没有发现模型摘要或合法 Artifact ID 直接写 confirmed。send 会复核当前任务、租约和取消状态；入队到消费之间也再次准入。SDK 先将 message_end 放入 Agent.state 再等待监听器，因此 consumed 表示成功纳入获准上下文，不证明后续模型调用、实际遵从或执行；取消也不能撤回取消前已交付的消息。

## 四、可延期项 P2 与未验证能力

| 已确认缺口或潜在风险 | 位置、触发与影响 | 最小建议 / 定向验收 |
|---|---|---|
| 历史校验可接受无对应调用的畸形结果（探针复现） | `history.ts:45–48`：缺少 toolCallId 和 toolName 时，Map.get 返回 undefined，与缺失名称相等。构造 user、无双字段的 toolResult、最终 stop，snapshot/restore 均接受。普通 Pi 消息具备这两字段；单独破坏存量记录而不改哈希仍会被拒，因此不升级为 P1。 | 明确检查非空字符串、calls.has(id) 再比对。验收孤儿、空名、重复 ID 和原生多工具配对。 |
| stderr 定位信息在单次 Pi 工具文本中丢失（源码确认） | `worker_tools.py:383` 把 artifact_id 指向 refs[0]；`remote-tools.ts:68–72,116–119` 收齐两流，却用单数 ID 过滤 ownRefs。stderr 文本合并显示，但仅 stderr 有关键线索时，Pi 当步可见来源可能只标 stdout。最终 WorkerResult 的全局输出引用仍可含 stderr，来源校验没有被绕过。 | 单次响应按它自己的 output_refs 收齐两流；分别输出不同标记，检查工具文本、report_finding 选择的引用和最终 Artifact 三处一致。 |
| Main 每轮推理前与 Worker 的同步耦合（代码路径确定，生产时延未测） | `middleware/collaboration.py:24–27` 在读发现之前 await reconcile_run；`domain/collaboration.py:179–215,226–234` 对最多八个 Worker 顺序查询/补发，持每 Worker advisory 事务锁跨 HTTP。默认 HTTP 超时 10 秒，单个不可达 Worker 可每轮拖慢推理；八个各遇一次超时约 80 秒只是条件估算。其他 Worker 的发现已在库内也被拖延。不是正常 delegate 会等待子任务结束。 | 优先读取已落库的发现，把例行回执核对移出必经推理路径，保留显式 get/send 的核对。注入一条失联消息和另一 Worker 的已存发现，测下一次 Main 模型开始的时间。 |
| 高频 DB/SSH 与 wait 轮询（性能风险，无收益实测） | `worker_tools.py:63–74,126–154` 和 `remote-tools.ts:62–67`：多个 begin/step/poll/finish 回调各自打开连接；`agent_delegations.py:308–319` 的 wait 先远端 refresh 再看发现，20 秒不是在途 HTTP 的硬截止。高频工具会放大往返。 | 真实测试按每个有效线索记录 SSH 握手、工具墙钟和等待分布，先处理热点；若优化轮询，验收并发取消、租约变更仍即时生效。不预先引入连接池或 Planner。 |

没有证据表明需要固定 Worker 角色、递归委派、任务 DAG、独立总结器或第二份记忆。现有意图/去重、执行台账、证据收据、checkpoint 游标各有明确责任；**没有明显的整体过度工程化**。局部过重之处是让 Main 反复同步核对消息，以及短工具调用的多次跨进程往返。修复正确性比增加编排层更有价值。

## 五、验证账与下一道门

| 证据层级 | 能说明什么 | 不能说明什么 |
|---|---|---|
| 单元、隔离 PostgreSQL、Mock 模型/Fake Executor | 本轮两个纯本地探针组验证历史投影和无叶拒绝；另用项目临时库夹具、实际 WorkerStore/PiExecutor 和受控准入复现 22P05 及乱序。无真实供应商请求或目标流量。既有 Stage 3 repairs、Stage 4 collaboration、Stage 5 history/frozen-focused 分别覆盖正常和部分故障路径。 | 不证明真实模型会做出正确委派，也不证明真实网络发生故障的频率。 |
| 真实 Linux Executor + 合成全链路 | Stage 5 linux-ctf.xml、linux-ctf-final.log 和 recap：1 项通过，35.68 秒；受控 Main/Pi 响应，实际 Linux 命令、输出来源、续用与取消。Stage 3 repair 的部分 Linux 证据是保留执行回读。Stage 5 测试直接装配 create_agent（`test_ultra_stage5.py:80`），非完整日常 Runner 生命周期验收。 | 不证明真实平台判题，也未覆盖 P1-4 的自然 END 故障交错。 |
| 真实供应商与真实 CTF | Stage 1 有一次真实 Worker 合成任务、3 次模型调用和 Mock 工具；Stage 2 有 4 次真实模型调用，在合成材料上读取证据。是小范围的 Provider/工具能力证据。 | 未见 Stage 5 真实 Main + Pi + Linux 针对实际 CTF 的自主取 Flag、平台接受、成功率或相对单 Agent 节时证据。本轮亦未开展此类测试。 |

**回归根因已核实，不以再跑全量为前置条件。** Stage 5 regression.xml 为 1110 项，1106 passed / 1 failed / 3 skipped。regression.log:21 是全新 six-tools Worker 收到历史容量错误；当前 `pi-runtime.ts:78` 无历史直接返回消息，正好移除了该失败的前提。原 eight-tools 参数化测试保留；compatibility-final.xml 的 3 项通过、frozen-focused.xml 的 2 项通过、linux-ctf.xml 的 1 项通过都是独立补验，不能拼成最终全量绿。部署材料也是当时桌面入口/API-only、Worker 加载及 Kali 哈希的历史记录，不等于本轮重新验收。

**放行条件：只修 P1-1～5，并通过每项所列的正反例。** 特别保留“可能执行仍未知”“未确认取消仍未停止”“Worker 报的是候选”三条边界。在此之前不建议让用户用真实靶场替代上述确定性验收。通过后可进入用户亲自开展的小范围真实 CTF 效果测试，届时再评估 Flag 平台结果、首个有效线索时间、Main/Worker 重复工作、模型成本及上述 P2 的实际权重。
