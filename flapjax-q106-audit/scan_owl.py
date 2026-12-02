import json, subprocess, time, os, threading
from concurrent.futures import ThreadPoolExecutor

TOKEN="0x90c8889f428F9Ebb77BB8f15CAD3a50a9aC680df"
TT="0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
topic1="0x"+"0"*24+"7c34e9e21ee28a49ff0b84b61774119e6633359f"
START,END=135595079,135786969
CHUNK=25
CKPT="q106/owl_ckpt.json"
U="https://rpc.owlracle.info/bsc/"
creds=json.load(open('/home/hatch/workspace/agent-earn/.secrets/webshare_account.json'))
proxies=creds['proxies']; user=creds['proxy_user']; pw=creds['proxy_password']
chunks=[(a,min(a+CHUNK-1,END)) for a in range(START,END+1,CHUNK)]
done={}
if os.path.exists(CKPT):
    done=json.load(open(CKPT)); print("resume",len(done),"of",len(chunks),flush=True)
lock=threading.Lock(); counter=[0]; t0=time.time()
def body(a,b): return json.dumps({"jsonrpc":"2.0","id":1,"method":"eth_getLogs","params":[{"address":TOKEN,"fromBlock":hex(a),"toBlock":hex(b),"topics":[TT,topic1]}]})
def fetch(chunk, idx):
    a,b=chunk; key=f"{a}-{b}"
    if key in done: return
    for attempt in range(40):
        if attempt%3==2:
            cmd=["curl","-s","--max-time","120","-H","Content-Type: application/json","-d",body(a,b),U]
        else:
            px=proxies[(idx+attempt)%len(proxies)]
            cmd=["curl","-s","--max-time","120","-x",f"http://{user}:{pw}@{px}","-H","Content-Type: application/json","-d",body(a,b),U]
        p=subprocess.run(cmd,capture_output=True,text=True)
        try:
            d=json.loads(p.stdout)
            if "error" in d: raise RuntimeError(str(d["error"])[:100])
            with lock:
                done[key]=d["result"]; counter[0]+=1
                if counter[0]%25==0:
                    json.dump(done,open(CKPT,"w"))
                    el=time.time()-t0; rate=counter[0]/el if el else 0
                    print(f"done {len(done)}/{len(chunks)} logs {sum(len(v) for v in done.values())} rate {rate:.2f}/s eta {(len(chunks)-len(done))/rate/60 if rate else 0:.1f}min",flush=True)
            return
        except Exception:
            time.sleep(min(3+attempt*2,30))
    print("FAILED",key,flush=True)
with ThreadPoolExecutor(max_workers=32) as ex:
    list(ex.map(lambda t: fetch(t[1],t[0]), enumerate(chunks)))
json.dump(done,open(CKPT,"w"))
missing=[f"{a}-{b}" for a,b in chunks if f"{a}-{b}" not in done]
print("FINISH missing",len(missing),missing[:10],flush=True)
logs=[]
for a,b in chunks: logs.extend(done.get(f"{a}-{b}",[]))
seen=set(); uniq=[]
for l in logs:
    k=(l["transactionHash"],l["logIndex"])
    if k not in seen: seen.add(k); uniq.append(l)
json.dump(uniq,open("q106/owl_merged_logs.json","w"),indent=1)
print("merged unique logs",len(uniq),flush=True)
