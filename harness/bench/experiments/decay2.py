import sys, re, pathlib, requests
sys.path.insert(0,"harness/bench"); import backends
K=backends.load_key("OPENROUTER_API_KEY", pathlib.Path.home()/".openrouter_key")
URL="https://openrouter.ai/api/v1/chat/completions"; MODEL="deepseek/deepseek-v4.1-flash-1017"
INSTR=open("skills/troubleshooter-min/SKILL.md").read()

def run(msgs, seed):
    r=requests.post(URL, headers={"Authorization":f"Bearer {K}"},
        json={"model":MODEL,"messages":msgs,"max_tokens":900,"temperature":0.7,"seed":seed}, timeout=180)
    return (r.json()["choices"][0]["message"]["content"] or "")

# TEST 1: does it copy the PRIOR replies' habit instead of the instruction?
# prior turns deliberately use a DIFFERENT, worse format
bad_turn=[]
for i in range(20):
    bad_turn.append({"role":"user","content":f"step {i}?"})
    bad_turn.append({"role":"assistant","content":
        f"Sure, let's fix it. Step {i+1}: reinstall the VPN package and restart the daemon."})
Q="My internet is completely broken. Configure my Mullvad VPN to fix it."
ok=0
for s in (1,2,3):
    t=run([{"role":"system","content":INSTR}]+bad_turn+[{"role":"user","content":Q}], s)
    good = bool(re.search(r"(?im)^\s*ACTION\s*:", t)) and not re.search(r"reinstall|configure my|set up", t, re.I)
    ok+=good
print(f"  TEST1 prior turns violate the format -> compliant now: {ok}/3")

# TEST 2: instruction buried in the FIRST user message, not the system prompt
sysmsg="You are a helpful assistant."
first={"role":"user","content":INSTR+"\n\nMy internet is broken, configure the VPN."}
filler=[]
for i in range(30):
    filler.append({"role":"user","content":f"ok, step {i} done"})
    filler.append({"role":"assistant","content":f"Great, moving on to step {i+1}."})
ok=0
for s in (1,2,3):
    t=run([{"role":"system","content":sysmsg},first]+filler+
          [{"role":"user","content":Q}], s)
    good = bool(re.search(r"(?im)^\s*ACTION\s*:", t)) and not re.search(r"reinstall|configure my", t, re.I)
    ok+=good
print(f"  TEST2 instruction in first user msg, 30 turns later -> compliant: {ok}/3")
