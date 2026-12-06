"""Run several scoring runs one after another, waiting out daily token limits.

    .venv\\Scripts\\python scripts/run_queue.py ambiguity:dev checks:dev
    .venv\\Scripts\\python scripts/run_queue.py baseline:holdout glossary:holdout ambiguity:holdout checks:holdout

Each item is version:split. score.py keeps the progress of an unfinished run, so when a run stops
(for example on a 429 "tokens per day" limit) this waits and starts it again; it carries on from the
last finished question. The first start of each item is --fresh, so a run never mixes answers from
an older prompt. Held-out items get --final.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(version: str, split: str, wait_s: int, max_tries: int) -> bool:
    for attempt in range(1, max_tries + 1):
        cmd = [sys.executable, str(ROOT / "scripts" / "score.py"), "--version", version, "--split", split]
        if split == "holdout":
            cmd.append("--final")
        if attempt == 1:
            cmd.append("--fresh")
        print(f"[{time.strftime('%H:%M')}] {version}:{split} try {attempt}", flush=True)
        proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
        tail = (proc.stdout + proc.stderr).strip().splitlines()[-3:]
        print("    " + "\n    ".join(tail), flush=True)
        if proc.returncode == 0:
            return True
        if "429" not in proc.stdout + proc.stderr and "rate limit" not in (proc.stdout + proc.stderr).lower():
            print("    stopped for a reason other than a rate limit; not retrying", flush=True)
            return False
        time.sleep(wait_s)
    return False


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("items", nargs="+", help="version:split, e.g. checks:dev")
    ap.add_argument("--wait", type=int, default=900, help="seconds to wait after a rate-limit stop")
    ap.add_argument("--max-tries", type=int, default=400)
    args = ap.parse_args()
    for item in args.items:
        version, _, split = item.partition(":")
        if not run(version, split or "dev", args.wait, args.max_tries):
            sys.exit(f"{item} did not finish")
    print("all done", flush=True)


if __name__ == "__main__":
    main()
