# P1 Prompt 变更审计

固定核心说明的唯一手工真源是 `contracts/graph_prompt.py`；Pi 副本由 `scripts/generate_graph_contract.py` 生成并测试一致。Main PROMPT_VERSION 从 20 增至 21。Main 原角色、控制、工具协调、写图与图维护说明保持原文；Worker 原角色正文保持原文，仅在具有 graph_access 的当前委派系统提示后追加同一核心说明。

用户第九节唯一的文字适配是在初始呈现句增加“预算不足时会明确省略图正文，仍可主动查询”。没有增加 Plan、Reflection、Graph Assessment、每轮读图、遍历全图、Main 中转或新的自然语言运行控制流程。

## 实际固定新增说明

### 共享双图与信息检索

你可以通过共享双图获取当前任务已经积累的事实、探索过程和攻击状态。

- **信息图**：记录目标实体、身份、接口、漏洞线索、实体关系以及对应的证据与假设，帮助你理解目前已经掌握了什么。
- **攻击图**：记录攻击状态、已尝试的方法、执行结果及状态之间的关系，帮助你理解哪些条件已经验证、哪些路径受阻，以及可能继续推进的方向。

任务开始时，你会根据上下文预算获得完整双图或简要的双图概览；预算不足时会明确省略图正文，仍可主动查询。需要了解最新整体进展时，可以使用 `graph_overview`；需要深入调查某个实体、攻击状态或相关线索时，可以使用 `graph_query`，从相关节点逐步展开关系，并在必要时读取原始证据。

图中的模型判断、未经验证的假设和真实工具观察应区别对待。不要仅因某项信息存在于图中，就认定它已经得到验证。

根据当前任务自主决定何时查询图，不需要每轮重复读取，也不必机械遍历全部节点。优先利用与当前目标相关的信息，并根据实际测试结果独立判断下一步行动。

## Tool Description 与参数

实际 Main 工具 Schema 见 tool-schemas.json；Worker 参数 Schema 见 worker/src/graph-contract.ts，工具说明见 worker/src/graph.ts。新增 graph_overview / graph_query / read_shared_graph。Worker list_evidence 说明新增 source_operation_id 到 Artifact 目录的解析，明确 Operation UUID 不能当作 read_evidence 输入。没有其他既有工具自然语言修改。

## 动态上下文模板

- Main：仍使用已有 host_context_update、完整当前状态与不可信 JSON 模板。新字段 shared_graph 是一次预算适配结果；同次新增投影不同时包含 full 与 overview。
- Main 完整维护页溢出说明：“完整历史核对页未呈现、未确认；get_graph 可重新取得 pending_page。”该分支不保留 page_id，不能确认未呈现历史。
- Pi 初始发送视图：“当前 Session 共享双图（仅本次模型请求的上下文视图）：”加 JSON。仅首次模型请求发送，不加入 Pi 持久消息历史；后续由模型主动查询。
- 初始化失败、omitted、source_refs 读取入口、稳定筛选规则和分页错误恢复说明都是工具返回的数据元信息，详见 domain/graph_read.py 与 worker/src/pi-runtime.ts。它们不包含任务规划建议或语义判断。

固定 System 文案不随图 revision 改写。Main 实际多轮假模型请求验证 System 相同；既有不可变前缀测试通过。原 host_context_update 旧投影保留语义不变，只有超预算时旧大型图投影才进入现有历史归档路径；这类必要归档可能影响归档点之后的缓存命中，不声称缓存命中率实测提升。

补充审计：graph_access 只留在可信交接包，taskPrompt 不向模型重复展示该新增控制端授权字段；原任务正文、背景和自然语言后缀保持。Pi 容量错误仅增加 input_bytes / estimated_input / input_budget 数字，未新增角色、流程或运行控制指令。图任务采用包含原生工具声明的完整序列化 Token 估算，按自身模型窗口扣实际输出并保留 10% 余量，不重复扣旧工具预留；非图任务的原字节保护保留。
