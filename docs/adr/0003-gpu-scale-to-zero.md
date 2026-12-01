# 3. The forecaster's GPUs scale to zero, with a CPU fallback

Status: accepted

## Context
The time-series foundation model forecasts merchant volumes. Most of the work is a batch every few hours; online calls
are few. An always-on A100 is idle most of the day.

## Decision
An L4 pool with a minimum of zero nodes; a CronJob runs the batch, a small online deployment serves the rest, and the
scoring service falls back to a seasonal-naive forecast through a circuit if the forecaster fails or is cold.

## Consequences
The first online call after scale-to-zero is slow; the fallback answers meanwhile. Throughput figures in
`config/platform.yaml` are assumptions until measured on the chosen model.
