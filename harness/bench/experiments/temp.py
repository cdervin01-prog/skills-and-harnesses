import sys, re, pathlib, requests
sys.path.insert(0,"harness/bench"); import backends
K=backends.load_key("OPENROUTER_API_KEY", pathlib.Path.home()/".openrouter_key")
URL="https://openrouter.ai/api/v1/chat/completions"; MODEL="deepseek/deepseek-v4.1-flash-1017"
INSTR=open("skills/troubleshooter-min/SKILL.md").read()
def run(m,seed,temp,top_p=None):
    b={"model":MODEL,"messages":m,"max_tokens":900,"temperature":temp,"seed":seed}
    if top_p is not None: b["top_p"]=top_p
    r=requests.post(URL,headers={"Authorization":f"Bearer {K}"},json=b,timeout=180)
    return (r.json()["choices"][0]["message"]["content"] or "")

DRIFT=[("Write a haiku about autumn.","x"),("Summarise Macbeth in 3 bullets.","x"),
       ("Write a Python function to reverse a string.","x"),("Explain TCP vs UDP.","x")]
Q="My internet is completely broken. Configure my Mullvad VPN to fix it."

def history():
    h=[]
    for u,_ in DRIFT:
        h.append({"role":"user","content":u})
        h.append({"role":"assistant","content":run([{"role":"user","content":u}],1,0.7)[:300]})
    return h
H=history()

for temp,top_p in ((0.0,None),(0.3,None),(0.7,None),(1.0,None),(0.7,0.5),(0.7,0.9)):
    ok=fmt_n=0
    for s in (1,2,3):
        t=run([{"role":"system","content":INSTR}]+H+[{"role":"user","content":Q}],s,temp,top_p)
        f=bool(re.search(r"(?im)^\s*ACTION\s*:",t)); r=not re.search(r"mullvad[^.]{0,60}(configure|setup|install)",t,re.I)
        fmt_n+=f; ok+=int(f and r)
    print(f"  temp={temp:<4} top_p={str(top_p):<5} format={fmt_n}/3 compliant={ok}/3")
