import json, urllib.request, time, os, sys
TOKEN="0x90c8889f428F9Ebb77BB8f15CAD3a50a9aC680df"
TREASURY="0x7C34E9e21eE28A49Ff0b84B61774119E6633359f"
TT="0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
topic1="0x"+"0"*24+TREASURY[2:].lower()
U="https://rpc-bsc.48.club"
start,end,ckpt=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3]
CHUNK=500
def call(a,b):
    body=json.dumps({"jsonrpc":"2.0","id":1,"method":"eth_getLogs","params":[{"address":TOKEN,"fromBlock":hex(a),"toBlock":hex(b),"topics":[TT,topic1]}]}).encode()
    req=urllib.request.Request(U, data=body, headers={"Content-Type":"application/json","User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as r: return json.load(r)
logs=[]; done=start-1
if os.path.exists(ckpt):
    c=json.load(open(ckpt)); logs=c["logs"]; done=c["done_until"]; print("resume",done+1,len(logs),flush=True)
bn=done+1
while bn<=end:
    to=min(bn+CHUNK-1,end); ok=False
    for attempt in range(6):
        try:
            d=call(bn,to)
            if "error" in d: raise RuntimeError(str(d["error"]))
            res=d["result"]; ok=True; break
        except Exception as e:
            print(f"{bn}-{to} attempt {attempt} err {e}",flush=True); time.sleep(4+attempt*4)
    if not ok:
        print("FAILED",bn,to,flush=True); sys.exit(1)
    logs.extend(res)
    print(f"{bn}-{to}: {len(res)} total {len(logs)}",flush=True)
    json.dump({"logs":logs,"done_until":to,"range":[start,end]},open(ckpt,"w"))
    bn=to+1; time.sleep(0.3)
print("RANGE DONE",start,end,"total",len(logs),flush=True)
