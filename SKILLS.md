# SKILLS.md

Repeatable tasks in this repository.

## Add a feature
1. Add it to `FEATURES` and to both `offline()` and `OnlineState.features()` in `src/runway/core/features.py`; bump `FEATURE_VERSION`.
2. Run `pytest tests/test_features.py`: the streaming and batch values must match on every event.
3. Recompile the pipeline (`python pipelines/train_pipeline.py`). Models trained on the old version fail the contract check until retrained.

## Release a new model kind (for example CatBoost)
1. Wrap it so `TreeModel.feature_names` returns its trained order and `predict` returns probabilities.
2. Add a latency estimate in `core/contracts.py` and a case in `tests/test_release.py`.
3. Run `runway dev` and compare with the README table.

## Onboard an acquired model
Follow `docs/runbook-onboarding.md`: map their inputs to ours, run the parity replay, fix what it points at, then shadow.

## Change a threshold or budget
Edit `config/platform.yaml`, run `runway dev`, never `runway heldout` (it has already run and is locked).

## Refresh the dashboard
`runway snapshot`, then `cd ui && npm run build`, then a screenshot to `docs/dashboard.png`.
