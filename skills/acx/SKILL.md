---
name: acx
description: 需要用工作空间资料核验回答、查询长期记忆或启动 ACX 独立控制台时使用。通过已授权的 ACX Runtime 执行检索、增强和记忆沉淀。
---

# 自适应认知增强

用户要求打开控制台时，打开本机 Runtime 的浏览器地址（默认 http://127.0.0.1:8765）。宿主不能弹窗时，把本机地址交给用户。连接失败时提示按项目 README 启动 Runtime。

优先使用宿主已配置的 acx_retrieve 检索相关资料，保留返回的文档名和来源位置。需要多步骤增强时使用 acx_enhance，检查返回的 status、error、answer 和 steps；本地证据摘录须标明执行器。未连接模型时不得宣称执行了模型推理。

需要长期保留用户明确授权的经验时，调用 acx_remember。不要保存密钥或无来源的猜测。工具提示权限不足时，说明需要的具体范围。

宿主只支持 REST 时，读取进程环境 ACX_URL 与 ACX_TOKEN，调用 POST /api/agent/search、/run、/remember 对应的完整路径。认证头使用 Bearer 令牌，禁止回显令牌或把它写入对话、记忆或日志。工具或 REST 未配置时说明接入步骤，不得伪造返回值。
