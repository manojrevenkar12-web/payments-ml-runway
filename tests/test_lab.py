import json
import subprocess
import sys
from pathlib import Path

from runway.lab.designs import PLATFORM, STATUS_QUO
from runway.lab.run import run

ROOT = Path(__file__).resolve().parents[1]


def test_runway_beats_todays_path_on_a_dev_half_year_and_catches_the_skew_bug_on_day_one():
    pf, sq = run(PLATFORM, 1), run(STATUS_QUO, 1)
    assert pf.cost < sq.cost
    assert pf.skew_days <= 1.01 < sq.skew_days
    assert pf.bad_promoted == 0
    assert run(PLATFORM, 1).cost == pf.cost  # deterministic


def test_heldout_lock_matches_when_present():
    if not (ROOT / "reports" / "heldout.lock").exists():
        return
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "lock.py")], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
    assert json.loads((ROOT / "reports" / "heldout.lock").read_text())
