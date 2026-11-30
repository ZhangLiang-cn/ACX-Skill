import { Panel, Table, Dialog, Form, type Field, Badge } from "../ui/kit";
import { Facts, useActions } from "../ui/actions";
import { useACX, type Row } from "../ui/state";
import { Config } from "./Policy";
const modelFields: Field[] = [
  { k: "name", l: "显示名称", required: true },
  {
    k: "provider",
    l: "供应商",
    t: "choice",
    opts: ["OpenAI", "DeepSeek", "通义千问", "Ollama", "其他兼容接口"],
  },
  { k: "model", l: "模型标识", required: true },
  { k: "url", l: "OpenAI 兼容基础地址", required: true },
  {
    k: "keyEnv",
    l: "服务端密钥变量名",
    hint: "例如 ACX_MODEL_KEY_PRIMARY。密钥只从 Runtime 环境读取。",
  },
  {
    k: "role",
    l: "用途",
    t: "choice",
    opts: ["对话模型", "Embedding（登记）", "Reranker（登记）"],
  },
  { k: "context", l: "上下文长度", t: "number", min: 512 },
  { k: "price", l: "每百万 Token 综合单价", t: "number", min: 0 },
  { k: "timeout", l: "超时（秒）", t: "number", min: 1, max: 120 },
  { k: "retries", l: "最大重试次数", t: "number", min: 0, max: 2 },
  { k: "tools", l: "支持工具调用", t: "toggle" },
  { k: "reasoning", l: "支持推理", t: "toggle" },
];
export function Models() {
  const { s, act, toast } = useACX(),
    a = useActions();
  const opts: [string, string][] = [
    ["", "未选择"],
    ...s.models
      .filter((r: Row) => r.role === "对话模型")
      .map((x: Row): [string, string] => [x.id, x.name]),
  ];
  const edit = (r: Row = {}) =>
    a.edit(r.id ? "编辑模型" : "添加模型", "model", modelFields, {
      url: "http://127.0.0.1:11434/v1",
      context: 8192,
      price: 0,
      timeout: 30,
      retries: 0,
      ...r,
    });
  return (
    <div className="stack">
      <Panel
        title="模型列表"
        extra={
          <button className="primary" onClick={() => edit()}>
            添加模型
          </button>
        }
      >
        <Table
          rows={s.models}
          cols={[
            ["name", "名称"],
            ["provider", "供应商"],
            ["role", "用途"],
            ["status", "实测状态"],
          ]}
          onView={(r) =>
            a.detail(
              "模型能力画像",
              <Facts
                rows={[
                  ["模型", r.model],
                  ["上下文", r.context],
                  ["推理", r.reasoning ? "支持" : "未声明"],
                  ["工具调用", r.tools ? "支持" : "未声明"],
                  ["密钥来源", r.keyEnv || "未配置"],
                  ["成本单价", r.price || "未计价"],
                ]}
              />,
            )
          }
          actions={(r) => (
            <>
              <button onClick={() => edit(r)}>编辑</button>
              {(r.role === "对话模型" || r.role === "Embedding（登记）") && (
                <button
                  onClick={async () => {
                    try {
                      const x = await act("probe", { id: r.id });
                      toast(x.status);
                    } catch {
                      /* API */
                    }
                  }}
                >
                  测试
                </button>
              )}
              <button onClick={() => a.del("models", r)}>删除</button>
            </>
          )}
        />
      </Panel>
      <Config
        group="routing"
        title="请求路由"
        fields={[
          { k: "primary", l: "默认对话模型", t: "choice", opts },
          { k: "fallback", l: "备用模型", t: "choice", opts },
        ]}
      />
      {a.modal}
    </div>
  );
}
export function Skills() {
  const { s, act, toast } = useACX(),
    a = useActions();
  return (
    <Panel
      title="已安装技能"
      extra={
        <button
          className="primary"
          onClick={() =>
            a.show(
              <Dialog title="安装 Agent Skill" onClose={a.close}>
                <Form
                  fields={[
                    {
                      k: "manifest",
                      l: "SKILL.md 内容",
                      t: "area",
                      required: true,
                    },
                    { k: "tags", l: "发现关键词（顿号分隔）" },
                    { k: "version", l: "版本" },
                    { k: "dependencies", l: "依赖说明" },
                    { k: "permissions", l: "权限说明" },
                  ]}
                  submit={async (d) => {
                    await act("skill", d);
                    a.close();
                    toast("技能已登记，可用于任务发现");
                  }}
                  label="安装技能"
                />
              </Dialog>,
            )
          }
        >
          安装技能
        </button>
      }
    >
      <Table
        rows={s.skills}
        cols={[
          ["name", "技能"],
          ["version", "版本"],
          ["tags", "分类关键词"],
          [
            "enabled",
            "状态",
            (r) => (
              <Badge tone={r.enabled ? "green" : ""}>
                {r.enabled ? "已启用" : "已禁用"}
              </Badge>
            ),
          ],
        ]}
        onView={(r) =>
          a.detail(
            r.name,
            <Facts
              rows={[
                ["说明", r.description],
                ["依赖", r.dependencies || "未声明"],
                ["权限", r.permissions || "仅发现"],
                ["技能正文", r.manifest],
                [
                  "匹配任务",
                  s.traces.filter((t: Row) =>
                    t.steps.some((step: Row) =>
                      step.detail?.["匹配技能"]?.includes(r.name),
                    ),
                  ).length,
                ],
              ]}
            />,
          )
        }
        actions={(r) => (
          <>
            <button
              onClick={async () => {
                try {
                  await act("toggle-skill", { id: r.id });
                } catch {
                  /* API */
                }
              }}
            >
              {r.enabled ? "禁用" : "启用"}
            </button>
            <button onClick={() => a.del("skills", r)}>卸载</button>
          </>
        )}
      />
      {a.modal}
    </Panel>
  );
}
