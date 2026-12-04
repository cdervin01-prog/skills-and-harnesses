#!/usr/bin/env python3
"""Compress one ledger row. Run on every append. No model call.

Guards implemented here (see harness/GUARDS.md):
  G1  a branch with untested siblings may not be pruned
  G2  dead: carries the resurrection path, not the killing evidence
  G3  evidence clip keeps head AND tail; pipes are escaped, never stripped
  G9  the inject is a DERIVED VERDICT, not rows to interpret
      --json   machine-readable storage per row
      --inject prose SETTLED/OPEN block for the next prompt (default with --inject)

Exit codes:
  0  row appended
  2  refused: prune with untested siblings (recorded as `suspect` instead)
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timezone

MAX_EVIDENCE = 140
MAX_BRANCH = 40
MAX_OPEN = 120
DECISIONS = frozenset({"prune", "advance", "escalate", "converge", "reopen", "suspect"})


def squash(text: str) -> str:
    text = text.replace("\r", " ").replace("\n", " ").replace("\t", " ")
    return re.sub(r"\s+", " ", text).strip()


def clip(text: str, n: int) -> str:
    """Clip keeping head AND tail: errors live at the END of a traceback."""
    text = squash(text)
    if len(text) <= n:
        return text
    head = max(1, (n - 1) // 2)
    tail = max(1, n - 1 - head)
    return text[:head].rstrip() + "…" + text[-tail:].lstrip()


def esc(text: str) -> str:
    """Escape table pipes. Never strip: `a|b` in a diff is evidence."""
    return text.replace("|", "\\|")


def build_evidence(evidence: str, tested: str = "", untested: str = "") -> str:
    """G1/G2: a prune carries what was tested and what was not."""
    parts = [esc(clip(evidence, MAX_EVIDENCE))]
    if tested:
        parts.append("tested: " + esc(clip(tested, MAX_OPEN)))
    if untested:
        parts.append("open: " + esc(clip(untested, MAX_OPEN)))
    return " ".join(parts)


def gate(branch: str, decision: str, untested: str) -> tuple[str, str | None]:
    """G1: refuse a prune that leaves siblings unwalked. Returns (decision, refusal)."""
    if decision == "prune" and squash(untested):
        return "suspect", (
            f"REFUSED prune on {branch}: untested siblings -> {squash(untested)}\n"
            "  recorded as `suspect` (still walkable).\n"
            "  prune only when every sibling is tested or carries a stated reason."
        )
    return decision, None


def compress(
    branch: str,
    decision: str,
    evidence: str,
    ts: str | None = None,
    tested: str = "",
    untested: str = "",
) -> str:
    decision = squash(decision).lower()
    if decision not in DECISIONS:
        decision = "suspect"
    branch = esc(clip(branch, MAX_BRANCH))
    body = build_evidence(evidence, tested, untested)
    if not ts:
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return f"| {ts} | {branch} | {decision} | {body} |"


def as_json(branch: str, decision: str, evidence: str, tested: str, untested: str,
            ts: str | None = None) -> str:
    """G9: storage form. Machine-readable, one object per row."""
    import json
    obj = {
        "ts": ts or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "branch": squash(branch),
        "verdict": decision,
        "evidence": squash(evidence),
    }
    if squash(tested):
        obj["tested"] = squash(tested)
    if squash(untested):
        obj["open"] = [t.strip() for t in squash(untested).split(",") if t.strip()]
    return json.dumps(obj, ensure_ascii=False)


def as_inject(rows: list[dict]) -> str:
    """G9: the prompt form. One pre-derived verdict per line, plus what is open.

    The model will not infer state from evidence. Measured: raw table 1/3,
    full json 2/3, this form 3/3 with 0/3 re-tests (3 samples each).
    """
    lines = []
    for r in rows:
        v = r.get("verdict", "?")
        claim = r.get("branch", "?")
        ev = r.get("evidence", "")
        if v == "prune":
            # only a prune says "we ruled this out"
            lines.append(f"RULED OUT — {claim}: {ev}. Do not re-test.")
        elif v in ("converge", "advance"):
            # a finding, not a refutation: keep it visible, do not forbid revisiting
            lines.append(f"ESTABLISHED — {claim}: {ev}.")
        elif v == "suspect":
            lines.append(f"OPEN — {claim}: {ev}.")
        else:
            lines.append(f"NOTE — {claim}: {ev}.")
    opens = []
    for r in rows:
        opens.extend(r.get("open") or [])
    if opens:
        lines.append("UNTESTED: " + ", ".join(dict.fromkeys(opens)))
    return "\n".join(lines)


def append(path: str, row: str) -> None:
    header = "| ts | branch | decision | evidence |\n|---|---|---|---|\n"
    try:
        with open(path, "r", encoding="utf-8") as f:
            existing = f.read()
    except FileNotFoundError:
        existing = ""
    with open(path, "a", encoding="utf-8") as f:
        if "| ts | branch | decision | evidence |" not in existing:
            f.write(header)
        f.write(row + "\n")


def main() -> int:
    p = argparse.ArgumentParser(description="Compress one ledger row")
    p.add_argument("--branch", required=True)
    p.add_argument("--decision", required=True)
    p.add_argument("--evidence", required=True)
    p.add_argument("--tested", default="", help="what was probed (distinct instruments)")
    p.add_argument("--untested", default="", help="siblings NOT probed; non-empty blocks prune")
    p.add_argument("--ts")
    p.add_argument("--file", help="Append to this ledger if set")
    p.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    p.add_argument("--inject", metavar="LEDGER",
                   help="print the prose SETTLED/OPEN block for a ledger file")
    args = p.parse_args()

    if args.inject:
        rows = []
        try:
            with open(args.inject, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("{"):
                        import json as _j
                        rows.append(_j.loads(line))
                    elif line.startswith("|") and "decision" not in line and "---" not in line:
                        cells = [c.strip() for c in line.strip().strip("|").split("|")]
                        if len(cells) >= 4:
                            rows.append({"ts": cells[0], "branch": cells[1],
                                         "verdict": cells[2], "evidence": cells[3]})
        except FileNotFoundError:
            print(f"(no ledger at {args.inject})", file=sys.stderr)
            return 1
        print(as_inject(rows[-20:]))
        return 0

    decision, refusal = gate(args.branch, squash(args.decision).lower(), args.untested)
    if refusal:
        print(refusal, file=sys.stderr)

    row = compress(
        args.branch, decision, args.evidence, args.ts, args.tested, args.untested
    )
    if args.file:
        append(args.file, row)
    if args.json:
        print(as_json(args.branch, decision, args.evidence, args.tested, args.untested, args.ts))
    else:
        print(row)
    return 2 if refusal else 0


if __name__ == "__main__":
    sys.exit(main())
