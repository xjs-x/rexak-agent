# 实际验证结果

| 项目 | 执行与结果 |
| --- | --- |
| 非交互 SSH | 主机指纹匹配。公钥认证失败，退出 255 |
| 严格校验的交互 SSH | 成功，远程检查结束后退出 0 |
| DNS / TLS | 对四个公共依赖源复现 DNS 失败。TLS 未建立 |
| 系统时间 | Chrony active，但系统未同步 |
| Docker Daemon / Compose | 两者只读查询成功。无容器，因此没有应用容器资源或健康样本 |
| Windows Artifact 边界、磁盘满路径与编码 | `uv run --no-sync pytest -p no:cacheprovider tests/unit/test_artifact_paths.py tests/unit/test_artifact_disk_full.py tests/unit/test_encoding.py -q`，10 passed |
| 合成工件与哈希 | Windows 临时目录，禁用 `.env` 载入；写入合成文本，重新创建 ArtifactStore 读回，核对字节和 SHA-256，并验证错误摘要被拒 |
| Linux 应用安装、Python 环境、Worker/Web 构建 | 未执行 |
| PostgreSQL、Checkpoint 与备份恢复 | 未执行 |
| 管理登录、页面、模型 API 与 MCP | 未执行 |
| 服务重启和数据持久化 | 未执行。Windows 文件回读仅覆盖临时文件存储 |
| 真实比赛与靶标 | 未执行 |

应用未启动，无运行版本、管理界面或实战能力的验收结论。
