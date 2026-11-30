import { useState, type ReactNode } from "react";
import { Dialog, Form, type Field } from "./kit";
import { useACX, type Row } from "./state";
export function useActions() {
  const { act, toast } = useACX();
  const [modal, show] = useState<ReactNode>(null);
  const close = () => show(null);
  function edit(
    title: string,
    op: string,
    fields: Field[],
    initial: Row = {},
    after?: (r: Row) => void,
  ) {
    show(
      <Dialog key={Math.random()} title={title} onClose={close}>
        <Form
          fields={fields}
          initial={initial}
          submit={async (data) => {
            const r = await act(op, data);
            close();
            toast("已保存");
            after?.(r);
          }}
        />
      </Dialog>,
    );
  }
  function del(kind: string, row: Row) {
    show(
      <Dialog title="确认删除" onClose={close}>
        <p>
          删除「{row.name}」{kind === "bases" ? "及其所有文档与索引" : ""}？
        </p>
        <footer>
          <button onClick={close}>取消</button>
          <button
            className="danger"
            onClick={async () => {
              try {
                await act("delete", { kind, id: row.id });
                close();
                toast("已删除");
              } catch {
                /* toast from API */
              }
            }}
          >
            确认删除
          </button>
        </footer>
      </Dialog>,
    );
  }
  function detail(title: string, body: ReactNode) {
    show(
      <Dialog title={title} drawer onClose={close}>
        {body}
      </Dialog>,
    );
  }
  return { modal, show, close, edit, del, detail };
}
export function Facts({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl className="facts">
      {rows.map(([k, v]) => (
        <div key={k}>
          <dt>{k}</dt>
          <dd>{v ?? "—"}</dd>
        </div>
      ))}
    </dl>
  );
}
