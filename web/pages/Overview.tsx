import { useState } from "react";
import {
  Activity,
  ArrowRight,
  BookOpen,
  Box,
  BrainCircuit,
  Cable,
  CheckCheck,
  Clock3,
  Database,
  FileText,
  FlaskConical,
  Layers3,
  Network,
  ShieldCheck,
  SlidersHorizontal,
  Workflow,
} from "lucide-react";
import { Badge, More, Panel, Tabs, Empty } from "../ui/kit";
import { go, stamp, useACX, type Row } from "../ui/state";
const stages = [
  {
    name: "接入",
    text: "连接 Agent 平台与底层模型",
    icon: Cable,
    to: "connect",
  },
  { name: "检索", text: "匹配知识片段与长期记忆", icon: Database, to: "rag" },
  {
    name: "增强",
    text: "应用认知策略与任务规划",
    icon: BrainCircuit,
    to: "cognitive",
  },
  {
    name: "验证",
    text: "核对事实声明与引用依据",
    icon: ShieldCheck,
    to: "verify",
  },
  { name: "沉淀", text: "将已核验的经验纳入记忆", icon: Layers3, to: "memory" },
];
export default function Overview() {
  const { s, online } = useACX();
  const [tab, set] = useState("任务");
  const cfg = s.settings.cognitive;
  const m = s.models.find((r: Row) => r.id === s.settings.routing.primary);
  const stats = [
    {
      name: "Agent 平台",
      v: s.adapters.filter((r: Row) => r.calls > 0).length,
      unit: "个已接入",
      icon: Network,
      to: "connect",
      sub: "查看接入配置",
    },
    {
      name: "当前模型",
      v: m ? m.name : "未连接",
      unit: "",
      icon: Box,
      to: "models",
      sub: m ? m.status : "配置模型路由",
    },
    {
      name: "知识库",
      v: s.bases.length,
      unit: "个",
      icon: BookOpen,
      to: "rag",
      sub: s.docs.length + " 份已索引文档",
    },
    {
      name: "长期记忆",
      v: s.memory.length,
      unit: "条",
      icon: Layers3,
      to: "memory",
      sub: "五层记忆空间",
    },
  ];
  const counts = [
    s.adapters.some((x: Row) => x.calls) ? "已调用" : "待接入",
    s.docs.length ? "已建索引" : "待导入",
    cfg.enabled ? "策略已启用" : "已关闭",
    s.checks.length ? "有核验记录" : "待核验",
    s.memory.length ? "已存储" : "待记录",
  ];
  const rec: Row[] =
    tab === "任务"
      ? s.traces
      : tab === "增强"
        ? s.traces.filter((r: Row) => r.status === "完成")
        : s.batches;
  return (
    <>
      <div className="metrics">
        {stats.map(({ name, v, unit, icon: I, to, sub }) => (
          <button key={name} className="metric" onClick={() => go(to)}>
            <div>
              <span>{name}</span>
              <I size={18} />
            </div>
            <strong>
              {v}
              <small>{unit}</small>
            </strong>
            <p>
              {sub}
              <ArrowRight size={13} />
            </p>
          </button>
        ))}
      </div>
      <div className="overview-grid">
        <Panel
          title="认知流程"
          extra={
            <Badge tone="blue">
              <Workflow size={13} />
              五阶段
            </Badge>
          }
          className="flowpanel"
        >
          <div className="flow">
            {stages.map(({ name, text, icon: I, to }, i) => (
              <button key={name} onClick={() => go(to)}>
                <span className={"flowicon f" + i}>
                  <I size={21} />
                </span>
                <span className="flowlabel">
                  <strong>{name}</strong>
                  <small>{text}</small>
                </span>
                <span className="flowstatus">{counts[i]}</span>
                <ArrowRight size={15} />
              </button>
            ))}
          </div>
        </Panel>
        <Panel title="运行与策略" extra={<SlidersHorizontal size={16} />}>
          <div className="statusline">
            <b>
              <Activity />
              Runtime
            </b>
            <Badge tone={online ? "green" : "amber"}>
              {online ? "在线" : "未连接"}
            </Badge>
          </div>
          <div className="statusline">
            <b>
              <BrainCircuit />
              认知增强
            </b>
            <span>{cfg.enabled ? cfg.mode : "已关闭"}</span>
          </div>
          <div className="statusline">
            <b>
              <ShieldCheck />
              幻觉治理
            </b>
            <span>{s.settings.verify.enabled ? "已启用" : "已关闭"}</span>
          </div>
          <div className="statusline">
            <b>
              <FlaskConical />
              防御回归
            </b>
            <span>
              {s.batches.length
                ? s.batches[0].passed + " / " + s.batches[0].total + " 通过"
                : "待测试"}
            </span>
          </div>
          <div className="statusline">
            <b>
              <CheckCheck />
              模型评测
            </b>
            <span>
              {s.evaluations.length
                ? s.evaluations.filter(
                    (x: Row) => x.modelId !== "local-extract",
                  ).length +
                  " 实测 / " +
                  s.evaluations.filter(
                    (x: Row) => x.modelId === "local-extract",
                  ).length +
                  " 演示"
                : "待测试"}
            </span>
          </div>
          <More onClick={() => go("cognitive")}>调整增强策略</More>
        </Panel>
      </div>
      <div className="overview-grid lower">
        <Panel
          title="最近活动"
          extra={
            <More onClick={() => go(tab === "测试" ? "lab" : "traces")}>
              查看全部
            </More>
          }
        >
          <Tabs items={["任务", "增强", "测试"]} value={tab} onChange={set} />
          {rec.length ? (
            rec.slice(0, 3).map((r) => (
              <div className="feed" key={r.id}>
                <FileText />
                <span>{r.name}</span>
                <small>{stamp(r.updated)}</small>
              </div>
            ))
          ) : (
            <Empty
              text={"暂无" + tab + "记录"}
              hint={
                tab === "测试"
                  ? "执行一次防御回归后，结果会显示在这里。"
                  : "运行增强任务后，可在这里查看执行记录。"
              }
            />
          )}
        </Panel>
        <Panel title="运行日志" extra={<Clock3 size={16} />}>
          {s.logs.length ? (
            s.logs.slice(0, 4).map((r: Row) => (
              <div className="feed" key={r.id}>
                <Activity />
                <span>{logLabel(r.name)}</span>
                <small>{stamp(r.updated)}</small>
              </div>
            ))
          ) : (
            <Empty text="暂无操作日志" />
          )}
        </Panel>
      </div>
    </>
  );
}
const logNames: Record<string, string> = {
  settings: "保存策略配置",
  base: "保存知识库",
  document: "导入文档",
  reindex: "重建索引",
  search: "执行知识检索",
  remember: "保存长期记忆",
  verify: "完成证据核验",
  lab: "执行防御回归",
  run: "执行增强任务",
  model: "保存模型配置",
  adapter: "创建平台接入",
  evaluate: "执行对照评测",
  set: "保存测试集",
  delete: "删除记录",
  confirm: "人工确认核验",
  diagnose: "完成拒答诊断",
  restore: "恢复备份",
  skill: "安装技能",
  probe: "探测模型连接",
  merge: "合并记忆",
  dedupe: "记忆去重",
  "import-memory": "导入记忆",
  "toggle-skill": "切换技能状态",
};
export const logLabel = (s: string) => logNames[s] || s;
