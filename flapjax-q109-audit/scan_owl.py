import json, urllib.request, time, os, sys, threading
from concurrent.futures import ThreadPoolExecutor
TOKEN="0x90c8889f428F9Ebb77BB8f15CAD3a50a9aC680df"
TT="0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
topic1="0x"+"0"*24+"7c34e9e21ee28a49ff0b84b61774119e6633359f"
START,END,CKPT=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3]
CHUNK=25
U="https://rpc.owlracle.info/bsc/"
chunks=[(a,min(a+CHUNK-1,END)) for a in range(START,END+1,CHUNK)]
done={}
if os.path.exists(CKPT):
    done=json.load(open(CKPT)); print("resume",len(done),"of",len(chunks),flush=True)
lock=threading.Lock(); counter=[0]; t0=time.time()
def fetch(chunk):
    a,b=chunk; key=f"{a}-{b}"
    if key in done: return
    body=json.dumps({"jsonrpc":"2.0","id":1,"method":"eth_getLogs","params":[{"address":TOKEN,"fromBlock":hex(a),"toBlock":hex(b),"topics":[TT,topic1]}]}).encode()
    for attempt in range(80):
        try:
            req=urllib.request.Request(U,data=body,headers={"Content-Type":"application/json","User-Agent":"Mozilla/5.0"})
            with urllib.request.urlopen(req,timeout=60) as r: d=json.load(r)
            if "error" in d: raise RuntimeError(str(d["error"])[:120])
            with lock:
                done[key]=d["result"]; counter[0]+=1
                if counter[0]%50==0:
                    json.dump(done,open(CKPT,"w"))
                    el=time.time()-t0; rate=counter[0]/el if el else 0
                    print(f"done {len(done)}/{len(chunks)} logs {sum(len(v) for v in done.values())} rate {rate:.2f}/s eta {(len(chunks)-len(done))/rate/60 if rate else 0:.1f}min",flush=True)
            time.sleep(0.4)
            return
        except Exception:
            time.sleep(min(2+attempt*1.5,25))
    print("FAILED",key,flush=True)
with ThreadPoolExecutor(max_workers=6) as ex:
    list(ex.map(fetch,chunks))
json.dump(done,open(CKPT,"w"))
missing=[f"{a}-{b}" for a,b in chunks if f"{a}-{b}" not in done]
print("FINISH missing",len(missing),missing[:10],flush=True)
logs=[]
for a,b in chunks: logs.extend(done.get(f"{a}-{b}",[]))
seen=set(); uniq=[]
for l in logs:
    k=(l["transactionHash"],l["logIndex"])
    if k not in seen: seen.add(k); uniq.append(l)
uniq.sort(key=lambda x:(int(x["blockNumber"],16),int(x["logIndex"],16)))
out=CKPT.replace("_ckpt.json","_logs.json")
json.dump(uniq,open(out,"w"),indent=1)
print("merged unique logs",len(uniq),"->",out,flush=True)
