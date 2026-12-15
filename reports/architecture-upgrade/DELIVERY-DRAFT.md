# 架构升级交付草稿：尚未完成最终验收

2026-11-29。正式代码实施已覆盖阶段1–5。最后发现的显式休眠缺口已修复，阶段6最后回归与正式报告收尾仍在进行。此文件不是完成声明。

## A. 架构与信息流

保留官方 create_agent、Pi、Main/独立Worker/可选Work Item/A2A/MissionEvent/Artifact/Checkpoint。没有迁移、第二个任务队列、Planner或新事实权威表。新增读投影与已有协作通道的适配；执行身份、候选/验证边界和unknown不重发仍有效。

`domain/worker_traces.py` 联合Delegation目标、可见事件、Operation、Artifact、长正文归档、协作记录。原件不复制到checkpoint。Main三读工具，Worker一个query_worker_traces；同Mission/Session权限、游标、分页、字节预算和覆盖限制一致。

## B–D. 借鉴与协作

吸收BaiZe按需过程检索、目录/延迟工具、轻量共享观察及来源组织；没有复制其任务调度器、图存储、前端或Skill内容。三个研究报告均读取并以当前工作树纠偏。

publish_observation区分observation/hypothesis/refutation/inference，均为candidate。普通记录只供共享查询，重要变化才进入MissionEvent。send_worker_message复用原协作日志和Worker inbox，同任务、执行中接收者、来源身份和幂等回执；不要求Main逐条转述。已有Work Item创建/认领/原子inline流程保留。

## E. Main恢复

mission_changes读取上次决策、状态计数和近期观察。新事件批次最多16条，先排除checkpoint已见ID；动态摘要进入可替换host_context_update，事件保留各自来源。

真实实验发现原set_mission_state(sleep)仅记录状态，模型仍在同Run继续调用。新增MissionSleepMiddleware在已提交完整工具批次后核对当前Run权威sleep决定，通过官方jump_to=end让出本轮。Runner识别明确sleep，不伪造最终回答，继续检查未决操作并复用原Mission唤醒。该修复最后验收尚待核对。

## F. 工具目录

描述由实际工具Schema派生。Main当前配置79项，其中18项选择性延迟；官方middleware控制请求可见工具和调用可达性，loaded_tools由checkpoint恢复。Pi使用prepareNextTurnWithContext，压缩先重放官方工具声明变更，预算只计一次Schema。

目录按关键词相关度排序；分页边界进入Schema。load_names仅返回指定项；非空query可显式load_results。自定义执行复用已有Execution Template/Skill Script/Executor，未另建命令执行器。

## G. MCP

官方Python SDK 1.30，stdio与Streamable HTTP，工具/资源/资源模板发现分页。mcp_client网关展示远端原Schema与definition_hash，再按server_id和原名调用；没有给每个外部工具创建平行处理器。

SDK会话由专属owner任务管理，按Agent范围保持；配置变化、任务结束或进程退出回收。角色授权与Worker创建时服务配置摘要固定；不会因Skill声明扩权。Operation记录真实inline Attempt/Work Item，原始typed content和structuredContent保存Artifact。响应不明保持unknown，重放读取旧回执，包括服务离线时。

HTTP MCP Server挂/mcp/，默认关闭，使用本机Bearer认证。提供Mission/Work Item/Delegation/Operation读取、Artifact分页、资源模板与既有pause/cancel/resume控制。没有第二套执行器；不提供额外的MCP任务创建、OAuth、旧SSE或资源订阅能力。

## H–I. Skill与前端

保留用户根目录、显式发布、不可变版本、Main/Worker共同库存、渐进正文/资源和Executor脚本。rexak.yaml.tools只揭示已授权工具交集，缺失依赖明确显示，卸载撤销Skill带来的可见性。

任务台增加过程检索、原件入口、普通观察类型、消息来源和全局变化查询。设置页配置MCP角色/传输/凭据引用并显式连接发现，工具目录展示原Schema。真实Edge页面操作已通过，截图desktop/capabilities-ui.png。

## J. 真实实验，保留负结果

| 对照 | 源/接收Worker调用 | 输入Token合计 | 结果 |
|---|---:|---:|---|
| 仅共享工件 | 7/15 | 198924 | 正确 |
| 过程检索 | 9/13 | 223125 | 正确 |
| 检索及消息 | 11/20 | 340442 | 正确；另有向已结束同伴回信409 |

三组各只调用一次amendment和一次logistics，基线已有工件共享，因此不能声称减少重复外部调查。真实消息在Worker inbox中为consumed；控制投影当时queued，原件inbox-proof.json。

C两组均回读新旧原件并识别反证；未证明决策质量提升。旧统计字段误把显式get_mission_changes工具回执计为动态投影，应按human host_projection重新统计后写正式报告。

D最终静态3次模型调用、输入6476/输出1133；动态5次、输入9854/输出830。首轮Schema6110→746字节，峰值动态1058，但总Token增加。保留选择性装配能力，不宣称普遍省成本。前期分页缺少Schema约束、全词AND空查和多余目录回执均保留失败记录并已修正。每组样本小，非统计性效率证明。

full-runtime/acceptance.json：真实Main亲自写/列文件，Pi/Kali协作，inline和独立Work Item均完成。live-sleep原始实验failed，live-sleep-fixed为修复后另一次验证，不能混为同一成功。

## K–M. 检查、复杂度和剩余

修复sleep前整组1449 passed/3 skipped/6 deselected；修复后python-after-sleep-final.log后台执行。sleep专项14 passed；最新Pyright零错误；编码930文件通过。Worker65 passed/13环境skip，Web84 passed和构建通过。桌面入口隔离启动exit0，日常库不变，Kali27文件哈希一致且boot保留，既有active job没有停止。

新增必要模块：trace读投影、mission变化读投影、工具可见性middleware、SDK连接生命周期和MCP领域适配。没有重复存储原始过程、没有自动广播或固定Agent流水线。删除了工具预算重复计数，复用了共同消息队列；没有无证据大规模删除旧代码。

当前待办：睡眠修复真实证据和完整回归、最终范围Ruff及manifest核对、决策0032和implementation-status更新、正式FINAL.md A–M及12问题结论。完成前不标记可以无条件进入领域专项阶段。参考仓库保持clean，主库未commit/push。
