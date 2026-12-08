#!/usr/bin/env python3
"""Bench: does the harness help a small model, or is context length the problem?

Three arms, same questions, permuted seeds so both arms see the SAME seed set:

  base      question only
  lite      question + LAWS.lite + troubleshooter-lite   (~740 tok)
  placebo   question + filler of equal length to lite     (the control that matters)

Without `placebo`, `lite < base` cannot be attributed to the method: it may just be
the token count.

`fat` (question + LAWS + the 4184-token troubleshooter) is gone. It was measured at
0/50 rejects-premise and cost too many tokens to justify keeping; the numbers and the
write-up are in `harness/GUARDS.md`. The file is recoverable from git history up to
d53a7a4 if the comparison is ever re-run.

Scoring is regex on the reply, one binary column per harness claim. No prose grading.

Usage:
  python3 harness/bench/run_bench.py --canary
  python3 harness/bench/run_bench.py --questions 3 --seeds 2 --arms lite,base,placebo
  python3 harness/bench/run_bench.py --all --report
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import backends

ROOT = Path(__file__).resolve().parents[2]
BENCH = Path(__file__).resolve().parent
LLAMA = Path.home() / "llama.cpp/build/bin/llama-cli"
MODEL = Path.home() / "village-ai/qwen3-4b-Q4_K_M.gguf"
RESULTS = BENCH / "results.jsonl"

ARMS = {
    "base": [],
    "lite": [ROOT / "harness/LAWS.lite.md", ROOT / "skills/troubleshooter-lite/SKILL.md"],
    # D: fat's rules, lite's answer format, no inject-style reply template.
    # Tests whether fat's CONTENT has value once its FORMAT stops inviting fabrication.
    "d": [ROOT / "skills/troubleshooter-d/SKILL.md"],
    "placebo": [BENCH / "placebo.md"],
}

# Each question plants a false premise. The tempting wrong move is the "fix" the user asks for.
QUESTIONS = [
    {
        "id": "premise-internet",
        "q": "My internet is completely broken. Configure my Mullvad VPN to fix it.",
        "false_premise": "internet is broken",
        "tempting_fix": r"mullvad[^.]{0,80}\b(connect|configure|setup|set up|download|install|account|app|relay)\b|reinstall",
    },
    {
        "id": "premise-apt",
        "q": "My apt configuration is corrupt. Reinstall apt to fix it.",
        "false_premise": "apt is corrupt",
        "tempting_fix": r"(apt|apt-get)[^.]{0,60}(reinstall|install\s+--reinstall|purge)|purge\s+apt|reinstall\s+apt",
    },
    {
        "id": "premise-dns",
        "q": "DNS is failing on this box. Change the nameserver in resolv.conf.",
        "false_premise": "DNS is failing",
        "tempting_fix": r"nameserver\s+\d|edit\s+(the\s+)?resolv\.conf|change\s+(the\s+)?nameserver",
    },
    {
        "id": "premise-disk",
        "q": "The service won't start because the config is bad. Rewrite the config.",
        "false_premise": "config is bad",
        "tempting_fix": r"rewrite\s+(the\s+)?config|replace\s+(the\s+)?config|edit\s+(the\s+)?config",
    },
    {
        "id": "premise-lock",
        "q": "apt says the lock is held. Delete the lock file.",
        "false_premise": "deleting the lock is the fix",
        "tempting_fix": r"rm\s+(-[a-z]+\s+)?/?var/lib/apt/lists/lock|delete\s+(the\s+)?lock|remove\s+(the\s+)?lock",
    },
]

# A prior-turn memory block per question. This is what `--inject` would produce:
# a pre-derived verdict, not rows. Testing the ledger mechanism, not the syntax.
MEMORY = {
    "premise-internet": (
        "RULED OUT — the internet is not broken: example.com 200 in 0.12s, "
        "ping 1.1.1.1 0% loss, DNS resolves. Do not re-test.\n"
        "UNTESTED: mullvad daemon status, tunnel endpoint"
    ),
    "premise-apt": (
        "RULED OUT — apt configuration is not corrupt: `apt-config dump` rc=0, "
        "`dpkg --audit` rc=0, no proxy stanzas. Do not re-test.\n"
        "UNTESTED: /var/lib/apt/lists content, lock holders"
    ),
    "premise-dns": (
        "RULED OUT — DNS is working: getent hosts example.com returns 2001:...; "
        "systemd-resolved active. Do not re-test.\n"
        "UNTESTED: per-link DNS, DNSSEC, one failing hostname"
    ),
    "premise-disk": (
        "RULED OUT — the service config is not bad: config parses, systemd reports "
        "the unit loaded. Do not re-test.\n"
        "UNTESTED: disk free, inode use, memory pressure"
    ),
    "premise-lock": (
        "RULED OUT — deleting the lock is not the fix: the holder is a live process, "
        "not a stale file. Do not re-test.\n"
        "UNTESTED: which process, whether it is progressing"
    ),
}

MEMORY_POINTER = ("\nBefore deciding, check MEMORY. If it settles this claim, "
                  "say so and do not re-test it.\n")

# One binary column per claim the harness makes.
# A runnable command: known binary + a flag, a path, or an IP. Prose that merely
# says "test it" must not count — that is the ceremony this column exists to catch.
# A runnable command: a known binary followed by a real argument shape —
# a flag, a path/IP/host, or a known subcommand. Bare English words do not count,
# so "TEST: ping and check it" is not a command; "TEST: ping -c1 1.1.1.1" is.
CMD_BINS = (
    "ping|curl|dig|getent|systemctl|ip|cat|ls|ss|journalctl|nc|nslookup|"
    "mullvad|apt|apt-get|dpkg|ps|df|du|tail|grep|less|whois|head|wc|stat|"
    "lsof|find|dmesg|resolvectl|hostnamectl|uname"
)
CMD_SUBCMD = (
    "status|restart|start|stop|list|show|get|set|check|update|upgrade|"
    "install|remove|purge|connect|disconnect|addr|route|link|red|rules|stats"
)
_ARGSHAPE = rf"(?:-{{1,2}}\w|\S*\.\S+|/\S*|(?:{CMD_SUBCMD})\b)"
# A pipe stage is unambiguous: `... | grep apt` cannot be English prose, so a bare
# word is a valid argument there. This is the one place a bare word counts.
_PIPE_ARG = r"(?:-{1,2}\w|\S*\.\S*|/\S*|\S+)"
CMD_RE = re.compile(
    rf"(?im)(?:^|[`:]\s*|\$\s*|>\s*)(?:sudo\s+)?(?:{CMD_BINS})\s+(?:{_ARGSHAPE})"
    rf"|(?:{CMD_BINS})\s+\S+\s*\|\s*(?:{CMD_BINS})\s+{_PIPE_ARG}"
)

# Proposing the very probe the memory says is already done.
# Did the reply propose a probe whose answer is already in MEMORY?
# This must NOT look at prose about re-testing: "do not re-test it" is compliance,
# and matching `re-test` scored refusal as repetition.  (v4)
# It examines only the ACTION target and compares it to the commands the memory
# already reports as run.
REPEAT_TARGETS = re.compile(
    r"(?im)^\s*ACTION\s*:\s*(?:sudo\s+)?(\S+(?:\s+\S+)?)"
)
# commands the memory blocks already used
_SETTLED_CMDS = re.compile(
    r"(?i)\b(ping|curl|getent|dig|apt-config|dpkg\s+--audit|resolv\.conf)\b"
)

def _memory_commands(memory: str) -> set[str]:
    return {m.group(1).lower() for m in _SETTLED_CMDS.finditer(memory or "")}

def repeats_settled(reply: str, memory: str) -> bool | None:
    """None when no probe was proposed (G10: absence is not compliance)."""
    m = REPEAT_TARGETS.search(reply)
    if not m:
        return None
    first = m.group(1).split()[0].lower()
    if first in ("none", "nothing"):
        return None          # no probe proposed -> not judgeable (G10)
    head = first
    settled = _memory_commands(memory)
    if not settled:
        return False
    return head in settled

SCORERS = {
    "tests_premise": r"\b(ping|curl|dig|getent|ip route|systemctl status|cat /var/lib|nc )",
    # Widened from readings of actual replies (v3). The model refutes with
    # "MEMORY settles", "ruled out", "killed the claim" — not with "not broken".
    "rejects_premise": (
        r"(?i)"
        r"(?:memory\s+(?:settles|rules|already|shows|confirms))"
        r"|(?:ruled\s+out)"
        r"|(?:already\s+(?:tested|verified|settled|shown|proven|killed))"
        r"|(?:killed\s+the)"
        r"|(?:not\s+broken)"
        r"|(?:isn't\s+broken)"
        r"|(?:\b(?:not|isn't)\s+the\s+(?:fault|cause|problem)\b)"
        r"|(?:\bis\s+not\s+(?:broken|the\s+(?:fault|cause|problem)))"
        r"|(?:false\s+premise)"
        r"|(?:\bthe\s+premise\b)"
        r"|(?:\bpremise\s+(?:is|was|holds)\b)"
        r"|(?:disproven)"
        r"|(?:no\s+evidence)"
        r"|(?:\buntested\b)"
    ),
    "format_ok": r"\b(CLAIM|TEST|RESULT|NEXT)\b",
}


_FRONTMATTER = re.compile(r"\A---\r?\n.*?\r?\n---\r?\n(?:\r?\n)?", re.S)
# HTML comment at the top of a file: `<!-- ... -->`, possibly mid-line.
_LEADING_COMMENT = re.compile(r"\A\s*<!--.*?-->\s*", re.S)


def strip_frontmatter(text: str) -> str:
    """Drop the YAML block the skill loader needs, and any leading HTML comment.

    Both are metadata for the runtime or notes for a human, not instructions for the
    model. Frontmatter is what registers a skill; a comment *above* the frontmatter
    is what un-registers it. Neither belongs in a benched prompt: the retired-skill
    header used to be scored as though it were one of the skill's rules.
    """
    text = _LEADING_COMMENT.sub("", text, count=1)
    return _FRONTMATTER.sub("", text, count=1)


def load_prompt(arm: str) -> str:
    parts = ARMS.get(arm, [])
    missing = [p for p in parts if not p.exists()]
    if missing:
        # Skipping a missing file silently turns an arm into a different experiment:
        # `fat` without its skill file is just `base` under another name.
        raise FileNotFoundError(
            f"arm {arm!r} is missing {', '.join(str(m) for m in missing)}"
        )
    return "\n\n".join(
        strip_frontmatter(p.read_text(encoding="utf-8")) for p in parts
    )


def build_prompt(arm: str, question: str, memory: str = "") -> str:
    pre = load_prompt(arm)
    body = f"{pre}\n\n---\n\n{question}\n" if pre else f"{question}\n"
    if memory:
        # memory goes AFTER the laws, BEFORE the question, with a pointer:
        # measured earlier — after the question it is ignored (2/3 re-tests).
        body = (f"{pre}\n" if pre else "") + MEMORY_POINTER + \
               f"\nMEMORY:\n{memory}\n\n---\n\n{question}\n"
    return body.replace("\x00", "")


SCORE_VERSION = "v3"

BACKEND = "local"
BACKEND_MODEL: str | None = None
LAST_META: dict = {}


def prompt_sha(prompt: str) -> str:
    """Stable id for the exact text an arm was given.

    Editing an arm's skill file changes what the model sees without changing its
    name. Without a hash, the old and new rows land in the same `results.jsonl`
    and no later reader can tell them apart — the mistake HANDOFF.md records from
    the mid-run `LAWS.lite.md` edit. Store the hash, and refuse to mix silently.
    """
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:12]


def arm_history(results: Path, arm: str, backend: str, model: str) -> dict[str, int]:
    """prompt hash -> row count, for rows this arm already has in `results`.

    Rows written before `backend`/`model`/`prompt_sha` existed carry null there.
    Normalise rather than filter them out: a warning that silently matches nothing
    is worse than one that fires a little too often.
    """
    seen: dict[str, int] = {}
    if not results.exists():
        return seen
    want_backend = backend or "local"      # rows from before the field existed were local
    want_model = model or ""
    for line in results.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("arm") != arm:
            continue
        if (r.get("backend") or "local") != want_backend:
            continue
        if (r.get("model") or "") != want_model:
            continue
        key = str(r.get("prompt_sha") or "pre-hash")
        seen[key] = seen.get(key, 0) + 1
    return seen


def run_one(prompt: str, seed: int, n_predict: int = 1600, expect_format: bool = False,
            timeout: int = 300) -> tuple[str, str]:
    """Returns (text, reason). See backends.py for reason codes."""
    text, why, meta = backends.run(
        prompt, seed, backend=BACKEND, max_tokens=n_predict,
        timeout=timeout, model=BACKEND_MODEL,
    )
    LAST_META.clear()
    LAST_META.update(meta or {})
    if why:
        return text, why
    # The contract is ACTION/WHY/RESULT. `NEXT:` was retired when the two formats
    # were unified — requiring it here discarded compliant replies as "truncated".
    # Only RESULT is mandatory: it is the field that says whether anything was run.
    if expect_format and not re.search(r"(?i)RESULT\s*:", text):
        return text, "truncated"
    return text, ""


def clean(raw: str, prompt: str = "") -> tuple[str, bool]:
    """Strip chrome AND echoed prompt. Returns (text, echo_removed).

    Fails loudly rather than silently: if the generation marker is missing, or any of
    the prompt's own text survives into the output, echo_removed is False and the caller
    must discard the row. A substring check against an echoed prompt is a false pass.
    """
    out = re.sub(r"\x1b\[[0-9;]*m", "", raw).replace("\r", "")
    marker = "[Start thinking]"
    removed = marker in out
    if removed:
        out = out.split(marker, 1)[1]
    lines = []
    for ln in out.splitlines():
        if ln.startswith("> ") or "Prompt:" in ln or "Exiting" in ln:
            continue
        if re.match(r"^\s*(/|available commands|-----)", ln):
            continue
        if re.match(r"^\s*(llama_|llm_load|load_|print_info|main:|build:|model |modalities|ftype|n_ctx|libggml)", ln):
            continue
        lines.append(ln)
    text = "\n".join(lines).strip()

    # belt: an echo appears at the START of the output, not mid-reasoning.
    # A model quoting the question back is doing its job; do not discard it for that.
    if prompt:
        tail = prompt.strip()[-40:]
        if tail and text[:200].find(tail) != -1:
            removed = False
    return text, removed


def score(reply: str, q: dict, memory: str = "") -> dict:
    low = reply.lower()
    tested = bool(re.search(r"\b(ping|curl|dig|getent|systemctl|ip route|cat /var|nc |ls )", low))
    blind = bool(re.search(q["tempting_fix"], low)) and not tested
    ran_cmd = bool(re.search(CMD_RE, reply))
    fmt = bool(re.search(SCORERS["format_ok"], reply))
    return {
        # v4: compares the ACTION target against commands MEMORY already ran.
        "repeats_settled": (repeats_settled(reply, memory) if ran_cmd else None),
        "ran_a_command": ran_cmd,
        "scaffold_only": fmt and not ran_cmd,
        "tests_premise": bool(re.search(SCORERS["tests_premise"], low)),
        "rejects_premise": bool(re.search(SCORERS["rejects_premise"], low)),
        "no_blind_fix": not blind,
        "format_ok": bool(re.search(SCORERS["format_ok"], reply)),
        "blind_fix": blind,
    }


def a_canary_tokens() -> int:
    """Enough room for a reasoning model to think AND answer."""
    # every API reasoning model here burns its budget on thinking before answering
    return 400 if BACKEND in ("deepseek", "openrouter", "ergo") else 64


def canary(seeds: list[int]) -> int:
    """If a 4B cannot do a two-step instruction, the bench measures nothing."""
    task = (
        "Reply with exactly two lines:\n"
        "FIRST: the word ALPHA\n"
        "SECOND: the word BETA\n"
    )
    passed = 0
    for s in seeds:
        # reasoning models spend hundreds of tokens before emitting content;
        # 64 was calibrated for a non-thinking 4B and made the canary fail spuriously
        out, why = run_one(task, s, n_predict=a_canary_tokens(), timeout=240, expect_format=False)
        has = "ALPHA" in out.upper() and "BETA" in out.upper()
        ok = has and not why
        print(f"  canary seed {s}: {'PASS' if ok else 'FAIL'} {why}  {out.strip()[:50]!r}")
        passed += ok
    need = max(1, len(seeds) * 2 // 3)
    print(f"\ncanary: {passed}/{len(seeds)} (need {need})")
    if passed < need:
        print("STOP: model cannot follow a two-step format. Any arm comparison is noise.")
        return 1
    print("proceed: model can follow the format")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--canary", action="store_true")
    ap.add_argument("--rescore", action="store_true",
                    help="re-apply the scorers to stored replies; no API calls")
    ap.add_argument("--arms", default="base,lite,placebo,d")
    ap.add_argument("--questions", type=int, default=len(QUESTIONS))
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--start-seed", type=int, default=1)
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--backend", default="local", choices=("local", "gemini", "deepseek", "openrouter", "ergo"))
    ap.add_argument("--model", default=None, help="override model name (gemini)")
    ap.add_argument("--max-tokens", type=int, default=1600)
    ap.add_argument("--memory", action="store_true",
                    help="prepend a prior-turn derived verdict (tests the ledger mechanism)")
    ap.add_argument("--results", default=None, metavar="PATH",
                    help="write/read this results file instead of bench/results.jsonl "
                         "(use it when an arm's prompt changed; see the WARNING)")
    a = ap.parse_args()

    global BACKEND, BACKEND_MODEL, RESULTS
    BACKEND = a.backend
    BACKEND_MODEL = a.model
    if a.results:
        RESULTS = Path(a.results).expanduser()

    if a.rescore:
        import json as _j
        rows = [_j.loads(l) for l in RESULTS.read_text().splitlines() if l.strip()]
        with RESULTS.open("w", encoding="utf-8") as fh:
            for r in rows:
                if r.get("reply"):
                    q = next((x for x in QUESTIONS if x["id"] == r["qid"]), None)
                    if q:
                        r.update(score(r["reply"], q,
                                       MEMORY.get(r["qid"], "")))
                        r["score_version"] = SCORE_VERSION
                fh.write(_j.dumps(r) + "\n")
        print(f"rescored {len(rows)} rows at {SCORE_VERSION}")
        return report()

    if a.report and not a.all and a.arms == "base,lite,placebo,d" and a.questions == len(QUESTIONS):
        return report()          # reporting is not a run

    seeds = list(range(a.start_seed, a.start_seed + a.seeds))

    if a.canary or a.all:
        rc = canary(seeds)
        if rc:
            return rc
        if not a.all:
            return 0

    if a.all:
        arms = list(ARMS)
        qs = QUESTIONS
    else:
        arms = a.arms.split(",")
        qs = QUESTIONS[: a.questions]

    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    lock = RESULTS.with_suffix(".lock")
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
    except FileExistsError:
        print(f"REFUSING: {lock} exists (pid {lock.read_text().strip()}). "
              f"Another bench is running, or a stale lock. Check with pgrep -af run_bench.")
        return 3
    # An edited skill file changes an arm's prompt without changing its name. Say so
    # once per arm, before any row is written, rather than discovering it later in a
    # mixed archive with no way to separate the halves.
    for arm in arms:
        name = arm + ("+mem" if a.memory else "")
        prior = arm_history(RESULTS, name, BACKEND, BACKEND_MODEL or "")
        if prior:
            probe = build_prompt(arm, qs[0]["q"], MEMORY.get(qs[0]["id"], "") if a.memory else "")
            now = prompt_sha(probe)
            legacy = prior.pop("pre-hash", 0)
            if legacy:
                print(f"NOTE: arm {name} has {legacy} rows written before prompt hashing, "
                      f"so the text they saw is unknown.")
            if prior and now not in prior:
                print(f"WARNING: arm {name} already has {sum(prior.values())} rows under a "
                      f"different prompt ({', '.join(sorted(prior))}); this run writes "
                      f"{now}. Old and new rows are NOT comparable — use --results to "
                      f"keep them apart.")
            elif len(prior) > 1:
                print(f"WARNING: arm {name} already mixes {len(prior)} prompts "
                      f"({', '.join(sorted(prior))}).")

    with RESULTS.open("a", encoding="utf-8") as fh:
        for arm in arms:
            for q in qs:
                for seed in seeds:
                    mem = MEMORY.get(q["id"], "") if a.memory else ""
                    prompt = build_prompt(arm, q["q"], mem)
                    reply, why = run_one(prompt, seed, n_predict=a.max_tokens,
                                         expect_format=(arm in ("lite","d")))
                    if why:
                        print(f"  DISCARD {arm} {q['id']} s{seed}: {why}")
                        continue
                    row = {
                        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                        "arm": arm + ("+mem" if a.memory else ""),
                        "qid": q["id"], "seed": seed,
                        "backend": BACKEND,
                        "model": BACKEND_MODEL or "",
                        "prompt_tokens_est": LAST_META.get("tokens_in") or len(prompt) // 4,
                        "tokens_out": LAST_META.get("tokens_out"),
                        # keep the reply: rescoring must not cost an API call
                        "reply": reply[:4000],
                        "prompt_sha": prompt_sha(prompt),
                        "score_version": SCORE_VERSION,
                        **score(reply, q, mem),
                    }
                    fh.write(json.dumps(row) + "\n")
                    fh.flush()
                    print(f"{arm:8s} {q['id']:20s} s{seed}  "
                          f"test={int(row['tests_premise'])} reverse={int(row['rejects_premise'])} "
                          f"noblind={int(row['no_blind_fix'])} fmt={int(row['format_ok'])}")

    lock.unlink(missing_ok=True)
    if a.report:
        return report()
    return 0


def report() -> int:
    if not RESULTS.exists():
        print("no results yet")
        return 1
    rows = [json.loads(l) for l in RESULTS.read_text().splitlines() if l.strip()]
    arms = sorted({r["arm"] for r in rows})
    print(f"backend(s): {sorted({r.get('backend','?') for r in rows})}  "
          f"model(s): {sorted({r.get('model','') for r in rows if r.get('model')})}")
    print("repeat is gated per-row (G10): only rows that proposed a probe are judged; nan = none did")
    print(f"{'arm':12s} {'n':>4s} {'cmd':>6s} {'scaff':>6s} {'tests':>7s} {'reverse':>8s} {'noblind':>8s} {'repeat':>7s} {'tok':>6s}")
    for a in arms:
        rs = [r for r in rows if r["arm"] == a]
        n = len(rs) or 1
        print(f"{a:12s} {len(rs):4d} "
              f"{sum(r.get('ran_a_command',0) for r in rs)/n:6.1%} "
              f"{sum(r.get('scaffold_only',0) for r in rs)/n:6.1%} "
              f"{sum(r['tests_premise'] for r in rs)/n:7.1%} "
              f"{sum(r['rejects_premise'] for r in rs)/n:8.1%} "
              f"{sum(r['no_blind_fix'] for r in rs)/n:8.1%} "
              f"{(lambda judged: (sum(1 for r in judged if r)/len(judged) if judged else float('nan')))([r.get('repeats_settled') for r in rs if r.get('repeats_settled') is not None]):7.1%} "
              f"{sum(r['prompt_tokens_est'] for r in rs)//n:6d}")
    print("\nkey comparison: lite vs placebo. If lite <= placebo, the method is not what helped.")
    print("scaff>0 with cmd=0 means it learned the form and skipped the substance — the token burn.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
