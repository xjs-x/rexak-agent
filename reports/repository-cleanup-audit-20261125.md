# Rexak Agent 仓库容量与文件清理审计

扫描日期为 2026-11-25，范围为本地 C:\xjs\rexak-agent。仓库内可枚举的 342,227 个普通文件合计 **25.11 GiB 逻辑大小**。直接清单包含 **19,084 个普通文件和 719 个目录链接**，逻辑大小约 **331.87 MiB**，扣除仍由其他路径持有的 NTFS 硬链接后，估计可释放约 **27.62 MiB**。扫描未执行删除、移动、测试运行或 Git 清理。

**容量主要来自备份和 Git 对象。** Git 已跟踪且当前存在的 1,222 个文件只有 12.71 MiB。整个 reports 目录约 137.87 MiB，测试相关的 Python 与 TypeScript 文件约 2.05 MiB。清理测试源码对缩小目录的作用很有限，还可能丢失历史兼容覆盖。

| 交付文件 | 用途 |
|---|---|
| [逐文件直接删除清单](repository-cleanup-audit-20261125/direct-delete-manifest.json) | 相对根目录路径、字节数、Git 状态、候选依据、保留副本及独立的目录链接列表 |
| [测试与报告逐文件复核表](repository-cleanup-audit-20261125/review-inventory.json) | 278 个测试相关源码、5,018 个报告文件、可见引用、精确重复组、测试函数及扫描缺口 |
| [容量和扫描摘要](repository-cleanup-audit-20261125/scan-summary.json) | 原始字节、目录容量、硬链接估算和 Git 对象统计 |

## 可直接清理的文件

| 逐文件清单中的范围 | 普通文件数 | 逻辑大小 | 依据 |
|---|---:|---:|---|
| data/tmp/readme-validation/node_modules 之内 | 11,865 | 192.77 MiB | 临时 README 渲染验证依赖。同目录的 package.json、pnpm-lock.yaml、脚本与已有输出均保留 |
| .workbench/web-validation/node_modules 之内 | 6,358 | 113.75 MiB | 历史 Web 验证副本依赖。该副本仍有源码和锁文件，正常控制台使用 web 目录 |
| .workbench/web-validation/dist 之内 | 3 | 0.74 MiB | 上述独立副本的构建结果 |
| 项目源码、工具及测试目录内的 __pycache__ | 669 | 13.02 MiB | Python 可再生的 .pyc，逐文件列出，排除快照、依赖环境和归档 |
| 主 Web 的 Vite 转换缓存 | 17 | 3.81 MiB | Vite 临时转换输出，下次使用时重建 |
| 根目录 .pytest_cache、.ruff_cache | 168 | 1.51 MiB | 仅删除工具缓存，pytest 会重新建立上次失败记录和缓存 |
| reports 中已解包的 ripgrep 工具副本 | 1 | 6.29 MiB | 保留原压缩包，已对其中 rg 成员与解包文件做 SHA-256 比对 |
| reports 中同目录重复的静态检查日志 | 3 | 150 字节 | 每份均有 SHA-256 相同的保留副本，未发现显式引用 |

reports 中可直接删的四个文件如下。保留列的文件不属于删除清单。

| 删除候选 | 保留副本 |
|---|---|
| reports/ultra-goal-stage3/rg-linux-14.1.1 | 同目录 ripgrep-14.1.1-x86_64-unknown-linux-musl.tar.gz 中的 rg 成员 |
| reports/tpctf-vps-migration/execution-20261118T164931Z/remote/rexak-encoding-final.log | 同目录 rexak-encoding.log |
| reports/tpctf-vps-migration/execution-20261118T164931Z/remote/rexak-pyright-retry.log | 同目录 rexak-pyright-final.log |
| reports/tpctf-vps-migration/execution-20261118T164931Z/remote/rexak-ruff-final.log | 同目录 rexak-ruff.log |

719 个目录链接均位于两套临时 Node 依赖内，逐项列在清单的 directory_link_entries_remove_link_only 中。后续清理应操作链接项本身，避免跟随到共享依赖仓库。执行前只需确认两套临时验证及对应测试/构建当前无进程在使用，按清单核对路径与当前 Git 状态即可。

332 MiB 是路径视图中的大小。当临时依赖与共享存储保有相同 inode，删除临时路径只减去引用，底层文件仍存在。27.62 MiB 是依据扫描时的硬链接计数估算的数据内容大小，磁盘实际变化还会受到 NTFS 的簇分配、压缩和目录元数据影响。

## 测试文件复核

**直接删除的测试源码为 0 个。** 已检查 Python 测试函数体、参数、装饰器、引用，以及 Worker/Web 的测试文件和当前入口。单元、集成、恢复和旧协议用例仍承担覆盖。例如：

| 路径 | 处置理由 |
|---|---|
| tests/integration/test_finish_gate_spans.py | 验证退役节点不会产生审查 span。decision 0015 保留旧 Checkpoint 的恢复桥，旧名字是测试目标 |
| tests/integration/test_legacy_bundle.py | 验证旧版本数据库无需升级也能导出证据 |
| tests/integration/test_retired_runs.py 与 tests/unit/test_retired_run_policy.py | 验证赛事历史不可恢复执行，保护清理后的正常调度 |
| tests/recovery/、executor/tests/、worker/test/ | 覆盖恢复、Ledger、A2A 和 Worker 等不同入口。测试在 Windows 上跳过可能是平台条件 |
| tests/experiments/ | 11 个测试模块和 1 个辅助文件，约 222 KiB，属于历史研究复现。默认 pytest 的 testpaths 包含 tests，此目录仍参与默认收集。如要缩减日常测试范围，先迁移入口和引用，再保留独立复现套件 |

在 S14-C 的 R2 和 R3 中发现一对 AST 相同的负例，函数名为 test_native_conversion_and_malformed_json_are_not_content_decoding_errors。两个文件分别导入各轮的 harness，并继续包含独立用例。适合随实验套件一同归档或单独评估共享夹具，证据不足以删除其中任何一个文件。函数相同也无法证明两个模块的全局配置、夹具和执行语义相同。

## 过时报告如何处置

reports 有 **262 个 Markdown 文件**，其余多为原始日志、JSON、附件和实验产物。识别出 22 组字节完全相同的文本，共涉及 121 个路径。只有上表三份重复静态检查日志进入直接清单。不同 Run 或不同轮次的日志即使内容相同，路径也可能仍关联各自的证据清单。

| 归档复核对象 | 处置依据 |
|---|---|
| reports/rexak-agent-architecture-handover.md 与 reports/tpctf-post-competition-cleanup-audit.md | 两份清理前审计已标记为历史。它们记录需要保留的基线和取舍，且与当前实施报告互相引用。归档时一起处理并更新链接 |
| reports/agent-prompts-inventory.md | 约 0.69 MiB 的旧提示词盘点。当前提示以源码为准，历史版本差异仍可用于复盘。可移入归档目录 |
| reports/p1-real-model-evaluation/ 与 reports/p1-real-model-evaluation-round2/ | 合计约 92.63 MiB。两轮控制条件不同，保留结果、封存基线、请求轨迹与日志的对应关系，适合成组外部归档 |
| reports/ultra-goal-stage3/ 与 reports/ultra-goal-stage3-review-fixes/ | 旧阶段实现与修复验收。保留阶段记录、SDK tarball 及对照证据。直接清单仅包含已核实的解包副本 |
| reports/tpctf-vps-migration/ | 已退役环境的历史资料，适合归档；三份字节相同的静态检查日志已经列为可直接清理 |
| 当前实现交付、决策所引验收与仍在调查的报告 | 保留报告与引用目标。Git 未跟踪文件也可能是唯一一份证据 |

## 大目录与实际减量机会

| 路径 | 普通文件逻辑大小 | 建议处置 |
|---|---:|---|
| data/backups | 8.26 GiB | 先做备份保留计划、校验可恢复性并核对副本。最大的 full-rollout-2026-10-19 约 2.06 GiB |
| backups | 3.85 GiB | 多套旧回滚点。按生成批次、数据库/CAS 配套关系及唯一恢复价值评估 |
| .git | 3.54 GiB | Git 存储需单独维护。连接性扫描在排除 reflog 后报出 4,660 个匹配的松散对象文件，约 3.13 GiB，这些对象可能用于 reflog 恢复或旁支历史。仓库有三个本地分支和一个额外 worktree，禁止按目录或对象文件直接删除 |
| .workbench/cleanup-backups | 3.22 GiB | 11 月 23 日赛后清理的源码回滚点和私有数据备份。保留快照、清单和凭据备份 |
| work/p0-deploy-backups | 1.70 GiB | 部署备份集中，需核对与其他保留点是否同一时刻、同一数据版本 |
| ctf-redstone 与 _ctf | 1.85 GiB 合计 | 独立研究资料和依赖树，优先整项目归档并保留其自有依赖清单与成果 |
| experiments | 476.34 MiB | 包括实验、基线和研究结果，以及 252 个已跟踪文件。graph_update_engineering_fix_20261028 约 379.40 MiB，适合复核归档 |
| 主项目 .venv、web/node_modules、worker/node_modules | 567.66 MiB 合计 | 可重建，删除会影响当前开发或启动。节约空间时作为单独操作，保留锁文件，按仓库冻结依赖方案重装 |
| 主项目 web/dist、worker/dist | 约 0.94 MiB 合计 | 启动器直接读取，清掉会导致正常启动检查失败，收益很小 |
| data/artifacts、data/settings、data/kali-docker、部署与迁移 | 有各自持久化用途 | 保留证据、工作区、配置、身份、密钥、Ledger、备份关系和版本历史 |

体积治理建议优先从备份入手，之后复核 Git 存储，再归档结项实验和历史报告。纯粹为了磁盘空间时，一次可验证的备份归档通常比删掉全部报告和测试源码更有收益。上述大目录都需要独立的保留决策，它们没有进入逐文件直接清单。

## 证据与扫描边界

- 基线为 master 的 94bd7317210ebeb62276554e7d2cafb268adaee2。扫描时 Git 状态显示 45 个已跟踪修改和 10 个已跟踪删除。清单里的直接候选均不在 Git index，现有工作区改动原样保留。
- 对可访问路径做文件大小统计，未跟随 1,279 个 Windows 重解析点。其中 96 个 experiments 路径在枚举后无法打开，保留原样并在复核表列明。容量不含工作树之外的 Docker 卷、镜像和另一个 worktree。
- 引用复核覆盖 7,796 个项目文本，跳过四个超过 4 MiB 的文本数据文件。依据显式路径、文件名和可解析的测试导入，不能覆盖动态拼接、数据库引用或仓库外的使用者。未引用的唯一文件仍归入复核范围。
- 重复比对使用 SHA-256；测试重复用 Python AST 作候选筛选后人工比对模块导入。扫描未运行测试，也未将测试通过率作为删除依据。
- 直接清单和复核表只包含路径、尺寸、分类、引用与哈希等元数据。私有配置、数据库、凭据和工件正文没有写入交付件。
