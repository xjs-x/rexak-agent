# 验收记录

|检查|范围与结果|原始输出|
|---|---|---|
|原版回归|首批 3 项均失败|[日志](evidence/before-tests.log)|
|满页补测|初版修正后 200 → 201 仍失败，最终通过|[日志](evidence/full-page-before.log)|
|Web 全套|19 个文件，95 项通过，包含 7 项新增回归|[Vitest](evidence/web.log)|
|TS 类型|退出码 0|[tsc](evidence/typecheck.log)|
|Web 隔离构建|221 模块，主 JS 724.20 kB，gzip 220.72 kB，保留超过 500 kB 的警告|[Vite](evidence/build.log)|
|Python 定向测试|编码、离线账目合计 8 项通过|[pytest](evidence/python.log)|
|快照接口|模拟读取行与授权，走实际快照函数和响应类型，1 项通过|[测试](evidence/test_snapshot_read.py) · [日志](evidence/snapshot.log)|
|Ruff|路由与证据目录通过|[日志](evidence/ruff.log)|
|Pyright|路由文件 0 错误，0 警告|[日志](evidence/pyright.log)|
|编码检查|仓库检查覆盖 946 个文件，专项目录检查覆盖 19 个文件，均通过。另逐个解码交付文本与日志并核对 Markdown 链接|UTF-8 无 BOM|
|真实浏览器|Chromium 151.0.7922.34，离线挂载生产构建的组件，两个宽度，脚本错误 0|[步骤](EXPERIMENTS.md) · [截图](FRONTEND.md)|

## 测试中的失败

初次改造曾让既有 TaskResults 测试找不到“读取更早的发现”。在无需网络读取时也设置了加载态，短暂替换了按钮文案。已改为只在需要拉取时进入加载态。最初 Ruff 的导入顺序问题已改正。完整 Web 结果为修复后重跑。新增测试覆盖首尾页一起变化、仅状态变化、满页溢出、首页故障、仅正文修订、尾页故障、报告版本及引用的重试。

## 复核命令

从仓库根目录开始，使用已安装的依赖。

```powershell
$e = 'reports/capability-performance-upgrade/evidence'
uv run --no-sync python -m pytest tests/unit/test_encoding.py "$e/test_archive_totals.py" -p no:cacheprovider -q
uv run --no-sync python -m pytest "$e/test_snapshot_read.py" -p no:cacheprovider -q
uv run --no-sync ruff check src/agent_workbench/api/routes.py $e
uv run --no-sync pyright src/agent_workbench/api/routes.py
uv run --no-sync python scripts/check_encoding.py
uv run --no-sync python scripts/check_encoding.py --root reports/capability-performance-upgrade
$dest = Join-Path $env:TEMP ('web-check-' + [guid]::NewGuid().ToString('N'))
Push-Location web
try {
    node node_modules/vitest/vitest.mjs run
    node node_modules/typescript/bin/tsc --noEmit
    node node_modules/vite/bin/vite.js build --outDir $dest
} finally {
    Pop-Location
}
```

## 验收边界

未执行全仓 Python 单元和集成回归、Worker 测试、实际 PostgreSQL 读写、真实模型任务、原桌面启动器或 Kali 同步验收。未覆盖 web/dist。构建通过说明前端可生成产物，当前运行服务是否加载改动未验证。
