import { useState } from "react";
import { download, go, stamp, useACX, type Row } from "../ui/state";
import { Dialog, Form, Panel, Table, Tabs } from "../ui/kit";
import { Facts, useActions } from "../ui/actions";
import { Config } from "./Policy";
import { ragFields } from "./Rag";
import { memoryFields } from "./Memory";
import { verifyFields } from "./Verify";
import { logLabel } from "./Overview";
export default function Settings() {
  const { s, act, toast, online } = useACX(),
    a = useActions(),
    [tab, set] = useState("基础与外观");
  return (
    <>
      <Tabs
        items={["基础与外观", "引擎配置", "数据与备份", "服务与日志"]}
        value={tab}
        onChange={set}
      />
      {tab === "基础与外观" ? (
        <Config
          group="general"
          title="工作空间与外观"
          fields={[
            { k: "name", l: "工作空间名称", required: true },
            { k: "language", l: "界面语言", t: "choice", opts: ["简体中文"] },
            {
              k: "theme",
              l: "主题",
              t: "choice",
              opts: ["明亮", "深色", "跟随系统"],
            },
            { k: "font", l: "界面字号", t: "number", min: 13, max: 19 },
          ]}
        />
      ) : tab === "引擎配置" ? (
        <div className="stack">
          <Config group="rag" title="RAG 设置" fields={ragFields} />
          <Config group="memory" title="记忆设置" fields={memoryFields} />
          <Config group="verify" title="安全与核验策略" fields={verifyFields} />
          <div className="actions">
            {[
              ["models", "模型配置"],
              ["connect", "API 管理"],
              ["skills", "插件管理"],
            ].map(([id, l]) => (
              <button key={id} onClick={() => go(id)}>
                {l}
              </button>
            ))}
          </div>
        </div>
      ) : tab === "数据与备份" ? (
        <Panel title="工作空间备份">
          <Facts
            rows={[
              ["存储引擎", "SQLite · 本地数据目录"],
              ["备份内容", "知识库、文档原文、五层记忆、引擎与外观设置"],
              ["恢复方式", "以新知识库导入，保留当前数据，应用备份中的设置"],
            ]}
          />
          <div className="actions">
            <button
              className="primary"
              onClick={async () => {
                try {
                  download("acx-workspace.json", await act("backup"));
                  toast("备份已导出");
                } catch {
                  /* API */
                }
              }}
            >
              导出备份
            </button>
            <button
              onClick={() =>
                a.show(
                  <Dialog title="恢复工作空间备份" onClose={a.close}>
                    <Form
                      fields={[
                        {
                          k: "raw",
                          l: "备份文件 JSON 内容",
                          required: true,
                          t: "area",
                        },
                      ]}
                      submit={async (d) => {
                        await act("restore", { backup: JSON.parse(d.raw) });
                        a.close();
                        toast("备份已恢复");
                      }}
                      label="确认恢复"
                    />
                  </Dialog>,
                )
              }
            >
              导入备份
            </button>
          </div>
        </Panel>
      ) : (
        <div className="stack">
          <Panel title="运行服务">
            <Facts
              rows={[
                ["运行版本", "ACX Skill 0.1.0"],
                ["Runtime", online ? "已连接" : "未连接"],
                ["环境", s.preview ? "隔离预览工作空间" : "本地部署"],
                ["控制台", "独立浏览器页面，关闭页面后服务继续运行"],
              ]}
            />
          </Panel>
          <Panel title="操作日志">
            <Table
              rows={s.logs}
              cols={[
                ["name", "操作", (r) => logLabel(r.name)],
                ["updated", "时间", (r: Row) => stamp(r.updated)],
              ]}
            />
          </Panel>
        </div>
      )}
      {a.modal}
    </>
  );
}
