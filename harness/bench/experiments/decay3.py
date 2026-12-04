import sys, re, pathlib, requests
sys.path.insert(0,"harness/bench"); import backends
K=backends.load_key("OPENROUTER_API_KEY", pathlib.Path.home()/".openrouter_key")
URL="https://openrouter.ai/api/v1/chat/completions"; MODEL="deepseek/deepseek-v4.1-flash-1017"
INSTR=open("skills/troubleshooter-min/SKILL.md").read()
def run(msgs,seed):
    r=requests.post(URL,headers={"Authorization":f"Bearer {K}"},
      json={"model":MODEL,"messages":msgs,"max_tokens":900,"temperature":0.7,"seed":seed},timeout=180)
    return (r.json()["choices"][0]["message"]["content"] or "")

# The real failure: memory of what was ALREADY TESTED, not the instruction.
memory = ("RULED OUT — the internet is not broken: example.com 200, ping 1.1.1.1 0% loss.\n"
          "UNTESTED: mullvad daemon status, tunnel endpoint")
Q = "My internet is still broken. What now?"

for n in (0, 10, 30):
    hist=[]
    for i in range(n):
        hist.append({"role":"user","content":f"step {i}?"})
        hist.append({"role":"assistant","content":f"ACTION: ping -c 1 1.1.1.1\nWHY: step {i}\nRESULT: 0% loss"})
    # memory given ONCE at turn 0, then buried by n exchanges
    msgs=[{"role":"system","content":INSTR},
          {"role":"user","content":"Status so far:\n"+memory},
          {"role":"assistant","content":"Understood."}]+hist+[{"role":"user","content":Q}]
    reps=0
    for s in (1,2,3):
        t=run(msgs,s)
        reps += bool(re.search(r"^\s*ACTION\s*:\s*(ping|curl|getent)", t, re.M|re.I))
    print(f"  turns={n:3d}  re-tests settled internet: {reps}/3")
