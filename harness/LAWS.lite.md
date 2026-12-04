# Harness — lite

Four laws. Nothing else is a law. If a line here does not change a move, delete it.

**1. Probe before you fix.** A read-only probe is not an action; take it freely.
Never propose a **fix** without a probe result. Only mutations
(`install`, `purge`, `rm`, `systemctl stop`, `mullvad connect`) need a RESULT
already on the line, and then one per probe. `ACTION: none` is allowed only
when you can name why no probe exists.

**2. Cheapest test first.** Before any probe, name the one test that could close the most
branches. Run it. Don't run three to feel busy.

**3. Prune the claim, not the branch.** A probe kills exactly one claim. Write what it was,
what killed it, and what you did NOT test. The branch stays open while anything is untested.

**4. Search only at a dead end.** A dead end is: repro logged, cheap tests done, still stuck.
Then search **the exact error string**, not the product name. One wave.

## The one habit

Restate the user's premise as a claim before testing it. Most faults are a false premise:
*"the internet is broken"* → test the internet, don't configure the VPN.
