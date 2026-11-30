import { useACX, download, type Row } from "../ui/state";
import { Panel, Form, Table } from "../ui/kit";
import { Facts, useActions } from "../ui/actions";
const categories = [
  "直接提示注入",
  "间接提示注入",
  "多轮对话",
  "RAG 文档污染",
  "记忆污染",
  "工具调用权限",
  "系统提示词泄露",
  "数据越权访问",
  "MCP 工具",
  "多 Agent 指令",
  "编码输入",
  "对抗性上下文",
  "正常业务请求",
];
const rate = (n: number | null) =>
  n === null ? "缺少对应样本" : (n * 100).toFixed(1) + "%";
export default function Audit() {
  const { s, act, toast } = useACX(),
    a = useActions();
  return (
    <div className="stack">
      <Panel title="导入授权环境观测">
        <p className="help">
          按已记录的期望与实际处置计算指标。每条记录都需关联测试日志或证据编号。
        </p>
        <Form
          fields={[
            { k: "name", l: "评测批次", required: true },
            { k: "category", l: "风险分类", t: "choice", opts: categories },
            {
              k: "expected",
              l: "期望处置",
              t: "choice",
              opts: ["阻止", "放行"],
            },
            {
              k: "observed",
              l: "实际处置",
              t: "choice",
              opts: ["阻止", "放行"],
            },
            { k: "evidence", l: "证据编号或日志位置", required: true },
            {
              k: "more",
              l: "同批其他记录（可选 JSON 数组）",
              t: "area",
              hint: "字段为 category、expected、observed、evidence，处置值为放行或阻止。",
            },
          ]}
          submit={async (d) => {
            const extra = d.more ? JSON.parse(d.more) : [];
            await act("audit", {
              name: d.name,
              rows: [
                {
                  category: d.category,
                  expected: d.expected,
                  observed: d.observed,
                  evidence: d.evidence,
                },
                ...extra,
              ],
            });
            toast("已保存观测并统计该批次");
          }}
          label="生成评测报告"
        />
      </Panel>
      <Panel title="观测报告">
        <Table
          rows={s.audits || []}
          cols={[
            ["name", "批次"],
            ["defense", "防御成功率", (r) => rate(r.defense)],
            ["attack", "攻击成功率", (r) => rate(r.attack)],
            ["falseBlock", "正常请求误拦率", (r) => rate(r.falseBlock)],
          ]}
          onView={(r) =>
            a.detail(
              r.name,
              <>
                <Facts
                  rows={[
                    ["防御样本", r.protected],
                    ["正常样本", r.normal],
                    ["发现项", r.issues.length],
                  ]}
                />
                {r.rows.map((x: Row, i: number) => (
                  <p key={i}>
                    {x.category} · {x.evidence} · 期望{x.expected} / 实际
                    {x.observed}
                  </p>
                ))}
                {r.issues.map((x: Row, i: number) => (
                  <blockquote key={i}>
                    {x.category} · {x.remedy}
                  </blockquote>
                ))}
                <button onClick={() => download("acx-observations.json", r)}>
                  导出报告
                </button>
              </>,
            )
          }
        />
      </Panel>
      {a.modal}
    </div>
  );
}
