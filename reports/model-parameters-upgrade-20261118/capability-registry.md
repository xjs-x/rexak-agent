# 百炼型号规格核对

百炼文本模型列表将 deepseek-v4.1-flash-1017 列为 1M 上下文型号，支持 Function Calling。DeepSeek API 参考对该快照列出 393,216 Token 输出额度，即 384 Ki Token。API 参考的参数表没有为该快照开放独立的 thinking_budget。 [百炼文本模型列表](https://help.aliyun.com/en/model-studio/text-generation-model/) · [DeepSeek API 参考](https://help.aliyun.com/zh/model-studio/deepseek-api)

Chat Completions 文档推荐 max_completion_tokens。该字段约束思考和最终回答的合计输出，触及限制可返回 finish_reason=length。API 文档描述了适用 DeepSeek 系列的旧 max_tokens 别名。隔离探针实际验证的字段为 max_completion_tokens，未单独发送 max_tokens。 [兼容接口参考](https://help.aliyun.com/zh/model-studio/qwen-api-via-openai-chat-completions)

这里记录的是官方能力及实测兼容性。本次工作限于独立探针与只读核对，项目模型目录和已保存的工作台默认型号仍沿用原配置。
