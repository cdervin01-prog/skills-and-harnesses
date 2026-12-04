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
