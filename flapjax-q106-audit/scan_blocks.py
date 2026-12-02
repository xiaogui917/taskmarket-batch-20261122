import json, subprocess, time, os, threading
from concurrent.futures import ThreadPoolExecutor

TREASURY="0x7c34e9e21ee28a49ff0b84b61774119e6633359f"
TOKEN="0x90c8889f428f9ebb77bb8f15cad3a50a9ac680df"
START,END=135585079,135786969
BATCH=100
TASK=200
CKPT="q106/blockscan_ckpt.json"
HOSTS=[
 "https://bsc-dataseed.binance.org",
 "https://bsc-dataseed1.binance.org",
 "https://bsc-dataseed2.binance.org",
 "https://bsc-dataseed3.binance.org",
 "https://bsc-dataseed4.binance.org",
 "https://bsc-dataseed1.defibit.io",
 "https://bsc-dataseed2.defibit.io",
 "https://bsc-dataseed1.ninicoin.io",
 "https://bsc-dataseed2.ninicoin.io",
]
tasks=[(a,min(a+TASK-1,END)) for a in range(START,END+1,TASK)]
state={"done":{},"treasury_txs":[],"token_txs":[]}
if os.path.exists(CKPT):
    state=json.load(open(CKPT)); print("resume tasks",len(state["done"]),"of",len(tasks),flush=True)
lock=threading.Lock(); counter=[0]; t0=time.time()
creds=json.load(open('/home/hatch/workspace/agent-earn/.secrets/webshare_account.json'))
proxies=creds['proxies']; puser=creds['proxy_user']; ppw=creds['proxy_password']
def fetch_batch(host, blocks, px=None):
    payload=[{"jsonrpc":"2.0","id":i,"method":"eth_getBlockByNumber","params":[hex(b),True]} for i,b in enumerate(blocks)]
    cmd=["curl","-s","--max-time","300","-H","Content-Type: application/json","-d",json.dumps(payload),host]
    if px: cmd[2:2]=["-x",f"http://{puser}:{ppw}@{px}"]
    p=subprocess.run(cmd,capture_output=True,text=True)
    d=json.loads(p.stdout)
    m={x["id"]:x for x in d}
    out=[]
    for i,b in enumerate(blocks):
        x=m.get(i)
        if not x or x.get("result") is None: raise RuntimeError(f"missing block {b}")
        out.append(x["result"])
    return out
def fetch(task, idx):
    a,b=task; key=f"{a}-{b}"
    if key in state["done"]: return
    tre=[]; tok=[]
    blocks=list(range(a,b+1))
    for s in range(0,len(blocks),BATCH):
        chunk=blocks[s:s+BATCH]
        for attempt in range(30):
            host=HOSTS[(idx+attempt)%len(HOSTS)]
            px=proxies[(idx+attempt)%len(proxies)] if attempt%4!=3 else None
            try:
                blks=fetch_batch(host, chunk, px); break
            except Exception:
                time.sleep(min(3+attempt*3,30))
        else:
            print("FAILED batch",chunk[0],flush=True); return
        for blk in blks:
            bn=int(blk["number"],16)
            for tx in blk["transactions"]:
                frm=tx["from"].lower(); to=(tx.get("to") or "").lower()
                if frm==TREASURY:
                    tre.append({"hash":tx["hash"],"block":bn,"nonce":int(tx["nonce"],16),"to":to,"input":tx["input"][:10]})
                if to==TOKEN:
                    tok.append({"hash":tx["hash"],"block":bn,"from":frm,"input":tx["input"][:10]})
    with lock:
        state["done"][key]=1; state["treasury_txs"].extend(tre); state["token_txs"].extend(tok); counter[0]+=1
        json.dump(state,open(CKPT,"w"))
        if counter[0]%5==0:
            el=time.time()-t0; done_blocks=sum(int(k.split("-")[1])-int(k.split("-")[0])+1 for k in state["done"])
            rate=done_blocks/el if el else 0
            print(f"tasks {len(state['done'])}/{len(tasks)} blocks {done_blocks} tre_txs {len(state['treasury_txs'])} tok_txs {len(state['token_txs'])} rate {rate:.1f} blk/s eta {(END-START+1-done_blocks)/rate/60 if rate else 0:.1f}min",flush=True)
with ThreadPoolExecutor(max_workers=10) as ex:
    list(ex.map(lambda t: fetch(t[1],t[0]), enumerate(tasks)))
missing=[f"{a}-{b}" for a,b in tasks if f"{a}-{b}" not in state["done"]]
print("FINISH missing tasks",len(missing),missing[:10],flush=True)
print("treasury txs",len(state["treasury_txs"]),"token txs",len(state["token_txs"]),flush=True)
