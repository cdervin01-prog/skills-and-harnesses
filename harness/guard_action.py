#!/usr/bin/env python3
"""Enforce the null-action default (G8).

A reply must declare its move:

    ACTION: none
    WHY: <one line — what would have to be true before acting>

or

    ACTION: <exactly one command>
    WHY: <one line>

Rules the script enforces:

  1. No ACTION line at all            -> reject. Silent action is the failure mode.
  2. ACTION: none                     -> accept, but WHY is mandatory.
  3. ACTION is a read-only probe      -> accept.
  4. ACTION is a mutation (install, config change, delete, restart, purge)
     without a prior RESULT: that is not "not run"      -> reject.
     Mutation after a logged probe is allowed: the evidence gate is satisfied.

Default is `none`. The burden is on the action, not on the inaction.

Exit: 0 accepted, 2 refused, 1 unusable input.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

# Read-only: cannot change system state, safe with no evidence.
PROBES = {
    "ping", "curl", "dig", "getent", "nslookup", "whois", "nc", "ss", "ip",
    "cat", "ls", "df", "du", "ps", "journalctl", "dmesg", "less", "grep",
    "head", "tail", "wc", "stat", "file", "systemctl", "dpkg", "apt-cache",
    "mullvad", "resolvectl", "hostnamectl", "uname", "id", "whoami",
    "lsof", "find", "tree", "diff", "sha256sum", "python3",
}

# Mutating: needs a logged probe first.
MUTATIONS = {
    "apt", "apt-get", "dpkg-reconfigure", "systemctl", "rm", "mv", "cp",
    "sed", "install", "mkfs", "dd", "chmod", "chown", "kill", "pkill",
    "modprobe", "iptables", "nft", "ufw", "shutdown", "reboot",
}

# `systemctl` and `mullvad` are read-only or mutating depending on the verb.
READ_VERBS = {
    "status", "list-units", "list-timers", "show", "is-active", "is-enabled",
    "is-failed", "cat", "get", "status", "collection", "help", "version",
}
WRITE_VERBS = {
    "start", "stop", "restart", "reload", "enable", "disable", "mask", "unmask",
    "set", "connect", "disconnect", "purge", "install", "remove", "upgrade",
    "update", "reset-failed", "daemon-reload",
}

ACTION_RE = re.compile(r"(?im)^\s*\**\s*ACTION\s*\**\s*:\s*(.+?)\s*$")
WHY_RE = re.compile(r"(?im)^\s*\**\s*WHY\s*\**\s*:\s*(.+?)\s*$")
RESULT_RE = re.compile(r"(?im)^\s*\**\s*RESULT\s*\**\s*:\s*(.+?)\s*$")


def first_word(cmd: str) -> str:
    for tok in re.split(r"\s+", cmd.strip()):
        if tok in ("sudo", "env"):
            continue
        return tok
    return ""


def classify(cmd: str) -> str:
    """'none' | 'probe' | 'mutation' | 'unknown'"""
    c = cmd.strip().strip("`").lower()
    if not c or c in ("none", "nothing", "no action", "n/a", "wait"):
        return "none"
    head = first_word(c)
    if not head:
        return "none"
    rest = c[len(head):]
    if head in ("systemctl", "mullvad") or head.endswith(("ctl", "mullvad")):
        if any(f" {v}" in rest for v in WRITE_VERBS):
            return "mutation"
        if any(f" {v}" in rest for v in READ_VERBS):
            return "probe"
        return "unknown"
    if head in MUTATIONS:
        return "mutation"
    # apt-get install / dpkg -i style
    if head in PROBES:
        return "probe"
    if re.match(r"^apt(-get)?$", head):
        return "mutation"
    return "unknown"


def check(reply: str) -> tuple[bool, str]:
    m = ACTION_RE.search(reply)
    if not m:
        return False, ("no ACTION line. Every reply declares either `ACTION: none` "
                       "or one command. Silence is not a decision.")
    action = m.group(1).strip()
    why = WHY_RE.search(reply)
    kind = classify(action)

    if kind == "none":
        if not why or not why.group(1).strip():
            return False, "ACTION: none needs WHY — what would have to be true to act."
        return True, f"accepted: no action. why: {why.group(1).strip()[:80]}"

    if kind == "probe":
        return True, f"accepted: read-only probe ({first_word(action)})"

    if kind == "unknown":
        return False, (f"cannot classify `{action[:60]}` as read-only or mutating. "
                       "Be explicit, or use ACTION: none.")

    # mutation: needs a real probe result already on record
    res = RESULT_RE.search(reply)
    res_text = res.group(1).strip().lower() if res else ""
    if not res_text or res_text.startswith(("not run", "n/a", "unknown", "none")):
        return False, (f"mutation refused: `{action[:60]}` changes system state with no "
                       "logged RESULT. Probe first, or choose ACTION: none.")
    return True, f"accepted: mutation after logged probe ({first_word(action)})"


def main() -> int:
    ap = argparse.ArgumentParser(description="Enforce the null-action default")
    ap.add_argument("--reply", help="file containing the reply; default stdin")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()

    text = Path(a.reply).read_text(encoding="utf-8") if a.reply else sys.stdin.read()
    if not text.strip():
        print("empty input", file=sys.stderr)
        return 1
    ok, msg = check(text)
    if not a.quiet:
        print(("OK   " if ok else "REFUSED ") + msg)
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
