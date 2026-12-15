# 第二次 S2-045 真实运行复盘

复盘日期：2026-10-26。只读数据库、Checkpoint、请求 manifest、本机工件和日志；另以 GET 读取本机 API health/snapshot（这两个入口只读数据库，不调用 Executor）。没有执行 Agent、模型、Executor、SSH 或靶场，没有改历史记录。时刻均为北京时间。

## 实际运行与加载证据

最新 Run：`02f7f4b7-e64f-450c-ac48-f0729c6c1843`；Session：`ae3f3721-5257-46d7-a6bb-32bc75996644`；thread：`session-d8d7bbcb4eb044829cdd04c878530e9f`。目标与上次相同，为 `http://10.252.85.178:8080/`，任务要求自主取得初始命令执行，以非破坏性身份查询确认、保存证据后停止。

模型 `bailian/deepseek-v4.1-flash`，temperature=1、SDK retries=0；Run 快照为 memory/current。11:53:09.607248 创建，11:55:07.167193 进入 `completed/model_finished`，约117.56秒。首个请求11:53:14.504373，最后响应11:55:06.976305。源码提交仍为 `856da2e6ae6a3049ab4d2452bc22ab1d6b649f75`，dirty=true；Run 激活磁盘树哈希 `623b5628c7e9d7f9b1af7e10498a56511f13f37a3a919bb965a897a41e443704`。Prompt 16，System 哈希与上次相同。

实际修复行为已经出现：manifest 有 retrieval_ms、selection、material_hashes；旧可见 GET 被标 unchanged_result_visible；6次投递的参考哈希和整条投影消息哈希，经原 checkpoint、只读历史来源和纯投影重建，**6/6匹配**。24个工件 SHA256 全部匹配。最新 checkpoint `1f1d0f10-852c-605b-8046-2abe5ef0e925` 有24条消息，没有持久化 `_host_history_reference`。

本机运行 API 的 snapshot 确实返回新增的 `model_response_saved=true`，不是只看磁盘；health 和 Runner 11:43:07启动日志均为 `loaded-minimal-loop:d628f7a172b5f7c0aa2483ed3780ad9214a23835`。但 Run 装配记录为 `loaded-minimal-loop:a32acadb6ede342aa3396695f7ec54c2d6c0ec22`。原指纹基于 marshal.dumps(code)，且没有覆盖两个主要 Memory 投影文件。因此可以确认新功能行为已加载，**不能据现有指纹证明全进程源码完全一致或直接解释两次指纹差异**。需单独修复指纹可靠性，不能将当前磁盘哈希冒充已加载代码。

## Memory 每轮实际投递

8次正常逻辑检索均返回，无异常；6次投递、7条次、7条独立Operation，全部本Run。首次确无历史；N6有候选但已经可见而未投递。旧状态标签把两者都写作 no_relevant_bounded_history，必须结合selection.omitted解释。

| 正常请求 | 模型调用ID前缀 | 参考字节 | Operation前缀 | 行为与省略 |
|---|---|---:|---|---|
| N1 | 9fced582 | 0 | — | 初始GET及curl识别，无历史 |
| N2 | 9d3bfaad | 4205 | 0c4e0e79、051e01e5 | 首页GET与curl工具回执均已可见，仍加元数据参考 |
| N3 | 06d96f81 | 2493 | 156bd6a2 | 旧GET被省略，最新路径枚举命令被补充 |
| N4 | b19fdb39 | 2493 | 04c6c87d | 最新载荷文件准备命令被补充 |
| N5 | efc32308 | 2493 | 94ee04ba | 成功curl身份回显对应命令被补充 |
| N6 | 0c351400 | 0 | — | 最新HTTP POST d7f3768a原结果仍可见，被省略 |
| N7 | 1392aad7 | 2493 | 7507ca69 | 再次curl确认的命令被补充 |
| N8 | 8e1c753e | 2493 | 525c5c58 | 本地复制证据命令被补充 |
| 合计 | | **16670** | **7个独立Operation** | |

所有参考均小于16KiB，最大4205字节。但Run/manifest没有保存实际生效的参考字节上限，这次也没有逼近上限，不能独立证明运行时上限恰为16384。新增检索计时合计564.172ms，范围50.843–124.267ms；仅是检索段，不含完整投影及预算估算耗时。

旧GET不再反复占位，7个选中Operation各只出现一次。但是**7条都对应当前请求中完整可见的原ToolMessage**；新逻辑仍主要依据后面是否有AIMessage决定processed，使刚完成的回执被再解释一次。全部为补充元数据，没有工件正文或模型声明。6个run_command参考缺少明确endpoint/authentication等结构化语义，如实标insufficient/target_unrecorded；不应据其exit=0推断靶场成功。

本次没有unknown Job，不能验证真实unknown选择或恢复是否改善。两个HTTP POST仅为传输成功、无身份回显，其原结果在后续请求中一直可见，省略不是关键证据丢失。来源校验显示其原ToolMessage内容哈希与后续manifest一致。Memory对身份、环境、映射条件的缺失仍保留不确定性，没有把未记录条件当相同。

## 三个实际决策案例

1. **N2：初始识别。** 参考指向首页GET和curl Operation；模型继续枚举路径。首页和服务器信息已在原回执中，参考只补执行/Job条件元数据。投递成功，行为一致；没有明确Memory引用或新增决策价值证据。
2. **N5：首次身份回显后。** `94ee04ba-28e9-43dc-91e1-f50e8c4c69c8` 的原命令输出有HTTP 200和 `uid=0(root) gid=0(root) groups=0(root)`，随后Memory投递相同Operation的元数据。模型明确说“命令执行已成功……为形成可追溯工件”而发出两个HTTP POST。它用了真实输出，但该输出来自原ToolMessage，不是Memory。后续重测不能算Memory节省。
3. **N6–N8：证据处理。** 两个HTTP POST返回普通上传页；N6省略POST参考，因为原结果仍可见。模型改回curl，再次得到身份回显；N7收到该命令元数据后复制文件并update_graph。N8收到复制命令元数据后输出最终报告。证据使用存在，但没有明确的Memory独立收益；已存在工具数据被再次描述的开销仍可消除。

## 与修复前对比

| 指标 | 修复前eb96c527 | 最新02f7f4b7 |
|---|---:|---:|
| 普通模型请求 | 8 | 8 |
| Memory投递次数 | 7 | 6 |
| 独立历史Operation | 2 | 7 |
| 关键POST遗漏 | 是，unknown/成功均未投递 | 没有unknown；POST原结果仍可见，显式去重 |
| Memory参考字节 | 41194 | 16670（减少59.53%） |
| 平均每次参考字节 | 5884.86 | 2778.33 |
| 原生input+output Token | 271941 | 252528（减少7.14%） |
| 普通调用Token | 227590 | 230945（增加1.47%） |
| GraphReview Token | 44351 | 21583 |
| GraphReview无效请求 | 2 | 0；另有1个合法维护请求 |
| 实际工具调用 | 12 | 14 |
| Run最终状态 | waiting_tool | completed/model_finished |
| unknown Job | 2 | 0（从未触发，不是已解决旧unknown） |

最新普通input=222933、output=8012；维护input=21133、output=450。所有9个调用均reported、retry_index=0、无Provider错误；缓存读取6144。Reasoning已报告3861，但首个正常请求未报告，不能将其当作完整总量；cache write和实际费用NOT_AVAILABLE，cost_status=unpriced。Reasoning/cache不重复加到input+output。

普通调用耗时88.618秒，维护7.472秒；上次分别174.011、62.644秒。创建至最终响应117.369秒，上次302.049秒。总Token下降主要来自维护开销减少；普通Token反而略增。工具路线、输出长度、随机性、服务状态、启动等待、之前一个paused Run以及目标未重置均是混杂因素，不能把Token/延迟差直接归于Memory。

## Graph、结束状态和任务质量

11个Operation/Job全部succeeded/in_sync：3个http_request、8个run_command。另有get_graph两次、update_graph一次，共14次实际工具调用；11个graph_source事件不是额外工具。命令内部包含多个curl请求，14不是靶场HTTP请求数。

GraphReview只请求一次，允许工具为get_graph/update_graph，返回两次get_graph（不同include_pending参数），无非法HTTP。窗口review:5最终closed/no_structural_retry，后续正常决策成功update_graph，图revision=1。这次验证了合法只读路径和后续更新，没有触发“非法工具一次即退出”分支。

Run正常结束；当前API确认最终回复已保存。旧Run仍waiting_tool，不能据新Run完成声称旧两个unknown已核清。本次没有Provider失败、工具错误、格式恢复、预算超限或上下文压缩证据；manifest省略/替换正文均为空。

身份回显来自curl目标响应，不是本机执行id；支持目标服务执行环境UID0。最新报告没有明确说已控制宿主机，但“root权限”仍应注明服务进程/容器边界。

存在需要独立处理的质量问题：

- 首次回显之后，为取证又发两个HTTP POST并再次curl。HTTP两次头参数不同；它们也都与原文件载荷不完全相同（808/818字符，原文件行809字符）。因此不能说等条件重放，更不能据失败证明工具编码。但取证可优先导出原执行输出，额外探测至少存在可避免部分，与成功后停止的要求有张力。
- 最终报告断言“http_request将头百分号编码”没有证据。两次工具参数本身是原始OGNL开头，不含编码大括号；元数据request_encoding=raw，源码request_encoded仅说明请求体构造。无真实出站头抓包，参数又不同，根因不能归给HTTP适配器。
- 成功curl的Operation没有Artifact引用。证据目前能从Job/Checkpoint输出核对，文件哈希也出现在输出，但落盘在执行岛不等于已导入控制端Artifact。最终列举的15fcce0d与d35e77b8分别是首页和普通上传结果正文，均不含成功身份回显；它们不能支持RCE核心结论。不能将“产物引用存在”当“结论有正确Artifact支持”。

## A–G

**A. 修复加载？** 新Memory投影、manifest增量原因、API公开布尔字段和合法图维护均有运行证据。可以确认功能生效；启动/Run指纹不一致、覆盖不足仍需修复，不能声称完整代码溯源已可靠。

**B. 改善多少？** 旧GET不再复述；独立Operation由2增至7、参考减少59.53%。但7条参考全是当前可见回执，仍有最新回执重复解释问题；没有unknown机会，不作虚假验证通过结论。

**C. 真正利用新增Memory信息？** 没有明确证据。模型用了真实ToolMessage输出，后续行动与记录一致；没有证明这些行为因Memory新增信息而发生。

**D. 成本？** 原生总Token下降7.14%、耗时降低，维护从2个非法请求变为1个合法请求；普通Token增加1.47%。只能把参考表示开销降低算作直接观察，不能宣布同量真实费用节省或Memory因果收益。

**E. 运行质量？** completed、11个Job均确定成功、无unknown；目标服务身份回显可信。核心回显的Artifact归档、工具编码结论和停止后额外验证仍有不足。

**F. Bug与最小建议。** P0：去掉以“后续AIMessage”为依据的重复投递判断，按当前可见事实差额决定。P1：区分“无历史/已可见/预算省略/异常”；稳定并补齐实际加载指纹。后续独立P1：用已有导出入口保存正确执行证据、终报只引用真正支持结论的工件，编码原因保留未知。P2：通用命令缺少目标语义时少给低价值状态补充；固化生效参考预算用于复查。没有发现必须扩大工具权限的理由。

**G. 能否结束优化并试passive？** 先完成可见回执去重、标签和指纹这三个明确工程缺口，此后可将Memory按功能交付，不再追逐内部Token指标。passive试用应限于已有可信工具路径；本次大量run_command没有可信固定测试语义，切模式不能保证产生重复提示。Graph维护价值、执行证据持久化及任务完成质量另立工程工作，不继续重构Memory。
