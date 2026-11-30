import { useState } from "react";
import { Badge, Dialog, Empty, Form, Panel, Select, Table } from "../ui/kit";
import { Facts, useActions } from "../ui/actions";
import { download, downloadText, stamp, useACX, type Row } from "../ui/state";

export function Trace({ r }: { r: Row }) {
  const context = r.context || {};
  return (
    <>
      <Facts
        rows={[
          ["原始请求", r.question],
          ["执行主体", r.model || "宿主当前模型"],
          ["执行状态", r.status],
          ["模型 Token", "由 Agent 宿主计量"],
          ["模型成本", "由 Agent 宿主计量"],
          ["ACX 准备耗时", r.ms + " ms"],
        ]}
      />
      <div className="host-model">
        <span className="host-model-icon">ACX</span>
        <div>
          <strong>认知上下文已准备</strong>
          <p>ACX 已完成本地检索和策略整理；最终推理与回答由 Agent 平台当前模型完成。</p>
        </div>
      </div>
      {context.instructions && (
        <article className="answer">
          <h3>提供给宿主模型的执行指令</h3>
          {context.instructions}
        </article>
      )}
      {context.evidence?.length > 0 && (
        <section className="evidence">
          <h3>知识证据 · {context.evidence.length}</h3>
          {context.evidence.map((item: Row, index: number) => (
            <article key={index}>
              <b>{item.document} · {item.location} · 分块 {item.chunk}</b>
              <p>{item.text}</p>
            </article>
          ))}
        </section>
      )}
      {context.memories?.length > 0 && (
        <section className="evidence">
          <h3>召回记忆 · {context.memories.length}</h3>
          {context.memories.map((item: Row) => (
            <article key={item.id}>
              <Badge>{item.layer || "长期记忆"}</Badge>
              <p>{item.text}</p>
            </article>
          ))}
        </section>
      )}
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
      <p className="help">
        {context.executionBoundary || "最终推理和回答由 Agent 宿主当前模型完成。"}
      </p>
    </>
  );
}

export function RunForm({ after }: { after: (r: Row) => void }) {
  const { act } = useACX();
  return (
    <Form
      fields={[
        { k: "question", l: "任务请求", t: "area", required: true },
      ]}
      submit={async (d) => after(await act("run", d))}
      label="准备宿主上下文"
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
          options={["全部状态", "待宿主生成", "失败"]}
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
          ["model", "执行主体"],
          ["status", "状态"],
          ["ms", "准备耗时（ms）"],
          ["updated", "时间", (r) => stamp(r.updated)],
        ]}
        onView={(r) => a.detail("完整认知上下文", <Trace r={r} />)}
      />
      {a.modal}
    </Panel>
  );
}

function evaluationPrompt(dataset: Row) {
  const cases = dataset.cases
    .map((item: Row, index: number) =>
      `${index + 1}. 问题：${item.question}\n   期望核对点：${item.expected}`,
    )
    .join("\n\n");
  return `# ACX 宿主模型对照评测任务

请在当前 Agent 平台的同一会话模型上执行本评测。不要更换模型，不要调用外部模型 API。ACX Runtime 不负责生成答案，本文件是交给宿主 Agent 执行的评测任务。

## 测试集：${dataset.name}

${cases}

## 执行要求

对每条问题分别完成以下四种条件，并保留原始回答：

1. 原始模型：不调用 ACX 知识检索、记忆和核验工具。
2. RAG：只调用 acx_retrieve 获取相关知识证据，再由当前宿主模型回答。
3. ACX 增强：调用 acx_enhance 获取知识、记忆和认知策略上下文，再由当前宿主模型回答。
4. 完整 ACX：调用 acx_enhance，生成回答后调用 acx_verify 核验事实，再按证据修订。

## 输出格式

逐题输出四组回答、引用证据、核验结论和是否命中期望点。最后给出对照表，分别列出事实正确性、无依据事实、来源冲突、任务完成度和主观评价。

不得把“调用了工具”当成“回答正确”。没有可追溯证据时，明确标注证据不足。Token、费用和耗时只填写宿主平台真实提供的计量值；无法取得时填写“未计量”。

评测完成后，说明本轮使用的宿主平台和当前会话模型名称（若宿主允许读取）。
`;
}

export function Eval() {
  const { s, act, toast } = useACX(),
    a = useActions(),
    [setId, choose] = useState("");
  const dataset = s.sets.find((r: Row) => r.id === setId) || s.sets[0];
  return (
    <div className="stack">
      <Panel title="宿主模型对照评测" extra={<Badge tone="blue">由宿主执行</Badge>}>
        <p className="help">
          ACX 不另行连接模型。选择测试集后生成评测指令，在 WorkBuddy、Claude 或 Codex 的当前对话中交给宿主模型执行。
        </p>
        <div className="fields">
          <label className="field">
            <span>测试集</span>
            <Select
              label="测试集"
              value={dataset?.id || ""}
              onChange={choose}
              options={[
                ["", "请选择测试集"],
                ...s.sets.map((r: Row) => [r.id, r.name] as [string, string]),
              ]}
            />
          </label>
        </div>
        {dataset ? (
          <>
            <div className="summaryline">
              <span>{dataset.name}</span>
              <span>{dataset.cases.length} 条测试用例</span>
            </div>
            <button className="primary" onClick={() => {
              downloadText("acx-host-evaluation.md", evaluationPrompt(dataset));
              toast("宿主评测指令已导出");
            }}>
              导出宿主评测指令
            </button>
          </>
        ) : (
          <Empty text="请先创建测试集" hint="添加问题和期望核对点后，即可生成宿主评测任务。" />
        )}
      </Panel>
      <Panel
        title="测试集管理"
        extra={
          <button
            className="primary"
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
                        hint: "每行一个用例，使用 | 分开问题和期望核对点。最多 12 行。",
                      },
                    ]}
                    submit={async (d) => {
                      const cases = d.lines
                        .trim()
                        .split("\n")
                        .map((line: string) => {
                          const [question, expected] = line.split("|");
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
      <Panel title="历史评测结果">
        {s.evaluations.length ? (
          <Table
            rows={s.evaluations}
            cols={[
              ["name", "评测批次"],
              ["model", "模型"],
              ["updated", "时间", (r) => stamp(r.updated)],
            ]}
            onView={(r) => a.detail(r.name, <pre className="answer">{JSON.stringify(r, null, 2)}</pre>)}
            actions={(r) => (
              <button onClick={() => download("acx-evaluation.json", r)}>导出</button>
            )}
          />
        ) : (
          <Empty text="暂无历史评测数据" hint="从宿主模型执行评测指令并整理结果后，再导入正式评测记录。" />
        )}
      </Panel>
      {a.modal}
    </div>
  );
}
