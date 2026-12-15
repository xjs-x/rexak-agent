# 实施决策

## 2026-11-29

1. 三份报告均采用真实工作树；Astra 强调要求/证据版本和恢复变化，Sol 强调复用台账/Skill，DeepSeek 提出低信任观察及工具延迟。不能把报告推测当行为证明。
2. 不采用无任务证据的正则动作等级/固定调用预算/三次循环强制熔断；用户要求通用自主协作，这会新增运行政策而非解决过程隔离。保留真实故障支持的取消、授权、锁序与 unknown。
3. 不新增 trace 权威表。visible_events 只读，Operation/Artifact 为执行来源；截断部分只从原件补读。先显式覆盖范围与有界扫描，避免伪装全文检索。
4. Worker 复用现有 evidence HMAC/guard/callback，新增 trace actions；读取原件继续用 read_evidence，保持既有证据收据。普通 list/read 请求摘要必须保持兼容。
5. Main/Worker 读同一个领域投影，模型不能选择 Session/凭据。新授权只发给新委派，不回填旧 allowlist。

6. Worker 采用一个 query_worker_traces(action=list|search|get) 统一读入口；Main 保留三项命名工具。实际 16K Pi 夹具表明三份重复 Schema 促使过早压缩，收敛为单契约后既有证据链测试恢复。不是删掉查询能力，身份/授权继续按 action 检查。
7. 当前源码已经归档长可见正文为 pi-visible:<delegation>:<sequence> 工件；已纳入检索，不仅依赖早期报告中的截断 visible_events。

8. 观察复用delegation_collaboration的finding方向，加observation_kind与notify_main；不新建事实表、不把模型自述提升为confirmed。默认安静，重要反证进入MissionEvent。
9. 同伴消息复用原_queue_message/reconcile_messages/Node inbox；新source_delegation_id是来源数据，不是权限。公共锁序Session→Mission→Run/Delegation，远端投递在短事务之外。
10. Main只在新事件批次附全局有界反馈，不每轮持久追加全图。工具目录使用官方ModelRequest.override，Worker使用Pi prepareRequest，不另写循环。
11. MCP采用官方SDK1.30稳定系列(<2)，官方主源 https://github.com/modelcontextprotocol/python-sdk 。以稳定mcp_client网关暴露发现所得原始Schema与定义hash，保留外部名称；暂不为每个远端名称注册Python闭包，避免runtime参数碰撞与全目录Schema占用。外部结果所有类型/structuredContent原件保存，模型仅收摘要。
12. MCP写操作无回执不重发；unknown不能用Kali取消回执结算。Worker操作按真实内联Attempt归属并使用现有额度/锁，不创建第二套远端Job。stdio只继承SDK环境白名单，显式凭据引用在控制端解析。
13. Skill只揭示当前工具集合的交集；卸载撤销Skill带来的可见性，不撤销独立手工加载。缺失依赖明确诊断；不导入BaiZe技能内容。

14. Pi1.5在prepareRequest之前生成tool changes；使用官方prepareNextTurnWithContext更新下一轮执行集合与Schema。原生测试验证下一轮立即生效，压缩先getCurrentSystemMessage重放变更，避免丢Schema。
15. Main全局摘要只放现有host_context_update替换视图，不持久写入每个Mission唤醒消息。事件保持各自来源；每次交付16条，SQL先排除checkpoint已见ID以防饥饿。
16. OperationRegistry.prepare必须传播仓储created结果为replayed；真实双连接竞争测试证明只有一方新准入。这是已复现的一致性修复，不扩展任务调度语义。

17. 真实AB未证明消息默认更有效；保持按需查询为主，不自动群聊/转发。真实D首次动态发现因Schema没有分页边界失败，已将边界进入原Schema；后续显示中文/英文全词AND检索造成连续空页，改为关键词相关度排序并提供空查询浏览。显式load_names仅回执指定项，不附整页重复目录；load_results仅非空query且未给names时生效，避免无意加载干扰Schema。所有失败与额外轮次保留，不能声称动态工具已经降低总Token。
18. MCP stdio必须保持Agent范围会话，不能把无状态资料成功泛化为有状态工具可用。新增连接owner任务只管理SDK上下文；生命周期从现有Mission/Worker记录读取，结束/配置变更回收；不存第二份任务状态。API和Runner退出显式关闭，会话重连有generation且不重放操作。
19. 远端Worker已结束但MCP效果unknown时保留unknown/remote_state和原始结果，不结算Work Item。原生专项复现重复投影结果工件主键冲突，已复用同一不可变哈希工件并拒绝版本改写。

20. 真实休眠验收复现“DB sleeping、同Run仍继续调用模型”，以官方middleware在完整工具批次后按当前Run决定跳END，并调整Runner显式sleep完成判定。修复后3个Main Run、58个sleep+活跃Worker采样、两个Worker完成；不新增休眠状态权威，详见0032。
21. MCP服务ID加远端工具名可能超过既有Operation.tool_name的128字符。只对超长账本标签使用原名SHA-256前32位，完整原名保留在execution_context及请求摘要输入，SDK实际路由保持原名；不为显示标签做数据库迁移。真实SDK以48字符服务ID和128字符工具名调用成功并落账，6项Client专项通过。首轮测试误断言不存在的row.arguments字段，改为验证实际返回和完整来源后通过；首轮失败及日志覆盖限制在TESTS中记录。
