# 对照实验与复现

## 页面前后配对

控制变量为相同 Chromium、相同尺寸、相同模拟数据和相同刷新序列。唯一比较对象是变更前后工作树中的页面代码。每版各执行一轮，计数来自模拟 API 入口和真实 DOM。不能用于估计线上网络等待的均值或分位数。

1. 读取首页，手动加载尾页。两个版本都展示 101 条，末项有有效的示例验证引用。
2. 在最前插入一条，同时把原末项改回候选、清空验证引用并增加修订号。等待自动刷新。旧版缺 r99、误显示 r100 已验证，新版完整显示 102 条，r100 待验证。
3. 保持输入不变再等待 8.5 秒。旧版问题持续。新版复用尾页，同一报告详情累计只读一次。详见[逐项数据](PERFORMANCE.md)。
4. 另用组件测试把起始数量变成恰好两满页。首次修补仍丢失挤到第三页的末条，见[失败日志](evidence/full-page-before.log)。补读一页后回归通过。没有用组件结果冒充独立浏览器样本。

## 在本机复现修复后页面

需要现有 Web 依赖、项目 Python 环境中的 Playwright 和本机 Windows Playwright 的 Chromium headless shell。以下命令从仓库根目录开始。脚本只在新临时目录构建合成页面，浏览器关闭网络。

```powershell
$repo = (Get-Location).Path
$e = Join-Path $repo 'reports/capability-performance-upgrade/evidence'
$tmp = Join-Path $env:TEMP ('archive-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $tmp | Out-Null
Push-Location -LiteralPath $tmp
try {
    node "$e/archive.mjs" $repo
    if ($LASTEXITCODE) { throw '归档页面构建失败' }
    & "$repo/.venv/Scripts/python.exe" "$e/archive.py" $tmp after
    if ($LASTEXITCODE) { throw '归档页面检查失败' }
    Get-Content -LiteralPath "$tmp/after.json" -Encoding UTF8
} finally {
    Pop-Location
}
```

[构建脚本](evidence/archive.mjs) · [浏览器脚本](evidence/archive.py) · [原始改前结果](evidence/before.json) · [原始改后结果](evidence/after.json)

改前记录来自现场旧文件。仅更换脚本的输出标签无法还原旧代码，HEAD 也不能代表当时未提交的工作树。保留改前截图、失败日志、调用序列，不回退工作树。

## 样本和未测项

[离线历史核算](evidence/archive_totals.py)固定读取既存两份 JSON 及一份用量表，运行会在脚本目录重新生成 [archive-totals.json](evidence/archive-totals.json)。取消样本和缺失用量均保留。历史记录没有形成针对本轮改动的模型实验组。

用户提出的 A 单体与多体、B 完整模型任务前后比较、C 同伴复用、D 反证改向、E 长上下文和 F 工具呈现均未进行。页面试验只支持显示正确性和页面请求次数结论。没有本轮模型调用、超时或失败样本，任务成功率和费用变化均未知。
