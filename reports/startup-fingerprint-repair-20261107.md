# 启动源码指纹阻塞修复

日期：2026-11-07。

RUN-e96dab 首次模型请求前，Runner 等待全工作树指纹约 128 秒。原范围包含实验归档和报告，当前约 540 MB。

运行接管改用明确的生产实现 pathspec：控制端、Executor、Worker、前端、脚本、部署、迁移和依赖锁文件等。实验、报告、测试不再参与启动指纹；完整导出仍沿用原全树采集。指纹明确标为 runtime_implementation_pathspec_v1，并保存实际 pathspec，不冒充完整工作树或已加载字节码。仍逐次读取真实文件，不按 HEAD 缓存，因此未提交及新增源码可被检测。未修改权限、执行身份、Agent 循环、模型或委派策略。

本机连续三次独立启动指纹采集为 1.585、1.105、1.098 秒，421 文件、约 4.70 MB。原 128 秒来自历史运行，当前测量仅覆盖指纹函数，两者不是同环境端到端 A/B；未发起真实模型/靶场测试，不能宣称完整运行开局已实测缩短同样秒数。

专项：源码指纹 3 项、原入口部署 33 项通过。覆盖完整导出原语义、缺失 Git、实验归档不被读取、归档变化不影响运行指纹、未提交/新增源码仍改变指纹。Ruff 修改文件、Pyright、编码检查通过；前端构建通过。按用户要求未跑大规模全量回归。

Kali 25 个已安装源码文件哈希一致、身份与能力核对通过，active_jobs=0，保留原进程。原桌面 Rexak Agent 快捷方式仍指向 start-workbench.cmd；本机通过原入口使用 --no-recover 加载新进程，避免恢复历史运行。前后保留核对显示 9 个非终态 Run（6 paused、3 recovering）快照摘要、凭据摘要及模型调用计数保持。私有核对证据位于用户目录 .workbench/startup-fingerprint-before.json、startup-fingerprint-after.json，启动日志 startup-fingerprint-launch.log。

未提交或推送 Git，未删除历史文件。
