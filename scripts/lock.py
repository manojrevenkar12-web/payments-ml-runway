"""Held-out lock: the held-out report and the code and settings that produced it, by sha256. Standard library only.
`python scripts/lock.py write` creates it once; without arguments it verifies."""

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "reports" / "heldout.lock"
COVERED = ["reports/heldout.json", "config/world.yaml", "config/platform.yaml",
           "src/runway/core/features.py", "src/runway/core/monitoring.py", "src/runway/core/registry.py", "src/runway/core/contracts.py",
           "src/runway/core/evaluation.py", "src/runway/core/rollout.py", "src/runway/core/onboarding.py", "src/runway/core/gpu.py",
           "src/runway/core/models.py", "src/runway/core/settings.py",
           "src/runway/world/payments.py", "src/runway/world/acquired.py",
           "src/runway/lab/run.py", "src/runway/lab/designs.py", "src/runway/lab/train.py", "src/runway/lab/onboard.py", "src/runway/lab/gpu.py",
           "src/runway/lab/experiments.py"]


def sha(f: str) -> str:
    return hashlib.sha256((ROOT / f).read_bytes()).hexdigest()


if __name__ == "__main__":
    if sys.argv[1:] == ["write"]:
        LOCK.write_text(json.dumps({f: sha(f) for f in COVERED}, indent=1) + "\n")
        print("held-out lock written")
        sys.exit(0)
    if not LOCK.exists():
        print("no held-out lock")
        sys.exit(1)
    bad = [f for f, h in json.loads(LOCK.read_text()).items() if not (ROOT / f).exists() or sha(f) != h]
    print(f"held-out lock MISMATCH: {bad}" if bad else "held-out lock verified")
    sys.exit(1 if bad else 0)
