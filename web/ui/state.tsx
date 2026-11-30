import {
  createContext,
  useContext,
  useState,
  useEffect,
  useCallback,
  type ReactNode,
} from "react";
export type Row = Record<string, any>;
export type State = {
  settings: Record<string, Row>;
  workspace: string;
  preview: boolean;
} & Record<string, any>;
type Context = {
  s: State;
  act: (name: string, data?: Row) => Promise<any>;
  toast: (text: string) => void;
  busy: boolean;
  online: boolean;
};
const C = createContext<Context | null>(null);
export function useACX() {
  const v = useContext(C);
  if (!v) throw Error("Runtime context missing");
  return v;
}
export function Provider({ children }: { children: ReactNode }) {
  const [s, set] = useState<State | null>(null),
    [error, fail] = useState(""),
    [message, notify] = useState(""),
    [pending, count] = useState(0);
  const load = useCallback(async () => {
    const r = await fetch("/api/state", { signal: AbortSignal.timeout(8000) });
    if (!r.ok) throw Error("Runtime 未连接，请检查服务后重试");
    const next = await r.json();
    set(next);
    fail("");
  }, []);
  useEffect(() => {
    const refresh = () => {
      if (!document.hidden)
        load().catch(() =>
          fail("Runtime 未连接，当前显示上次读取的工作空间数据"),
        );
    };
    refresh();
    const timer = setInterval(refresh, 20000);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [load]);
  useEffect(() => {
    if (message) {
      const t = setTimeout(() => notify(""), 4700);
      return () => clearTimeout(t);
    }
  }, [message]);
  async function act(name: string, data: Row = {}) {
    count((n) => n + 1);
    try {
      const res = await fetch("/api/actions/" + name, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-ACX-Console": "1" },
        body: JSON.stringify(data),
      });
      const payload = await res.json();
      if (!res.ok) throw Error(payload.error || "操作失败");
      await load();
      return payload.result;
    } catch (e) {
      const msg = e instanceof Error ? e.message : "请求失败";
      notify(msg);
      throw e;
    } finally {
      count((n) => n - 1);
    }
  }
  if (!s)
    return (
      <section className="startup">
        <strong>ACX 认知流程台</strong>
        <p>{error || "正在连接本地 Runtime…"}</p>
        {error && (
          <button onClick={() => load().catch((e) => fail(e.message))}>
            重新连接
          </button>
        )}
      </section>
    );
  return (
    <C.Provider
      value={{ s, act, toast: notify, busy: pending > 0, online: !error }}
    >
      {children}
      {error && (
        <div className="toast" role="alert">
          {error}
        </div>
      )}
      {message && (
        <div className="toast" role="status">
          {message}
        </div>
      )}
      {pending > 0 && (
        <div
          className="loading"
          role="progressbar"
          aria-label="正在处理"
          aria-valuetext="正在处理请求"
        >
          <span />
        </div>
      )}
    </C.Provider>
  );
}
export const fmt = (v: unknown) => (v == null || v === "" ? "—" : String(v));
export const stamp = (v: string) =>
  v
    ? new Date(v).toLocaleString("zh-CN", {
        hour12: false,
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
      })
    : "—";
export function download(name: string, value: unknown) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(value, null, 2)], { type: "application/json" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export const go = (id: string) => {
  location.hash = id;
};


export function downloadText(name: string, value: string) {
  const url = URL.createObjectURL(
    new Blob([value], { type: "text/markdown;charset=utf-8" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
