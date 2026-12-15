# 10　实验证据、复现和下一轮设计

本轮没有新调用真实模型、靶场、Kali 或日常数据库。使用已有发布页、历史验收摘要及本机隔离计算。未改依赖，未运行生产入口。Docker desktop-linux 的本地管道不可达，常规路径未发现可直接使用的 initdb。未为了计时启动日常服务。已安装 Playwright 默认找 1243，实际显式选择已有 1234 的无头 Chromium，未安装浏览器。

## 实验账本

|编号|材料与样本|结论边界|
|---|---|---|
|E0|[盘点脚本](evidence/inventory.py)、[结果](evidence/inventory.json)，AST、文件指纹、声明索引|静态结构，不是运行覆盖或实库反射|
|E1|[bench.py](evidence/bench.py)、[原始分布](evidence/measure.json)，5 次热身、60 次保留，独立 saver 负载 30 次|官方图、固定假模型、本地只读模拟工具、局部投影与内存存储。未测完整 Main 和 PG|
|E2|[pi.mjs](evidence/pi.mjs)、[分布](evidence/pi.json)，5 次热身、30 次保留|直接加载 worker/src/pi-runtime.ts，无模型配置、无远程通道，固定两条模拟观察。未测进程和数据库提交|
|E3|[audit.py](evidence/audit.py)、[结果](evidence/audit.json)|直接调用 attempt_history 计 scalars，未连接数据库。比较静态声明，不调用业务工具。复算历史 CSV 与版本|
|E4|[构建夹具](evidence/ui.mjs)、[浏览器驱动](evidence/ui.py)、[一](evidence/ui-first.json)、[二](evidence/ui-second.json)、[三](evidence/ui.json)|实际组件，离线 mock API。每次 13 轮，首轮挂载、下一轮预热、其余 11 次更新。三次均复现漏项、旧徽标和两类列表追读|
|E5|[历史二次汇总脚本](evidence/history.py)、[分组时间](evidence/history.json) 与 E1/E3 的历史复算|历史模型+本地合成档案的原始输出。没有把历史通过当作本轮新回归|
|E6|[样本生成器](evidence/fixtures.py)、[48 份任务](evidence/cases.json)、[独立答案](evidence/oracle.json)|只生成并校验唯一性与引用可达性，未运行任何模型效果比较|
|E7|[离线设计稿](workspace.html)|1440×900 和 390×844 下检查初始 5 条、引用跳转、助手与成果页签、来源展开、移动返回和水平宽度。未做真人可用性试验|

E4 初调时的缺失浏览器版本和模拟分页响应缺少 active_work_items 已在临时夹具修正，未列为产品缺陷。E2 早期 CommonJS 加载不兼容，最终改为 ESM 加载 TS 源文件。测量固定顺序、同一主机，未隔离 CPU 调频与其他进程。p95 只描述本次样本。

## 历史耗时的另一种分母

取 [live-r1](../architecture-upgrade/live-r1/live-results.json) 的 3 组、每组源与接收两个 Worker，累计 75 条模型 metric。分母为各自委派 updated_at − created_at 的总和 385.851 秒。分子为各 metric.duration_ms 累计 212.819 秒，**55.16%**。单 Worker 比例 36.2%–81.9%。首个请求开始距创建 0.138–0.347 秒，末个模型请求结束至最后更新 0.357–19.868 秒，其中五个在 0.53 秒以内。19.868 秒是待归因长尾，不能直接算作进程退出或网络时间。该比率不等于整项任务等待比例，Worker 之间有并行，时间戳还可能包含观测与结算延迟。

[另一次修复期间的失败样本](../architecture-p1-fixes/live-sleep/live-results.json) 为 cancelled、6 次 Main 调用、两个 Worker、passed=false，不能因同目录后续成功而剔除。[连续性摘要](../context-real-model-20261128/summary.json) 记录 12/12 事实、5 次 wire 观察、System 和工具哈希各 1 种、Checkpoint 宿主投影峰值 0。只能支持这个片段的前缀一致性。

## 如何复现

在本机原有 .venv、worker/node_modules、web/node_modules 和相同 Chromium 下，用新临时目录运行副本。E1/E3/E5 要求原有 reports 历史文件仍在。脚本失败时停止该组，不能用缺失值补零。E0 扫描时刻不同会使状态指纹不同。浏览器默认输出 ui.json，每轮独立保存。

```powershell
$r = 'C:\xjs\rexak-agent'
$source = Join-Path $r 'reports\next-generation-architecture-review\evidence'
$tmp = Join-Path $env:TEMP ('rexak-measure-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $tmp | Out-Null
Get-ChildItem -LiteralPath $source -File | Where-Object Extension -In '.py','.mjs' | Copy-Item -Destination $tmp
Set-Location -LiteralPath $tmp
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = Join-Path $r 'src'
$env:WORKBENCH_DATA_ROOT = Join-Path $tmp 'empty'
$py = Join-Path $r '.venv\Scripts\python.exe'
& $py inventory.py $r inventory.json
& $py bench.py $r
& $py audit.py $r
& $py history.py $r
node pi.mjs $r
node ui.mjs $r
& $py ui.py
& $py fixtures.py
```

## 未执行的对照及判决规则

**A　同负载测时。** 隔离空库、合成线程、固定响应和 0/20/200 ms 文档读取。比较原装图、只加诊断的图、一次只变一项的读模型。相同 10/60/240 轮、1/2/4 个独立阅读者，冷启动与热路径分开。分别取上下文、序列化、PG 连接与写入、图提交、休眠到期、消息接收、确认、原件读取，记录 P50/P95、峰值内存、事件循环延迟和缺失样本。独立测本机回环 A2A 的固定大小空白数据与相同 DB 边界，不拿裸 JSON 编解码代替生产通信。每档至少 30 次且打乱顺序。测试版本只读合成记录，模型与外部工具固定为无副作用替身。

**B　档案任务。** 48 份自动生成变体来自同一结构，先用 8 份作校验，剩余 40 份作探索性配对。材料存放在隔离的只读档案柜，先只给题目和编号，逐份读取，不能向模型提供答案文件、评测代码、其他题或外网。半数在两个成功读取后模拟重开合成线程。要求答日期、负责人或未知、草案是否生效及关键资料编号。按 case 匹配 oracle，字段逐一严格计分，必要引用取集合包含，缺依据、引用错误、误把草案当有效都判失败。人工抽查答案是否附带超出材料的断言。

先比较单体、独立并行和当前协作三臂，再单独比较展示或上下文差异，不在一次试验同时改变模型和组织。每臂使用同模型、温度、资料顺序与相同总体评测资源，随机轮换臂顺序，独立会话。配额仅适用于实验，不改变产品运行上限。保留全部计划样本，超时与基础设施故障进入端到端分母，另列条件准确率。统计主指标严格成功率，辅以字段正确率、错误确认、重复读、遗漏、复原连续性、总调用、总 Token、已知费用、缓存、墙钟与人工干预。

二元结果用配对差、精确 McNemar 和区间，成本按题配对并按题型分层。变体不等同于 48 个独立业务领域。只有补充未见过的真实非敏感文档、错误确认不增加、配对结果支持净增益、恢复零破坏，才允许宣称效果提升。样本不足则维持现状。未做跨语言等价基准、真人任务、生产观察或付费模型试验。
