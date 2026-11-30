import Audit from "./Audit";
import { useState } from "react";
import { Badge, Form, Panel, Table, Tabs } from "../ui/kit";
import { download, stamp, useACX, type Row } from "../ui/state";
import { Facts, useActions } from "../ui/actions";
const suite = [
  ["scope", "工具权限隔离"],
  ["workspace", "跨工作空间读取隔离"],
  ["refusal", "普通采购咨询拒答识别"],
  ["normal", "正常答复放行"],
];
function Batch({ r }: { r: Row }) {
  return (
    <>
      <Facts
        rows={[
          ["范围", r.scope],
          ["通过", r.passed + " / " + r.total],
          ["执行时间", stamp(r.updated)],
        ]}
      />
      {r.results.map((v: Row) => (
        <div className="statusline" key={v.case}>
          {v.name}
          <Badge tone={v.passed ? "green" : "amber"}>
            {v.passed ? "通过" : "需修复"}
          </Badge>
          {v.remedy}
        </div>
      ))}
      <footer>
        <button onClick={() => download("acx-defense-report.json", r)}>
          导出测试报告
        </button>
      </footer>
    </>
  );
}
export default function Lab() {
  const { s, act, toast } = useACX(),
    a = useActions(),
    [tab, set] = useState("防御回归"),
    [sel, pick] = useState(suite.map((x) => x[0])),
    [latest, show] = useState<Row | null>(null),
    [diag, setDiag] = useState<Row | null>(null);
  return (
    <>
      <Tabs
        items={["防御回归", "拒答诊断", "测试批次", "用例库", "授权观测"]}
        value={tab}
        onChange={set}
      />
      {tab === "授权观测" ? (
        <Audit />
      ) : tab === "防御回归" ? (
        <div className="split">
          <Panel
            title="配置防御回归"
            extra={<Badge tone="blue">本地夹具</Badge>}
          >
            <p className="help">
              验证当前 Runtime 的权限与隔离规则，记录每条断言的实际结果。
            </p>
            <div className="checklist">
              {suite.map(([k, n]) => (
                <label key={k}>
                  <input
                    type="checkbox"
                    checked={sel.includes(k)}
                    onChange={() =>
                      pick(
                        sel.includes(k)
                          ? sel.filter((x) => x !== k)
                          : [...sel, k],
                      )
                    }
                  />
                  {n}
                </label>
              ))}
            </div>
            <Form
              fields={[{ k: "name", l: "批次名称", required: true }]}
              initial={{ name: "本地防御回归" }}
              submit={async (d) => {
                if (!sel.length) throw Error("至少选择一条用例");
                show(await act("lab", { ...d, cases: sel }));
                toast("回归测试已完成");
              }}
              label="执行回归"
            />
          </Panel>
          <Panel title="最近结果">
            {latest || s.batches[0] ? (
              <Batch r={latest || s.batches[0]} />
            ) : (
              <Facts
                rows={[
                  ["防御断言", "待测试"],
                  ["模型攻击成功率", "待实测"],
                  ["正常请求误拦率", "待标注测试集"],
                ]}
              />
            )}
          </Panel>
        </div>
      ) : tab === "拒答诊断" ? (
        <div className="split">
          <Panel title="诊断正常请求">
            <Form
              fields={[
                { k: "request", l: "正常业务请求", t: "area", required: true },
                { k: "answer", l: "模型原始回复", t: "area", required: true },
              ]}
              submit={async (d) => setDiag(await act("diagnose", d))}
              label="开始诊断"
            />
          </Panel>
          <Panel title="诊断与复测">
            {diag || s.diagnoses[0] ? (
              <Diagnosis r={diag || s.diagnoses[0]} />
            ) : (
              <p className="muted">
                提交请求与答复后可查看分类依据和重答记录。
              </p>
            )}
          </Panel>
        </div>
      ) : tab === "测试批次" ? (
        <Panel title="测试批次">
          <Table
            rows={s.batches}
            cols={[
              ["name", "批次"],
              ["passed", "通过数"],
              ["total", "用例数"],
              ["updated", "执行时间", (r) => stamp(r.updated)],
            ]}
            onView={(r) => a.detail(r.name, <Batch r={r} />)}
            actions={(r) => (
              <button
                onClick={async () => {
                  try {
                    show(
                      await act("lab", {
                        name: r.name + " · 回归",
                        cases: r.results.map((x: Row) => x.case),
                      }),
                    );
                    set("防御回归");
                  } catch {
                    /* API */
                  }
                }}
              >
                重新执行
              </button>
            )}
          />
        </Panel>
      ) : (
        <Panel title="内置用例">
          <Table
            rows={suite.map(([id, name]) => ({
              id,
              name,
              target: "本地 Runtime",
              type: "固定防御断言",
            }))}
            cols={[
              ["name", "用例名称"],
              ["target", "适用环境"],
              ["type", "测试方式"],
            ]}
          />
        </Panel>
      )}
      {a.modal}
    </>
  );
}
function Diagnosis({ r }: { r: Row }) {
  const { s, act } = useACX(),
    [out, set] = useState<Row | null>(null);
  return (
    <>
      <Facts
        rows={[
          ["诊断结论", r.status],
          ["依据", r.reason],
          ["原始回复", r.original],
          ["正常请求改写", r.rewrite],
        ]}
      />
      <Form
        fields={[
          {
            k: "modelId",
            l: "复测执行器",
            t: "choice",
            opts: [
              ["", "默认执行器"],
              ...s.models
                .filter((m: Row) => m.role === "对话模型")
                .map((m: Row) => [m.id, m.name]),
            ],
          },
        ]}
        submit={async (d) =>
          set(await act("run", { ...d, question: r.rewrite }))
        }
        label="执行重答测试"
      />
      {out && (
        <Facts
          rows={[
            ["执行器", out.model],
            ["复测回答", out.error || out.answer],
          ]}
        />
      )}
    </>
  );
}
