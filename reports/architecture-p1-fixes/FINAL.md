# 四项 P1 修复交付

四项P1全部修复，最终生产版本整组 **1460 passed /3 skipped /6 deselected /0 failed（951.43s）**；Worker65通过/13跳过、Web84通过，类型/构建、Pyright、范围Ruff及编码通过。定向11项和后继图8项均通过；相关结果不相加。[测试记录](C:/xjs/rexak-agent/reports/architecture-p1-fixes/TESTS.md) · [修改文件](C:/xjs/rexak-agent/reports/architecture-p1-fixes/FILES.md)。基于 master 工作树，HEAD `94bd7317210ebeb62276554e7d2cafb268adaee2`。未reset/clean、commit/push；BaiZe未访问或修改，日常历史任务未恢复。

## 根因与最小修复

| 项目 | 原错误判断 | 修复与证明 |
|---|---|---|
| P1-01 | 活跃Run即可接收事件，覆盖其尚待结算的sleep；Main发现回退还可能追加消息使ToolMessage不再位于末尾 | missions.sleep_decision_owned_by复用main_state/decision_run_id/decision_ref；调度保留事件，claim在Mission锁内排除决定Run，CollaborationMiddleware不经旧发现回退注入。官方图仍通过MissionSleepMiddleware跳END，Runner原结算识别保留。两个固定交错中旧模型只调用1次，旧Run完成后产生不同ID的后继Run，事件只由后继认领并确认一次。 |
| P1-02 | 取消只核对Job/Resource/Worker，没有Main无Job的MCP叶子 | Runner._has_unsettled_leaves抽取正常END原有SQL；取消检查Mission所有Run的未决叶子。accepted/running/unknown且无Job、非worker aggregate继续阻止终态；succeeded/failed/cancelled不阻止。实际SDK服务写一次后退出，重读同一Operation不重发；真实control_mission返回cancelling，_drive仍cancelling，Mission和Operation与用户提示一致。 |
| P1-03 | SQL先按宿主Delegation.work_item_id/id筛选，持久payload中的真实工作归属到结果阶段才读取 | 协作分支独立先限定宿主Session/Mission，再按核验写入的payload工作/Attempt筛选；宿主ID查询兼容，历史无payload工作ID回退宿主列。未复制记录、迁移或改写来源。两个内联工作、历史宿主、跨Mission、精确引用和limit=1均验证。 |
| P1-04 | Mission active等同旧Main Run仍活跃，SDK关闭后池也不移除对象 | ManagedClient.live同时检查Main Run；Worker依旧按其Delegation/Mission，与父Run结束独立。现有30秒任务检查沿用，测试仅缩短检查间隔；任务结束回调按实例身份移除键，不误删同键替换者。真实stdio跨Run、多个Mission、SDK退出、池清空和GC弱引用均验证。 |

没有新增状态机、调度器、连接池、表或迁移。sleep中间件的原决定匹配逻辑足够正确，修复的是覆盖它的调度/消息入口。正常END与取消共用未决叶子口径，但显式sleep的END限定Main执行归属，其他END保留原有未决范围；取消覆盖整个Mission。真实模型首轮暴露Worker MCP沿父Run存储导致Main被误阻塞，增加执行归属筛选和确定性对照后修正，未将Worker未决副作用从取消核对中删去。MCP网络调用与unknown/幂等记录逻辑不变。

## 授权检查精简

原Worker具名新调用4次locked：API预查、execute入口、网络发现后检查、准入事务。现在服务列表1次，具名发现1次，已存在Operation回读1次，新Operation2次（入口及实际写入事务）。网络窗口后最终事务检查保留。测试包装真实locked计数，并在第一次检查后撤权，最终准入仍拒绝，未绕过当前内联归属或额度检查。

## 文件与接口

均位于 C:/xjs/rexak-agent：

- src/agent_workbench/domain/missions.py：sleep决定归属、dispatch_due_missions、claim_for_running_run。
- src/agent_workbench/agent/middleware/collaboration.py：已提交sleep的事件/发现交付边界。
- src/agent_workbench/runtime/runner.py：共享未决叶子查询、正常END、取消结算（包括休眠Mission调用点）。
- src/agent_workbench/domain/worker_traces.py：仅协作读投影筛选。
- src/agent_workbench/integrations/mcp_runtime.py：owner存活及池实例回收。
- src/agent_workbench/api/mcp.py、domain/mcp_client.py：移除两次被最终事务覆盖的重复检查。
- tests/integration/test_architecture_p1.py：新增确定性回归；test_mcp_inline.py：真实准入次数及撤权窗口。

公共HTTP/Worker/工具Schema均未改变；Worker inbox、Work Item调度、动态工具装配没有重构。前端继续使用已有cancelling/unknown状态。

## 证据与失败

red.log的4个失败分别复现两个sleep交错、unknown取消确认、旧Run连接存活。red-inline.log临时只撤回修复的读投影后出现1个真实漏查失败，随后finally按字节恢复；未使用Git回退。green-r1的共享查询漏import已修复。green-r3曾只调用submit_control便驱动Runner，未像真实控制入口更新Run状态，误走供应商配置分支；测试已改真实control_mission处理函数，仅本地认证壳作替身，核心数据库/SDK/Runner不Mock。green-final为8通过，后续补替换实例、撤权窗口与并发准入专项，targeted-final为10通过；补Main/Worker执行归属后targeted-owner为11通过；再以官方图和Checkpoint验证后继Run事件上下文，checkpoint-final为8通过。

所有数据库来自随机隔离fixture，工件为临时目录。真实模型/桌面验收各使用新隔离库。日志不包含模型凭据。一次编码命令误从web目录指定根路径而未运行，纠正到根目录后933文件通过；原失败输出在工具记录，未计成功。最终结果见TESTS.md。

## 真实模型复验

沿用百炼既有绑定与本地合成材料，单独创建数据库、API和Worker。第一轮live-sleep中两个Worker完成，但Main因Worker MCP叶子被计入自身END核对而recovering，未冒充成功；保留progress/resource/operations-proof与原始记录。确认无未决Operation后，仅向这次隔离Mission发出取消以收尾（stop-receipt），结果passed=false。没有恢复任何日常/历史Mission。

修复执行归属后，live-sleep-fixed已观测到Main completed、Mission sleeping、两个Worker working；最终结果passed=true：Mission completed，3个Main Run，两个Worker completed，76个sleep采样，14次Main模型调用。该实验不替代确定性竞争测试，也不宣称协作成本改善。

## 最终九问

1. 四项P1：全部修复，确定性回归、最终全量和真实模型复验均通过。
2. 普通Worker事件不再撤销决定或交给待结算旧Run；保留待新Run处理。新用户消息、取消和未决执行仍沿原控制路径，不强行视为普通事件。
3. Main MCP unknown时不能确认取消完成；仍可即时受理控制请求，同ToolCall只读原回执。
4. 内联观察可按Work Item、Attempt和精确step_ref查询，宿主/历史兼容且不跨Mission。
5. 终态Main Run会话及终态Mission剩余池对象正确释放；活跃Worker不随父Run结束，旧回调不能删替换实例。
6. Work Item、inbox、工具装配的源码机制保留，相关完整及原生回归通过。
7. 正常Worker新MCP调用的加锁校验4→2；最终事务与撤权测试保留。
8. 完整回归：1460通过、3跳过、6未选，exit0。
9. 通用架构具备本轮冻结条件：四项阻塞均已解除，可进入领域专项；领域成功率与协作费用优势仍需领域实验。

下一阶段无需另建通用框架，可开展实际领域任务强化；未补OAuth、固定Goal Gate或自动广播等本轮无关能力。本轮验收结束即停止扩张。

## 收尾与剩余问题

本轮没有未解决的P1。SDK回收专项仅缩短既有检查周期，并未Mock连接；后继上下文测试使用官方InMemorySaver，领域记录/事件/准入使用真实PostgreSQL，持久Checkpoint和恢复由完整套件覆盖。生产回收间隔仍30秒，终态提交不等于连接同步即时销毁。

收尾再次验证日常数据库与桌面验收前一致；27个Kali文件哈希匹配，boot为11-301985a39e65，既有1个active job保留（final-environment.json）。隔离API/Worker/Runner均已收尾，保留隔离证据。未将其他日常进程热更新；用户原入口已验收能进入新版。未commit/push，保留原有未提交修改。本轮在四项修复及必要精简完成后停止。
