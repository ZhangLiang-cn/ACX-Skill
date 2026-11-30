import { useState } from "react";
import { Plus } from "lucide-react";
import { download, stamp, useACX, type Row } from "../ui/state";
import { Dialog, Form, Panel, Table, Tabs, type Field } from "../ui/kit";
import { useActions, Facts } from "../ui/actions";
import { Config } from "./Policy";
const layers: Record<string, string> = {
  STM: "短期记忆",
  WM: "工作记忆",
  EM: "情景记忆",
  SM: "语义记忆",
  PM: "程序记忆",
};
const fields: Field[] = [
  { k: "layer", l: "记忆层级", t: "choice", opts: Object.entries(layers) },
  { k: "text", l: "记忆正文", t: "area", required: true },
  { k: "source", l: "来源" },
  { k: "weight", l: "权重", t: "number", min: 0, max: 100 },
  { k: "confidence", l: "置信度", t: "number", min: 0, max: 100 },
  { k: "expiry", l: "有效期", t: "date" },
];
export const memoryFields: Field[] = [
  { k: "extract", l: "自动提取原文匹配的经验", t: "toggle" },
  { k: "decay", l: "检索时按时间衰减权重", t: "toggle" },
  { k: "isolation", l: "隔离策略", t: "choice", opts: ["独立工作空间"] },
];
export default function Memory() {
  const { s, act, toast } = useACX(),
    a = useActions(),
    [layer, set] = useState("全部"),
    [tab, show] = useState("记忆条目"),
    [ids, sel] = useState<string[]>([]);
  const rows: Row[] = s.memory.filter(
    (x: Row) => layer === "全部" || x.layer === layer,
  );
  const edit = (r: Row = {}) =>
    a.edit(r.id ? "编辑记忆" : "新建记忆", "remember", fields, {
      layer: layer === "全部" ? "SM" : layer,
      weight: 80,
      confidence: 80,
      ...r,
    });
  return (
    <>
      <Tabs items={["记忆条目", "沉淀策略"]} value={tab} onChange={show} />
      {tab === "沉淀策略" ? (
        <Config group="memory" title="记忆提取与隔离" fields={memoryFields} />
      ) : (
        <div className="resource-layout">
          <Panel title="记忆分层">
            {[["全部", "全部记忆"], ...Object.entries(layers)].map(([k, v]) => (
              <button
                className={"resource " + (k === layer ? "selected" : "")}
                key={k}
                onClick={() => {
                  set(k);
                  sel([]);
                }}
              >
                {v}
                <small>
                  {k === "全部"
                    ? s.memory.length
                    : s.memory.filter((r: Row) => r.layer === k).length}
                </small>
              </button>
            ))}
          </Panel>
          <Panel title={layers[layer] || "全部记忆"}>
            <div className="actions">
              <button className="primary" onClick={() => edit()}>
                <Plus size={16} />
                新建记忆
              </button>
              <button
                disabled={ids.length < 2}
                onClick={() =>
                  a.show(
                    <Dialog title="合并所选记忆" onClose={a.close}>
                      <p>
                        将 {ids.length} 条同层记忆合并，保留不同的正文和来源。
                      </p>
                      <footer>
                        <button
                          className="primary"
                          onClick={async () => {
                            try {
                              await act("merge", { ids });
                              sel([]);
                              a.close();
                              toast("已合并");
                            } catch {
                              /* API */
                            }
                          }}
                        >
                          确认合并
                        </button>
                      </footer>
                    </Dialog>,
                  )
                }
              >
                合并所选
              </button>
              <button
                onClick={() =>
                  a.show(
                    <Dialog title="记忆去重" onClose={a.close}>
                      <p>清理同层、同来源、同有效期的重复正文。</p>
                      <footer>
                        <button
                          className="primary"
                          onClick={async () => {
                            try {
                              const r = await act("dedupe");
                              a.close();
                              sel([]);
                              toast("已清理 " + r.removed + " 条重复记忆");
                            } catch {
                              /* API */
                            }
                          }}
                        >
                          确认去重
                        </button>
                      </footer>
                    </Dialog>,
                  )
                }
              >
                去重
              </button>
              <button onClick={() => download("acx-memory.json", rows)}>
                导出
              </button>
              <button
                onClick={() =>
                  a.show(
                    <Dialog title="导入记忆" onClose={a.close}>
                      <Form
                        fields={[
                          {
                            k: "items",
                            l: "记忆 JSON 数组",
                            t: "area",
                            required: true,
                          },
                        ]}
                        submit={async (d) => {
                          await act("import-memory", {
                            items: JSON.parse(d.items),
                          });
                          a.close();
                          toast("记忆已导入");
                        }}
                        label="导入"
                      />
                    </Dialog>,
                  )
                }
              >
                导入
              </button>
            </div>
            <Table
              rows={rows}
              cols={[
                [
                  "sel",
                  "选择",
                  (r) => (
                    <input
                      type="checkbox"
                      aria-label={"选择 " + r.name}
                      checked={ids.includes(r.id)}
                      onChange={() =>
                        sel(
                          ids.includes(r.id)
                            ? ids.filter((i) => i !== r.id)
                            : [...ids, r.id],
                        )
                      }
                    />
                  ),
                ],
                ["name", "记忆内容"],
                ["layer", "层级", (r) => layers[r.layer]],
                ["confidence", "置信度"],
              ]}
              onView={(r) =>
                a.detail(
                  "记忆详情",
                  <Facts
                    rows={[
                      ["正文", r.text],
                      ["层级", layers[r.layer]],
                      ["来源", r.source],
                      ["权重", r.weight],
                      ["置信度", r.confidence],
                      ["有效期", r.expiry || "长期"],
                      ["更新时间", stamp(r.updated)],
                    ]}
                  />,
                )
              }
              actions={(r) => (
                <>
                  <button onClick={() => edit(r)}>编辑</button>
                  <button
                    onClick={async () => {
                      try {
                        await act("compress-memory", { id: r.id });
                        toast("压缩完成，已移除重复行与空行");
                      } catch {
                        /* API */
                      }
                    }}
                  >
                    压缩
                  </button>
                  <button onClick={() => a.del("memory", r)}>删除</button>
                </>
              )}
            />
          </Panel>
        </div>
      )}
      {a.modal}
    </>
  );
}
