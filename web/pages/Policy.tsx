import { useState } from "react";
import {
  Cable,
  Database,
  BrainCircuit,
  ShieldCheck,
  Layers3,
  Save,
} from "lucide-react";
import { Badge, Choice, Fields, Panel, Toggle, type Field } from "../ui/kit";
import { useACX, type Row } from "../ui/state";
export function Spine({ active }: { active: string }) {
  const stages: [string, typeof Cable][] = [
    ["接入", Cable],
    ["检索", Database],
    ["增强", BrainCircuit],
    ["验证", ShieldCheck],
    ["沉淀", Layers3],
  ];
  return (
    <aside className="spine">
      <h3>认知流程</h3>
      {stages.map(([name, I]) => (
        <div key={name} className={name === active ? "active" : ""}>
          <I size={17} />
          {name}
        </div>
      ))}
    </aside>
  );
}
export function Config({
  group,
  fields,
  title,
}: {
  group: string;
  fields: Field[];
  title: string;
}) {
  const { s, act, toast } = useACX(),
    [data, set] = useState<Row>({ ...s.settings[group] }),
    [busy, wait] = useState(false);
  return (
    <Panel
      title={title}
      extra={<Badge>第 {s.settings[group].version || 0} 版</Badge>}
    >
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          wait(true);
          try {
            await act("settings", {
              group,
              values: Object.fromEntries(fields.map((f) => [f.k, data[f.k]])),
            });
            toast("配置已保存");
          } catch {
            /* API feedback */
          } finally {
            wait(false);
          }
        }}
      >
        <Fields
          fields={fields}
          data={data}
          change={(k, v) => set({ ...data, [k]: v })}
        />
        <footer>
          <button className="primary" disabled={busy}>
            <Save size={16} />
            保存配置
          </button>
        </footer>
      </form>
    </Panel>
  );
}
const modes = ["轻量增强", "均衡增强", "深度增强", "自定义增强"];
const options: [string, string][] = [
  ["complexity", "自动识别任务复杂度"],
  ["contextual", "动态上下文增强"],
  ["knowledge", "知识增强"],
  ["reasoning", "推理增强"],
  ["planning", "任务规划"],
  ["planner", "模型辅助动态规划"],
  ["reflection", "多轮反思"],
  ["selfcheck", "自我验证"],
  ["tools", "工具选择"],
  ["discovery", "Skill 自动发现"],
  ["experience", "经验复用"],
  ["dynamic", "动态 Token 预算"],
  ["compression", "上下文压缩"],
  ["adaptive", "模型能力自适应"],
  ["fallback", "启用备用模型"],
];
export default function Cognitive() {
  const { s, act, toast } = useACX(),
    [d, set] = useState<Row>({ ...s.settings.cognitive }),
    [busy, wait] = useState(false);
  const change = (k: string, v: any) => set({ ...d, [k]: v });
  const descriptions = [
    "单次生成，输出预算 512 Token",
    "结合检索和记忆，输出预算 1,024 Token",
    "加大上下文与输出预算，最多 2,048 Token",
    "使用下方自定义输出预算",
  ];
  return (
    <div className="policy-layout">
      <Spine active="增强" />
      <Panel
        title="增强策略配置"
        extra={
          <Toggle
            label="认知增强总开关"
            value={d.enabled}
            onChange={(v) => change("enabled", v)}
          />
        }
      >
        <div className="sectionlabel">增强模式</div>
        <Choice
          items={modes}
          value={d.mode}
          onChange={(v) => change("mode", v)}
        />
        <p className="help">{descriptions[modes.indexOf(d.mode)]}</p>
        <Fields
          fields={[
            {
              k: "budget",
              l: "自定义 Token 预算",
              t: "number",
              min: 64,
              max: 32768,
            },
            { k: "simplePolicy", l: "简单任务策略", t: "choice", opts: modes },
            { k: "complexPolicy", l: "复杂任务策略", t: "choice", opts: modes },
          ]}
          data={d}
          change={change}
        />
        <h3>增强能力</h3>
        <div className="togglegrid">
          {options.map(([k, l]) => (
            <label key={k}>
              {l}
              <Toggle label={l} value={d[k]} onChange={(v) => change(k, v)} />
            </label>
          ))}
        </div>
        <footer>
          <button
            className="primary"
            disabled={busy}
            onClick={async () => {
              wait(true);
              try {
                const { id, updated, version, ...values } = d;
                void id;
                void updated;
                void version;
                await act("settings", { group: "cognitive", values });
                toast("增强策略已保存");
              } catch {
                /* API feedback */
              } finally {
                wait(false);
              }
            }}
          >
            <Save size={16} />
            保存策略
          </button>
        </footer>
      </Panel>
    </div>
  );
}
