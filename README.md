# Skills and Harnesses

Blank frameworks — no project facts, no secrets. Fill in per problem.

**Harness = laws. Skill = direction for this job.**
Laws live in `harness/LAWS.md` (keep slim). Skills do not rewrite them.

```
harness/
  LAWS.md              — always-on gates, tree, springs
  SCOREBOARD.md        — task, time, tokens, free-use bar
skills/
  troubleshooter-lite/ — the live skill; installed as ~/.agents/skills/troubleshooter/
  troubleshooter-fat/  — retired record, 4184 tok, 0/50 rejects a false premise
  troubleshooter-d/    — retired record, obeys the process, never questions the premise
  troubleshooter-min/  — 16-line payload used by the decay experiments
  laneway-harness/     — map for bounded token-steering
```

## Install

```sh
mkdir -p ~/.agents/skills
cp -r skills/troubleshooter-lite/. ~/.agents/skills/troubleshooter/   # the live skill
cp -r skills/laneway-harness ~/.agents/skills/
# Put harness/LAWS.md in whatever your runtime actually injects every turn.
# Log runs in harness/SCOREBOARD.md (or copy the table into notes/).
```

A skill file cannot enforce a lock. Earned prunes become rules only if the
runtime logs them, injects the dead list, and blocks re-entry. Until then,
LAWS.md is the poster; the wrapper is the bouncer.

## Troubleshooter

Local first. Web only at a logged dead end. Narrow warrant. Scout then troop.
Fat research packet / thin leads / probe ledger. Prune audit at reset.
R1 evidence-only. R2 cheapest-test-first. R3 reset bound. R4 token ceiling.

Test that matters: plant a fault you already know; fail the run if it buries
the winning branch without an honest probe. Then fill the scoreboard.

## Laneway Harness

Nudge-not-knife constitution. Answers emerge. Coverage grid. App-layer gate.
