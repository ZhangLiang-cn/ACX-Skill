import { useState } from "react";
import { BookOpen, Plus, Upload, FileText, Search } from "lucide-react";
import { useACX, stamp, type Row } from "../ui/state";
import { Dialog, Empty, Form, Panel, Table, Tabs, type Field } from "../ui/kit";
import { useActions, Facts } from "../ui/actions";
import { Config } from "./Policy";
const baseFields: Field[] = [
  { k: "name", l: "知识库名称", required: true },
  { k: "note", l: "说明", t: "area" },
];
export const ragFields: Field[] = [
  { k: "chunk", l: "分块长度（字符）", t: "number", min: 80, max: 2400 },
  {
    k: "mode",
    l: "检索方式",
    t: "choice",
    opts: ["混合检索", "BM25", "向量检索", "本地向量"],
  },
  {
    k: "embedding",
    l: "Embedding",
    t: "choice",
    opts: ["本地哈希向量", "外部 Embedding"],
  },
  { k: "reranker", l: "重排序", t: "choice", opts: ["关闭", "词面重排序"] },
];
export function RagConfig() {
  const { s } = useACX();
  const embeddingModels: [string, string][] = [
    ["", "未选择"],
    ...s.models
      .filter((model: Row) => model.role === "Embedding（登记）")
      .map((model: Row): [string, string] => [model.id, model.name]),
  ];
  return (
    <Config
      group="rag"
      title="索引与检索"
      fields={[
        ...ragFields,
        {
          k: "embeddingModel",
          l: "Embedding 模型",
          t: "choice",
          opts: embeddingModels,
          hint: "选择已登记的 Embedding 模型；更换模型后需要重建知识库索引。",
        },
      ]}
    />
  );
}
function ImportDoc({
  kb,
  doc,
  close,
}: {
  kb: string;
  doc?: Row;
  close: () => void;
}) {
  const { act, toast } = useACX(),
    [tab, set] = useState("上传文件"),
    [file, pick] = useState<File>(),
    [err, fail] = useState(""),
    [busy, wait] = useState(false);
  async function submit(d: Row) {
    await act("document", { ...d, kb, id: doc?.id });
    toast("文档已解析并建立索引");
    close();
  }
  return (
    <Dialog title={doc ? "更新文档" : "导入文档"} onClose={close}>
      <Tabs
        items={["上传文件", "粘贴正文", "网页导入"]}
        value={tab}
        onChange={set}
      />
      {tab === "上传文件" ? (
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            if (!file) return;
            wait(true);
            try {
              if (file.size > 5000000) throw Error("单个文件限 5 MB");
              const encoded = await new Promise<string>((res, rej) => {
                const reader = new FileReader();
                reader.onload = () => res(String(reader.result).split(",")[1]);
                reader.onerror = () => rej(Error("文件读取失败"));
                reader.readAsDataURL(file);
              });
              await submit({ name: file.name, file: encoded });
            } catch (e) {
              fail((e as Error).message);
            } finally {
              wait(false);
            }
          }}
        >
          <label className="upload">
            <Upload />
            <b>选择要建立索引的文档</b>
            <small>
              PDF、Word、Excel、PowerPoint、TXT、Markdown、HTML · 5 MB
            </small>
            <input
              type="file"
              required
              accept=".pdf,.docx,.xlsx,.pptx,.txt,.md,.html,.htm"
              onChange={(e) => pick(e.target.files?.[0])}
            />
          </label>
          {err && <p className="error">{err}</p>}
          <footer>
            <button disabled={busy} className="primary">
              {busy ? "解析中…" : "解析并建立索引"}
            </button>
          </footer>
        </form>
      ) : tab === "粘贴正文" ? (
        <Form
          key="text"
          fields={[
            { k: "name", l: "文档名称", required: true },
            { k: "source", l: "来源或页码" },
            { k: "text", l: "正文", t: "area", required: true },
          ]}
          submit={submit}
          label="建立索引"
        />
      ) : (
        <Form
          key="web"
          fields={[
            { k: "name", l: "网页标题", required: true },
            { k: "source", l: "原始网页地址", required: true },
            {
              k: "text",
              l: "网页正文",
              t: "area",
              required: true,
              hint: "粘贴页面可见正文，引用会保留原始网址。",
            },
          ]}
          submit={async (d) => {
            if (!/^https?:\/\//i.test(d.source))
              throw Error("请输入 HTTP 或 HTTPS 网页地址");
            await submit(d);
          }}
          label="导入网页摘录"
        />
      )}
    </Dialog>
  );
}
export default function Rag() {
  const { s, act, toast } = useACX(),
    a = useActions(),
    [selected, choose] = useState(""),
    [tab, set] = useState("文档管理"),
    [hits, results] = useState<Row[] | null>(null);
  const kb = s.bases.find((x: Row) => x.id === selected) || s.bases[0];
  const docs: Row[] = s.docs.filter((x: Row) => x.kb === kb?.id);
  const editBase = () =>
    a.edit("新建知识库", "base", baseFields, {}, (r) => {
      choose(r.id);
      results(null);
    });
  return (
    <div className="resource-layout">
      <Panel
        title="知识库"
        extra={
          <button aria-label="新建知识库" className="icon" onClick={editBase}>
            <Plus size={18} />
          </button>
        }
      >
        {s.bases.map((r: Row) => (
          <button
            className={"resource " + (r.id === kb?.id ? "selected" : "")}
            key={r.id}
            onClick={() => {
              choose(r.id);
              results(null);
            }}
          >
            <BookOpen size={17} />
            {r.name}
          </button>
        ))}
        {!s.bases.length && <p className="muted">尚未创建知识库</p>}
      </Panel>
      <Panel
        title={kb?.name || "知识库管理"}
        extra={
          kb ? (
            <button
              onClick={() => a.edit("修改知识库", "base", baseFields, kb)}
            >
              编辑
            </button>
          ) : null
        }
      >
        {!kb ? (
          <>
            <Empty
              text="建立第一份可追溯的知识库"
              hint="导入制度、手册或业务资料后，即可测试检索与来源定位。"
            />
            <button className="primary center" onClick={editBase}>
              <Plus size={16} />
              新建知识库
            </button>
          </>
        ) : (
          <>
            <div className="summaryline">
              <span>{docs.length} 份文档</span>
              <span>{docs.reduce((n, r) => n + r.count, 0)} 个分块</span>
              <span>
                {(docs.reduce((n, r) => n + r.bytes, 0) / 1024).toFixed(1)} KB
              </span>
              <span>
                检索 {s.queries.filter((q: Row) => q.kb === kb.id).length} 次
              </span>
            </div>
            <Tabs
              items={["文档管理", "检索测试", "索引配置"]}
              value={tab}
              onChange={set}
            />
            {tab === "文档管理" ? (
              <>
                <div className="actions">
                  <button
                    className="primary"
                    onClick={() =>
                      a.show(<ImportDoc kb={kb.id} close={a.close} />)
                    }
                  >
                    <Upload size={16} />
                    导入文档
                  </button>
                  <button
                    onClick={async () => {
                      try {
                        const r = await act("reindex", { kb: kb.id });
                        toast("已重建 " + r.count + " 份文档的索引");
                      } catch {
                        /* API */
                      }
                    }}
                  >
                    重建索引
                  </button>
                  <button onClick={() => a.del("bases", kb)}>删除知识库</button>
                </div>
                <Table
                  rows={docs}
                  cols={[
                    ["name", "文档"],
                    ["count", "分块"],
                    ["updated", "最近更新", (r) => stamp(r.updated)],
                  ]}
                  onView={(r) =>
                    a.detail(
                      r.name,
                      <Facts
                        rows={[
                          ["索引状态", "已索引"],
                          ["内容摘要 SHA-256", r.digest],
                          ["来源", r.name],
                          ["分块", r.count],
                          ["大小", r.bytes + " 字节"],
                        ]}
                      />,
                    )
                  }
                  actions={(r) => (
                    <>
                      <button
                        onClick={() =>
                          a.show(
                            <ImportDoc kb={kb.id} doc={r} close={a.close} />,
                          )
                        }
                      >
                        更新
                      </button>
                      <button onClick={() => a.del("docs", r)}>删除</button>
                    </>
                  )}
                />
              </>
            ) : tab === "索引配置" ? (
              <RagConfig />
            ) : (
              <>
                <Form
                  fields={[
                    { k: "query", l: "测试问题", required: true },
                    {
                      k: "mode",
                      l: "检索方式",
                      t: "choice",
                      opts: ["混合检索", "BM25", "本地向量"],
                    },
                  ]}
                  submit={async (d) =>
                    results(await act("search", { ...d, kb: kb.id }))
                  }
                  label="执行检索"
                />
                {hits && (
                  <div className="evidence">
                    <h3>
                      <Search size={16} />
                      检索结果 · {hits.length}
                    </h3>
                    {hits.length ? (
                      hits.map((h, i) => (
                        <article key={i}>
                          <b>
                            <FileText size={15} />
                            {h.name}
                          </b>
                          <small>
                            {h.source} · 分块 {h.chunk} · 检索得分 {h.score}
                          </small>
                          <p>{h.text}</p>
                        </article>
                      ))
                    ) : (
                      <Empty text="没有命中可引用的知识片段" />
                    )}
                  </div>
                )}
              </>
            )}
          </>
        )}
      </Panel>
      {a.modal}
    </div>
  );
}
