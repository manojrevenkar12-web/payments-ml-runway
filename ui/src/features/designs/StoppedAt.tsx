import { Empty } from "../../components/States";

const NAMES: Record<string, string> = { "offline gate": "Out-of-time gate", "contract check": "Contract check", shadow: "Shadow", canary: "Canary" };
const ORDER = Object.keys(NAMES);

/** Where the runway stopped candidates, in the order a model meets each check. */
export function StoppedAt({ caughtBy }: { caughtBy: Record<string, number> }) {
  const rows = ORDER.filter((k) => k in caughtBy).concat(Object.keys(caughtBy).filter((k) => !ORDER.includes(k)));
  if (!rows.length) return <Empty what="No candidate was stopped." fix="runway dev && runway snapshot" />;
  const max = Math.max(...rows.map((k) => caughtBy[k]));
  return (
    <ol style={{ listStyle: "none", margin: 0, padding: 0, display: "grid", gap: 14 }}>
      {rows.map((k) => (
        <li key={k} style={{ display: "grid", gridTemplateColumns: "140px 1fr 40px", alignItems: "center", gap: 12 }}>
          <span>{NAMES[k] ?? k}</span>
          <span style={{ height: 10, borderRadius: 3, background: "var(--line-soft)", position: "relative" }}>
            <span style={{ position: "absolute", inset: 0, width: `${(caughtBy[k] / max) * 100}%`, background: "var(--held)", borderRadius: 3 }} />
          </span>
          <span style={{ textAlign: "right" }}>{caughtBy[k].toFixed(1)}</span>
        </li>
      ))}
    </ol>
  );
}
