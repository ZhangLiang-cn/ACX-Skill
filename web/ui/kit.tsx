import { useEffect, useState, useRef, type ReactNode } from "react";
import {
  ArrowRight,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Inbox,
  Search,
  X,
} from "lucide-react";
import { fmt, type Row } from "./state";
export function Badge({
  children,
  tone = "",
}: {
  children: ReactNode;
  tone?: string;
}) {
  return <span className={"badge " + tone}>{children}</span>;
}
export function Empty({
  text = "暂无记录",
  hint,
}: {
  text?: string;
  hint?: string;
}) {
  return (
    <div className="empty">
      <Inbox size={24} />
      <b>{text}</b>
      {hint && <span>{hint}</span>}
    </div>
  );
}
export function Panel({
  title,
  extra,
  children,
  className = "",
}: {
  title: string;
  extra?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={"panel " + className}>
      <div className="panelhead">
        <h2>{title}</h2>
        {extra}
      </div>
      {children}
    </section>
  );
}
export function More({
  children,
  onClick,
}: {
  children: ReactNode;
  onClick: () => void;
}) {
  return (
    <button className="link" onClick={onClick}>
      {children}
      <ArrowRight size={14} />
    </button>
  );
}
export function Tabs({
  items,
  value,
  onChange,
}: {
  items: string[];
  value: string;
  onChange: (v: string) => void;
}) {
  return (
    <div className="tabs">
      {items.map((t) => (
        <button
          key={t}
          aria-pressed={value === t}
          className={value === t ? "selected" : ""}
          onClick={() => onChange(t)}
        >
          {t}
        </button>
      ))}
    </div>
  );
}
export function Toggle({
  value,
  onChange,
  label,
}: {
  value: boolean;
  onChange: (v: boolean) => void;
  label: string;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-label={label}
      aria-checked={value}
      className={"switch " + (value ? "on" : "")}
      onClick={() => onChange(!value)}
    >
      <i />
    </button>
  );
}
export function Select({
  value,
  onChange,
  options,
  label,
}: {
  value: string;
  onChange: (s: string) => void;
  options: (string | [string, string])[];
  label: string;
}) {
  return (
    <span className="select">
      <select
        aria-label={label}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      >
        {options.map((x) => {
          const [v, t] = Array.isArray(x) ? x : [x, x];
          return (
            <option value={v} key={v}>
              {t}
            </option>
          );
        })}
      </select>
      <ChevronDown size={14} />
    </span>
  );
}
export function Dialog({
  title,
  onClose,
  children,
  drawer = false,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
  drawer?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    d?.showModal();
    return () => d?.close();
  }, []);
  return (
    <dialog
      ref={ref}
      className={drawer ? "drawer" : ""}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClick={(e) => {
        if (e.target === ref.current) onClose();
      }}
      aria-label={title}
    >
      <div className="dialog-body">
        <header>
          <h2>{title}</h2>
          <button className="icon" aria-label="关闭" onClick={onClose}>
            <X size={19} />
          </button>
        </header>
        {children}
      </div>
    </dialog>
  );
}
export type Field = {
  k: string;
  l: string;
  t?: "text" | "area" | "number" | "choice" | "toggle" | "date";
  opts?: (string | [string, string])[];
  required?: boolean;
  min?: number;
  max?: number;
  hint?: string;
};
export function Fields({
  fields,
  data,
  change,
}: {
  fields: Field[];
  data: Row;
  change: (k: string, v: any) => void;
}) {
  return (
    <div className="fields">
      {fields.map((f) => {
        const v = data[f.k];
        return (
          <label
            className={"field " + (f.t === "toggle" ? "togglefield" : "")}
            key={f.k}
          >
            <span>
              {f.l}
              {f.required && <em> *</em>}
            </span>
            {f.t === "toggle" ? (
              <Toggle
                label={f.l}
                value={!!v}
                onChange={(b) => change(f.k, b)}
              />
            ) : f.t === "choice" ? (
              <Select
                label={f.l}
                value={v ?? ""}
                onChange={(s) => change(f.k, s)}
                options={f.opts || []}
              />
            ) : f.t === "area" ? (
              <textarea
                rows={4}
                required={f.required}
                value={v ?? ""}
                onChange={(e) => change(f.k, e.target.value)}
              />
            ) : (
              <input
                type={f.t || "text"}
                required={f.required}
                min={f.min}
                max={f.max}
                value={v ?? ""}
                onChange={(e) =>
                  change(
                    f.k,
                    f.t === "number" ? Number(e.target.value) : e.target.value,
                  )
                }
              />
            )}
            {f.hint && <small>{f.hint}</small>}
          </label>
        );
      })}
    </div>
  );
}
export function Form({
  fields,
  initial = {},
  submit,
  label = "保存",
  children,
}: {
  fields: Field[];
  initial?: Row;
  submit: (d: Row) => Promise<unknown>;
  label?: string;
  children?: ReactNode;
}) {
  const [data, set] = useState<Row>(() => ({
      ...Object.fromEntries(
        fields
          .filter((f) => f.t === "choice")
          .map((f) => [
            f.k,
            Array.isArray(f.opts?.[0]) ? f.opts[0][0] : f.opts?.[0],
          ]),
      ),
      ...initial,
    })),
    [err, fail] = useState(""),
    [busy, wait] = useState(false);
  return (
    <form
      onSubmit={async (e) => {
        e.preventDefault();
        wait(true);
        fail("");
        try {
          await submit(data);
        } catch (e) {
          fail(e instanceof Error ? e.message : "操作失败");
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
      {children}
      {err && (
        <p className="error" role="alert">
          {err}
        </p>
      )}
      <footer>
        <button className="primary" disabled={busy}>
          {busy ? "处理中…" : label}
        </button>
      </footer>
    </form>
  );
}
export function Table({
  rows,
  cols,
  onView,
  actions,
  empty = "暂无记录",
}: {
  rows: Row[];
  cols: [string, string, ((r: Row) => ReactNode)?][];
  onView?: (r: Row) => void;
  actions?: (r: Row) => ReactNode;
  empty?: string;
}) {
  const [q, query] = useState(""),
    [page, setPage] = useState(1);
  const size = 8;
  const filtered = rows.filter((r) =>
    Object.values(r)
      .filter((x) => typeof x === "string")
      .join(" ")
      .toLocaleLowerCase()
      .includes(q.toLocaleLowerCase()),
  );
  const pages = Math.max(1, Math.ceil(filtered.length / size)),
    p = Math.min(page, pages);
  return (
    <>
      <div className="tabletools">
        <label className="search">
          <Search size={16} />
          <input
            aria-label="搜索记录"
            placeholder="搜索记录…"
            value={q}
            onChange={(e) => {
              query(e.target.value);
              setPage(1);
            }}
          />
        </label>
        <span>{filtered.length} 条记录</span>
      </div>
      {filtered.length ? (
        <div className="tablewrap">
          <table>
            <thead>
              <tr>
                {cols.map(([k, l]) => (
                  <th key={k}>{l}</th>
                ))}
                {(onView || actions) && <th>操作</th>}
              </tr>
            </thead>
            <tbody>
              {filtered.slice((p - 1) * size, p * size).map((r) => (
                <tr key={r.id}>
                  {cols.map(([k, , render]) => (
                    <td key={k}>{render ? render(r) : fmt(r[k])}</td>
                  ))}
                  {(onView || actions) && (
                    <td>
                      <div className="rowactions">
                        {onView && (
                          <button onClick={() => onView(r)}>查看</button>
                        )}
                        {actions?.(r)}
                      </div>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <Empty text={q ? "没有匹配记录" : empty} />
      )}
      <div className="pager">
        <button
          aria-label="上一页"
          disabled={p <= 1}
          onClick={() => setPage(p - 1)}
        >
          <ChevronLeft size={15} />
        </button>
        {p} / {pages}
        <button
          aria-label="下一页"
          disabled={p >= pages}
          onClick={() => setPage(p + 1)}
        >
          <ChevronRight size={15} />
        </button>
      </div>
    </>
  );
}
export function Choice({
  items,
  value,
  onChange,
}: {
  items: string[];
  value: string;
  onChange: (s: string) => void;
}) {
  return (
    <div className="choice">
      {items.map((x) => (
        <button
          key={x}
          className={x === value ? "selected" : ""}
          onClick={() => onChange(x)}
        >
          {x === value && <Check size={15} />}
          {x}
        </button>
      ))}
    </div>
  );
}
