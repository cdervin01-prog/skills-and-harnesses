# HANDOFF — harness, updated 2026-12-04

**The question is answered.** Lite works. Fat and D do not. Numbers below.

## Verdict

50 samples per arm, Gemini flash, 5 false-premise questions, memory block in all arms.

| arm | tokens | rejects premise | probe | repeat | |
|---|---|---|---|---|---|
| **lite** | **893** | **74%** | 46% | 4.3% | **keep** |
| d (fat rules + lite format) | 3946 | 20% | 98% | 10.2% | retire |
| fat | 4184 | 0% | 36% | 0.0% | retire |
| base (no harness) | 97 | 24% | 48% | 100% | control |
| placebo (matched filler) | 4129 | 18% | 20% | 40% | control |

```
lite vs placebo  p = 2.6e-08
lite vs d        p = 9.4e-08
d    vs placebo  p = 1.0        <- D == filler
```

`d` scores 98% on "proposes a command" by proposing `tail -5 notes/troubleshoot_ledger.log`
rather than a diagnostic. It obeys the process and never questions the premise. That is
the expensive failure mode, and it is invisible to a probe-rate metric.

`troubleshooter/` was deleted on 2026-12-08 for token cost; recoverable at `d53a7a4`.

Full write-up: `harness/GUARDS.md` § "Measured — what to stop shipping".

## What to ship

- `harness/LAWS.lite.md` + `skills/troubleshooter-lite/SKILL.md` — 893 tokens, works.
- `guard_action.py` — null-action default, refuses silent action / `none` without WHY /
  mutation without logged RESULT.
- `compress_ledger.py --inject` — emits `RULED OUT / ESTABLISHED / OPEN / UNTESTED`.
  `--json` for storage. `--untested` blocks a prune with live siblings.

Do **not** ship `LAWS.md` + `troubleshooter/SKILL.md` to a model as instructions. Keep
them as documentation, or for a large model where attention is not the constraint.

## Method findings worth keeping

1. **A fact in context is not a decision procedure.** `base+mem` gets the verdict handed
   to it and still re-tests 100% of the time. The memory is worthless without an answer
   contract to attach it to.
2. **The model will not infer state from evidence.** Raw table 1/3 settled, full JSON
   2/3, single derived verdict 3/3. Python function 0/3 — worse than nothing.
3. **Position beats length.** Ledger after the question: 2/3 re-tests. Before it with a
   pointer: 0/3. A rule in a laws file does nothing; the pointer must sit by the decision.
4. **Formats invite fabrication.** Fat's `err:/tree:/log:/` invented a PID 3125 and logged
   the false premise as an `advance`. D inherited none of that but buried the one question
   that mattered.
5. **Metrics can be won by silence** (G10). Gate any "absence" score on the presence of
   the thing it is the absence of.

## Bugs found in my own measurement code (all fixed)

double-start (8 dup keys) · echo false-pass · quote rejected as echo · truncation demanded
of a format-free canary · `startswith((""))` refusing everything · `--report` running 40
inferences · placeholder text copied verbatim · per-arm gate instead of per-row.

Pattern: **every guard failed by being invisible when it failed.** Any new guard needs a
test where it must say NO.

## Repo state

Branch `guards`, uncommitted. `results*.jsonl` archives: 60 no-mem, 200 mem-v1,
250 mem-v2, 22 local-4b. Test suite: 25 assertions, all pass.

## Open

- Run the same comparison on a **large model** (GPT-class) to test whether the fat content
  pays off when attention is not scarce. That is the one hypothesis the data cannot settle.
- `rejects_premise` is a phrase match and under-counts reasoning that moves into the
  memory handoff. Needs a behavioural scorer before the 74% is quoted externally.
- Unrelated to harness: `enp7s0` carrier=0 (usb0 tether), `sudo mullvad anti-censorship
  set mode auto` not run.
