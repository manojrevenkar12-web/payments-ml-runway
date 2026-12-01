# AGENTS.md

payments-ml-runway is an ML platform for payments models on GCP: a Kubeflow training pipeline on Vertex AI, a
streaming feature service with one definition for training and serving, model contracts, out-of-time evaluation,
shadow and canary promotion with rollback, parity replay for onboarding acquired models, and a GPU planner for a
time-series foundation model. A simulated payments world with hidden truth scores every release design.

## Layout

| Path | What it is | May import |
|---|---|---|
| `src/runway/core/` | The platform: features, monitoring, contracts, evaluation, registry, rollout, onboarding, gpu, forecast, models, serving | `runway.core` |
| `src/runway/world/` | Simulated card payments, fraud, chargeback delays, the acquired company's models | `runway.core.features` |
| `src/runway/lab/` | Candidate training, release designs, experiments, reports, dashboard snapshot | everything |
| `config/world.yaml` | The world's truth. Read only by `world/` and `lab/` | |
| `config/platform.yaml` | Everything the platform knows or assumes: budgets, thresholds, SLOs, GPU prices | |
| `pipelines/` | KFP v2 pipeline and its compiled YAML | |
| `deploy/k8s`, `infra/terraform`, `Dockerfile` | GKE manifests, GCP infrastructure, serving image | |
| `ui/` | React + Vite + Framer Motion dashboard over `ui/public/snapshot.json` | |
| `reports/` | Generated. Never edit by hand | |

## Invariants

1. `runway.core` never imports `runway.world` or `runway.lab` (`tests/test_boundary.py`).
2. Offline and online features come from one definition; `tests/test_features.py` replays a stream through both.
3. Evaluation before traffic is out of time: the candidate is scored on weeks after its training data, never a random split.
4. A model reaches all traffic only through contract check, shadow and canary; rollback is automatic.
5. Every design runs on the same payments, the same candidates and the same feature bug; a design is the platform with steps switched off.
6. Held-out seeds run once (`runway heldout`); `reports/heldout.lock` freezes the report and the code that made it; CI checks it.
7. README numbers come from `runway report` / `runway heldout`. Never type a result into the README.

## Commands

```bash
pip install -e ".[dev]"
pytest -q                        # about 1 minute (the lab test trains real models)
ruff check src tests pipelines scripts && mypy
runway dev                       # dev seeds; tune only here
runway snapshot                  # dashboard data
python pipelines/train_pipeline.py   # recompile the KFP YAML after changing the pipeline
```
