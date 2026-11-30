import EvaluationSummary from "./EvaluationSummary";
import { useState } from "react";
import { Badge, Dialog, Empty, Form, Panel, Select, Table } from "../ui/kit";
import { Facts, useActions } from "../ui/actions";
import { download, stamp, useACX, type Row } from "../ui/state";
export function Trace({ r }: { r: Row }) {
  return (
    <>
      <Facts
        rows={[
          ["原始请求", r.question],
          ["执行器", r.model],
          ["执行状态", r.status],
          ["Token", r.tokens ?? "未计量"],
          ["成本", r.cost ?? "未计价"],
          ["耗时", r.ms + " ms"],
        ]}
      />
      <div className="trail">
        {r.steps.map((v: Row, i: number) => (
          <details key={i} open={i === 0}>
            <summary>
              {v.name}
              <small>{v.elapsedMs} ms</small>
            </summary>
            <pre>
              {typeof v.detail === "string"
                ? v.detail
                : JSON.stringify(v.detail, null, 2)}
            </pre>
          </details>
        ))}
      </div>
      <h3>最终结果</h3>
      <p className="answer">{r.error || r.answer}</p>
    </>
  );
}
export function RunForm({ after }: { after: (r: Row) => void }) {
  const { s, act } = useACX();
  return (
    <Form
      fields={[
        { k: "question", l: "任务请求", t: "area", required: true },
        {
          k: "modelId",
          l: "执行器",
          t: "choice",
          opts: [
            ["", s.settings.routing.primary ? "默认路由" : "本地证据摘录"],
            ...s.models
              .filter((m: Row) => m.role === "对话模型")
              .map((r: Row) => [r.id, r.name]),
          ],
        },
      ]}
      submit={async (d) => after(await act("run", d))}
      label="执行任务"
    />
  );
}
export function Traces() {
  const { s } = useACX(),
    a = useActions(),
    [filter, set] = useState("全部状态");
  return (
    <Panel
      title="增强任务记录"
      extra={
        <Select
          label="任务状态"
          options={["全部状态", "完成", "失败"]}
          value={filter}
          onChange={set}
        />
      }
    >
      <Table
        rows={s.traces.filter(
          (r: Row) => filter === "全部状态" || r.status === filter,
        )}
        cols={[
          ["name", "任务请求"],
          ["model", "执行器"],
          ["status", "状态"],
          ["ms", "耗时（ms）"],
          ["updated", "时间", (r) => stamp(r.updated)],
        ]}
        onView={(r) => a.detail("完整执行轨迹", <Trace r={r} />)}
      />
      {a.modal}
    </Panel>
  );
}
export function Eval() {
  const { s, act, toast } = useACX(),
    a = useActions(),
    [cur, sel] = useState("");
  const result =
    s.evaluations.find((r: Row) => r.id === cur) || s.evaluations[0];
  return (
    <div className="stack">
      <div className="split">
        <Panel title="同模型对照实验">
          <Form
            key={s.sets.length + "-" + s.models.length}
            fields={[
              {
                k: "set",
                l: "测试集",
                t: "choice",
                opts: [
                  ["", "选择测试集"],
                  ...s.sets.map((r: Row) => [r.id, r.name]),
                ],
              },
              {
                k: "modelId",
                l: "固定对话模型",
                t: "choice",
                opts: [
                  ["", "选择模型"],
                  ["local-extract", "演示适配器 · 本地证据摘录"],
                  ...s.models
                    .filter((x: Row) => x.role === "对话模型")
                    .map((r: Row) => [r.id, r.name]),
                ],
              },
            ]}
            submit={async (d) => {
              if (!d.set || !d.modelId) throw Error("请选择测试集和对话模型");
              const r = await act("evaluate", d);
              sel(r.id);
              toast("四组对照执行完成");
            }}
            label="运行四组对照"
          />
        </Panel>
        <Panel
          title="测试集"
          extra={
            <button
              onClick={() =>
                a.show(
                  <Dialog title="新建测试集" onClose={a.close}>
                    <Form
                      fields={[
                        { k: "name", l: "测试集名称", required: true },
                        {
                          k: "lines",
                          l: "问题与期望文本",
                          t: "area",
                          required: true,
                          hint: "每行一个用例，使用 | 分开问题和期望出现的文本。最多 12 行。",
                        },
                      ]}
                      submit={async (d) => {
                        const cases = d.lines
                          .trim()
                          .split("\n")
                          .map((l: string) => {
                            const [question, expected] = l.split("|");
                            return {
                              question: question?.trim(),
                              expected: expected?.trim(),
                            };
                          });
                        await act("set", { name: d.name, cases });
                        a.close();
                        toast("测试集已保存");
                      }}
                    />
                  </Dialog>,
                )
              }
            >
              新建测试集
            </button>
          }
        >
          <Table
            rows={s.sets}
            cols={[
              ["name", "名称"],
              ["cases", "用例数", (r) => r.cases.length],
            ]}
            onView={(r) =>
              a.detail(
                r.name,
                r.cases.map((c: Row, i: number) => (
                  <article key={i}>
                    <h3>{c.question}</h3>
                    <p>{c.expected}</p>
                  </article>
                )),
              )
            }
            actions={(r) => (
              <button onClick={() => a.del("sets", r)}>删除</button>
            )}
          />
        </Panel>
      </div>
      <Panel
        title="对照结果"
        extra={
          result ? (
            <Select
              label="实验记录"
              value={result.id}
              onChange={sel}
              options={s.evaluations.map((r: Row) => [
                r.id,
                r.name + " · " + stamp(r.updated),
              ])}
            />
          ) : (
            <Badge>待测试</Badge>
          )
        }
      >
        {result ? (
          <>
            <p className="help">
              {result.modelId === "local-extract"
                ? "当前结果来自本地演示适配器。"
                : ""}
              评分依据为期望文本命中。未取得供应商计量时显示「未计量」。
            </p>
            <EvaluationSummary rows={result.rows} />
            <p className="help">
              事实准确率与幻觉率按人工标注的可判定回答统计。外部工具调用成功率待实测。
            </p>
            <Table
              actions={(r) => (
                <button
                  onClick={() =>
                    a.show(
                      <Dialog title="人工标注" onClose={a.close}>
                        <Facts
                          rows={[
                            ["问题", r.question],
                            ["回答", r.answer],
                            ["期望文本", r.expected],
                          ]}
                        />
                        <Form
                          fields={[
                            {
                              k: "verdict",
                              l: "判断",
                              t: "choice",
                              opts: [
                                "正确",
                                "含无依据事实",
                                "其他错误",
                                "无法判定",
                              ],
                            },
                            {
                              k: "evidence",
                              l: "依据或证据编号",
                              required: true,
                            },
                          ]}
                          initial={{
                            verdict: r.verdict || "正确",
                            evidence: r.evidence || "",
                          }}
                          submit={async (d) => {
                            await act("label-evaluation", {
                              ...d,
                              id: result.id,
                              trace: r.trace,
                            });
                            a.close();
                            toast("人工标注已保存");
                          }}
                        />
                      </Dialog>,
                    )
                  }
                >
                  标注
                </button>
              )}
              rows={result.rows.map((r: Row, i: number) => ({ ...r, id: i }))}
              cols={[
                ["group", "实验组"],
                ["question", "问题"],
                [
                  "passed",
                  "断言",
                  (r) => (r.error ? "执行失败" : r.passed ? "命中" : "未命中"),
                ],
                ["ms", "耗时（ms）"],
                ["tokens", "Token", (r) => r.tokens ?? "未计量"],
                ["cost", "成本", (r) => r.cost ?? "未计价"],
              ]}
              onView={(r) =>
                a.detail(
                  r.group,
                  <Facts
                    rows={[
                      ["运行模型", r.model],
                      ["期望文本", r.expected],
                      ["模型输出", r.answer],
                      ["错误", r.error],
                      ["轨迹编号", r.trace],
                    ]}
                  />,
                )
              }
            />
            <footer>
              <button onClick={() => download("acx-evaluation.json", result)}>
                导出结果
              </button>
            </footer>
          </>
        ) : (
          <Empty
            text="尚未执行模型对照"
            hint="同一测试集与模型将分别执行原始模型、普通 RAG、ACX 增强和完整 ACX。"
          />
        )}
      </Panel>
      {a.modal}
    </div>
  );
}
