import { motion } from "framer-motion";
import type { Design } from "../../data/types";
import { eur, signedEur } from "../../data/format";
import { color, motion as m } from "../../theme/tokens";

/** Cost per design on the same simulated periods. The runway is the only coloured bar; the whisker on every other
 *  bar is the paired 95% interval of its difference from the runway. */
export function CostBars({ designs }: { designs: Design[] }) {
  const max = Math.max(...designs.map((d) => d.cost)) * 1.05;
  const W = 640, label = 250, rowH = 38, valueW = 150;
  const x = (v: number) => label + (v / max) * (W - label - valueW);
  const runway = designs.find((d) => d.name === "PLATFORM");
  return (
    <div className="scroll-x">
    <svg viewBox={`0 0 ${W} ${designs.length * rowH + 24}`} width="100%" role="img" aria-label="Cost per design" style={{ display: "block", minWidth: 520 }}>
      {designs.map((d, i) => {
        const y = i * rowH + 6;
        const isRunway = d.name === "PLATFORM";
        const ci = d.vs_platform && runway ? [runway.cost + d.vs_platform[1], runway.cost + d.vs_platform[2]] : null;
        return (
          <g key={d.name}>
            <text x={0} y={y + 17} fontSize={13} fill={color.ink} fontWeight={isRunway ? 650 : 400}>{d.label}</text>
            <motion.rect
              x={label} y={y + 4} height={18} rx={3} fill={isRunway ? color.runway : color.other}
              initial={{ width: 0 }} animate={{ width: x(d.cost) - label }} transition={{ ...m.enter, delay: i * 0.04 }}
            />
            {ci && <line x1={x(ci[0])} x2={x(ci[1])} y1={y + 13} y2={y + 13} stroke={color.ink} strokeWidth={1.5} />}
            <text x={W - valueW + 8} y={y + 17} fontSize={13} fill={color.ink}>
              {eur(d.cost)}
              {d.vs_platform && <tspan fill={color.ink3}>{`  ${signedEur(d.vs_platform[0])}`}</tspan>}
            </text>
          </g>
        );
      })}
      <line x1={label} x2={label} y1={0} y2={designs.length * rowH + 4} stroke={color.line} />
    </svg>
    </div>
  );
}
