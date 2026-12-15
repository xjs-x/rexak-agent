# 真实百炼兼容性验证

项目模型客户端从现有安全配置加载凭据。独立 create_agent 实例只注册一个内存仓库目录工具。钩子保存允许的请求参数、HTTP 状态、终止原因和供应商 usage。

| 模式 | 实际 model 字段 | 实际 max_completion_tokens | HTTP | Function Calling |
|---|---|---:|---|---|
| enable_thinking=true | deepseek-v4.1-flash-1017 | 8,192 | 200、200 | 工具选用和最终货架标签正确 |
| enable_thinking=false | deepseek-v4.1-flash-1017 | 1,024 | 200、200 | 工具选用和最终货架标签正确 |

两组的终止原因分别为 tool_calls、stop。第一组工具回合用量含 22 个推理 Token，第二组没有推理字段。四次响应都有用量。测试证明当前百炼入口接受该快照和上述两组参数。384 Ki 输出上限和 1M 输入边界未进行饱和实测。

该证据仅覆盖隔离客户端路径。Main、Pi Worker、GraphReview、辅助摘要、配置界面和未来实验默认值未迁移，也未完成对应端到端回归。探针 Ruff 检查通过。 [探针代码](probe.py) · [脱敏请求结果](probe.json)
