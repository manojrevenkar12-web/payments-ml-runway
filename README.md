# payments-ml-runway

A GCP machine-learning platform for payments models, built as a portfolio piece for Mollie's ML Platform team. It takes a
fraud model from a Kubeflow pipeline on Vertex AI to LightGBM and XGBoost serving on GKE, through contract checks,
shadow and canary promotion, a streaming feature service with training-serving skew checks, and a parity replay for
onboarding models from an acquired company. A time-series foundation model runs on GPUs that scale to zero.

The platform is measured against today's "notebook to production" path on simulated 20-week periods of card payments, where
the truth (which payments are fraud, which candidate models are flawed) is known.

![Dashboard](docs/dashboard.png)

## Results

<!-- headline:start -->
Measured on 5 held-out periods of simulated card payments (seeds 51, 52, 53, 54, 55): 20 weeks each (6 of history, then 14 live), about 15,000 payments a week, card takeovers, a fraud ring that appears in week 11, chargebacks that arrive 10 to 45 days late, a candidate model every two weeks, and one online feature pipeline release with a bug.

| | Notebook to production (today) | Runway | |
|---|---:|---:|---|
| Fraud let through + cost of good payments declined, per period | €166.3k | **€155.3k** | 7% lower |
| Fraud caught | 65.7% | **69.0%** | at a 2.05% decline rate |
| Flawed models that reached all traffic | 2.0 | **0.2** | per period |
| Days the online feature bug served wrong values | 28 | **1** | found by the skew check on day one |
| Engineer hours on releases | 98 | **18** |  |

- **The contract check carries the most weight.** Leaked labels, a shuffled feature order and a model too slow for the 30 ms SLO are all caught before any traffic; without it the cost rises to €171.7k even with shadow and canary in place.
- **Shadow and canary did not pay for themselves here.** Skipping them was €1.8k cheaper a period (95% CI €434 to €3.5k): they delay every release by a week during drift, and on these seeds they stopped 0.0 candidates a period that the contract check had let through. They are insurance against flaws this simulation rarely produces (a model that is right offline and wrong on live traffic); the week they cost is the number to beat.
- **Onboarding the acquired models:** replaying 5,000 historical requests through both stacks caught 5 of 5 ports that would have changed decisions (units, windows, codes, time zone, a missing input), and passed the one that was right.
- **GPUs for the time-series foundation model:** scale-to-zero batch plus a small online pool on g2-standard-8 (1x L4) costs $862 a month against $2,642 for an always-on A100, meeting the SLO on 30 of 30 days (throughput figures are assumptions, see limits).
<!-- headline:end -->

<!-- results:start -->
### Every release design on the same periods

Cost = fraud let through + 20% of the value of good payments declined (lost margin and friction). Weeks to production
counts from the week a candidate is handed over.

| Design | Cost | Fraud let through | Good payments declined (cost) | Fraud caught | Decline rate | Promoted | Flawed promoted | Skew days | Weeks to production | vs Runway (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Notebook to production (today's path) | €166.3k | €102.0k | €64.4k | 65.7% | 2.05% | 4.6 | 2.0 | 28 | 0.0 | +€11.1k [€3.3k, €20.8k] |
| Runway | €155.3k | €92.5k | €62.8k | 69.0% | 2.05% | 3.0 | 0.2 | 1 | 1.0 | — |
| No online/offline skew check | €157.3k | €92.0k | €65.3k | 69.1% | 2.10% | 3.0 | 0.2 | 28 | 1.0 | +€2.1k [€811, €3.8k] |
| No contract check | €171.7k | €112.6k | €59.1k | 63.5% | 1.90% | 5.0 | 2.2 | 1 | 1.0 | +€16.4k [€5.4k, €28.5k] |
| No shadow or canary | €153.5k | €90.8k | €62.7k | 69.6% | 2.04% | 3.0 | 0.2 | 1 | 0.0 | −€1.8k [−€3.5k, −€434] |
| Random-split offline gate | €155.8k | €92.4k | €63.4k | 68.9% | 2.05% | 2.8 | 0.4 | 1 | 1.0 | +€470 [−€153, €1.5k] |

Where the runway stopped candidates, per period: contract check 2.6, offline gate 0.4.

One period of the runway (first held-out seed):

- week 8: candidate from week 8 (slow) stopped at contract check: estimated p99 40 ms over the 30 ms SLO
- week 9: skew check: 25% of sampled payments differ online vs offline (card_tx_24h); pipeline release rolled back
- week 11: candidate from week 10 (none) promoted after shadow and canary
- week 12: candidate from week 12 (leakage) stopped at contract check: uses features not served online: chargeback_signal
- week 14: candidate from week 14 (leakage) stopped at contract check: uses features not served online: chargeback_signal
- week 16: candidate from week 16 (slow) stopped at contract check: estimated p99 40 ms over the 30 ms SLO
- week 18: candidate from week 18 (schema_swap) stopped at contract check: model was trained on a different feature order than its metadata says

### Onboarding acquired models: parity replay before traffic

Each acquired direct-debit model is replayed on 5,000 historical requests through its original features and through
ours. A port is held until at least 99.5% of decisions match.

| What differed | Decisions matching | Runway | Inputs it pointed at | Harm if shipped, per 5,000 requests | Days to fix |
|---|---:|---|---|---:|---:|
| Different category codes | 95.1% | held | category_code | €277 | 1 |
| Amounts in cents, ours in euros | 91.2% | held | amount_cents | €477 | 0.5 |
| Input we do not store (bank-account age) | 82.5% | held | bank_account_age_days | €825 | 5 |
| No issue | 100.0% | passed | — | €0 | 0 |
| Hours in UTC, ours local | 97.3% | held | hour_utc | €148 | 0.5 |
| 30-day failure window, ours is 28 days | 98.5% | held | failures_30d | €99 | 3 |
<!-- results:end -->

## What is in the box

| Path | What it is |
|---|---|
| `src/runway/core` | The platform: feature definitions (offline batch and online streaming from one spec), skew and drift checks, model contracts, out-of-time evaluation, registry with stages, shadow and canary verdicts, onboarding parity, GPU planner, forecast fallback, FastAPI serving with Prometheus metrics |
| `src/runway/world` | The simulated payments world and the acquired company's models. The core never imports it |
| `src/runway/lab` | Training, the release designs compared, experiments and report generation |
| `pipelines/` | Kubeflow Pipelines v2 training pipeline (features, train, out-of-time gate, contract check, register) and its compiled YAML for Vertex AI Pipelines |
| `deploy/k8s` | GKE manifests: scoring Deployment with HPA and PodDisruptionBudget, GPU forecaster on an L4 pool |
| `infra/terraform` | GKE with a GPU node pool that scales 0 to N, Artifact Registry, GCS, Pub/Sub, BigQuery, Memorystore, Workload Identity |
| `ui/` | The dashboard (React, Vite, Framer Motion) |
| `docs/` | Architecture decisions, the onboarding runbook |

## How a model gets to production

1. **Pipeline** (Kubeflow on Vertex AI): build features from BigQuery with the same definitions the online service uses,
   train, evaluate on the most recent weeks (out of time, never a random split), check the contract, register in MLflow.
2. **Contract check**: every input must be served online at the registered feature version, in the trained order, and the
   model must fit the 30 ms p99 budget.
3. **Shadow** on all traffic for a week: the candidate scores every payment without deciding. It must stay inside the
   decline budget and catch at least as much early-reported fraud as production.
4. **Canary** on 10% of cards, chosen by a stable hash: it decides for real, guarded by the decline rate.
5. **Promote**, with automatic rollback on a decline spike or a fall in recall once chargebacks mature.
6. **Skew check** every day: a sample of payments is recomputed offline and compared with what was served.

## Run it

```bash
pip install -e ".[dev]"
pytest -q                     # unit, serving and lab tests
runway dev                    # dev seeds: tune here
runway heldout                # held-out seeds: runs once, then locked by hash (scripts/lock.py)
runway snapshot               # writes ui/public/snapshot.json for the dashboard
runway serve                  # FastAPI scoring service on :8750 (/v1/models/{name}/score, /v1/forecast, /metrics)
cd ui && npm ci && npm run dev
```

## Limits

- **The payments, fraud and acquired models are simulated.** Volumes, fraud patterns, chargeback delays and costs are
  assumptions chosen to be plausible, not Mollie data. The numbers compare designs on the same simulated world; they
  are not a forecast of savings.
- **GPU throughput and prices are assumptions** (L4 and A100 list prices, throughput per instance). The time-series
  foundation model is a stand-in interface; the lab does not run Chronos or TimesFM.
- **The Kubeflow pipeline compiles in CI but is not run on Vertex AI here**, and the Terraform is validated, not applied.
- Held-out seeds were run once after tuning on dev seeds; `scripts/lock.py` fails CI if the code or settings that
  produced them change.
