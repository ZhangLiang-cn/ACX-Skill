import { useEffect, useState, useRef, useId, type ReactNode } from "react";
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
          type="button"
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
  const id = useId().replace(/:/g, "");
  const root = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const items = options.map((item) =>
    Array.isArray(item) ? { value: item[0], label: item[1] } : { value: item, label: item },
  );
  const filtered = items.filter((item) =>
    item.label.toLocaleLowerCase().includes(query.toLocaleLowerCase()),
  );
  const selected = items.find((item) => item.value === value);
  const choose = (next: string) => {
    onChange(next);
    setOpen(false);
    setQuery("");
  };
  useEffect(() => {
    if (!open) return;
    const closeOutside = (event: PointerEvent) => {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    };
    const closeEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
        setQuery("");
      }
    };
    document.addEventListener("pointerdown", closeOutside);
    document.addEventListener("keydown", closeEscape);
    return () => {
      document.removeEventListener("pointerdown", closeOutside);
      document.removeEventListener("keydown", closeEscape);
    };
  }, [open]);
  const move = (step: number) => {
    if (!filtered.length) return;
    setActive((index) => (index + step + filtered.length) % filtered.length);
  };
  return (
    <div className="select" ref={root}>
      <button
        type="button"
        className={"select-trigger " + (open ? "is-open" : "")}
        role="combobox"
        aria-label={label}
        aria-expanded={open}
        aria-haspopup="listbox"
        aria-controls={"select-options-" + id}
        onClick={() => {
          setOpen((shown) => !shown);
          setQuery("");
          setActive(Math.max(0, items.findIndex((item) => item.value === value)));
        }}
        onKeyDown={(event) => {
          if (event.key === "ArrowDown" || event.key === "ArrowUp") {
            event.preventDefault();
            if (!open) {
              setOpen(true);
              setActive(Math.max(0, items.findIndex((item) => item.value === value)));
            } else {
              move(event.key === "ArrowDown" ? 1 : -1);
            }
          } else if (event.key === "Enter" && open && filtered[active]) {
            event.preventDefault();
            choose(filtered[active].value);
          } else if (event.key === "Escape") {
            setOpen(false);
          }
        }}
      >
        <span className="select-current">{selected?.label || value || "请选择"}</span>
        <ChevronDown size={16} className={open ? "rotated" : ""} />
      </button>
      {open && (
        <div className="select-menu">
          {items.length > 7 && (
            <label className="select-search">
              <Search size={15} />
              <input
                type="search"
                aria-label={"搜索" + label}
                placeholder="搜索选项"
                value={query}
                onChange={(event) => {
                  setQuery(event.target.value);
                  setActive(0);
                }}
                onKeyDown={(event) => {
                  if (event.key === "ArrowDown" || event.key === "ArrowUp") {
                    event.preventDefault();
                    move(event.key === "ArrowDown" ? 1 : -1);
                  } else if (event.key === "Enter" && filtered[active]) {
                    event.preventDefault();
                    choose(filtered[active].value);
                  }
                }}
              />
            </label>
          )}
          <div
            id={"select-options-" + id}
            className="select-options"
            role="listbox"
            aria-label={label}
          >
            {filtered.length ? filtered.map((item, index) => (
              <button
                type="button"
                role="option"
                aria-selected={item.value === value}
                className={
                  "select-option " +
                  (item.value === value ? "selected " : "") +
                  (index === active ? "active" : "")
                }
                key={item.value}
                onMouseEnter={() => setActive(index)}
                onClick={() => choose(item.value)}
              >
                <span>{item.label}</span>
                {item.value === value && <Check size={15} />}
              </button>
            )) : (
              <div className="select-empty">没有匹配的选项</div>
            )}
          </div>
        </div>
      )}
    </div>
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
    <div className="choice" role="radiogroup">
      {items.map((x) => (
        <button
          type="button"
          role="radio"
          aria-checked={x === value}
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
