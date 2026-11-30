import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  Box,
  ChevronRight,
  PanelLeftClose,
  PanelLeftOpen,
  Play,
  Workflow,
  Monitor,
  Menu,
  X,
} from "lucide-react";
import { nav } from "./navigation";
import { Provider, useACX, go } from "./ui/state";
import { useActions } from "./ui/actions";
import { Dialog } from "./ui/kit";
import Overview from "./pages/Overview";
import Cognitive from "./pages/Policy";
import Rag from "./pages/Rag";
import Memory from "./pages/Memory";
import Verify from "./pages/Verify";
import Lab from "./pages/Lab";
import { Host, Skills } from "./pages/Registry";
import { Traces, Eval, RunForm, Trace } from "./pages/Tasks";
import Connect from "./pages/Connect";
import Settings from "./pages/Settings";
import "./style.css";
const pages: Record<string, () => React.JSX.Element> = {
  overview: Overview,
  cognitive: Cognitive,
  rag: Rag,
  memory: Memory,
  verify: Verify,
  lab: Lab,
  skills: Skills,
  host: Host,
  traces: Traces,
  eval: Eval,
  connect: Connect,
  settings: Settings,
};
const desc: Record<string, string> = {
  overview: "查看工作空间的连接状态、认知流程与近期活动。",
  cognitive: "按任务复杂度配置检索、推理和验证策略。",
  rag: "管理知识来源，检验检索结果并追溯到原文。",
  memory: "查看和维护 ACX 在当前工作空间保留的记忆。",
  verify: "将回答拆成事实声明，逐条核对来源与修正依据。",
  lab: "诊断正常请求误拒，并复测本地授权与隔离规则。",
  skills: "读取 Agent 平台已经安装的技能、插件和连接器。",
  host: "查看 Agent 宿主、当前会话模型和本机已安装插件。",
  traces: "回看每次任务的输入、检索依据、输出与耗时。",
  eval: "生成评测指令，由宿主当前模型执行同模型对照测试。",
  connect: "配置平台入口，管理每个适配器的独立权限。",
  settings: "管理工作空间、运行策略、数据备份与日志。",
};
function App() {
  const { s } = useACX(),
    a = useActions(),
    [id, set] = useState(location.hash.slice(1) || "overview"),
    [collapsed, collapse] = useState(localStorage.getItem("acx-nav") === "1"),
    [mobile, open] = useState(false);
  useEffect(() => {
    const f = () => {
      set(location.hash.slice(1) || "overview");
      open(false);
      scrollTo(0, 0);
    };
    addEventListener("hashchange", f);
    return () => removeEventListener("hashchange", f);
  }, []);
  useEffect(() => {
    const cfg = s.settings.general;
    const media = matchMedia("(prefers-color-scheme:dark)");
    function apply() {
      document.documentElement.dataset.theme =
        cfg.theme === "深色" || (cfg.theme === "跟随系统" && media.matches)
          ? "dark"
          : "light";
      document.documentElement.style.setProperty("--font", cfg.font + "px");
    }
    apply();
    media.addEventListener("change", apply);
    return () => media.removeEventListener("change", apply);
  }, [s.settings.general]);
  const page = nav.find((x) => x.id === id) || nav[0],
    Page = pages[page.id];
  const run = () =>
    a.show(
      <Dialog title="准备增强上下文" onClose={a.close}>
        <RunForm after={(r) => a.detail("宿主执行上下文", <Trace r={r} />)} />
      </Dialog>,
    );
  return (
    <div
      className={
        "app " + (collapsed ? "collapsed " : "") + (mobile ? "mobile-open" : "")
      }
    >
      {mobile && (
        <button
          className="scrim"
          aria-label="关闭菜单"
          onClick={() => open(false)}
        />
      )}
      <aside className="sidebar">
        <div className="brand">
          <span className="brandicon">
            <Workflow size={26} strokeWidth={2.6} />
          </span>
          <div>
            <b>ACX</b>
            <span>认知流程台</span>
          </div>
          <button
            className="mobile-close"
            onClick={() => open(false)}
            aria-label="关闭导航"
          >
            <X size={17} />
          </button>
        </div>
        <nav>
          {nav.map((n, i) => (
            <div key={n.id}>
              {(i === 0 || nav[i - 1].group !== n.group) && <h4>{n.group}</h4>}
              <a
                href={"#" + n.id}
                title={n.name}
                aria-current={n.id === page.id ? "page" : undefined}
                className={n.id === page.id ? "active" : ""}
              >
                <n.icon size={18} />
                <span>{n.name}</span>
              </a>
            </div>
          ))}
        </nav>
        <div className="sidefoot">
          <Box size={17} />
          <div>
            <strong>ACX Skill</strong>
            <small>版本 0.2.1</small>
          </div>
          <i />
        </div>
      </aside>
      <section className="workspace">
        <header className="topbar">
          <div className="crumb">
            <button
              className="icon menu-toggle"
              aria-label="展开菜单"
              onClick={() => open(true)}
            >
              <Menu size={19} />
            </button>
            <button
              className="icon collapse-toggle"
              aria-label="折叠或展开导航"
              onClick={() => {
                collapse(!collapsed);
                localStorage.setItem("acx-nav", collapsed ? "0" : "1");
              }}
            >
              {collapsed ? (
                <PanelLeftOpen size={18} />
              ) : (
                <PanelLeftClose size={18} />
              )}
            </button>
            <span>控制台</span>
            <ChevronRight size={14} />
            <b>{page.name}</b>
          </div>
          <button className="workspacebtn" onClick={() => go("settings")}>
            <Monitor size={15} />
            {s.preview ? "预览工作空间" : s.settings.general.name}
          </button>
        </header>
        <main>
          <div className="pagetitle">
            <div>
              <h1>{page.name === "总览" ? "工作空间总览" : page.name}</h1>
              <p>{desc[page.id]}</p>
            </div>
            {["overview", "traces"].includes(page.id) && (
              <button className="primary" onClick={run}>
                <Play size={16} />
                准备上下文
              </button>
            )}
          </div>
          <Page key={page.id} />
          <div className="pagefoot">
            <Activity size={13} />
            ACX Runtime<span>0.2.1</span>
          </div>
        </main>
      </section>
      {a.modal}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(
  <Provider>
    <App />
  </Provider>,
);
