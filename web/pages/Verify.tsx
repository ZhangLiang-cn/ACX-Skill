import { useState } from "react";
import { FileCheck2, FileText } from "lucide-react";
import { Badge, Empty, Form, Panel, Table, Tabs, type Field } from "../ui/kit";
import { stamp, useACX, type Row } from "../ui/state";
import { useActions } from "../ui/actions";
import { Config, Spine } from "./Policy";
export const verifyFields: Field[] = [
  { k: "enabled", l: "启用事实检测", t: "toggle" },
  {
    k: "strictness",
    l: "严格程度",
    t: "choice",
    opts: ["宽松", "标准", "严格"],
  },
  { k: "coverage", l: "词面证据覆盖阈值（%）", t: "number", min: 10, max: 100 },
  { k: "correct", l: "自动应用满足独立证据门槛的数字修正", t: "toggle" },
  {
    k: "correctMinSources",
    l: "自动修正最低独立来源数",
    t: "number",
    min: 2,
    max: 5,
    hint: "至少两份不同文档给出一致证据，才允许自动修正。",
  },
  {
    k: "correctMinScore",
    l: "自动修正最低证据匹配度（%）",
    t: "number",
    min: 80,
    max: 100,
    hint: "规则匹配度，不代表统计概率。建议保持 90% 以上。",
  },
  { k: "second", l: "要求二次复核", t: "toggle" },
  { k: "citations", l: "修正回答附带引用", t: "toggle" },
  { k: "warn", l: "低置信度提醒", t: "toggle" },
  { k: "rounds", l: "补充检索次数", t: "number", min: 0, max: 4 },
  {
    k: "unknown",
    l: "无法验证时",
    t: "choice",
    opts: ["说明证据不足", "转人工复核"],
  },
];
export function Review({ r }: { r: Row }) {
  return (
    <div className="evidence">
      {r.warning && <p className="help">部分声明需要补充或复核证据。</p>}
      {r.autoCorrectionReason && (
        <p className="help">
          自动修正策略：{r.autoCorrectionReason}
        </p>
      )}
      <div className="compare">
        <article>
          <b>原始回答</b>
          <p>{r.original}</p>
        </article>
        <article>
          <b>修正建议</b>
          <p>{r.corrected}</p>
        </article>
      </div>
      <h3>
        <FileCheck2 size={17} />
        逐条核验
      </h3>
      {r.claims.map((c: Row, i: number) => (
        <article key={i}>
          <Badge tone={c.verdict === "与原文一致" ? "green" : "amber"}>
            {c.verdict}
          </Badge>
          <p>{c.claim}</p>
          <small>
            证据匹配度 {c.evidenceScore ?? 0}% · 独立来源{" "}
            {c.independentSources ?? 0} 份 · 自动修正
            {c.autoCorrectEligible ? "满足条件" : "未满足条件"}
          </small>
          {c.evidence ? (
            <blockquote>
              <b>
                <FileText size={15} />
                {c.evidence.name} · {c.evidence.source} · 分块{" "}
                {c.evidence.chunk}
              </b>
              {c.evidence.text}
            </blockquote>
          ) : (
            <small>未找到足够的外部证据</small>
          )}
        </article>
      ))}
    </div>
  );
}
export default function Verify() {
  const { s, act, toast } = useACX(),
    a = useActions(),
    [tab, set] = useState("事实核验"),
    [current, select] = useState("");
  const r = s.checks.find((c: Row) => c.id === current) || s.checks[0];
  const claims = s.checks.flatMap((x: Row) => x.claims) as Row[];
  return (
    <>
      <Tabs
        items={["事实核验", "治理规则", "检测记录", "类型分布"]}
        value={tab}
        onChange={set}
      />
      {tab === "治理规则" ? (
        <Config group="verify" title="检测与处理策略" fields={verifyFields} />
      ) : tab === "检测记录" ? (
        <Panel title="检测记录">
          <Table
            rows={s.checks}
            cols={[
              ["name", "原始回答"],
              ["status", "状态"],
              ["updated", "时间", (x) => stamp(x.updated)],
            ]}
            onView={(x) => a.detail("核验记录", <Review r={x} />)}
          />
        </Panel>
      ) : tab === "类型分布" ? (
        <Panel title="声明核验统计">
          {claims.length ? (
            [
              "与原文一致",
              "数字或日期冲突",
              "引用位置不符",
              "来源间冲突",
              "可能存在逻辑矛盾",
              "需独立复核",
              "证据不足",
            ].map((k) => (
              <div className="statusline" key={k}>
                {k}
                <b>{claims.filter((c) => c.verdict === k).length} 条</b>
              </div>
            ))
          ) : (
            <Empty
              text="待测试"
              hint="完成核验后汇总实际声明，准确率需要人工标注的测试集。"
            />
          )}
        </Panel>
      ) : (
        <div className="policy-layout">
          <Spine active="验证" />
          <div className="stack">
            <Panel
              title="核验模型回答"
              extra={<Badge tone="blue">知识库证据</Badge>}
            >
              <Form
                fields={[
                  {
                    k: "kb",
                    l: "证据来源",
                    t: "choice",
                    opts: [
                      ["", "所有知识库"],
                      ...s.bases.map((x: Row) => [x.id, x.name]),
                    ],
                  },
                  { k: "answer", l: "待核验回答", t: "area", required: true },
                ]}
                submit={async (d) => {
                  const x = await act("verify", d);
                  select(x.id);
                  toast("核验完成");
                }}
                label="拆分声明并核验"
              />
            </Panel>
            {r && (
              <Panel title="核验结果" extra={<Badge>{r.status}</Badge>}>
                <Review r={r} />
                <footer>
                  <button
                    disabled={r.status === "人工已复核"}
                    onClick={async () => {
                      try {
                        await act("confirm", { id: r.id });
                        toast("复核已记录");
                      } catch {
                        /* API */
                      }
                    }}
                  >
                    确认已人工复核
                  </button>
                </footer>
              </Panel>
            )}
          </div>
        </div>
      )}
      {a.modal}
    </>
  );
}
