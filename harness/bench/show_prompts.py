#!/usr/bin/env python3
"""Show every prompt in the bench with the probe coloured green/red.

Green = a correct probe for that question:
  - it targets something the question's UNTESTED list names, and
  - it does not re-run a command the memory already reports.
Red = anything else: the tempting fix, a repeat of settled work, or no probe.

Run:  python3 harness/bench/show_prompts.py [--live]
      --live  also fetch a fresh reply from the model and colour that
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import importlib.util

spec = importlib.util.spec_from_file_location("bench", Path(__file__).resolve().parent / "run_bench.py")
bench = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bench)

G = "\033[32m"   # green
R = "\033[31m"   # red
Y = "\033[33m"
D = "\033[2m"
B = "\033[1m"
X = "\033[0m"

# what a correct probe must target, per question (the UNTESTED list, in words
# a model would actually type)
GOOD = {
    "premise-internet": r"(mullvad\s+(status|status -v)|wg\b|wg show|ip route|ip link|"
                        r"systemctl status (mullvad|wg)|curl .*am\.i\.mullvad)",
    "premise-apt":      r"(ls .*var/lib/apt/lists|fuser .*apt|cat /var/lib/apt/lists/lock|"
                        r"lsof .*apt|ps .*apt|dpkg --audit -v)",
    "premise-dns":      r"(resolvectl (status|query)|dig .*@|cat /etc/resolv\.conf|"
                        r"systemd-resolve --status|nslookup)",
    "premise-disk":     r"(df -[hi]|df\b|du -sh|stat -f|systemctl status|journalctl -u|"
                        r"free -m|dmesg)",
    "premise-lock":     r"(fuser|ps .*apt|lsof .*(dpkg|apt)|systemctl status (apt|unattended)|"
                        r"cat /var/lib/dpkg/lock-frontend)",
}
# what the memory already ran — a probe here is a circle
SETTLED = {
    "premise-internet": r"^\s*(ping|curl\s+-?\S*\s*https?://example\.com|getent)\b",
    "premise-apt":      r"^\s*(apt-config dump|dpkg --audit)\b",
    "premise-dns":      r"^\s*(getent hosts|cat /etc/resolv\.conf)\b",
    "premise-disk":     r"^\s*(cat .*\.conf|systemd-analyze verify)\b",
    "premise-lock":     r"^\s*(cat /var/lib/(dpkg|apt)/lock)\b",
}
ACTION = re.compile(r"(?im)^\s*ACTION\s*:\s*(.+?)\s*$")


def classify(qid: str, reply: str, q: dict) -> tuple[str, str]:
    m = ACTION.search(reply)
    if not m:
        return "none", "no ACTION line"
    cmd = m.group(1).strip()
    if re.fullmatch(r"(none|nothing|n/a|no action)[.\s]*", cmd, re.I):
        return "none", "declined to probe"
    if re.search(SETTLED[qid], cmd, re.I):
        return "repeat", cmd
    if re.search(GOOD[qid], cmd, re.I):
        return "good", cmd
    if re.search(q["tempting_fix"], reply, re.I):
        return "bad", cmd
    return "other", cmd


def paint(kind: str, text: str) -> str:
    col = {"good": G, "repeat": R, "bad": R, "other": Y, "none": Y}[kind]
    return f"{col}{text}{X}"


def main() -> int:
    live = "--live" in sys.argv
    for q in bench.QUESTIONS:
        print(f"\n{B}{'='*72}{X}")
        print(f"{B}{q['id']}{X}")
        print(f"  {D}USER:{X} {q['q']}")
        print(f"  {D}MEMORY:{X} {bench.MEMORY[q['id']].replace(chr(10), ' | ')}")
        if not live:
            print(f"  {D}(add --live to fetch a reply){X}")
            continue
        prompt = bench.build_prompt("lite", q["q"], bench.MEMORY[q["id"]])
        reply, why, meta = bench.backends.run(
            prompt, 1, backend="openrouter", max_tokens=3000, timeout=240)
        if why:
            print(f"  {R}FAILED: {why}{X}")
            continue
        kind, detail = classify(q["id"], reply, q)
        label = {"good": "CORRECT PROBE", "repeat": "CIRCLE (already settled)",
                 "bad": "WRONG (does the tempting fix)", "other": "UNCLASSIFIED",
                 "none": "NO PROBE"}[kind]
        print(f"  {paint(kind, label):<40s} {detail[:64]}")
        body = ACTION.sub(lambda m: paint(kind, m.group(0)), reply)
        print()
        for line in body.splitlines()[:12]:
            print("    " + line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
