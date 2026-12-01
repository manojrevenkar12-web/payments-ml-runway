import { Empty } from "../../components/States";
import type { Onboarding } from "../../data/types";
import { eur, pct } from "../../data/format";

export function ParityTable({ rows }: { rows: Onboarding[] }) {
  if (!rows.length) return <Empty what="No acquired models were replayed." fix="runway dev && runway snapshot" />;
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>What differed</th>
            <th className="num">Decisions matching</th>
            <th>Runway</th>
            <th>Pointed at</th>
            <th className="num">Harm if shipped</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => {
            const held = r.caught >= 0.5;
            return (
              <tr key={r.issue}>
                <td>{r.issue}</td>
                <td className="num">{pct(r.agreement)}</td>
                <td style={{ whiteSpace: "nowrap", color: held ? "var(--held)" : "var(--promoted)", fontWeight: 600 }}>{held ? "◆ Held" : "● Passed"}</td>
                <td>{r.worst.join(", ") || "—"}</td>
                <td className="num">{eur(r.harm)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
