import { Panel } from "./components/Panel";
import { Failed, Loading } from "./components/States";
import { eur } from "./data/format";
import type { Snapshot } from "./data/types";
import { useSnapshot } from "./data/useSnapshot";
import { CostBars } from "./features/designs/CostBars";
import { DesignTable } from "./features/designs/DesignTable";
import { StoppedAt } from "./features/designs/StoppedAt";
import { GpuCost } from "./features/gpu/GpuCost";
import { ParityTable } from "./features/onboarding/ParityTable";
import { RunwayStrip } from "./features/runway-strip/RunwayStrip";

export function App() {
  const s = useSnapshot();
  return (
    <main className="page">
      <header>
        <h1>What happened to every fraud model on its way to production</h1>
        {s.status === "ready" ? <Lede data={s.data} /> : <p className="lede">A Kubeflow-to-GKE release path for payments models, measured on simulated card payments.</p>}
      </header>
      {s.status === "loading" && <Panel title="Releases, week by week"><Loading /></Panel>}
      {s.status === "error" && <Panel title="Releases, week by week"><Failed message={s.message} /></Panel>}
      {s.status === "ready" && <Dashboard data={s.data} />}
    </main>
  );
}

function Lede({ data }: { data: Snapshot }) {
  const sq = data.designs.find((d) => d.name === "STATUS_QUO");
  const pf = data.designs.find((d) => d.name === "PLATFORM");
  if (!sq || !pf) return null;
  return (
    <>
      <p className="lede">
        On the same simulated payments, the runway cost {eur(pf.cost)} in fraud and wrongly declined payments against {eur(sq.cost)} for
        today’s notebook-to-production path. {pf.bad_promoted === 0 ? "No model worse than production reached all traffic" : `Models worse than production reached all traffic ${pf.bad_promoted.toFixed(1)} times a period, against ${sq.bad_promoted.toFixed(1)}`},
        and the online feature bug was found within {Math.max(1, Math.round(pf.skew_days))} day{Math.round(pf.skew_days) > 1 ? "s" : ""}.
      </p>
      <p className="meta">
        {data.split === "heldout" ? "Held-out" : "Dev"} seeds {data.seeds.join(", ")}. Simulated world; see the README for limits.
      </p>
    </>
  );
}

function Dashboard({ data }: { data: Snapshot }) {
  return (
    <>
      <Panel id="strip" title="Releases, week by week" intro={`One simulated period of the runway (seed ${data.seeds[0]}). A candidate arrives every two weeks; hover or focus a mark for what happened.`}>
        <RunwayStrip events={data.events} firstWeek={data.live_weeks[0]} lastWeek={data.live_weeks[1]} />
      </Panel>
      <div className="grid-2">
        <Panel id="cost" title="Cost by release design" intro="Fraud let through plus 20% of the value of good payments declined. Whiskers: paired 95% interval of the difference from the runway.">
          <CostBars designs={data.designs} />
        </Panel>
        <Panel id="stopped" title="Where candidates were stopped" intro="Per simulated period, in the order a model meets each check.">
          <StoppedAt caughtBy={data.caught_by} />
        </Panel>
      </div>
      <Panel id="table" title="Every design on the same periods">
        <DesignTable designs={data.designs} />
      </Panel>
      <div className="grid-2">
        <Panel id="parity" title="Onboarding acquired models" intro="5,000 historical requests replayed through their features and ours. A port is held below 99.5% matching decisions.">
          <ParityTable rows={data.onboarding} />
        </Panel>
        <Panel id="gpu" title="GPUs for the forecaster" intro="Time-series foundation model; prices and throughput are assumptions.">
          <GpuCost gpu={data.gpu} />
        </Panel>
      </div>
    </>
  );
}
