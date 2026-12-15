# TSecBench v2 独立托管部署验收

2026-12-08。工程镜像已构建并完成本地隔离验收，平台真实评测仍待验证。

## 交付

- 镜像为 `rexak-tsecbench:v2`，完整 ID 为 `sha256:e63c0612652676fe873163763359b98478aba103d2e056d58e112ac1586ce548`。
- 上传包位于 `C:\Users\HP\.workbench\tsecbench\images\rexak-agent-v2-20261208-e63c06126526.tar.gz`。
- 压缩包大小为 767,483,019 字节，小于平台 3 GB 限制。SHA-256 为 `39901f98829944491f89e40dd18a71d872e62d6e392f0420284f452dbe4bdb1f`。
- 压缩包以流式 tar 读取验证，内含 `rexak-tsecbench:v2`。镜像与本机对应的 355 个 Python/TypeScript 源码文件哈希一致。

模型默认采用小米 `mimo-v2.6-pro`，供应商、模型、地址、Key 和必要的上下文参数通过运行时环境变量配置。
Main 与 Pi Worker 继续共用本轮模型绑定。完整参数及命令见[部署说明](../../deploy/tsecbench/README.md)。

## 日常入口与数据保持

修改前对 `src`、`executor/src`、`worker/src`、`web/src` 和 `scripts` 中 433 个运行文件建立基线，交付时全部哈希相同。
Agent 主循环、提示词、工具注册、状态迁移、暂停恢复、每题上限及原评测单题与串行流程保持原实现。

桌面 `Rexak Agent.lnk` 仍指向 `start-workbench.cmd`，通过该入口执行 API-only、禁止恢复历史任务的启动验收，退出码为 0。
数据库、SSH、Executor、控制台及 Pi Worker 就绪检查通过。核对的 84 条本机任务 ID 与状态保持，现有 `.env`、模型设置及被核对的凭据配置文件哈希保持。
Kali 实际安装的 27 个执行端 Python 文件与本机哈希一致，身份 `kali-docker-01`、协议 1、命令和浏览器能力核对通过。

测试中修正了 `test_model_settings_browser` 的一处过时 CSS 定位器，改用现有按钮的可访问名称。前端产品代码保持原字节。

## 托管容器验收

最终交付镜像使用 `--network none --cpus 8 --memory 16g` 创建一次性容器。
新建 PostgreSQL、业务与 checkpoint 表，启动独立用户运行的 Executor、SSH、模型透传网关、API 和 Pi Worker，全部就绪检查通过。
Worker 使用现有 `worker_process` 生成启动配置，并直接 exec Node，服务关闭正常。
执行端身份为 `tsecbench-executor`，协议 1，命令与浏览器能力可用。
以实际执行端系统用户核对，控制端私有目录不可读，专属执行端服务环境没有模型 Key、数据库和评测凭据。
模型调用为 0，平台调用为 0。验收结束后容器自动移除。

模型网关仅转发到本轮配置选定的白名单地址，保留 Chat Completions 正文、响应状态、流式内容和重试提示，处理压缩响应及中断清理。
原 Main/Pi 的地址校验保持原实现。平台 Token 只提供给评测适配器。
镜像构建上下文排除 `.env`、`.git`、运行数据、历史工件、报告和测试目录，逐项在最终镜像中核对不存在。

本次基础系统选择 Debian Bookworm，预装执行工具。Kali 运行实例与托管镜像的工具版本可能不同，需以各自环境发现结果判断。
构建使用清华软件镜像加速下载，Python 依赖保留锁定版本和原工件哈希。原仓库锁文件未改动。
本机用户安装 Skill 目录当前为空，托管新库同样采用空用户 Skill 库。

## 检查结果

| 检查 | 结果 |
| --- | --- |
| 本机依赖同步 | `uv sync --frozen --all-packages --group dev --extra benchmark` 通过 |
| 全仓 Ruff | 失败，26283 项来自既有靶场、实验、报告及临时文件，分布见 `ruff-summary.json` |
| 产品和部署 Ruff | `src executor/src scripts tests deploy/tsecbench` 全部通过 |
| 全仓 Pyright | 通过 |
| 新增部署及专项测试 Pyright | 通过 |
| UTF-8 编码 | 默认范围及新增部署目录通过 |
| 前端和 Pi Worker 构建 | 依赖安装与构建通过 |
| 全量 unit/integration 首轮 | 1491 通过、8 跳过、1 个旧 UI 定位器失败 |
| 修正定位器后浏览器复测 | 1 通过，原测试覆盖的模型配置流程保持 |
| 最终托管及既有 TSecBench 专项 | 84 通过，其中新增托管测试 19 项 |
| 最终断网容器启动 | 通过，覆盖服务启动、模型配置读取、SSH、身份能力及凭据权限 |
| 日常入口 | 原 `.cmd` API-only 启动通过 |

全量首轮结束后，测试定位器的修改仅针对该浏览器用例复测。随后针对新增网关、二进制导出和既有评测流程完成专项复测。
机器可读证据见[acceptance.json](acceptance.json)，上传包元数据见[image-export-final.json](image-export-final.json)。

## 尚待验证

TSecBench 平台实际是否允许该镜像的用户及进程权限、网关及靶场路由、供应商模型权限和 Key 认证、计分与真实解题效果，均需实际平台验证。
本地断网验收只证明镜像能自包含启动，当前状态应标记为工程准备完成、平台端到端未验证。
正式上传和开始评测由用户配置平台凭据后启动。
