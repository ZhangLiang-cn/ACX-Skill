# ACX-Skill

**Adaptive Cognitive eXtension · 自适应认知增强引擎**

ACX 是一套可安装、可分发、可跨 Agent 宿主使用的认知增强 Skill。它不自建模型服务，而是直接使用 WorkBuddy、Claude、Codex、Cursor 等 Agent 平台当前会话已经接入的模型。

## 0.2.1 产品边界

- **宿主模型负责**：任务理解、规划、推理、文本生成。
- **ACX 负责**：RAG 知识检索、长期记忆、认知策略、事实核验、任务轨迹和安全回归。
- **插件发现**：只读扫描宿主已安装的 Skill、插件缓存和连接器清单。
- **连接方式**：Agent Skills、MCP stdio、REST 工具接口。
- **模型密钥**：ACX 不要求用户重复配置模型 API，也不读取宿主模型密钥。

ACX Runtime 的任务接口返回可追溯的知识证据、记忆和执行指令，由宿主当前模型生成最终答案。生成后可调用 `acx_verify` 核验事实声明。

## 安装与启动

1. 打开 [GitHub Actions 构建页](https://github.com/ZhangLiang-cn/ACX-Skill/actions/workflows/verify.yml)，进入最新成功的 ACX checks 运行记录。
2. 下载 `acx-skill-0.2.1` 构建产物，先解压外层 Artifact，再解压其中的 `acx-skill-0.2.1.zip`，进入包含 `SKILL.md` 的 `acx` 目录。
3. 将该目录安装到 Agent 宿主的 Skill 管理入口。需要 Python 3.11 或更新版本；压缩包包含已构建的控制台前端。
4. 按宿主需要配置 ACX Runtime 的 REST 或 MCP 工具令牌。此令牌用于授权 ACX 工具，不是模型 API Key。

Windows 终端：

```powershell
python -m pip install -r requirements.txt
python scripts/open_console.py
```

macOS/Linux 可将 `python` 替换为 `python3`。无桌面环境可执行 `python scripts/open_console.py --no-browser`。

本机默认控制台地址为 `http://127.0.0.1:8765`。关闭浏览器不会结束后台 Runtime。用户数据默认保存在个人目录 `.acx`，可通过 `ACX_DATA` 指定其他目录。

## 在宿主中使用

1. 在「RAG 知识库」创建知识库，导入制度、手册或项目资料。检索结果会保留文档名、页码和分块来源。
2. 在「长期记忆」管理可复用信息。保存记忆前应确认来源与使用授权。
3. 在 WorkBuddy 等宿主对话中调用 ACX Skill。ACX 返回知识、记忆和认知策略上下文；最终回答由宿主当前模型完成。
4. 宿主模型生成回答后调用 `acx_verify`。若发现数字/日期冲突、来源冲突或证据不足，应按核验结果修订或披露限制。
5. 在「技能管理」查看 WorkBuddy、Claude、Codex、Cursor、OpenClaw、CodeBuddy 等已发现的技能和插件。启用、禁用、更新和卸载仍由各宿主管理。
6. 在「评测中心」选择测试集，导出宿主评测指令，再交给同一个宿主模型执行对照测试。
7. 在「破甲实验室」运行本地防御回归，或导入授权环境已有观测。报告保留各项指标的样本分母。

## RAG 与模型说明

当前 RAG 使用本地 BM25、哈希向量和混合检索，不需要额外 Embedding 模型。哈希向量属于轻量词项特征，不等同于神经 Embedding；语义召回质量需要使用真实业务语料持续评测。

ACX 控制台无法越过宿主权限读取其私有模型密钥、内部推理参数或模型账单。Token、费用和耗时只有在宿主显式提供时才展示，不会用估算值冒充实测值。

## 从源码运行

```bash
git clone --branch feature/acx-skill-v0.2.0 https://github.com/ZhangLiang-cn/ACX-Skill.git
cd ACX-Skill
python -m pip install -r requirements.txt
npm ci
npm run build
python skills/acx/scripts/open_console.py
```

建议使用 Node.js 22 和 Python 3.12。需要前端热更新时，先关闭占用 8765 端口的 Runtime，再运行 `npm run dev`。完整打包命令为 `python scripts/package_skill.py`。

## 项目结构

| 路径 | 职责 |
| --- | --- |
| `skills/acx` | Agent Skill 入口与独立启动器 |
| `adapters` | MCP stdio 工具桥 |
| `acx` | Runtime、RAG、记忆、宿主发现、事实核验和安全审核 |
| `web/pages`、`web/ui` | 控制台页面、共享控件和设计系统 |
| `scripts`、`tests` | 构建打包、浏览器验收、引擎和 HTTP 集成测试 |
| `docs`、`release` | 接口说明、验收边界和安装包 |

[接口说明](docs/API.md) · [测试报告与验收边界](docs/ACCEPTANCE.md) · [页面截图](docs/screenshots)
