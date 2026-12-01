# Runbook: onboarding a model from an acquired company

1. **Inventory.** List the model's inputs, their units, windows, codes and time zone, and where each comes from today.
2. **Map.** Write a `FeatureMap` per input from our features (`core/onboarding.py`). Anything we do not store is a gap:
   build it, or retrain without it. Do not fill it with zeros.
3. **Replay.** Run 5,000 historical requests through their original pipeline and through the mapped one. The port is
   held unless at least 99.5% of decisions match and no score moves by more than 0.01.
4. **Fix what the report points at.** The parity report ranks inputs by how far they differ; the top one is almost always
   the cause (cents vs euros, 30-day vs 28-day windows, category codes, UTC vs local hours).
5. **Shadow, then canary** through the normal runway. The acquired team keeps ownership of the model's logic; the
   platform owns serving, features and monitoring.
