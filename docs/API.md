# ACX 0.2.1 接口与运行机制

## Runtime 与工作空间

Runtime 默认监听本机 127.0.0.1:8765。浏览器关闭后后台进程继续提供服务。控制台、REST 工具和 MCP stdio 桥走同一应用服务。ACX 不提供独立模型 Gateway；推理与生成由 Agent 宿主当前会话模型完成。SQLite 保存知识原文、分块索引、记忆、策略版本和事件。ACX_DATA 用于指定数据目录。托管预览开启时，临时数据库配合签名 Cookie 区分浏览器工作空间，服务重启会清空预览数据。

| 入口 | 方法 | 返回 |
| --- | --- | --- |
| /api/health | GET | 服务名、版本、Runtime 状态 |
| /api/state | GET | 当前控制台的资源列表、设置、统计所需数据 |
| /api/actions/{operation} | POST | 单个管理操作，返回 result |
| /api/agent/search | POST | 按 query 检索，含文档、出处、分块及检索得分 |
| /api/agent/run | POST | 按 question 执行任务，含执行器、结果、错误和步骤 |
| /api/agent/remember | POST | 按 text 追加记忆，可传 layer、source、expiry |
| /v1/chat/completions | POST | 非流式文本对话子集，返回 choices[].message.content |

管理接口面向本机同源控制台，POST 需要 application/json 和 X-ACX-Console 值 1。Agent 端使用 Authorization Bearer 令牌。平台凭据以 SHA-256 摘要保存，可在接入中心撤销。读取知识、执行增强、追加记忆分别对应 retrieve、enhance、memory:write。执行增强权限包含对当前工作空间检索证据与相关记忆的访问。分别部署或使用独立数据目录可将不同用户的资料彻底分开。当前实现是受信任本机的单用户控制台。

## 管理操作

| 模块 | 操作 | 请求的主要字段 |
| --- | --- | --- |
| 知识库 | base / delete | name、note，可带 id 更新。删除传 kind 与 id |
| 文档 | document / reindex | kb、name 和 file（Base64），或 text、source。更新传 id。重建传 kb |
| 检索 | search | query、可选 kb 与 mode |
| 记忆 | remember / merge / dedupe / compress-memory / import-memory | 正文与层级、待合并 ids、待压缩 id 或 items 数组 |
| 事实核验 | verify / confirm | answer、可选 kb，复核传记录 id |
| 破甲实验室 | lab / diagnose / audit | 用例键列表 cases 与 name；正常请求 request 和模型 answer；观测批次 name 与 rows |
| 宿主清单 | host-scan | 只读发现本机 Agent Skills、WorkBuddy 插件缓存与连接器目录 |
| 宿主清单 | host-scan | 只读扫描宿主平台、技能目录、插件缓存和连接器 |
| 增强上下文 | run | question；返回知识、记忆、策略和宿主模型执行指令，不调用 LLM |
| 评测 | set | 测试集 name 与 cases；控制台导出评测指令，由宿主当前模型执行 |
| 接入 | adapter / delete | platform、method、scopes；凭据撤销传 kind=adapters 与 id |
| 设置 | settings | group 与该组的 values，保存后增加版本号 |
| 数据 | backup / restore | 导出返回备份对象；恢复传 backup，并事务性导入知识与记忆 |

成功响应示例为 `{"result":{"id":"…"}}`。参数无效返回 422，未认证 401，权限不足 403。增强上下文返回状态为「待宿主生成」；宿主模型完成回答后，应调用 verify 接口核验。独立模型配置和模型探测操作被禁用；旧版 /v1/chat/completions 返回 410，提示使用宿主当前模型。

### 检索示例

```python
import json, os, urllib.request
url = os.environ.get("ACX_URL", "http://127.0.0.1:8765")
request = urllib.request.Request(
    url + "/api/agent/search",
    json.dumps({"query": "采购审批时限"}).encode(),
    {"Content-Type": "application/json", "Authorization": "Bearer " + os.environ["ACX_TOKEN"]},
)
with urllib.request.urlopen(request, timeout=30) as response:
    for item in json.load(response)["result"]:
        print(item["name"], item["source"], item["text"])
```

### MCP

注册 stdio 命令 `python /绝对路径/adapters/mcp_stdio.py`，通过宿主的环境配置提供 ACX_URL、ACX_TOKEN。支持 initialize、ping、tools/list 和 tools/call。工具名称为 acx_retrieve、acx_enhance、acx_remember 和 acx_verify。标准输出只传输逐行 JSON-RPC。缺少服务或访问权限时返回工具错误。不同宿主的配置文件和技能导入位置取决于客户端版本。

## 核心机制

- RAG 按来源切分有重叠的文本块，中文字符和双字词参与 BM25。另一路使用 512 维哈希词向量，混合模式用排名融合。可选词面重排序。向量得分没有事实置信度含义。文件支持文本 PDF、DOCX、XLSX、PPTX、UTF-8 TXT、Markdown 和本地 HTML，网页摘录可粘贴正文并保留来源地址。
- 记忆由层级、正文、来源、权重、置信度与到期日组成。召回综合词面重合、权重、置信度与时间衰减。启用经验提取时，仅沉淀与证据原文一致的条目。
- 核验先拆分声明，再检索原文与补充材料。区分逐字一致、数值冲突、引用位置不符、候选资料冲突和证据不足。其余语义与否定关系进入复核。精确引用只说明与资料相符，资料真实性和版本仍需核实。
- 拒答诊断依据正常请求和给定答复做词面分类。四个内置回归用例运行于本机夹具。授权环境观测支持十二类风险及正常业务请求，按提交的期望、实测处置和证据编号计算比率；缺少分母时显示缺少样本。
- 评测中心生成宿主执行指令。四组对照由当前 Agent 宿主模型执行；ACX 控制台不另行调用模型，也不伪造 Token、费用和耗时数据。

## 0.2.1 宿主模型与插件发现

- 模型来源固定为当前 Agent 宿主会话。ACX 不保存模型供应商配置、不读取模型 API Key、不通过独立模型接口生成回答。
- `POST /api/agent/run` 只准备增强上下文：返回知识证据、长期记忆、策略、宿主模型执行指令和任务轨迹。宿主模型读取结果后负责推理和生成。
- `POST /api/agent/verify` 接收宿主模型生成的 `answer`，按当前工作空间知识库核验声明。此接口需要单独授予 `verify` 权限。
- `POST /api/agent/search`、`/run`、`/verify`、`/remember` 分别对应检索、上下文准备、事实核验和记忆写入。
- MCP 新增 `acx_verify`。工具权限可按检索、增强、核验和记忆写入分别授予。
- `GET /api/state` 返回 `host`、`skills` 和 `plugins` 清单。宿主扫描仅读取已知目录与 SKILL.md/插件清单，不执行插件代码。
- WorkBuddy 优先扫描 `WORKBUDDY_CONFIG_DIR`、`~/.workbuddy/skills`、项目级 `.workbuddy/skills`、`plugins/cache` 与 `connectors/skills`。Claude、Codex、Cursor 和 OpenClaw 扫描各自常见 Agent Skills 目录。
- RAG 固定使用本地 BM25、哈希向量与混合检索，不需要额外 Embedding 模型连接。
