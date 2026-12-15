# 隔离复现

Windows 独立工作树和 pytest 随机 PostgreSQL 测试库/临时 CAS；没有读取生产 DB 作为测试库，没有真实模型请求。测试库由 tests/conftest.py 独立创建并清理。初次测试环境缺少会话签名测试配置，且长参数自动测试 ID 超过 Windows 环境变量长度；已改用合成签名与短测试 ID，最终 66 passed。

test_ctfy_attachment_decode.py 覆盖文本 CRLF/LF、中文特殊 JSON、XML、80KB、1MB base64，并拒绝路径、错误大小/编码/哈希和截断。
test_attachment_materialization.py 的 MCP 参数覆盖 ZIP、80KB XML、中文 JSON、1MB 二进制：MCP 风格结果→真实响应 Artifact→import_download→Session 附件→Main materialize→Worker attachment_ids/input_files→真实 ASGI Executor 输入 API→Worker 独立目录。断言文件字节与源完全相同、同一导入返回同一附件 ID、跨 Session 来源拒绝；两 Worker 独立目录；回执丢失不重复产生副作用；交付失败不启动 A2A。A2A 提交被确定性测试替身接收，未启动模型。

VPS 额外运行 container_reproduction.py：docker run --rm -i --network none --user 1000:1000 --entrypoint /opt/rexak-executor/.venv/bin/python rexak-kali-executor:local -。
这是新容器，无任何比赛卷/宿主挂载。真实已安装 Executor 的 ASGI 路由、SQLite ledger、文件系统均实际运行。没有经过生产 Executor 台账。5 类文件和原 operation 重放均通过原字节比较。

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| small.txt | 13 | 6825eec65a7385d7b1e713ccc3ff37df54f90b38aed6edca93bddb734fad0b42 |
| special.json | 20 | d3d42d48ee6b5e3092257e0441d0a19f3bdebae24b0d64bc08de007bea278b2e |
| small.xml | 25 | 61e22ef1b86414001c9f62cacb1728b007f26b0ebf02bd117074454cbc0c3723 |
| large.circ | 80013 | 3d922bc42309c156b4a1afae54cb04c43a21e99bebe94b56f936b6f8d803c541 |
| large.bin | 1048576 | fbbab289f7f94b25736c58be46a994c441fd02552cc6022352e3d86d2fab7c83 |

容器测试验证文件传输的 Linux 端，不声称完整修复版已在生产网络完成端到端验收。完整新适配链在独立 PostgreSQL/ASGI 测试中验证。未把 bomb.circ 原文交给 LLM 或交付到真实比赛目录。
