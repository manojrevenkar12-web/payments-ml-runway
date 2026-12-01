export type Kind = "promoted" | "stopped" | "flawed" | "rollback" | "skew";
const cap = (t: string) => t.charAt(0).toUpperCase() + t.slice(1);

export type Mark = { week: number; kind: Kind; title: string; detail: string };

/** Turns the lab's event lines ("week 9: rejected candidate from week 8 (leak) at contract: ...") into strip marks. */
export function parseEvents(lines: string[]): Mark[] {
  const out: Mark[] = [];
  for (const line of lines) {
    const m = /^week (\d+): (.*)$/.exec(line);
    if (!m) continue;
    const week = Number(m[1]);
    const rest = m[2];
    const rej = /^candidate from week (\d+) \(([^)]*)\) stopped at (.+?): (.*)$/.exec(rest);
    if (rej) {
      out.push({ week, kind: "stopped", title: `Stopped at ${rej[3].replace("offline gate", "out-of-time gate")}`, detail: `Candidate from week ${rej[1]} (flaw: ${rej[2]}). ${cap(rej[4])}` });
      continue;
    }
    const pro = /^candidate from week (\d+) \(([^)]*)\) (.*?)( — worse than what it replaced)?$/.exec(rest);
    if (pro) {
      const bad = !!pro[4];
      out.push({ week, kind: bad ? "flawed" : "promoted", title: bad ? "Promoted, but worse than production" : "Promoted to all traffic", detail: `Candidate from week ${pro[1]} (flaw: ${pro[2]}), ${pro[3]}.` });
      continue;
    }
    if (rest.startsWith("rolled back")) out.push({ week, kind: "rollback", title: "Rolled back", detail: rest.replace(/^rolled back /, "") });
    else if (rest.startsWith("skew check")) out.push({ week, kind: "skew", title: "Skew check fired", detail: rest.replace(/^skew check: /, "") });
  }
  return out;
}

export const LANES: { kind: Kind[]; label: string }[] = [
  { kind: ["promoted", "flawed"], label: "Reached all traffic" },
  { kind: ["stopped"], label: "Stopped before traffic" },
  { kind: ["rollback", "skew"], label: "Caught in production" },
];
