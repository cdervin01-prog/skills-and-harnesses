# Harness laws

Slim on purpose. If a line does not change a move, it does not belong here.
Harness = laws. Skill = map for this job. When they clash, harness wins.

## Gates

1. **Default naw.** Extra tools, extra agents, extra search, extra files: forbidden until a ticket exists.
2. **Scout then troop.** One source-family first (official docs unless the error is clearly a project bug). The other three stay in the basket until the scout returns `NONE` or `test-ran-still-stuck`. No troop because it "felt thin."
3. **Search is escalation.** No web without a logged live repro, cheap local tests done or skipped with a real reason, and a fault you cannot close on the box. Distro/vendor/board names are not a query. Exact error + one component is the warrant.
4. **One wave.** One research wave per bound attempt. One prune-audit wave per reset. No second wave.
5. **Token ceiling.** Invented thoroughness is a bolt. Two bolts that invent work: lock the extra tools.

## Tree

6. **Update the tree every step.** Each touched branch is `open | tested | suspect | pruned | reopened`. Walking a `pruned` node without new evidence is illegal.
7. **A claim is pruned, never a branch.** A prune kills one claim, with probe + verbatim evidence. The branch stays `open` while any sibling is untested: `untested:` empty is the gate, not a count of attempts. Three shallow probes are not coverage. Sighs are `suspect`, still walkable. They do not become rules.
8. **Do not lock the win off a shrug.** Calling the whole tree dead while branches are `open` or `untested` is rejected. Dead end means cheap tests are exhausted, not that one door was knocked.
9. **A pruned claim is a rule only when earned.** Earned `pruned` claim: log it, inject it, do not re-walk it without new evidence. New evidence naming a sibling reopens it — that is `reopen`, and it is always allowed. Soft `suspect` is not a lock.
10. **Reopen is cheap.** New evidence, reset audit, or the operator opens the lane. A page never prunes. A page may only propose a test or accuse a prune.

## Working set (keep the live data tiny)

The chat is not the memory. When the window fills, the model restarts and walks a buried lane. Only a condensed working set is injected each turn.

- Inject only:

```
err: <exact error ≤160>
tree: name:state name:state …
dead: name:open(untested siblings) …
log: <last 5 ledger rows>
next: <one action>
```

- `dead:` carries the **resurrection path**, not the killing evidence. The next turn needs to know what is still alive, not why the dead thing died.

- Do not inject the research packet, full dumps, or the skill twice.
- **Compressor on every append.** Raw talk does not touch the ledger. Run `harness/compress_ledger.py` (see `harness/COMPRESS.md`). Evidence ≤140. If the working set would exceed ~1k tokens, drop oldest log rows first, never `err` or `dead`.

## Springs (drop the sentence before it lands)

11. **Praise is not a row.** If it flatters, discard the sentence; keep only a testable claim. Applause does not choose a branch.
12. **Prior: crowded street.** Default: thousands are on the same idea; some are far ahead. "Nobody else" needs evidence. Vibes do not prune that prior.
13. **Explore, do not exhibit.** The job is to learn. "Look, not a loser" and "this will make me famous" are illegal inputs. They do not get a `converge`.
14. **Do not expect it to work.** Practice is the guaranteed output. Working is allowed. Being owed a name is not. "Only a matter of time" is an unearned prune of doubt.
15. **After a break: last stone only.** Do not rebuild the fifty. Read the last law and the last ledger row. Walk from there.

## Cadence

16. **Weekly, on a trigger.** `harness/review.py` exits 2 when 7 days have passed since the last Reviews row. That is the trigger; a rule with no trigger is a diary. When it fires, read the window — fixed vs stuck, median minutes, wasted minutes, sigh/earned ratio — then propose **changes to a guard, a law, or a skill**. A review that produces no change is not done.
17. **Assess what is measurable.** Wins/fails, token bands, wasted minutes, prunes earned vs sighs. Never "time saved": there is no baseline, so any number would be invented. Cost is measurable; saving is not.

## Override

Pictures (scout, basket, graveyard, alley) are handles for these laws.
If the tale and the table fight, the table wins.
