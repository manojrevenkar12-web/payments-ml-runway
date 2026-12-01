# 1. Evaluate candidates out of time, not on a random split

Status: accepted

## Context
Payments fraud drifts (new rings, new merchants) and labels arrive late (chargebacks take 10 to 45 days). A random split
mixes future rows into training, so leaked or stale features look fine offline.

## Decision
The offline gate scores a candidate on the most recent labelled week, after its training window. A candidate may be
slightly worse there (`min_auc_gain: -0.002`) and still go to shadow, where live traffic decides.

## Consequences
In the lab, the random-split design promotes candidates that a time split would have stopped. The out-of-time gate also
rejects some good candidates when production is scored on its own training rows; that is accepted because shadow
catches the rest.
