import sys, pathlib, requests
sys.path.insert(0,"harness/bench"); import backends
K=backends.load_key("OPENROUTER_API_KEY", pathlib.Path.home()/".openrouter_key")
URL="https://openrouter.ai/api/v1/chat/completions"; MODEL="deepseek/deepseek-v4.1-flash-1017"

# If top_k is honoured, top_k=1 must equal temp=0 determinism: same seed -> identical text.
# If it is silently dropped, temp=1.0 + top_k=1 will still vary across seeds.
P="Write one creative sentence about a fox. Be original."
def run(seed, temp, top_k=None):
    b={"model":MODEL,"messages":[{"role":"user","content":P}],"max_tokens":80,
       "temperature":temp,"seed":seed}
    if top_k is not None: b["top_k"]=top_k
    r=requests.post(URL,headers={"Authorization":f"Bearer {K}"},json=b,timeout=120)
    return (r.json()["choices"][0]["message"]["content"] or "").strip()

print("  control (temp=1.0, no top_k):")
outs=[run(s,1.0) for s in (1,2,3)]
for o in outs: print(f"    {o[:60]}")
print(f"    distinct: {len(set(outs))}/3\n")

print("  temp=1.0 + top_k=1 (should collapse to ONE answer if honoured):")
outs=[run(s,1.0,1) for s in (1,2,3)]
for o in outs: print(f"    {o[:60]}")
print(f"    distinct: {len(set(outs))}/3")
