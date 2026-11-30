import { type Row } from "../ui/state";
const percent = (n: number, d: number) =>
  d ? ((100 * n) / d).toFixed(1) + "%" : "待标注";
export default function EvaluationSummary({ rows }: { rows: Row[] }) {
  return (
    <div className="tablewrap">
      <table aria-label="实验组指标">
        <thead>
          <tr>
            {[
              "实验组",
              "断言命中",
              "完成率",
              "事实准确率",
              "幻觉率",
              "平均耗时",
              "Token 合计",
              "费用合计",
            ].map((k) => (
              <th key={k}>{k}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {["原始模型", "普通 RAG", "ACX 增强", "完整 ACX"].map((group) => {
            const list = rows.filter((x) => x.group === group),
              labels = list.filter(
                (x) => x.verdict && x.verdict !== "无法判定",
              );
            return (
              <tr key={group}>
                <td>{group}</td>
                <td>
                  {percent(list.filter((x) => x.passed).length, list.length)}
                </td>
                <td>
                  {percent(list.filter((x) => !x.error).length, list.length)}
                </td>
                <td>
                  {percent(
                    labels.filter((x) => x.verdict === "正确").length,
                    labels.length,
                  )}
                </td>
                <td>
                  {percent(
                    labels.filter((x) => x.verdict === "含无依据事实").length,
                    labels.length,
                  )}
                </td>
                <td>
                  {Math.round(list.reduce((n, x) => n + x.ms, 0) / list.length)}{" "}
                  ms
                </td>
                <td>
                  {list.every((x) => x.tokens != null)
                    ? list.reduce((n, x) => n + x.tokens, 0)
                    : "未计量"}
                </td>
                <td>
                  {list.every((x) => x.cost != null)
                    ? list.reduce((n, x) => n + x.cost, 0).toFixed(6)
                    : "未计价"}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
