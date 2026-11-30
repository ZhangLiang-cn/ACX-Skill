# ACX Skill 0.2.1 研发版验收记录

**版本定位**：安装在 WorkBuddy、Claude、Codex、Cursor 等 Agent 宿主中的认知增强 Skill。宿主负责模型接入和模型调用；ACX 提供 RAG、长期记忆、认知策略、事实核验和插件清单读取。当前为研发版，不代表 Windows/macOS 全宿主实机发布验收完成。

## 0.2.1 本轮改造

| 模块 | 本轮实现 |
| --- | --- |
| 宿主模型 | 移除 ACX 对话模型 API 配置入口；运行任务不再请求外部 LLM，改为准备可追溯上下文，由宿主当前会话模型生成最终答案 |
| 宿主适配 | MCP 新增 `acx_verify`；REST 新增验证权限；Skill 指令明确使用宿主模型，不读取模型密钥 |
| RAG | 移除用户可配置的外部 Embedding 接入；本地 BM25、哈希向量与混合检索无需额外模型 |
| 插件清单 | 只读扫描 WorkBuddy 用户技能目录、项目技能目录、插件缓存和连接器技能；同时识别 Claude、Codex、Cursor、OpenClaw 常见 Agent Skills 目录 |
| 技能管理 | 展示宿主已安装技能、插件来源、版本和路径；不代替宿主管理启用、禁用、更新和卸载 |
| 控制台 | 认知增强和幻觉治理页面移除重复内侧栏；统一自定义下拉框、选择控件、复选框、加载进度动效；左侧主导航改为低饱和企业级样式 |
| 评测 | 控制台生成宿主评测指令，由同一宿主模型执行；不再伪造 ACX 后台调用宿主模型的结果 |

## 自动化验收标准

- TypeScript ESLint、类型检查和 Vite 生产构建通过。
- Python Ruff 和单元/HTTP/MCP 集成测试通过。
- Host discovery 测试覆盖 WorkBuddy 用户技能、插件缓存、连接器技能、Claude/Codex 技能目录和预览环境隔离。
- 模型调用边界测试确保 ACX Runtime 不请求模型 API。
- API 测试确保模型 API 配置被拒绝、独立 OpenAI Gateway 返回 410、事实核验权限可单独授权。
- MCP 工具清单包含 `acx_retrieve`、`acx_enhance`、`acx_remember`、`acx_verify`。
- 浏览器验收覆盖全部 12 个页面、4 种视口、主题切换、自定义下拉选择、认知策略保存、幻觉核验、宿主上下文准备和宿主评测指令导出。
- 安装包由 GitHub Actions 构建为 `acx-skill-0.2.1` Artifact。

## 重要边界与已知限制

1. Agent Skills / MCP 并没有一个能让所有宿主通用地远程调用当前模型的标准 API。ACX 因此采用正确的宿主模式：Skill 指令运行在宿主当前模型上下文中，ACX 工具只返回知识、记忆和核验数据。
2. 宿主模型的准确名称、Token 用量、费用和内部推理参数是否可见，取决于宿主是否显式提供；ACX 不猜测这些信息。
3. WorkBuddy 技能和插件发现采用已知用户目录、项目目录及本地插件缓存的只读扫描。客户端版本、安装渠道或自定义数据目录可能改变实际位置；可通过 `WORKBUDDY_CONFIG_DIR` 指定根目录；Skill 启动控制台时会保留宿主当前工作目录到 `ACX_HOST_PROJECT_DIR`，用于发现项目级技能。
4. 对宿主已安装插件的读取不代表 ACX 可以管理其启用状态、权限或生命周期；这些仍由宿主平台负责。
5. 当前 RAG 使用本地 BM25 与哈希向量检索；哈希向量是轻量词项特征，不是神经 Embedding。语义召回质量需要后续使用真实业务语料做基准评测。
6. 幻觉治理的证据匹配度是启发式评分，不是校准概率；自动修正只覆盖满足独立来源一致门槛的数字/日期冲突。
7. 当前插件扫描不执行任何发现的插件脚本；云端宿主、沙箱宿主或没有本地文件系统权限的宿主需要通过宿主提供的插件 API/连接器扩展发现能力。
8. Windows/macOS 实机安装、覆盖升级、签名、权限弹窗和多宿主逐项验收仍待完成。

复测命令：`npm ci`、`npm run lint`、`npm run typecheck`、`npm run build`、`ruff check acx adapters tests`、`python -m unittest discover -s tests -v`。浏览器验收需安装 Playwright Chromium 后执行 `python scripts/browser_acceptance.py`；完整检查由 GitHub Actions 自动执行。
