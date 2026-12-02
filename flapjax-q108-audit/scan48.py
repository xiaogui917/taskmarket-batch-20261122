import json, urllib.request, time, os, sys, threading
from concurrent.futures import ThreadPoolExecutor
TOKEN="0x90c8889f428F9Ebb77BB8f15CAD3a50a9aC680df"
TREASURY="0x7C34E9e21eE28A49Ff0b84B61774119E6633359f"
TT="0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
tp="0x"+"0"*24+TREASURY[2:].lower()
U="https://rpc-bsc.48.club"
# args: start end topicpos(1=out,2=in) ckpt
start,end,pos,ckpt=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
topics=[TT,tp] if pos==1 else [TT,None,tp]
CHUNK=500
chunks=[(a,min(a+CHUNK-1,end)) for a in range(start,end+1,CHUNK)]
done={}
if os.path.exists(ckpt):
    done=json.load(open(ckpt)); print("resume",len(done),"of",len(chunks),flush=True)
lock=threading.Lock(); cnt=[0]; t0=time.time()
def fetch(chunk):
    a,b=chunk; key=f"{a}-{b}"
    if key in done: return
    body=json.dumps({"jsonrpc":"2.0","id":1,"method":"eth_getLogs","params":[{"address":TOKEN,"fromBlock":hex(a),"toBlock":hex(b),"topics":topics}]}).encode()
    for attempt in range(40):
        try:
            req=urllib.request.Request(U,data=body,headers={"Content-Type":"application/json","User-Agent":"Mozilla/5.0"})
            with urllib.request.urlopen(req,timeout=120) as r: d=json.load(r)
            if "error" in d: raise RuntimeError(str(d["error"])[:200])
            with lock:
                done[key]=d["result"]; cnt[0]+=1
                if cnt[0]%50==0:
                    json.dump(done,open(ckpt,"w"))
                    el=time.time()-t0; rate=cnt[0]/el if el else 0
                    print(f"done {len(done)}/{len(chunks)} logs {sum(len(v) for v in done.values())} rate {rate:.2f}/s eta {(len(chunks)-len(done))/rate/60 if rate else 0:.1f}min",flush=True)
            return
        except Exception as e:
            time.sleep(min(5+attempt*4,60))
    print("FAILED",key,flush=True)
with ThreadPoolExecutor(max_workers=3) as ex:
    list(ex.map(fetch,chunks))
json.dump(done,open(ckpt,"w"))
missing=[f"{a}-{b}" for a,b in chunks if f"{a}-{b}" not in done]
print("FINISH missing",len(missing),missing[:10],flush=True)
logs=[]
for a,b in chunks: logs.extend(done.get(f"{a}-{b}",[]))
seen=set(); uniq=[]
for l in logs:
    k=(l["transactionHash"],l["logIndex"])
    if k not in seen: seen.add(k); uniq.append(l)
uniq.sort(key=lambda x:(int(x["blockNumber"],16),int(x["logIndex"],16)))
out=ckpt.replace("_ckpt.json","_logs.json")
json.dump(uniq,open(out,"w"),indent=1)
print("merged unique logs",len(uniq),"->",out,flush=True)
