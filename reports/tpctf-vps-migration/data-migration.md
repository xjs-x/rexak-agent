# 数据、配置与凭据

建议将 Windows 环境保留为原始档案和回退来源。新环境若只需新的项目空间，使用干净数据库。Windows 的 Session、Run、Checkpoint 与历史工件留存在原环境，少量经审核的静态资源可按授权单独导入或查阅。

| 类别 | 内容 |
| --- | --- |
| A，目标需要重新建立 | 目标版本对应的 PostgreSQL 业务 schema 和 LangGraph 框架 schema、独立角色、会话密钥和文件权限。需在保留旧状态时，业务库、Worker 台账、框架 Checkpoint/Store 与被引用的 Artifact 是同一备份集合 |
| B，按需迁移 | 去除敏感信息的 Provider/Model 偏好、人工审核的 Skill 源、已获许可的附件原件和解析视图。Skill 安装版本与 Artifact 有关联，只复制导入目录无法恢复版本历史 |
| C，可重新生成 | venv、node_modules、静态构建、容器构建缓存、临时解析文件。可重新签发的凭据走各自授权渠道 |
| D，留在 Windows | 历史 Run、比赛/实验日志、历史模型响应、旧代理与浏览器状态、DPAPI 文件、旧 SSH 私钥、过期的令牌、无明确用途的未跟踪文件 |

## 权威数据和一致性

Alembic 业务表与 LangGraph Postgres Saver / Store 由不同路径初始化，但共用关系库配置。全库历史备份需覆盖 `app`、`agent_checkpoint`、`agent_memory` 以及 `ultra_worker`。盘点时同时记录 `app.alembic_version`、各 schema 表定义、需要保存的对象及 Job 的最后已知状态。Checkpoint 可保留模型/图运行状态，远程进程状态以对应台账为准。存在 `recovering`、`unknown`、`uncertain` 或缺回执的记录时，不以备份恢复强制判成功或重放。

跨库与文件的一致性要求同一停写窗口。由管理员确认无活动写入，保留只读查询，暂停写入方，取得一致的数据库逻辑快照，再归档有引用的文件。生成包含相对键、大小和 SHA-256 的清单。验证 `artifacts.relative_key`、附件原件和解析键、Skill 版本指向的工件、Session / Run / Job 标识与 Checkpoint 所属 thread。比对失败时保留旧备份，回到同一停写窗口重取。只读审计没有访问或导出实际 Windows 业务数据。

## PostgreSQL 隔离恢复演练

以下命令在受限备份目录内运行，只对批准的测试源和新建的空测试库操作。准备独立的 libpq service 配置和安全的认证方式。密码通过原生提示符输入或由受权限保护的凭据来源提供。备份文件名采用新名字，避免覆盖既有备份。SQL 恢复前确认输入归档已获授权，并在隔离实例验证来源。 [pg_dump](https://www.postgresql.org/docs/16/app-pgdump.html) · [pg_restore](https://www.postgresql.org/docs/16/app-pgrestore.html)

```bash
(
set -e
umask 077
backup_dir=$(mktemp -d ./pg-backup.XXXXXXXX)
cd "$backup_dir"
pg_dump --dbname='service=approved_backup_source' --format=custom --file=verified-source.dump
pg_restore --list verified-source.dump > verified-source.toc
sha256sum verified-source.dump verified-source.toc > archive.sha256
sha256sum --check archive.sha256
pg_restore --dbname='service=isolated_empty_restore' --no-owner --no-privileges \
  --single-transaction --exit-on-error verified-source.dump
psql --dbname='service=isolated_empty_restore' -X -v ON_ERROR_STOP=1 -c 'SELECT current_database(), current_user'
)
```

备份不复制运行中的 PGDATA。角色和授权单独审核和重建，校验目标与源的 PostgreSQL 主版本、扩展、编码和 locale。新环境独立角色的权限在测试库验证。恢复后比对 schema 版本、表数量及选定记录数、Checkpoint 最近写入和工件哈希。不要用成批恢复覆盖 Windows 原库。

Windows DPAPI 禁止导出明文。Key 和 Token 仅经批准的安全输入渠道配置新值，在归档和日志中只记录凭据来源、访问权限及轮换日期。Linux 的 `0600` 保护依赖服务用户和目录权限，独立备份应加密、记录保管人及保留期限。
