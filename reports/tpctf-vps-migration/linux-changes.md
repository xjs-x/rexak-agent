# Linux 适配与新增文件

2026-11-19。本轮未修改 Main/Worker 决策 Prompt、官方 create_agent 循环、ToolDispatch、图协议或既有迁移。初始 754 项来源文件与 Windows 逐项哈希一致。

| 新增文件 | 用途 |
| --- | --- |
| deploy/linux/compose.yaml | 独立比赛库/卷、回环端口、资源与日志限制；Kali extends 原 compose.kali.yaml |
| deploy/linux/rexak-infrastructure.service | 基础容器、健康等待与自启动 |
| deploy/linux/rexak-api.service | 原 CLI API，rexak 用户、journal、受限可写路径 |
| deploy/linux/rexak-worker.service | 原 Worker 启动器、控制组停止、原回环 A2A |
| deploy/linux/rexak-runner.service | 原 Runner、租约/恢复语义保持 |
| deploy/linux/bootstrap.py | 首次生成独立凭据/角色，已有配置拒绝覆盖 |
| deploy/linux/validate_storage.py | 不创建 Run 的合成 CAS/DB 引用/Checkpoint/Store 探针 |
| deploy/linux/backup_drill.py | 复用原备份命令，在新库/目录恢复；凭据独立备份 |
| deploy/linux/rexak-executor.logrotate | 卷内 Executor 日志轮转，debug 检查通过 |
| open-tpctf-console.cmd、scripts/open_tpctf_console.ps1 | 新增 Windows VPS 管理入口，原入口不变 |

运行目录使用 Linux 绝对路径。源码归 root、组 rexak，无组/其他用户写权限；数据实际位于 /var/lib/rexak-workbench。源码下 data 只是到该目录的兼容链接。配置、上传临时文件、模型偏好和 POSIX 凭据已重新定位；不复制 Windows DPAPI 密文供 Linux 使用。

Python 3.13.18 在项目 >=3.12,<3.14 范围内，从经校验的已有 Linux OCI 运行时导出，动态链接/导入/测试通过。uv 冻结安装被锁文件内 files.pythonhosted.org URL 阻塞，改为 uv export --frozen --all-packages --group dev --extra benchmark --no-emit-workspace 导出精确版本和哈希，再通过清华 pip --isolated --require-hashes 安装。uv.lock 未修改，有效 pip 配置为空，未采用预置 trusted-host。

Worker 使用原 npm 锁和完整性哈希；Web 使用原 pnpm 锁。补齐 registry 元数据后原供应链检查通过，没有关闭检查或改依赖版本。构建在 VPS 实际执行。测试所需模板、冻结夹具、支持 Python 文件采用单独白名单，并创建空报告输出目录；没有复制历史测试报告来冒充本次结果。

各份 *manifest.json 与 node-offline-package.json 记录路径、大小、来源和 SHA-256；仅导入当前项目镜像与 PostgreSQL，不迁移 Windows 数据库、node_modules、秘密目录或历史运行资料。无 Git commit/push。
