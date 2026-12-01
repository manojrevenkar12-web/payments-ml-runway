/** The same tokens as theme.css, for SVG attributes. */
export const color = {
  ink: "var(--ink)",
  ink2: "var(--ink-2)",
  ink3: "var(--ink-3)",
  line: "var(--line)",
  lineSoft: "var(--line-soft)",
  panel: "var(--panel)",
  runway: "var(--runway)",
  other: "var(--other)",
  promoted: "var(--promoted)",
  held: "var(--held)",
  flawed: "var(--flawed)",
  rollback: "var(--rollback)",
} as const;

export const motion = {
  enter: { duration: 0.32, ease: [0.2, 0, 0, 1] as const },
  stagger: 0.035,
};
