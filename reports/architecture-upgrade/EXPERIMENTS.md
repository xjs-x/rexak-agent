# 真实实验与证据说明

供应商：bailian / deepseek-v4.1-flash-1017。均为独立数据库和本地合成材料，不是靶场、领域成功率或统计性效率实验。原始失败未删除。

## A/B：信息复用与消息

| 组 | 源模型调用 | 接收调用 | 输入Token | 输出Token |
|---|---:|---:|---:|---:|
| AB:artifacts_only | 7 | 15 | 198924 | 9942 |
| AB:traces | 9 | 13 | 223125 | 7921 |
| AB:traces_and_message | 11 | 20 | 340442 | 11256 |

三组各读取amendment一次、logistics一次，原始计数见live-r1/document-reads.jsonl；因此没有证明新增机制减少外部重复调查。普通观察/过程信息确实被接收Worker复用。消息组控制回执queued，独立Worker消息表consumed（inbox-proof.json），可见事件有相同message_id，二者为不同投影时点。向结束同伴的回信409保留。

## C：恢复与变化视图

live-cd-r2中两个C均正确定位反证、回读两份资料并保留未知。各2次模型请求。两组都主动调用了get_mission_changes，不能将效果归于自动摘要；保存消息中自动host投影为0，各1个显式工具回执。旧checkpoint_contains_dynamic_projection误计该回执，保留原字段，但采用EXPERIMENTS.json中修正后的统计。

## D：选择性工具装配

- D:static：3次模型请求，输入6476，输出1133，每轮Schema字节[6110, 6110, 6110]。
- D:deferred：5次模型请求，输入9854，输出830，每轮Schema字节[746, 746, 1058, 1058, 1058]。

结论：Schema变小而总输入/轮次增加。live-cd-r2动态组因分页边界未体现在Schema失败；live-d-r3/r4揭示全词AND查询和加载回执冗余，促成通用修正。最终两组资料答案均正确；未宣称工具选择效率普遍提升。D用的是无害本地工具夹具，不能当作真实浏览器执行证明。

## 明确sleep缺陷的前后对照

- live-sleep：passed=False，Main Run=1，sleep采样=53，Main模型调用=24，Worker状态=['completed', 'completed']。
- live-sleep-fixed：passed=True，Main Run=3，sleep采样=58，Main模型调用=13，Worker状态=['completed', 'completed']。

原始失败有两次真实sleep调用却继续同Run工作的tool_activity证据。新middleware在官方完整批次边界兑现决定；新Run与Mission事件持续证据在live-sleep-fixed/live-results.json。此项证明具体语义修复，模型随机、小样本且无货币账单对照，不推导通用性能提升。

## 真实执行与来源

full-runtime/acceptance.json：真实Main文件操作、原生Pi/A2A、真实Kali、inline与独立Work Item均完成。extra-proof.json列出Main执行工具和原始状态。所有案例使用随机隔离库；保留库名和Artifact根目录供追溯，没有恢复日常历史任务。原始模型可见正文为第三方模型实际输出，不把其自述当作状态权威。
