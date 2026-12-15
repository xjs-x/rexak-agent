# 本轮实测记录

时间：2026-11-29（GMT+8）。环境：Windows + Git Bash，Python 3.12（项目 `.venv`），Go 1.26.10。
原则：只读研究；不修改任何功能代码、测试、配置；不新增迁移；不触碰日常数据库；不调用真实模型。

## 1. 基线核对

```
R: git rev-parse HEAD      → 94bd7317210ebeb62276554e7d2cafb268adaee2
R: git status --porcelain  → 661 项（其中 548 未跟踪）；未提交改动全部保留，本轮未 add/commit/clean
R: git diff --stat         → 112 files changed, 4256 insertions(+), 2844 deletions(-)（已跟踪部分）
B: git rev-parse HEAD      → db6dc2c83e1815012087dfa63168c6718d076e2f
B: git status --porcelain  → 空（开始时干净；未 clone/pull/update）
```

未对两仓库执行任何写操作。`go build` 只在 Go 模块缓存写入依赖（`~/go/pkg/mod`），不修改仓库。

## 2. rexak-agent 测试

### 2.1 单元（无数据库）

```
.venv/Scripts/python.exe -m pytest \
  tests/unit/test_graph_read.py \
  tests/unit/test_external_skill_assembly.py \
  tests/unit/test_skill_packages.py -q
→ 57 passed（100%）
```

覆盖：共享图读取的三级披露与预算裁剪、外部技能装配边界、技能包路径与哈希安全。

说明：该次运行结束时，pytest 临时目录清理被本地安全策略拦截（`SAFE_DELETE_BULK_CONFIRM_REQUIRED`，
命中 `C:\Users\HP\AppData\Local\Temp\pytest-of-HP\...`，879 项）。**测试本身已通过**，
被拦截的是清理动作；此后改用隔离 TMPDIR 规避。

### 2.2 集成（隔离数据库）

先确认隔离方式（`tests/conftest.py:45-105`）：只要有用例需要数据库，就
`CREATE DATABASE workbench_test_<uuid>` + 临时 `WORKBENCH_DATA_ROOT`，结束时 DROP，
**不接触日常工作库**。据此执行：

```
TMPDIR=<report>/_tmp .venv/Scripts/python.exe -m pytest \
  tests/integration/test_ultra_collaboration.py \
  tests/unit/test_graph_read.py -q -p no:cacheprovider
→ 41 passed in 75.61s
```

覆盖：Worker→Main 候选发现上报、序号游标推进、MissionEvent 与协作路径去重、
身份/工具权限校验、共享图读取。

该次运行的 `api.log` / `worker.log`（含"并发 Worker 顺序"与"原生 Main 与 Pi 共用生命周期"两个场景）
已归档到 `evidence/logs/collaboration-run/`，作为真实运行产物保留。

未执行：`tests/recovery`（会扫描全部 Run，耗时且与本题关联低）、真实模型用例、真实靶场。

### 2.3 既有证据（引用，非本轮重跑）

`reports/consistency-20261128/acceptance.md`：Python 完整隔离回归 **1424 passed / 3 skipped / 6 deselected**，
专项 16 passed，Worker 原生 72 passed，真实 Node/A2A/Kali 两项通过，真实模型 Mission 完成一次。
该结果属于**既有报告证据**，用于确认"机制已通过验证"的地位；本轮不复述为自身结论。

## 3. BaiZe 测试

### 3.1 编译

```
go build ./... → BUILD_EXIT=0（耗时约 1 分 3 秒，含依赖下载）
```

意义：我阅读的源码树自洽可编译，排除了"部分文件缺失导致注释与实现不一致"的风险。

### 3.2 协作相关包测试

```
go test ./agent/group/ ./agent/delegation/ ./agent/a2a/ -count=1
→ ok  agent/group      1.477s
→ ok  agent/delegation 2.362s
→ ok  agent/a2a        3.246s
```

覆盖：房间/lead 路由与 @提及解析、`delegate_task` 参数校验与资源扇出、A2A 线协议。

### 3.3 图折叠算法测试

```
go test ./agent/ -run 'TestCold|TestHot|TestDigest|TestGroup' -count=1
→ ok  agent  7.426s
```

覆盖：冷热判定、连通分块、digest 签名与折叠。

### 3.4 未执行

- `go test ./db/...`：该仓库约定数据库测试仅在显式 `ARTEX_PG_DSN` 时运行（commit `281898b3`），
  本轮未提供隔离 PG，按设计跳过。因此**未验证** activity 检索在真实 PG 上的 ILIKE/分页表现。
- BaiZe 运行时端到端（需要 PG + LLM 通道 + 目标环境）：本轮不做，避免未经授权的外部系统交互。

## 4. 本轮补全的证据缺口

`go build` 把 `github.com/Autumn-27/norma@v0.4.3` 落盘到
`C:/Users/HP/go/pkg/mod/github.com/!autumn-27/norma@v0.4.3/`，使以下此前只能"推断"的实现变为**可读源码**：

| 此前状态 | 现在 |
|---|---|
| Skill 内部（目录预算、正文注入方式、frontmatter 字段）无法确认 | 全部直读 `skill/skill.go` |
| `SearchExtraTools/ExecuteExtraTool` 只存在于注释 | 直读 `tool/deferred.go`（272 行） |
| 工具参数是否真实校验 | 直读 `tool/schema.go` + `harness/tools.go:42` |
| 压缩后技能正文重注入限额 | 直读 `compaction/compaction.go:350-351` |

这条经验值得记录：**"SDK 不在本地"不是结论，先跑一次编译**。

## 5. 本轮结论的证据强度分布

| 类别 | 占比感受 | 说明 |
|---|---|---|
| 源码直接证明 | 绝大多数结论 | 每条在 `source-map.md` 有路径:行号 |
| 现有测试证明 | Skill/图/协作/折叠 | 见上 |
| 本轮运行证明 | 41 + 57 用例，2 组 Go 包 | 见上 |
| 文档声明 | R 的 Skill 预算常量、状态 schema 版本 | 未逐项读实现，已标 D |
| 推测 | 真实任务收益、模型遵从度 | 已标 U，不作为建议依据 |
