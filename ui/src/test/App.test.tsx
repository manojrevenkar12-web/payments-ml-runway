import { render, screen } from "@testing-library/react";
import { App } from "../App";
import type { Snapshot } from "../data/types";

const snap: Snapshot = {
  split: "dev",
  seeds: [1],
  live_weeks: [6, 19],
  designs: [
    { name: "STATUS_QUO", label: "Notebook to production", cost: 174000, fraud_loss: 120000, false_decline: 54000, recall: 0.6, decline_rate: 0.02, promoted: 7, bad_promoted: 2, rejected: 0, rollbacks: 0, skew_days: 28, engineer_hours: 90, weeks_to_prod: 2, vs_platform: [20000, 10000, 30000] },
    { name: "PLATFORM", label: "Runway", cost: 154000, fraud_loss: 100000, false_decline: 54000, recall: 0.66, decline_rate: 0.02, promoted: 4, bad_promoted: 0, rejected: 3, rollbacks: 0, skew_days: 1, engineer_hours: 20, weeks_to_prod: 3, vs_platform: null },
  ],
  caught_by: { "contract check": 2, shadow: 1 },
  events: ["week 9: candidate from week 8 (leakage) stopped at contract check: not served online"],
  onboarding: [{ issue: "No issue", caught: 0, agreement: 1, harm: 0, fix_days: 0, worst: [] }],
  gpu: { planner_instance: "L4", planner_usd_month: 854, a100_always_on_usd_month: 2642, l4_always_on_usd_month: 1224, slo_met_days: 30, days: 30 },
};

afterEach(() => vi.restoreAllMocks());

test("shows the dashboard once the snapshot loads", async () => {
  vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify(snap)));
  render(<App />);
  expect(screen.getByRole("status")).toBeTruthy();
  expect(await screen.findByText(/No model worse than production reached all traffic/)).toBeTruthy();
  expect(screen.getByRole("img", { name: /Week 9: Stopped at contract check/ })).toBeTruthy();
});

test("explains how to fix a missing snapshot", async () => {
  vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("nope", { status: 404 }));
  render(<App />);
  expect(await screen.findByRole("alert")).toHaveProperty("textContent", expect.stringContaining("runway snapshot"));
});
