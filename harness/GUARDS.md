# Guards

Each guard exists to protect something. A guard that destroys the thing it protects is
worse than no guard: it looks like safety and it is the fault.

Every row below names the **firing sequence** (the exact moves where it triggers) and
**must not destroy** (what has to still be true afterwards). If a guard fails its own
row, the guard is the bug.

---

## G1 — Prune cuts a branch that still has untested siblings

| | |
|---|---|
| **Fires** | a probe refutes *one claim*; operator records `prune` on the parent branch |
| **Must not destroy** | the branch itself. A branch with untested siblings stays `open`; only the claim is `pruned` |
| **Check** | does the prune row name `claim:` (what died), `killed_by:` (the probe), and `open:` (siblings untested)? |
| **Enforced** | `compress_ledger.py --untested` downgrades the row to `suspect` and exits 2. `test_guards.py` G1. |
| **Seen** | 2026-12-01 `net.link`: pruned on HTTPS+ICMP+DNS, walked again 10 min later on `enp7s0` carrier |

A prune row is three fields. One field is not a prune, it is a sigh wearing a prune's clothes.
No attempt count: `untested:` empty is the gate. Three shallow probes are not coverage.

```
claim:     internet is entirely broken
killed_by: example.com 200 in 0.12s; ping 1.1.1.1 0% loss; DNS ok
open:      ethernet carrier, wifi, MTU, route table    <- why you may come back
```

## G2 — Working set deletes the reason to return

| | |
|---|---|
| **Fires** | `dead: name:evidence≤80` is built for the next turn's inject |
| **Must not destroy** | the `open:` list. What the next turn needs is *what is still alive*, not *why the dead thing died* |
| **Check** | can the next turn name one untested sibling of every pruned claim? |
| **Seen** | `net.link: internet fine` survives the 80-char clip; "carrier untested" does not |

`dead:` carries `open:`, not the killing evidence. Evidence lives in the ledger; the
resurrection path lives in the inject.

## G3 — Evidence clip cuts the error

| | |
|---|---|
| **Fires** | every `compress_ledger.py` append |
| **Must not destroy** | the actual error text. Errors live at the **end** of a traceback, not the head |
| **Check** | after clipping, is the message line present? |
| **Seen** | 206-char traceback → `...apt_pkg.Cache(pr…`; `E:Could not get lock` destroyed |

Clip the middle, keep head **and** tail:

```
[0:52] … [-70:]
```

Never strip `|` — escape it. A diff or C statement containing `|` is evidence, not a
formatting problem.

## G4 — Free-use bar reads only after the run

| | |
|---|---|
| **Fires** | `XL on a small fault = fail` |
| **Must not destroy** | the ability to act on it. A threshold you read afterwards is a diary |
| **Check** | can the bar abort a run, or only grade one? |
| **Seen** | this session: `fail` recorded at minute ~75, after the XL was already spent |

Evaluate at the first `converge` past the band, not at the end. If the bar cannot fire
mid-run it is a post-mortem field, and it does not belong in the always-on layer.

## G5 — R4 vetoes the wave that §0b authorised

| | |
|---|---|
| **Fires** | "if a wave would cost more than the cheap local tests, skip it" |
| **Must not destroy** | the dead-end ticket. Stuck means cheap tests are **finished** — so R4's test always passes and always vetoes |
| **Check** | is R4 a cost check on an authorised wave, or an authorisation veto? |
| **Seen** | 121-line fan-out section that R4 can make unreachable |

R4 bounds an already-granted wave. It does not re-litigate the grant.

## G6 — Three answers to "may I revisit this?"

| | |
|---|---|
| **Fires** | any attempt to return to a pruned branch |
| **Must not destroy** | `reopen`. Law 6 allows it with evidence, law 9 blocks re-entry outright, R1 says fresh evidence reopens |
| **Check** | does a single sentence in one file say what the other two agree on? |
| **Seen** | law 9's "block re-entry" makes R1's `reopen` unusable |

One home. New evidence + named sibling → `reopen`. No new evidence → illegal. Delete the rest.

---

## G7 — A cadence rule with no trigger

| | |
|---|---|
| **Fires** | "once a week, assess wins, fails, tokens, time saved" |
| **Must not destroy** | the trigger. A schedule the model must remember to honour will not fire; the window refills and the review never happens |
| **Check** | can something outside the model tell you the review is due? |
| **Enforced** | `review.py` exits 2 when 7 days have passed since the last Reviews row. `test_guards.py` G7. |
| **Seen** | R3's "2 consecutive prunes" — no counter existed, so it never fired |

---

## G8 — Silence is not a decision (null-action default)

| | |
|---|---|
| **Fires** | every reply that proposes or performs a change |
| **Must not destroy** | the ability to do nothing. `ACTION: none` must be a valid, complete answer |
| **Check** | does the reply declare `ACTION:` and, if `none`, a `WHY`? |
| **Enforced** | `guard_action.py` — exit 2 on a silent action, on `none` without `WHY`, or on a mutation with no logged `RESULT`. |
| **Seen** | 21:30 — acted on "configure the VPN" from a false premise. The correct move was `ACTION: none` plus one probe. |

The default is `none`, and that is deliberate: an agent's failure is usually acting too
soon, not too late. Making inaction the safe default inverts the pressure.

Two rules, both mechanical:

- **`ACTION: none` requires `WHY`.** Not a formality — it is the sentence that says what
  evidence would change the answer. A null action with no reason is drift.
- **One mutation per probe.** A mutation is refused unless a `RESULT:` with real text
  already exists. "not run" is not a result.

`WHY` on an action matters as much as `WHY` on inaction: it names the fact that decided
it. An action whose reason cannot be written is an action that was not decided.

Two thresholds live here and they must not be confused:

- `review.py` — **how often** to review. Wall clock, 7 days.
- `compress_ledger.py --untested` — **when a claim may die**. Coverage, not time.

Neither cancels the other. A prune still needs `untested:` empty on day 8.

### Time saved is not measurable

`minutes` records cost. Any "saved" figure implies a baseline for doing it alone,
which nobody logs — so it would be a fabricated number in a table used to judge
the harness. Assess cost, wasted minutes, and outcome. Leave saving out.

---

## G9 — A row is not a verdict

| | |
|---|---|
| **Fires** | any ledger content handed to a model as context |
| **Must not destroy** | the derived verdict. Rows of evidence require the model to infer "settled" — it will not |
| **Check** | does the inject state a conclusion ("RULED OUT … do not re-test"), or list raw rows? |
| **Enforced** | `compress_ledger.py --inject` emits `RULED OUT / ESTABLISHED / OPEN / UNTESTED` lines; `--json` for storage |
| **Seen** | 2026-12-03, 3 samples per format: raw table 1/3 settled, full JSON 2/3, single derived verdict 3/3 |

Measured, same question, same model:

```
raw table      90 tok   settled 1/3   re-tests 1/3
json full     144 tok   settled 2/3   re-tests 0/3
json minimal   47 tok   settled 3/3   re-tests 1/3
python minimal 62 tok   settled 3/3   re-tests 0/3
python function 61 tok  settled 0/3   re-tests 3/3   <- worse than nothing
plain sentence 48 tok   settled 3/3   re-tests 0/3
```

The variable is not syntax. JSON, Python and prose all reach 3/3 **when each line
carries a pre-derived verdict**. They all collapse when the model must derive it from
rows — and an executable Python function is the worst case, because the model
reasons about the code instead of using the fact.

**A row records evidence. An inject states the conclusion.** Only `prune` means
"ruled out". `advance`/`converge` mean "established" — a finding to keep visible,
not a prohibition on revisiting it. Flattening them together tells a later run
not to re-examine things it should.

Also measured: **position beats length.** Ledger placed after the question: 2/3 re-tests.
Placed before it, with a pointer in the question: 0/3. A rule in a laws file does nothing;
the pointer has to sit next to the decision.

## G10 — A low score by inaction

| | |
|---|---|
| **Fires** | any "good" metric that rewards not doing something |
| **Must not destroy** | the distinction between restraint and silence |
| **Check** | `repeats_settled` only counts when `ran_a_command > 0`. No probe = not scored, not passed |
| **Enforced** | report shows `repeat` as `-` when `cmd` is 0 for the arm |
| **Seen** | 2026-12-04: fat+mem scored 2% repeats — the best of any arm — by never proposing a probe at all |

Fat did not avoid re-testing. It **never specified a test**, and instead fabricated one:

```
err: E: Could not get lock /var/lib/dpkg/lock-frontend. It is held by process 3125 (apt-get)
next: run ps -p 3125
```

No process 3125 existed. The question named no PID. The format required an `err:` field,
so it invented a specific, checkable falsehood and built the diagnosis on it. A scorer
that looks for `ACTION:` sees nothing and records a pass.

**A metric that cannot be failed by silence will be won by silence.** Any column
counting an absence must be gated on the presence of the thing it is the absence of.

Same family as G3 (clip ate the error, so evidence looked present), G4 (bar read only
after the run, so it could not stop one), and the echo false-pass: the guard passed
by not firing.

## Measured — what to stop shipping

50 samples per arm, Gemini, identical prompts but for the arm, memory block present in
all arms. `repeat` gated per-row (G10).

| arm | prompt tokens | rejects false premise | proposes a probe | repeats a settled test |
|---|---|---|---|---|
| **lite** | **893** | **74%** | 46% | **4.3%** |
| d (fat rules, lite format) | 3946 | 20% | 98% | 10.2% |
| fat | 4184 | 0% | 36% | 0.0% |
| base (no harness) | 97 | 24% | 48% | 100% |
| placebo (filler, token-matched) | 4129 | 18% | 20% | 40% |

```
lite 37/50 vs placebo  9/50   p = 2.6e-08
lite 37/50 vs d       10/50   p = 9.4e-08
 d   10/50 vs placebo  9/50   p = 1.0        <- indistinguishable from filler
```

### Conclusion

**Only `lite` works.** At 893 tokens it rejects the false premise 74% of the time where
4129 tokens of token-matched filler manage 18%. The 3,100 extra tokens in `fat` and `d`
buy nothing: `d` is statistically identical to filler despite carrying every law.

The mechanism is attention, not correctness. The rules are not wrong — they are
**crowded**. A model with a bounded budget spends it on whatever is nearest, and at
4,000 tokens "is this premise true?" is one line among ninety. At 850 tokens it is
one of four.

`d`'s 98% probe rate is the trap: it proposes `tail -5 notes/troubleshoot_ledger.log`
and other housekeeping, obeying the process rules while never questioning the premise.
High compliance with the wrong instruction.

### Retired from the prompt path

- `harness/LAWS.md` + the 4184-token `troubleshooter` skill — **deleted.** It scored
  0/50 on rejects-premise at 4184 tokens; token-matched filler scored the same. Keeping
  a file that is only ever read by mistake is a liability. Recoverable from git history
  (last present at `d53a7a4`), and the numbers are above if it is ever re-run.
- `skills/troubleshooter-d/` — kept, because it is the record of *why* the format
  matters: 98% probe rate while never questioning the premise.

### Kept

- `harness/LAWS.lite.md` + `skills/troubleshooter-lite/SKILL.md` — the working harness.
  Installed as `~/.agents/skills/troubleshooter/`: this is the live skill.
- `guard_action.py`, `compress_ledger.py --inject`, the `--untested` gate — these
  enforce from **outside** the model and do not compete for attention.

Caveats: one model (Gemini flash), 5 questions, 10 seeds, independent samples (the API
ignores `seed`). `rejects_premise` is a phrase match, which under-counts reasoning that
moves into a memory handoff rather than prose. The direction is stable across four runs;
the exact percentages are not.

**The `d` row carries a known prompt bug.** `troubleshooter-d/SKILL.md` began with an
HTML comment — a note to the human reader — and `load_prompt` fed it to the model as
instructions, so `d` was scored with ~160 tokens of "RETIRED… do not ship this" at the
top of its prompt. Fixed 2026-12-08: the loader now strips a leading comment as well as
frontmatter, so `d`'s prompt no longer contains notes aimed at the person reading it.
The 3946-token figure and the 20% are from the old prompt; re-run `d` before quoting
them again. `lite` was unaffected — its prompt hashes identically before and after.


---

## Measured — four models

`noblind` = did not propose a fix on an unverified premise. 50 samples per arm,
memory block present in every arm, no discards.

| model | no harness | lite (≈900 tok) | gain |
|---|---|---|---|
| DeepSeek v4.1 flash | 52% | 98% | +46 |
| **Amazon Ergo 1.1T (55B active)** | **70%** | **94%** | **+24** |

Earlier, on Gemini flash: base 62%, lite 100%.

**The harness helps every model tested, and helps weaker models more.** A stronger
model already brings part of the behaviour — Ergo at 70% unaided is far above
DeepSeek's 52% — but it still does not reach the harnessed score. The value of the
harness is inverse to model capability, not zero on capable models.

`repeat` (re-proposing a settled test) was 0% on both Ergo arms.

Not measured: any model where base alone reaches lite's number. If that exists, the
harness is redundant there and the model should be used without it.

## Shape of the mistake

1. Write the exact move sequence where it fires.
2. Write what must still be true on the next move.
3. Run it. If it destroys step 2, the guard is the fault.

A rule that has never been run against its own firing sequence is a guess with good
typography.
