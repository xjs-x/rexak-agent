# 524 与完成后实例关闭修复

2026-11-19。已部署至 VPS，API/Runner 新进程启动，API 和数据库健康，六个交付文件与本机哈希一致。部署前没有活动 Run，旧任务、凭据和提交回执保留，没有发起真实模型或靶场实验。

- Main 公共模型调用层补充 HTTP 524 自动恢复，至少等待 120 秒并尊重 Retry-After/数字 retry_after；每次独立记账，未知用量保留，不重放图和工具，取消与明确拒绝继续优先。
- submit_answer 只有平台明确 correct=true 且 challenge_fully_solved=true 才触发关闭。先持久化提交结果，再通过原操作台账准备稳定关闭身份，只操作请求中的实例 UUID；其他非终态 Run 已登记使用该实例时保留实例。
- 关闭后核对真实 REST 状态；404/stopped 才确认回收。202/stopping 保留待确认，Runner 后台继续只读核对，不依赖后续模型成功。未知停止请求不盲目重发，不虚报已关闭。模型自然 END 判定不变，历史 failed 不人为改成 completed。
- 本次已答对实例 6add9058-88c7-412e-bd47-5efe84eb1816 在部署前核对为 HTTP 404，已不存在或已回收，无须重复停止。原成功提交保留，没有再次提交。

验证：Windows 完整单元/集成回归 1386 passed、6 skipped；相关专项 65 passed；VPS 独立候选目录 CTFy/VPN 单测 42 passed。Pyright 零错误，修改路径 Ruff、UTF-8 检查及前端构建通过。冻结依赖同步后恢复原 benchmark extra；全量中的该可选包测试在同步期间跳过，不计为通过。

原 start-workbench.cmd 以 API-only/no-recover/smoke 模式验收通过，数据库、SSH、Executor、Ultra Worker/A2A 检查成功，没有启动历史 Runner。Windows Kali 27 个已安装 Python 源文件与本机一致，执行端代码未变、保留原实例。未进行新的真实模型/题目联合验收；JS/Pi 独立模型传输未修改。部署证据见 cleanup-deployed-20261119.json，技术边界见 decision 0028。
