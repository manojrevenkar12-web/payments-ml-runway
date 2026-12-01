import { parseEvents } from "../features/runway-strip/parseEvents";

test("turns lab event lines into strip marks", () => {
  const marks = parseEvents([
    "week 8: candidate from week 6 (none) promoted after shadow and canary",
    "week 9: candidate from week 8 (leakage) stopped at contract check: not served online: chargeback_signal",
    "week 10: skew check: 31% of sampled payments differ online vs offline (card_tx_24h); pipeline release rolled back",
    "week 12: candidate from week 10 (short_window) deployed straight to all traffic — worse than what it replaced",
    "week 14: rolled back to the previous model (decline spike)",
    "not an event",
  ]);
  expect(marks.map((m) => [m.week, m.kind])).toEqual([[8, "promoted"], [9, "stopped"], [10, "skew"], [12, "flawed"], [14, "rollback"]]);
  expect(marks[1].title).toBe("Stopped at contract check");
});
