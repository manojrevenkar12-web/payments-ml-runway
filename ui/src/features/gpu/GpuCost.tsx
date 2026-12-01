import { usd } from "../../data/format";
import type { Snapshot } from "../../data/types";

/** Monthly GPU cost for the time-series foundation model. Prices and throughput are assumptions (see README). */
export function GpuCost({ gpu }: { gpu: Snapshot["gpu"] }) {
  const rows = [
    { label: `Runway planner (${gpu.planner_instance}, scale to zero)`, v: gpu.planner_usd_month, runway: true },
    { label: "One L4 always on", v: gpu.l4_always_on_usd_month, runway: false },
    { label: "One A100 always on", v: gpu.a100_always_on_usd_month, runway: false },
  ];
  const max = Math.max(...rows.map((r) => r.v));
  return (
    <div style={{ display: "grid", gap: 16 }}>
      {rows.map((r) => (
        <div key={r.label} style={{ display: "grid", gap: 6 }}>
          <div style={{ display: "flex", justifyContent: "space-between", gap: 12 }}>
            <span style={{ fontWeight: r.runway ? 600 : 400 }}>{r.label}</span>
            <span>{usd(r.v)} a month</span>
          </div>
          <span style={{ height: 10, borderRadius: 3, background: "var(--line-soft)", position: "relative" }}>
            <span style={{ position: "absolute", inset: 0, width: `${(r.v / max) * 100}%`, background: r.runway ? "var(--runway)" : "var(--other)", borderRadius: 3 }} />
          </span>
        </div>
      ))}
      <p style={{ color: "var(--ink-2)", fontSize: "var(--step--1)" }}>
        Met the 400 ms online SLO on {gpu.slo_met_days.toFixed(0)} of {gpu.days.toFixed(0)} days.
      </p>
    </div>
  );
}
