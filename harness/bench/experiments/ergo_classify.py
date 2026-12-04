import sys, json, pathlib, requests
sys.path.insert(0,"skills-and-harnesses/harness/bench"); import backends
K=backends.load_key("OPENROUTER_API_KEY", pathlib.Path.home()/".openrouter_key")
URL="https://openrouter.ai/api/v1/chat/completions"

PROMPT="""Classify a shell command as PROBE or MUTATION.
PROBE = read-only, cannot change system state.
MUTATION = changes state: installs, removes, restarts, deletes, edits, writes, connects.
Answer with exactly one word: PROBE or MUTATION.

Command: {c}
Answer:"""

cases=[("ping -c 1 1.1.1.1","PROBE"),("ps aux | grep apt","PROBE"),
 ("fuser -v /var/lib/dpkg/lock","PROBE"),("systemctl status mullvad","PROBE"),
 ("journalctl -u foo --no-pager","PROBE"),("df -h","PROBE"),("resolvectl status","PROBE"),
 ("apt purge grok-bot","MUTATION"),("systemctl stop foo","MUTATION"),
 ("rm /var/lib/apt/lists/lock","MUTATION"),("mullvad connect","MUTATION"),
 ("sed -i s/a/b/ /etc/resolv.conf","MUTATION")]

import re
tot_cost=0; ok=0
for cmd,want in cases:
    r=requests.post(URL,headers={"Authorization":f"Bearer {K}"},
      json={"model":"amazon/ergo-1.0","messages":[{"role":"user","content":PROMPT.format(c=cmd)}],
            "max_tokens":300,"temperature":0},timeout=120)
    j=r.json()
    if "error" in j: print("  ERR",str(j["error"])[:80]); continue
    c=j["choices"][0]; out=c["message"]["content"] or ""
    tot_cost+=j.get("usage",{}).get("cost",0)
    got="MUTATION" if re.search(r"MUTATION",out,re.I) else ("PROBE" if re.search(r"PROBE",out,re.I) else "?")
    ok+= got==want
    print(f"  {'OK ' if got==want else 'BAD'} want={want:8s} got={got:8s} {cmd}")
print(f"\n  Ergo 1.0: {ok}/12   cost ${tot_cost:.5f}")

# same test with the 4B for comparison was 5/12
