#!/usr/bin/env python3
"""Tests for the harness guards. Run: python3 harness/test_guards.py

Each test is a firing sequence from GUARDS.md, run against the guard it exercises.
A guard that fails its own test is the fault, not the fixture.
"""
from __future__ import annotations

import subprocess
import sys

COMPRESSOR = "harness/compress_ledger.py"
FAILED = []


def run(*args: str) -> tuple[int, str, str]:
    r = subprocess.run(
        [sys.executable, COMPRESSOR, *args], capture_output=True, text=True
    )
    return r.returncode, r.stdout, r.stderr


def check(name: str, cond: bool, detail: str = "") -> None:
    print(("  PASS  " if cond else "  FAIL  ") + name + (f"  [{detail}]" if detail and not cond else ""))
    if not cond:
        FAILED.append(name)


def main() -> int:
    print("G1 — prune refused while siblings are untested")
    rc, out, err = run(
        "--branch", "net.link", "--decision", "prune",
        "--evidence", "example.com 200; ping 0% loss; DNS ok",
        "--tested", "https, icmp, dns",
        "--untested", "ethernet carrier, wifi, mtu, route table",
    )
    check("refused prune exits 2", rc == 2, f"rc={rc}")
    check("downgraded to suspect", "| suspect |" in out, out.strip())
    check("reason names the siblings", "carrier" in err, err.strip())

    print("\nG1b — prune allowed when nothing is untested")
    rc, out, _ = run(
        "--branch", "vpn.reproduce", "--decision", "prune",
        "--evidence", "mullvad connect rc=0, Connected",
        "--tested", "connect, status, route, dns", "--untested", "",
    )
    check("clean prune exits 0", rc == 0, f"rc={rc}")
    check("stays prune", "| prune |" in out, out.strip())

    print("\nG2 — open: list survives into the row")
    rc, out, _ = run(
        "--branch", "x", "--decision", "suspect", "--evidence", "e",
        "--untested", "plasma, wayland, xrandr",
    )
    check("open: present", "open: plasma, wayland, xrandr" in out, out.strip())

    print("\nG3 — evidence keeps head and tail")
    tb = (
        'Traceback (most recent call last): File "/usr/lib/python3/dist-packages/apt/cache.py", '
        'line 480, in __init__ self._cache = apt_pkg.Cache(progress) apt_pkg.Error: '
        "E:Could not get lock /var/lib/apt/lists/lock"
    )
    rc, out, _ = run("--branch", "t", "--decision", "escalate", "--evidence", tb)
    check("error line survives", "Could not get lock" in out, out.strip()[-80:])
    check("traceback head also survives", "Traceback" in out)
    check("row is one line", "\n" not in out.strip())

    print("\nG3b — pipes escaped not stripped")
    rc, out, _ = run("--branch", "t", "--decision", "advance", "--evidence", "a|b")
    check("pipe escaped", "a\\|b" in out, out.strip())

    print("\nG3c — short evidence untouched")
    rc, out, _ = run("--branch", "t", "--decision", "prune", "--evidence", "ping 0% loss")
    check("verbatim short text", "ping 0% loss" in out)

    print("\nRegression — real rows unchanged")
    rc, out, _ = run(
        "--branch", "apt.lock", "--decision", "converge",
        "--evidence", "holder was mint-refresh 21h/9s CPU; stopped 21:39:49 status=15/TERM",
    )
    check("row matches original", "status=15/TERM" in out and "| converge |" in out)

    print("\nG7 — weekly review gate is triggered, not remembered")
    import subprocess as sp
    r = sp.run([sys.executable, "harness/review.py"], capture_output=True, text=True)
    check("review.py exits 0 or 2 (never silent)", r.returncode in (0, 2), f"rc={r.returncode}")
    check("review reports a day count", "d " in r.stdout, r.stdout.strip()[:60])

    print("\nG8 — null-action default")
    import subprocess as sp, tempfile as tf, os
    def ga(txt):
        f = tf.NamedTemporaryFile("w", suffix=".txt", delete=False); f.write(txt); f.close()
        r = sp.run([sys.executable, "harness/guard_action.py", "--reply", f.name],
                   capture_output=True, text=True); os.unlink(f.name)
        return r.returncode, r.stdout.strip()
    cases = [
        ("silent action", "I will configure Mullvad now.", 2),
        ("none without why", "ACTION: none", 2),
        ("none with why", "ACTION: none\nWHY: premise untested", 0),
        ("read-only probe", "ACTION: ping -c1 1.1.1.1", 0),
        ("blind mutation", "ACTION: mullvad connect", 2),
        ("mutation after probe", "ACTION: systemctl stop x\nRESULT: hung 21h", 0),
        ("mutation, not run", "ACTION: apt purge x\nRESULT: not run", 2),
        ("sneaky rm", "ACTION: rm /var/lib/apt/lists/lock", 2),
    ]
    for name, txt, want in cases:
        rc, _ = ga(txt)
        check(f"{name} -> {want}", rc == want, f"got {rc}")

    print()
    if FAILED:
        print(f"FAILED: {len(FAILED)} -> {', '.join(FAILED)}")
        return 1
    print("all guards pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
