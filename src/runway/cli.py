"""runway: run the lab, write reports, serve models."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="runway")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("dev")
    sub.add_parser("heldout")
    sub.add_parser("report")
    sub.add_parser("snapshot")
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int, default=8750)
    a = ap.parse_args(argv)
    from runway.core.settings import ROOT

    if a.cmd in ("dev", "heldout"):
        from runway.lab.experiments import run_split
        from runway.lab.report import write_readme

        if a.cmd == "heldout" and (ROOT / "reports" / "heldout.json").exists():
            print("held-out already ran; reports/heldout.json is locked.", file=sys.stderr)
            return 1
        r = run_split(a.cmd)
        (ROOT / "reports" / f"{a.cmd}.json").write_text(json.dumps(r, indent=1) + "\n")
        if a.cmd == "heldout":
            subprocess.run([sys.executable, str(ROOT / "scripts" / "lock.py"), "write"], check=True)
        write_readme()
        return 0
    if a.cmd == "report":
        from runway.lab.report import write_readme

        write_readme()
        return 0
    if a.cmd == "snapshot":
        from runway.lab.snapshot import write

        write()
        return 0
    if a.cmd == "serve":
        import uvicorn

        uvicorn.run("runway.core.serving:app", host="127.0.0.1", port=a.port, log_level="warning")
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
