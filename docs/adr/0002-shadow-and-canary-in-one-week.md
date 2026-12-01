# 2. Shadow on all traffic and canary on 10% of cards in the same week

Status: accepted

## Context
Fraud labels take weeks, so a canary cannot be judged on recall within a week. Comparing two models' raw scores
(population stability) rejects good models that simply rank differently.

## Decision
Shadow judges what can be judged quickly: the decline rate at the candidate's own threshold, and recall on fraud that
issuers report within days (at least 30 such labels). The canary, on a stable hash of the card, decides for real and is
guarded by its decline rate after at least 1,000 payments. Promotion follows the trial week; rollback watches matured
chargebacks.

## Consequences
A release takes a week longer. The lab shows this costs money during drift, and buys protection against flaws a contract
cannot see.
