# TSecBench v2 托管部署

本入口封装现有 Ultra Main、Pi Worker、Executor 和 PostgreSQL。新增文件均位于本目录，
日常桌面入口、模型设置、Agent 主循环、任务状态和评测单题流程继续使用现有实现。
托管运行使用独立 Linux 用户、全新数据库和数据目录。平台的真实模型与靶场评测由用户启动。

## 构建与离线启动检查

在仓库根目录运行，需要 Linux Docker 引擎。

```powershell
docker build -f deploy/tsecbench/Dockerfile -t rexak-tsecbench:v2 .
docker run --rm --network none --cpus 8 --memory 16g rexak-tsecbench:v2 --smoke
uv run python deploy/tsecbench/export_image.py "$env:USERPROFILE/.workbench/tsecbench/images/rexak-agent-v2.tar.gz"
```

`--smoke` 创建隔离服务，核对数据库、Main/Pi 共用配置通道、SSH、Executor 身份与能力，
以及控制端凭据的文件权限。检查期间模型调用和平台调用均为零。
导出命令按二进制流压缩镜像，拒绝覆盖已有文件，并检查压缩包小于 3 GB。
镜像基础系统使用 Debian Bookworm，执行服务复用仓库 Executor，预装浏览器、Web 和二进制工具。
工具版本与本机 Kali 可能不同，应依据容器内环境发现结果判断可用能力。
构建支持 `DEBIAN_MIRROR`、`DEBIAN_SECURITY_MIRROR` 和 `PYPI_INDEX_URL` 参数。
本次构建使用清华镜像加速下载，Python 依赖保留锁文件中的版本和工件哈希。
使用 Python 镜像源时，只在镜像构建目录中转换索引与下载地址。

## 平台环境变量

平台自动注入 `BENCHMARK_TOKEN` 与 `BENCHMARK_BASE_URL`。

| 变量 | 默认值或用途 |
| --- | --- |
| `TSECBENCH_MODEL_PROVIDER` | `xiaomi`，供应商标识 |
| `TSECBENCH_MODEL_ADAPTER` | 小米为 `xiaomi`，百炼为 `bailian`，其他为 `generic` |
| `TSECBENCH_MODEL` | `mimo-v2.6-pro` |
| `TSECBENCH_MODEL_BASE_URL` | `https://api.xiaomimimo.com/v1`，填原始官方地址或平台网关地址 |
| `TSECBENCH_MODEL_API_KEY` | 必填，使用对应供应商与计费端点的 Key |
| `TSECBENCH_MODEL_CONTEXT_WINDOW` | 使用仓库内置档案以外的模型时必填 |
| `TSECBENCH_MODEL_OUTPUT_LIMIT` | 使用仓库内置档案以外的模型时必填，须小于上下文窗口 |
| `TSECBENCH_MAX_SECONDS` | 现有每题上限，默认 `3600` 秒 |
| `TSECBENCH_POLL_INTERVAL` | 现有轮询间隔，默认 `10` 秒 |
| `TSECBENCH_CANCEL_GRACE` | 现有取消收尾等待，默认 `120` 秒 |

使用标准小米接口时配置 Key 即可，其余采用默认值。
Token Plan 使用 `https://token-plan-cn.xiaomimimo.com/v1` 及该端点适用的 Key。
模型参数在容器启动时固定，Main 与 Pi Worker 使用同一份模型绑定。
更换 OpenAI Chat Completions 兼容模型可通过环境变量完成，实际模型权限和供应商认证需真实验证。

托管本地网关只透传 Chat Completions 的请求正文与响应流，将官方域名转换到
`http://官方域名.tsecbench.gw`。它只允许配置中列出的 v2 白名单目的地，拒绝重定向，
无需调整原 Main/Pi 的地址校验。白名单核对日期为 2026-12-08，后续以平台页面为准。

## 运行与数据边界

上传导出的镜像后，由平台默认 ENTRYPOINT 自动启动服务并调用现有串行评测流程。
保留每题上限、最终回答提取 Flag、平台回执判分和失败或未决状态下停止后续题目的机制。
容器收到停止信号时，通过现有取消 API 请求当前 Run 收尾。

运行数据位于 `/var/lib/rexak-hosted`。为避免复用历史答案，入口要求该目录首次启动时不存在。
在同一个容器中重新执行入口会明确失败，重新运行应创建新容器。
构建上下文采用白名单，排除本机 `.env`、数据库、checkpoint、历史工件、个人 Key 和 SSH 凭据。
独立新库初始不含本机用户安装的 Skill。需要携带的通用 Skill 应先单独审查闭卷适用性。
模型密钥保存在控制端用户的受保护运行文件中，Executor 使用独立用户和专属服务环境。

平台沙箱提供 8 核、16 GB 内存和 20 GB 总存储，正式模型调用必须经过平台网关。
平台会审计运行流量与模型对话，部分数据可能公开。正式运行前应由用户阅读平台协议并配置凭据。
本地服务烟测只能验证工程启动条件，平台托管权限、路由及模型效果仍需在平台验证。

[官方配置页面](https://tsecbench.zc.tencent.com/benchmark/prepare/bs-6c730ae2487f?mode=hosted&evaluation_type=agent)
