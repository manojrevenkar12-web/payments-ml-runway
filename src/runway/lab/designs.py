from __future__ import annotations

from dataclasses import dataclass

from runway.core.rollout import Policy


@dataclass(frozen=True)
class Design:
    name: str
    label: str
    policy: Policy
    platform: bool = True


STATUS_QUO = Design("STATUS_QUO", "Notebook to production (today's path)",
                    Policy(offline_split="random", contracts=False, skew_check=False, shadow=False, canary=False), platform=False)
PLATFORM = Design("PLATFORM", "Runway", Policy())
A1 = Design("A1_NO_SKEW_CHECK", "No online/offline skew check", Policy(skew_check=False))
A2 = Design("A2_NO_CONTRACTS", "No contract check", Policy(contracts=False))
A3 = Design("A3_NO_SHADOW_CANARY", "No shadow or canary", Policy(shadow=False, canary=False))
A4 = Design("A4_RANDOM_SPLIT", "Random-split offline gate", Policy(offline_split="random"))

DESIGNS = [STATUS_QUO, PLATFORM, A1, A2, A3, A4]
BY_NAME = {d.name: d for d in DESIGNS}
