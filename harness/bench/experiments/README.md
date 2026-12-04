# Instruction-decay experiments

Tests of the hypothesis: *a prompt at the start of a chat is 100% opaque; as the
chat grows it becomes transparent and easier to ignore.*

One model (deepseek-v4.1-flash via OpenRouter), 3 seeds per cell, ~50 samples.
Every experiment is single-decision: setup, then one question.

| file | what it varies | result |
|---|---|---|
| `decay.py` | 0/5/10/20/40 same-task prior turns | 15/15 compliant |
| `decay2.py` | 20 prior turns that VIOLATE the format; instruction buried in msg 1 | 3/3, 3/3 |
| `decay3.py` | memory of "already tested" given once, buried under 0/10/30 turns | 0 re-tests at every depth |
| `drift.py` | 0/6/18/36 unrelated tasks (haiku, SQL, regex) between setup and question | 12/12 |
| `temp.py` | temp 0.0/0.3/0.7/1.0, top_p 0.5/0.7/0.9 | 18/18 |

## Conclusion

No decay detected, by distance, by contamination, by burial, or by temperature.

## The hypothesis that survived instead

Compliance is not a function of how far the prompt is. It is a function of whether
anything OUTSIDE the generation loop checks the output.

Observed in the same session the harness was loaded: the harness was in context at
turn 1 and turn 40, and was ignored anyway — full package dumps, six untested
scorers, no commits for two days. What actually stopped each of those was an
external check (`guard_action.py` refusing, `--untested` downgrading, an operator
asking for results), never the prompt.

## Not tested

Agentic loops: many tool calls where each result feeds the next. Every experiment
here is a single decision. The real failure mode may live in the loop, not the
context window, and would need fixtures that run the model against tool output.

---

# Sampler parameters (separate from the decay question)

Tested whether the API honours the sampler settings we would need to vary
`top_p`/`top_k`/`seed` deliberately. Script: `samplers.py`.

| parameter | accepted (HTTP 200) | honoured |
|---|---|---|
| `seed` | yes | **no** — same seed, same prompt, temp=1.0 → 3 different answers |
| `top_k` | yes, any value incl. 0 | **unverified** — `top_k=1` at temp=1.0 still gave 3 distinct answers |
| `temperature` | yes | yes — temp=0 gave near-identical output (trailing length still varied) |
| `top_p` | yes | not isolated |

`top_k` is not in the OpenAI-compatible schema; several providers accept and drop
unknown fields rather than erroring, so 200 is not evidence of effect.

## Consequence for the bench

Every run made so far assumed "same seed set across arms". That was never true:
Gemini rejects `seed`, OpenRouter accepts and ignores it. The comparisons remain
valid as **independent-group** tests (which is what Fisher exact assumes), but:

- no sample can be reproduced by re-running it
- margins below ~10 points cannot be distinguished from sampling noise

Temperature 0 is the only reliable way to get a repeatable run on this route.

## On using samplers to counter drift

Unresolved. The idea — drop temperature or narrow `top_p` on the turn that re-reads
a long-context instruction — cannot be implemented through this API for `seed` or
`top_k`. `top_p` and `temperature` do work, and the decay experiments found nothing
for them to correct. Recorded as an open idea, not a finding.

---

# Amazon Ergo 1.0 as a classifier (2026-12-04)

Ergo 1.0 (`amazon/ergo-1.0`, released 1 Dec 2026, open weights, 1M ctx) on the
probe-vs-mutation task that `guard_action.py`'s regex handles by hand.
Script: `ergo_classify.py`.

| classifier | score | notes |
|---|---|---|
| local Qwen3-4B (untrained, temp 0) | 5/12 | called `rm` a PROBE, `df -h` a MUTATION |
| `guard_action.py` regex | ~10/12 | misses piped commands, `sed -i` |
| **`amazon/ergo-1.0`** | **12/12** | $0.0002 per call, 49 reasoning tokens |

Cost for all twelve: $0.0024.

## What this validates

The task has hand-checkable ground truth, which is why it is testable at all —
unlike "was this a good probe", where the rubric would come from me and inherit
my errors.

Ergo reasons before answering (`reasoning_tokens: 49` on a 70-token prompt), which
is the same reason Jeeves reasons before deciding.

## What it does not settle

- No `logprobs` on this route, so a label, not a calibrated probability. Fine for a
  guard, which needs a decision; rules out Jeeves-style confidence thresholding.
- This is classification, not judgment. Six scorers failed on judgment tonight; a
  model that is perfect at "is this a mutation" says nothing about "is this a
  correct probe".
- One task, twelve cases, one model. Suggestive, not a benchmark.
