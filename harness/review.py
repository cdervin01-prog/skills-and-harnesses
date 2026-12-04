#!/usr/bin/env python3
"""Weekly review gate (GUARDS.md G7). Run: python3 harness/review.py

Exit codes:
  0  not due
  2  review due — the weekly assessment has not run in 7+ days
  1  the scoreboard could not be parsed

A review with no trigger is a diary. This is the trigger.
The model does not get triggered by a document it may not inject; the operator
runs this, or a timer does.
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

BOARD = Path(__file__).with_name("SCOREBOARD.md")
DUE_DAYS = 7
TS = re.compile(r"^(\d{4}-\d{2}-\d{2})")

# Where the last completed review is remembered. A timer cannot write a markdown
# table, so the durable record is a state file; the Reviews table is the human log.
STATE_DEFAULT = Path.home() / ".local/state/harness/last-review"


def rows(text: str, after: str) -> list[str]:
    """Table rows belonging to the section that starts with `after`."""
    out, seen = [], False
    for line in text.splitlines():
        if not seen:
            seen = after in line
            continue
        if line.startswith("#"):
            break
        if line.strip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if cells and not set("".join(cells)) <= set("- :"):
                out.append(line)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Weekly harness review gate")
    ap.add_argument("--state", help="remember last review here (default ~/.local/state/harness/last-review)")
    ap.add_argument("--mark", action="store_true", help="record today as the last review and exit 0")
    args = ap.parse_args()

    state = Path(args.state) if args.state else STATE_DEFAULT

    if args.mark:
        state.parent.mkdir(parents=True, exist_ok=True)
        today = datetime.now(timezone.utc).date().isoformat()
        state.write_text(today + "\n", encoding="utf-8")
        print(f"marked {today} -> {state}")
        print("now add a row to SCOREBOARD.md '## Reviews' — the state file is the trigger, the table is the log")
        return 0

    if not BOARD.exists():
        print(f"no scoreboard at {BOARD}", file=sys.stderr)
        return 1
    text = BOARD.read_text(encoding="utf-8")

    runs = rows(text, "## Runs")
    reviews = rows(text, "## Reviews")

    # drop the header row of each table
    runs = [r for r in runs if not r.lstrip().startswith("| ts ")]
    reviews = [r for r in reviews if not r.lstrip().startswith("| ts ")]

    dates = [m.group(1) for r in reviews if (m := TS.match(r.strip().strip("|").strip()))]
    completed = [d for d in dates if d]

    # a state file written by the timer counts as a review, and is the freshest signal
    state_date = None
    if state.exists():
        raw = state.read_text(encoding="utf-8").strip()
        if TS.match(raw):
            state_date = TS.match(raw).group(1)
            completed.append(state_date)

    last_run = None
    for r in runs:
        cell = r.strip().strip("|").split("|")[0].strip()
        if TS.match(cell):
            last_run = cell

    now = datetime.now(timezone.utc).date()
    if not completed:
        print("no completed review on record")
        if last_run:
            print(f"last run: {last_run}")
            days = (now - datetime.fromisoformat(last_run).date()).days
            print(f"days since first run: {days}")
            if days < DUE_DAYS:
                print(f"not due ({days}d < {DUE_DAYS}d) — clock starts at the first run")
                return 0
        print("-> run the weekly assessment, then add a Reviews row")
        return 2

    last = max(datetime.fromisoformat(d).date() for d in completed)
    days = (now - last).days
    print(f"last review: {last}  ({days}d ago)")

    # signal per review window
    window = [r for r in runs if (c := r.strip().strip("|").split("|")[0].strip()) and TS.match(c)
              and datetime.fromisoformat(TS.match(c).group(1)).date() > last]

    def cell(r: str, i: int) -> str:
        parts = [c.strip() for c in r.strip().strip("|").split("|")]
        return parts[i] if i < len(parts) else ""

    fixed = sum(1 for r in window if cell(r, 2) == "fixed")
    stuck = sum(1 for r in window if cell(r, 2) == "stuck-escalated")
    wasted = [int(m.group(0)) for r in window if (m := re.match(r"\d+", cell(r, 4)))]
    mins = [int(m.group(0)) for r in window if (m := re.match(r"\d+", cell(r, 3)))]

    print(f"runs in window: {len(window)}  fixed={fixed}  stuck={stuck}")
    if mins:
        print(f"median minutes: {sorted(mins)[len(mins) // 2]}")
    if wasted:
        print(f"wasted minutes: {sum(wasted)}  ({sum(wasted) / max(1, sum(mins)):.0%} of total)")

    if days >= DUE_DAYS:
        print(f"DUE: {days}d since last review (threshold {DUE_DAYS}d)")
        print("-> assess wins, fails, token spend, wasted minutes. Propose changes, not essays.")
        # the notification is the trigger a human actually sees; systemd 'failed' is not
        note = f"Harness review due ({days}d). Run: python3 harness/review.py"
        if (ns := __import__("shutil").which("notify-send")):
            __import__("subprocess").run(
                [ns, "-u", "normal", "-a", "harness", "Harness weekly review", note],
                check=False,
            )
        return 2

    print(f"not due ({days}d < {DUE_DAYS}d)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
