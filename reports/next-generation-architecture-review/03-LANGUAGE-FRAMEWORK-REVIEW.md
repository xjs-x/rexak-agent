# 03　语言、框架和替换成本

**选择保留 Python Main、现有官方图和 Pi Worker，重做读路径与审计契约。** 目前没有同负载证据表明重写能解决已经复现的错误。此选择不锁死下一代框架。

## 可核实的版本

本地 Python 3.12.14，Node 24.13.1。uv.lock 和 .venv 包元数据抽核的 14 项一致，见 [audit.json](evidence/audit.json)。FastAPI 0.143.0，SQLAlchemy 2.1.4，psycopg 3.3.6，Pydantic 2.14.0，LangChain Core 1.6.7、OpenAI 适配 1.6.7，OpenAI SDK 3.26.1，LangGraph Checkpoint 4.2.0、Postgres 3.1.2，MCP 1.30.0，A2A Python/JS 均 1.3.0。

实际 node_modules 中两端 TypeScript 5.9.3。Worker 有 pi-ai 1.5.0、pg 8.16.3、Express 5.1.0，声明 Node ≥22.19.0。Web 有 React/DOM 19.3.0、Vite 8.3.4、@xyflow/react 12.12.0，声明 Node ≥20。Web 版本范围与已安装值分开，以实装值作为这次基准环境。

2026-12-13 读取公开发布页与包元数据。下表仅谈开源包许可证和当日可见维护信号，未做依赖树许可审计或新版兼容验收。

|组件|本地 → 公开版本|证据与限制|
|---|---|---|
|LangGraph|1.2.14 → [1.3.3](https://pypi.org/project/langgraph/1.3.3/)，12 月 12 日，MIT|[持久执行](https://docs.langchain.com/oss/python/langgraph/durable-execution)支持持久状态和恢复。重放有确定性与副作用管理要求，不能独立保证远端只执行一次。|
|LangChain|1.4.3 → [1.6.0](https://pypi.org/project/langchain/1.6.0/)，12 月 10 日，MIT|[Agent 文档](https://docs.langchain.com/oss/python/langchain/agents)中的 create_agent 与 middleware 正是当前扩展边界。升级要检查节点、消息、工具包装及恢复顺序。|
|Pi Agent Core|1.5.0 → [仓库最新发布 v1.10.0](https://github.com/earendil-works/pi/releases/tag/v1.10.0)，[该标签包清单](https://raw.githubusercontent.com/earendil-works/pi/v1.10.0/packages/agent/package.json)，[MIT](https://github.com/earendil-works/pi)|多次连续发布，npm latest 请求失败，未将仓库标签当作独立验证的 registry dist-tag。Agent 事件与消息循环可用。项目的 A2A、数据库所有权和历史适配仍由本地代码实现。|
|Temporal Python SDK|未装作项目依赖 → [1.38.0](https://pypi.org/project/temporalio/1.38.0/)，12 月 9 日，[MIT](https://github.com/temporalio/sdk-python)|可持久编排、计时、取消、信号和重放。工作流需遵守确定性约束，外部 I/O 要放在相应活动边界。还需服务端运维。SDK 版本不代表服务端版本。|

近期发版支持“仍有维护活动”这一有限判断，不保证未来维护期限。未对 Go、Rust 生态任意挑选 Agent 库作横评。Repository 的 create_agent 约定仍然有效，换主循环须先修订 decision 和 AGENTS 约束。

## 语言决策

|路线|能影响的成本|保不住或需重建的部分|裁决|
|---|---|---|---|
|保留 Python + asyncio|在模型、DB、文件、网络之间调度。易分段量化事件循环阻塞|深复制、JSON、长文本脱敏和同步文件读可能占用单线程|保留。先去重复读，测量阻塞，按需隔离纯计算。|
|全 TypeScript|统一消息类型生成和部分客户端，Node 事件模型适合 UI 与 Worker|Python ORM、迁移、官方图节点、供应商封装及历史线程均要适配。若进程仍隔离，A2A 往返还在|拒绝。语言统一不能消除所有权和网络边界。|
|全 Python|减少一套运行环境和类型映射|Pi 流式事件、中止、消息历史、工具增量、既有 Worker 任务兼容需要重建|拒绝。只在同样的交付与历史测试通过后再估维护节约。|
|Go 局部或全量|独立 CPU 或高连接服务可能受益|数据跨进程复制，增加部署与契约成本。无法消除 N+1、模型等待和过期页面|无当前迁移项。若独立只读聚合服务出现稳定 CPU 饱和，再比较。|
|Rust 局部或全量|纯字节处理、解析等可减少解释器成本|跨平台打包、FFI、错误语义、内存复制。现有哈希和数据库驱动已经调用原生组件|不重写。先比较相同字节量、输出哈希和峰值内存的局部实现。|

没有证据显示当前线程数、事件循环数或 IPC 占据主要墙钟。Runner 按会话创建任务，Node 是常驻服务，执行岛进程有隔离和结算价值。模型、外部服务等待、事务锁、无效重做和客户端漏项不能通过改语法解决。局部优化优先顺序为少读数据、减少重复投影、隔离实测阻塞、最后评估原生热点。Amdahl 上界为 `1/(1-f+f/s)`，f 必须取可替换部分在关键路径中的占比。未知 f 时不给迁移收益百分比。

## 框架 A–E

|路线|工程收益假设|需要付出的代价与反证|决定|
|---|---|---|---|
|A 现有组合|保住同步持久化、旧线程、独立取消与流式进度|两套消息、预算和错误模型仍需契约测试。小图毫秒级，完整运行开销待拆|采用此框架组合，配合总体路线 B。|
|B 轻量 Main|减少通用图状态和包装|旧 Checkpoint 包含 channel_versions、versions_seen、节点边界和待处理写入。保留数据表不能直接继续旧序列。需新旧线程分流、重建恢复和事件确认|暂缓。先证明框架是主要成本。|
|C 统一框架|复用适配和契约|全 Pi 需补 Main 可靠性，全 LangGraph 需补 Pi 消息与事件语义。两者都不能合并工作与执行身份|不做。统一对外事实格式及回归样本即可。|
|D 模型 SDK 薄循环|局部可少一次框架转换|需要自行处理消息配对、取消、未知用量、重试、持久边界、恢复和图迁移，违反当前主循环约定|不进入实施。|
|E Temporal 持久编排|多实例租约、定时、故障接续可由工作流设施承担|与 Mission、Runner、LangGraph 三方历史重叠。若仍靠 DB 判断授权与结算，会新增同步故障面|现阶段拒绝。仅当跨主机容灾成为已量化交付缺口才重开。|

**约束来源。** Pi 的 sequential 参数在 worker/src/pi-runtime.ts:287 显式配置，Main 的 sync 在 runtime/runner.py:1580 显式配置，工作槽位在 config/settings.py:91，均不能直接解释为框架强加的性能上限。图为模型决策提供可恢复边界，但不会检查业务结论是否正确。Pi 目前是兼容成本最低的选择，未证明在等价生产负载上性能第一。

**版本试验。** 将依赖升级与架构改造分开。固定原锁文件作控制，每次只升级一族，隔离克隆合成线程，验证 v1–7 迁移、v8 恢复、已确认事件不再交付、unknown 不重发、取消、流式断开、模型用量和报告哈希。任何差异先解释，回退环境并保留试验数据。不要让新版本触碰日常线程。
