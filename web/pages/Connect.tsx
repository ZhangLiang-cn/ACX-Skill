import { useState } from "react";
import { Cable, ExternalLink } from "lucide-react";
import { Badge, Dialog, Form, Panel, Table } from "../ui/kit";
import { Facts, useActions } from "../ui/actions";
import { useACX, type Row } from "../ui/state";
const guides: Record<string, [string, string]> = {
  WorkBuddy: [
    "Agent Skills",
    "将 ACX Skill 安装到 WorkBuddy 的技能管理目录。模型由 WorkBuddy 当前会话提供；ACX 通过授权工具读取知识、记忆并核验回答。",
  ],
  Claude: [
    "MCP",
    "在 Claude 客户端注册 ACX MCP 服务，授权检索、增强、事实核验和记忆写入工具。",
  ],
  Codex: ["MCP", "将 ACX MCP 服务注册到 Codex，模型由 Codex 当前会话负责，按工作空间授予工具权限。"],
  Cursor: [
    "MCP",
    "在 Cursor 的 MCP 设置中添加 stdio 命令与环境变量，再查看可用工具。",
  ],
  Dify: [
    "REST API",
    "使用工作流 HTTP 请求节点，提交 JSON 请求并配置 Bearer 认证。",
  ],
  Coze: [
    "REST API",
    "通过可访问 Runtime 的插件/API 节点配置接口；云端宿主需要可达的部署端点。",
  ],
  OpenClaw: [
    "Agent Skills",
    "在宿主支持的技能位置导入 skills/acx，将 Runtime 地址和令牌传入执行环境。",
  ],
  LangGraph: [
    "REST API",
    "用图中的工具节点调用授权 REST 端点，保留返回的来源与轨迹编号。",
  ],
  "通用 Agent": [
    "MCP",
    "通过 MCP 或 REST 调用 ACX 检索、上下文准备与事实核验工具；模型由宿主当前会话提供。",
  ],
};
export default function Connect() {
  const { s, act, toast } = useACX(),
    a = useActions(),
    [platform, set] = useState("WorkBuddy"),
    [scopes, pick] = useState(["retrieve", "enhance", "verify"]),
    [cred, token] = useState<Row | null>(null);
  const base = s.preview ? "http://127.0.0.1:8765" : location.origin;
  return (
    <div className="resource-layout">
      <Panel title="Agent 平台">
        {Object.keys(guides).map((p) => (
          <button
            className={"resource " + (platform === p ? "selected" : "")}
            key={p}
            onClick={() => {
              set(p);
              pick(["retrieve", "enhance", "verify"]);
            }}
          >
            <Cable size={16} />
            {p}
          </button>
        ))}
      </Panel>
      <div className="stack">
        <Panel
          title={platform + " 接入"}
          extra={
            <Badge>
              {s.adapters.some((r: Row) => r.name === platform && r.calls)
                ? "已调用"
                : "未连接"}
            </Badge>
          }
        >
          <p>{guides[platform][1]}</p>
          <Facts
            rows={[
              ["服务地址", base],
              ["认证方式", "独立 Bearer 令牌，服务端只保存摘要"],
              [
                "控制台入口",
                <a href={location.origin} target="_blank" rel="noreferrer">
                  在独立窗口打开 <ExternalLink size={13} />
                </a>,
              ],
            ]}
          />
          <Form
            key={platform}
            fields={[
              {
                k: "method",
                l: "接入方式",
                t: "choice",
                opts: ["Agent Skills", "MCP", "REST API"],
              },
            ]}
            initial={{ method: guides[platform][0] }}
            submit={async (d) => {
              const r = await act("adapter", { ...d, platform, scopes });
              token(r);
              toast("接入凭据已创建");
            }}
            label="创建接入凭据"
          >
            <div className="checklist horizontal">
              {[
                ["retrieve", "读取知识"],
                ["enhance", "执行增强"],
                ["memory:write", "追加记忆"],
                ["verify", "事实核验"],
              ].map(([v, l]) => (
                <label key={v}>
                  <input
                    type="checkbox"
                    checked={scopes.includes(v)}
                    onChange={() =>
                      pick(
                        scopes.includes(v)
                          ? scopes.filter((x) => x !== v)
                          : [...scopes, v],
                      )
                    }
                  />
                  {l}
                </label>
              ))}
            </div>
          </Form>
        </Panel>
        <Panel title="平台凭据与调用记录">
          <Table
            rows={s.adapters.filter((r: Row) => r.name === platform)}
            cols={[
              ["method", "方式"],
              ["status", "状态"],
              ["calls", "调用次数"],
              ["scopes", "权限", (r) => r.scopes.join(" / ")],
            ]}
            actions={(r) => (
              <button onClick={() => a.del("adapters", r)}>撤销</button>
            )}
          />
        </Panel>
      </div>
      {cred && (
        <Dialog title="接入凭据" onClose={() => token(null)}>
          <p>复制本次生成的令牌，关闭窗口后仅保留凭据摘要。</p>
          <TokenView token={cred.token} />
          <Facts
            rows={[
              ["REST 检索", base + "/api/agent/search"],
              ["事实核验", base + "/api/agent/verify"],
              ["MCP 启动命令", "python /绝对路径/adapters/mcp_stdio.py"],
              ["环境变量", "ACX_URL、ACX_TOKEN"],
            ]}
          />
        </Dialog>
      )}
      {a.modal}
    </div>
  );
}
function TokenView({ token }: { token: string }) {
  const [visible, set] = useState(false);
  return (
    <div className="credential">
      <code>{visible ? token : "••••••••••••••••"}</code>
      <button onClick={() => set(!visible)}>
        {visible ? "隐藏" : "查看一次性接入令牌"}
      </button>
    </div>
  );
}
