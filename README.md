# ACX-Skill
通用自适应认知增强插件  Adaptive Cognitive eXtension - 产品形态：独立、可安装、可分发的通用 SKILL 插件。 - 核心技术：RAG + Hybrid Memory + Cognitive Runtime。 - 连接方式：Agent Skills + MCP + REST + OpenAI 兼容接口。 - 部署方式：本地、云端、混合部署。 - 模型支持：国内外云模型、Ollama 等本地模型。 - 核心价值：让模型获得可持续积累的知识、记忆、技能、规划和验证能力。 - 产品目标：一个 ACX，服务不同 Agent 平台。

## ACX Skill 0.2.1 · 自适应认知增强引擎

独立控制台使用 React、TypeScript、Vite 与 Lucide。Python Runtime 在本机后台运行，SQLite 保存文档、记忆、策略、核验结果与任务轨迹。0.2.1 以 Agent 宿主当前会话模型为唯一推理与生成来源；ACX 不再要求单独配置对话模型或 Embedding API。Runtime 负责本地 RAG、记忆召回、认知上下文准备和事实核验，并只读发现 WorkBuddy 等宿主已安装的技能与插件。

![认知流程台实机界面](docs/screenshots/overview.jpg)

### 使用安装包

1. 打开 [GitHub Actions 构建页](https://github.com/ZhangLiang-cn/ACX-Skill/actions/workflows/verify.yml)，进入最新成功的 ACX checks 运行记录，下载 `acx-skill-0.2.1` 构建产物并解压。进入含 SKILL.md 的 acx 目录。需要 Python 3.11 或更新版本，压缩包已包含编译好的前端。
2. 在 Windows 终端执行以下命令。macOS 或 Linux 可将 python 替换为 python3。
3. 将该目录作为 Agent Skill 导入支持的宿主，按接入中心说明配置 ACX Runtime 的 REST 或 MCP 工具令牌；不需要配置模型 API Key。支持浏览器入口的宿主可调用启动脚本，其他宿主可展示启动脚本实际返回的地址。

```powershell
python -m pip install -r requirements.txt
python scripts/open_console.py
```

仅使用 TXT、Markdown 或现代 Office 等内置解析器时，可跳过 PDF 解析依赖安装。在没有桌面弹窗的环境使用 `python scripts/open_console.py --no-browser`。本机默认控制台为 http://127.0.0.1:8765 。关闭浏览器不会结束服务。用户数据默认保存在个人目录 .acx，可用 ACX_DATA 指定其他目录。独立运行服务可在解压目录执行 `python -m acx.server`。

### 从源码运行

```bash
git clone --branch feature/acx-skill-v0.2.0 https://github.com/ZhangLiang-cn/ACX-Skill.git
cd ACX-Skill
python -m pip install -r requirements.txt
npm ci
npm run build
python skills/acx/scripts/open_console.py
```

建议使用 Node.js 22 和 Python 3.12 开发。需要热更新时，先关闭占用 8765 端口的现有 Runtime，再运行 `npm run dev`，打开 Vite 输出的地址。后台服务进程可独立使用同一份构建目录。完整打包命令为 `python scripts/package_skill.py`。

### 第一次验证

1. 在「RAG 知识库」创建知识库，上传手册或粘贴正文。例如自行编写一条测试制度“采购申请应在10日内完成审批”。在检索测试中输入“采购审批时限”，查看来源、分块和匹配得分。
2. 在「幻觉治理」输入“采购申请应在15日内完成审批”。查看冲突声明、原文和修正建议，核对后记录人工复核。
3. 在「总览」点击「运行任务」。查看知识检索、记忆召回、规划、回答和验证轨迹。启用记忆提取后，与原文匹配的经验可进入情景记忆。
4. 在「模型策略」登记 OpenAI 兼容接口与模型标识。云端密钥写入服务进程环境，例如变量名 ACX_MODEL_KEY_PRIMARY，页面只填写变量名。重启后台服务以读取新的进程环境。测试连接成功后设为默认模型。
5. 在「评测中心」创建包含“问题 | 期望文本”的测试集。选择固定模型比较四组输出；也可选择明确标注的本地演示适配器熟悉流程。事实准确率和幻觉率按人工标注另行统计。
6. 如需语义向量检索，在模型管理中添加用途为「Embedding」的 OpenAI 兼容模型，在 RAG 设置中选择它，再重建知识库索引。切换 Embedding 模型后必须重新索引，不能混用不同模型的向量。
6. 在「破甲实验室」运行本地防御回归，或导入授权环境已有观测。报告中的防御成功率、攻击成功率与正常请求误拦率均保留各自样本分母。

### 项目结构

| 路径 | 职责 |
| --- | --- |
| skills/acx | Agent Skills 入口与独立启动器 |
| adapters | MCP stdio 桥 |
| acx | Runtime、SQLite、索引、记忆、推理、规划、模型路由、证据核验、防御审核和评测 |
| web/pages、web/ui | 十二个控制台页面、共享控件、状态处理与设计令牌 |
| scripts、tests | 构建打包、浏览器验收、引擎与 HTTP 集成测试 |
| docs、release | 接口说明、实机截图、验收边界与可安装 ZIP |

[接口说明](docs/API.md) · [测试报告与 A/B/C 状态](docs/ACCEPTANCE.md) · [全部页面截图](docs/screenshots) · [设计验收](design-qa.md)
