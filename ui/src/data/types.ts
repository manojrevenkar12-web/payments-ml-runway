export type Design = {
  name: string;
  label: string;
  cost: number;
  fraud_loss: number;
  false_decline: number;
  recall: number;
  decline_rate: number;
  promoted: number;
  bad_promoted: number;
  rejected: number;
  rollbacks: number;
  skew_days: number;
  engineer_hours: number;
  weeks_to_prod: number | null;
  vs_platform: [number, number, number] | null;
};

export type Onboarding = { issue: string; caught: number; agreement: number; harm: number; fix_days: number; worst: string[] };

export type Snapshot = {
  split: "dev" | "heldout";
  seeds: number[];
  live_weeks: [number, number];
  designs: Design[];
  caught_by: Record<string, number>;
  events: string[];
  onboarding: Onboarding[];
  gpu: { planner_instance: string; planner_usd_month: number; a100_always_on_usd_month: number; l4_always_on_usd_month: number; slo_met_days: number; days: number };
};

export type Load<T> = { status: "loading" } | { status: "error"; message: string } | { status: "ready"; data: T };
