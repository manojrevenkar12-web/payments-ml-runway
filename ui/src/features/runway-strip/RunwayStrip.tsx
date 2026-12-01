import { motion } from "framer-motion";
import { useState } from "react";
import { Empty } from "../../components/States";
import { color, motion as m } from "../../theme/tokens";
import { LANES, type Kind, type Mark, parseEvents } from "./parseEvents";

const FILL: Record<Kind, string> = { promoted: color.promoted, stopped: color.held, flawed: color.flawed, rollback: color.rollback, skew: color.rollback };
const LEGEND: { kind: Kind; label: string }[] = [
  { kind: "promoted", label: "Promoted" },
  { kind: "stopped", label: "Stopped" },
  { kind: "flawed", label: "Promoted but worse" },
  { kind: "rollback", label: "Rolled back or skew found" },
];

function Shape({ kind, x, y, r = 7 }: { kind: Kind; x: number; y: number; r?: number }) {
  const fill = FILL[kind];
  if (kind === "stopped") return <rect x={x - r} y={y - r} width={2 * r} height={2 * r} rx={2} fill={fill} transform={`rotate(45 ${x} ${y})`} />;
  if (kind === "flawed") return <polygon points={`${x},${y - r - 1} ${x + r + 1},${y + r} ${x - r - 1},${y + r}`} fill={fill} />;
  if (kind === "rollback" || kind === "skew") return <circle cx={x} cy={y} r={r} fill={color.panel} stroke={fill} strokeWidth={2.5} />;
  return <circle cx={x} cy={y} r={r} fill={fill} />;
}

export function RunwayStrip({ events, firstWeek, lastWeek }: { events: string[]; firstWeek: number; lastWeek: number }) {
  const marks = parseEvents(events);
  const [hover, setHover] = useState<{ mark: Mark; x: number; y: number } | null>(null);
  if (!marks.length) return <Empty what="No releases happened in this run." fix="runway dev && runway snapshot" />;

  const W = 1080, left = 170, right = 16, laneH = 56, top = 28;
  const weeks = Array.from({ length: lastWeek - firstWeek + 1 }, (_, i) => firstWeek + i);
  const step = (W - left - right) / weeks.length;
  const H = top + LANES.length * laneH + 8;
  const xOf = (w: number) => left + (w - firstWeek + 0.5) * step;
  const placed = marks.map((mk, i) => {
    const lane = LANES.findIndex((l) => l.kind.includes(mk.kind));
    const same = marks.filter((o, j) => j < i && o.week === mk.week && LANES.findIndex((l) => l.kind.includes(o.kind)) === lane).length;
    return { mk, x: xOf(mk.week) + same * 17, y: top + lane * laneH + laneH / 2, i };
  });
  const order = [...placed].sort((a, b) => a.mk.week - b.mk.week);

  return (
    <div style={{ position: "relative" }}>
      <ul aria-label="Legend" style={{ display: "flex", gap: 20, flexWrap: "wrap", listStyle: "none", padding: 0, margin: "0 0 12px", fontSize: "var(--step--1)", color: "var(--ink-2)" }}>
        {LEGEND.map((l) => (
          <li key={l.kind} style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <svg width="18" height="18" aria-hidden="true"><Shape kind={l.kind} x={9} y={9} r={5.5} /></svg>
            {l.label}
          </li>
        ))}
      </ul>
      <div className="scroll-x"><div style={{ position: "relative", minWidth: 760 }}>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={`Week by week releases of the runway, weeks ${firstWeek} to ${lastWeek}`} style={{ display: "block", overflow: "visible" }}>
        {weeks.map((w) => (
          <g key={w}>
            <text x={xOf(w)} y={14} textAnchor="middle" fontSize={12} fill={color.ink3}>{w}</text>
            <line x1={xOf(w) - step / 2} x2={xOf(w) - step / 2} y1={top} y2={H - 8} stroke={color.lineSoft} />
          </g>
        ))}
        <text x={0} y={14} fontSize={12} fill={color.ink3}>Week</text>
        {LANES.map((l, i) => (
          <g key={l.label}>
            <line x1={left} x2={W - right} y1={top + i * laneH + laneH / 2} y2={top + i * laneH + laneH / 2} stroke={color.line} />
            <text x={0} y={top + i * laneH + laneH / 2 + 5} fontSize={14} fill={color.ink}>{l.label}</text>
          </g>
        ))}
        {order.map(({ mk, x, y, i }, k) => (
          <motion.g
            key={i}
            initial={{ opacity: 0, scale: 0.6 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ ...m.enter, delay: 0.15 + k * m.stagger }}
            style={{ transformOrigin: `${x}px ${y}px`, cursor: "default" }}
            tabIndex={0}
            role="img"
            aria-label={`Week ${mk.week}: ${mk.title}. ${mk.detail}`}
            onMouseEnter={() => setHover({ mark: mk, x, y })}
            onMouseLeave={() => setHover(null)}
            onFocus={() => setHover({ mark: mk, x, y })}
            onBlur={() => setHover(null)}
          >
            <circle cx={x} cy={y} r={14} fill="transparent" />
            <Shape kind={mk.kind} x={x} y={y} />
          </motion.g>
        ))}
      </svg>
      {hover && (
        <div className="tip" style={{ left: `${(Math.min(hover.x, W - 320) / W) * 100}%`, top: `calc(${(hover.y / H) * 100}% + 16px)` }}>
          <strong>Week {hover.mark.week}: {hover.mark.title}</strong>
          <br />
          {hover.mark.detail}
        </div>
      )}
      </div></div>
    </div>
  );
}
