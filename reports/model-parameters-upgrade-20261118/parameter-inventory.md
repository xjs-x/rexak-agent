# 模型参数核对

当前保存的默认供应商为百炼，默认型号为 deepseek-v4.1-flash。模型偏好从 WORKBENCH_DATA_ROOT 下的 settings/models.json 读取。模型凭据由项目密钥接口加载，其模型密钥文件与模型偏好分开。只读探针只记录了默认型号及文件存在性。 [配置读取代码](../../src/agent_workbench/config/model_settings.py) · [隔离探针记录](probe.json)

| 参数 | 实际来源与含义 |
|---|---|
| 1,000,000 | 当前旧型号目录已登记的上下文及最大输入能力 |
| 393,216 | 当前旧型号目录的最大输出能力，同时被当前目录用于普通请求、恢复额度和输出预留 |
| 40,000 / 100,000 | 两轮 P1 历史夹具显式覆盖的上下文限制 |
| 4,096 / 8,192 | 两轮 P1 的普通请求额度和恢复额度 |

历史 4,096 来自实验绑定里的 request_output_limit。原生压缩复用该绑定的模型实例，摘要请求沿用这项额度。两轮实验额度与当前旧型号目录值有区别。第二轮用原始摘要输入复现了 C-on-03 的 length 终止，C-on-01 的同额度重放成功。 [模型目录](../../src/agent_workbench/config/catalog.py) · [第一轮夹具](../p1-real-model-evaluation/run.py) · [第二轮夹具](../p1-real-model-evaluation-round2/evaluate.py) · [摘要调用代码](../../src/agent_workbench/agent/middleware/compaction.py) · [历史复核](../p1-real-model-evaluation-round2/context-failure-audit.md)
