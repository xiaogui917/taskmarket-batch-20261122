import json, urllib.request, time, sys
TOKEN="0x90c8889f428F9Ebb77BB8f15CAD3a50a9aC680df"
TT="0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
topic1="0x"+"0"*24+"7c34e9e21ee28a49ff0b84b61774119e6633359f"
U="https://rpc.owlracle.info/bsc/"
# usage: owl_targeted.py out_logs.json out.json
logs=json.load(open(sys.argv[1]))
targets={}
for l in logs:
    bn=int(l["blockNumber"],16)
    a=(bn//25)*25
    targets.setdefault((a,a+24),[]).append((l["transactionHash"].lower(),int(l["logIndex"],16)))
print("target chunks",sorted(targets.keys()))
results={}
for (a,b),want in sorted(targets.items()):
    body=json.dumps({"jsonrpc":"2.0","id":1,"method":"eth_getLogs","params":[{"address":TOKEN,"fromBlock":hex(a),"toBlock":hex(b),"topics":[TT,topic1]}]}).encode()
    got=None
    for attempt in range(60):
        try:
            req=urllib.request.Request(U,data=body,headers={"Content-Type":"application/json","User-Agent":"Mozilla/5.0"})
            with urllib.request.urlopen(req,timeout=60) as r: d=json.load(r)
            if "error" in d: raise RuntimeError(str(d["error"])[:120])
            got=d["result"]; break
        except Exception as e:
            time.sleep(min(2+attempt*1.5,20))
    if got is None:
        results[f"{a}-{b}"]={"status":"FAILED"}; print(a,b,"FAILED"); continue
    gotset={(x["transactionHash"].lower(),int(x["logIndex"],16)) for x in got}
    wantset=set(want)
    results[f"{a}-{b}"]={"status":"ok","owl_logs":len(got),"want":sorted(wantset),"got":sorted(gotset),"match":gotset==wantset}
    print(a,b,"owl",len(got),"want",len(wantset),"match",gotset==wantset)
    time.sleep(1)
json.dump(results,open(sys.argv[2],"w"),indent=2)
print("all match:",all(v.get("match") for v in results.values()))
