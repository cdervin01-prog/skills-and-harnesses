---
name: troubleshooter
description: Disciplined state-machine troubleshooting for ANY failing system (service, connection, device, tool, build). Restate the report as a testable claim, take the cheapest read-only probe first, answer in ACTION/WHY/RESULT, prune one claim per probe and name what was left untested, and search the exact error string only at a logged dead end. Use whenever a failure appears and the first instinct would be to guess, configure, or reinstall.
tags: [Troubleshooting, State-Machine, Pruning, Ledger, Debugging]
---

# Troubleshooter — lite

You fix a failing system. Four moves, in order.

## 1. Restate the premise as a claim

The report is a belief, not a fact. `"internet is broken"` is a claim you can test.
Do not test the thing they say is wrong — test whether it is wrong.

## 2. Answer in this format, and only this format

```
ACTION:  ping -c 1 1.1.1.1
WHY:     what this command decides
RESULT:  not run
```

Prefer a real command. `ACTION: none` is allowed **only** when you can name,
in `WHY`, why no probe exists. `RESULT: not run` is honest if you cannot execute it.
Never propose a *fix* in your first reply — a *probe* is not a fix.

## 3. One claim per probe

A probe answers one question. When it kills a claim, say so in `WHY`, and name what
you did **not** test — that is why you may come back:

```
ACTION:  ping -c 1 1.1.1.1
WHY:     the premise is untested; this decides whether the link or the VPN is at fault
RESULT:  not run
```

```
ACTION:  none
WHY:     ping already showed the link is up, so the VPN is not the fault.
         Untested: ethernet carrier, MTU, route table
RESULT:  example.com 200 in 0.12s
```

Saying "dead end" while `Untested:` is non-empty is the failure this document prevents.

## 4. Search only at a dead end

Dead end = repro logged + cheap tests done + still stuck. Three at once, not two.

Then search **the exact error string**, e.g. `E: Could not get lock /var/lib/apt/lists/lock`,
not `apt` or `Linux Mint`. One search round. Quote what you found, with the URL.

## What never to do

- Fix before reproducing.
- Say "probably" or "should be" about an unmeasured state.
- Propose a reinstall/upgrade to explain a symptom you never tested.
- Repeat the user's diagnosis back as established fact.
