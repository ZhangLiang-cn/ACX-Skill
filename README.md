<div align="center">

<img src="assets/repository-cover.svg" width="100%" alt="AIBOT 开源项目封面" />

# ACX Skill

**Adaptive Cognitive eXtension · 自适应认知增强引擎**

面向 WorkBuddy、Claude、Codex、Cursor、OpenClaw 等 Agent 宿主的可移植认知增强插件。

[![CI](https://github.com/ZhangLiang-cn/ACX-Skill/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/ZhangLiang-cn/ACX-Skill/actions/workflows/verify.yml)
[![License](https://img.shields.io/badge/License-MIT-2563EB.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB.svg)](https://www.python.org/)
[![Node](https://img.shields.io/badge/Node.js-22%2B-339933.svg)](https://nodejs.org/)

[快速安装](#安装与启动) · [设计原理](#工作原理) · [功能清单](#核心能力) · [源码开发](#从源码运行) · [接口文档](docs/API.md) · [问题反馈](https://github.com/ZhangLiang-cn/ACX-Skill/issues)

</div>

---

| 产品形态 | 核心场景 | 获取方式 |
| :--- | :--- | :--- |
| 可移植 Agent 插件 | 知识检索、记忆、策略与核验 | Runtime / Skill / MCP / REST |

[全部开源作品](https://github.com/ZhangLiang-cn?tab=repositories) · [品牌官网](https://www.aibotcn.com) · [技术交流](mailto:578069230zl@gmail.com)

---

![ACX 控制台总览](docs/screenshots/overview.jpg)

## 项目定位

ACX Skill 是一套可安装、可分发、可跨 Agent 宿主使用的认知增强插件。它不训练新的基础模型，也不替换宿主模型；它为当前 Agent 会话提供可追溯的知识证据、长期记忆、任务策略和结果核验能力。

**核心原则：宿主模型负责理解、推理和生成；ACX Runtime 负责检索、记忆、策略组织、证据核验与运行记录。**

| 宿主模型负责 | ACX 负责 |
| --- | --- |
| 任务理解与最终回答 | RAG 知识检索与来源追踪 |
| 推理、规划与文本生成 | 长期记忆的保存、召回与生命周期管理 |
| 根据上下文执行任务 | 认知策略、任务轨迹与工具接口 |
| 对结果进行表达 | 事实核验、冲突提示与安全回归 |

## 工作原理

```text
Agent 宿主（WorkBuddy / Claude / Codex / Cursor 等）
                    ↓
             ACX Skill / MCP / REST
                    ↓
               ACX Runtime
                    ↓
     RAG + Memory + Strategy + Verification
                    ↓
          当前宿主已选择的模型
                    ↓
             结果核验与沉淀
```

ACX 不读取宿主私有模型密钥，不要求重复配置模型 API。宿主没有注册 MCP 或 REST 工具时，ACX 不会伪造调用结果；需要先完成 Runtime 地址和权限配置。

## 核心能力

- **RAG 知识增强**：导入制度、手册和项目资料，保留文档名、页码、分块及检索来源。
- **长期记忆**：管理可复用信息、来源、工作空间隔离、去重和生命周期；未经授权的信息不自动沉淀。
- **认知策略**：按任务需求准备上下文、规划指令和执行约束，由宿主模型完成实际推理。
- **事实核验**：检查关键数字、日期、实体、引用和来源冲突；证据不足时明确提示，不伪造确定性。
- **技能发现**：只读扫描宿主已安装的 Skill、插件缓存和连接器清单；启用、更新和卸载仍由宿主管理。
- **评测与安全实验**：通过测试集、破甲实验和回归报告观察增强效果，保留样本分母与证据边界。
- **多种接入方式**：Agent Skills、MCP stdio、REST 工具接口。

## 控制台预览

| 认知工作台 | RAG 知识库 | 长期记忆 |
| --- | --- | --- |
| ![认知工作台](docs/screenshots/cognitive.jpg) | ![知识库](docs/screenshots/rag.jpg) | ![长期记忆](docs/screenshots/memory.jpg) |

| 评测中心 | 破甲实验室 | 系统设置 |
| --- | --- | --- |
| ![评测中心](docs/screenshots/eval.jpg) | ![破甲实验室](docs/screenshots/lab.jpg) | ![系统设置](docs/screenshots/settings.jpg) |

## 安装与启动

### 下载构建包

1. 打开 [ACX Skill 最新成功构建](https://github.com/ZhangLiang-cn/ACX-Skill/actions/workflows/verify.yml)。
2. 进入最新成功的 **ACX checks** 运行记录，下载 `acx-skill-0.2.1` 构建产物。
3. 解压外层 Artifact，再解压其中的 Skill ZIP，找到包含 `SKILL.md` 的 `acx` 目录。
4. 在 Agent 宿主的 Skill 管理入口导入该目录。
5. 按宿主需要配置 ACX Runtime 的 REST 或 MCP 工具令牌。该令牌用于授权 ACX 工具，不是模型 API Key。

### 本机启动独立控制台

需要 Python 3.11 或更新版本。压缩包包含已构建的控制台前端。

```powershell
python -m pip install -r requirements.txt
python scripts/open_console.py
```

macOS/Linux 可将 `python` 替换为 `python3`。无桌面环境可运行 `python scripts/open_console.py --no-browser`。

本机默认地址为 `http://127.0.0.1:8765`。关闭浏览器不会结束后台 Runtime。用户数据默认保存在个人目录 `.acx`，可通过 `ACX_DATA` 指定其他目录。

## 在 Agent 宿主中使用

1. 在「RAG 知识库」创建知识库并导入授权资料。
2. 在「长期记忆」中管理可复用信息，保存前确认来源和使用授权。
3. 在宿主对话中调用 ACX Skill，获取知识、记忆和认知策略上下文。
4. 使用宿主当前模型生成回答，再调用 `acx_verify` 核验关键事实。
5. 对证据不足、数字冲突或来源冲突的内容进行修订或披露限制。
6. 在「评测中心」选择测试集，导出宿主评测指令并执行对照测试。

## RAG 与模型边界

当前轻量 RAG 使用本地 BM25、哈希向量和混合检索，不需要额外 Embedding 模型。哈希向量属于轻量词项特征，不等同于神经 Embedding；语义召回质量必须使用真实业务语料持续评测。

ACX 控制台无法越过宿主权限读取私有模型密钥、内部推理参数或模型账单。Token、费用和耗时只有在宿主显式提供时才展示，不会用估算值冒充实测值。

## 从源码运行

```bash
git clone https://github.com/ZhangLiang-cn/ACX-Skill.git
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

## 测试与文档

- [测试报告与验收边界](docs/ACCEPTANCE.md)
- [API 接口说明](docs/API.md)
- [第三方组件与许可证](docs/THIRD_PARTY.txt)
- [页面截图](docs/screenshots)
- [研发路线](docs/ACX_0.2.0_ROADMAP.md)

## 许可与使用边界

本仓库原创代码采用 [MIT License](LICENSE)。第三方组件及其许可证以 [docs/THIRD_PARTY.txt](docs/THIRD_PARTY.txt) 和各组件上游声明为准，不因本仓库许可而改变。使用者应自行核验所导入资料、模型、插件及生成结果的授权与准确性。

## 联系与项目生态

- 作者：张亮
- 邮箱：578069230zl@gmail.com
- 项目网站：[www.aibotcn.com](https://www.aibotcn.com)
- GitHub：[ZhangLiang-cn](https://github.com/ZhangLiang-cn)
- 问题反馈：[GitHub Issues](https://github.com/ZhangLiang-cn/ACX-Skill/issues)

欢迎提交 Issue、改进建议和经过脱敏的测试案例。

### 相关项目

[AIBOT Agent](https://github.com/ZhangLiang-cn/aibot-agent) · [ACX Platform](https://github.com/ZhangLiang-cn/acx-platform) · [全部开源作品](https://github.com/ZhangLiang-cn?tab=repositories)
