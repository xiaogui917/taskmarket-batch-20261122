import json, subprocess, time, os
BLAST="https://bsc-mainnet.public.blastapi.io"
TOK="0x90c8889f428F9Ebb77BB8f15CAD3a50a9aC680df"; TRE="0x7C34E9e21eE28A49Ff0b84B61774119E6633359f"
DATA="0x70a08231"+"000000000000000000000000"+TRE[2:].lower()
CACHE="q106/bal_cache.json"
cache={}
if os.path.exists(CACHE): cache=json.load(open(CACHE))
def batch(calls):
    payload=[{"jsonrpc":"2.0","id":i,"method":m,"params":p} for i,(m,p) in enumerate(calls)]
    for attempt in range(16):
        p=subprocess.run(["curl","-s","--max-time","90","-H","Content-Type: application/json","-d",json.dumps(payload),BLAST],capture_output=True,text=True)
        try:
            dd=json.loads(p.stdout)
            if isinstance(dd,dict) and "error" in dd: time.sleep(4+attempt*3); continue
            m={x["id"]:x for x in dd}
            if all(m[j].get("result") is not None for j in range(len(calls))): return [m[j]["result"] for j in range(len(calls))]
            time.sleep(4+attempt*3)
        except Exception: time.sleep(4+attempt*3)
    raise RuntimeError("fail")
def bals(blocks):
    need=[b for b in blocks if str(b) not in cache]
    if need:
        res=batch([("eth_call",[{"to":TOK,"data":DATA},hex(b)]) for b in need])
        for b,r in zip(need,res): cache[str(b)]=int(r,16)
        json.dump(cache,open(CACHE,"w"))
    return [cache[str(b)] for b in blocks]
B0,B1=bals([135629113,135702456])
print("B0",B0,"B1",B1,"diff",B1-B0,flush=True)
segs=[(135629113,B0,135702456,B1)]
jumps=[]
rnd=0
while segs:
    rnd+=1
    mids=[]
    for lo,blo,hi,bhi in segs:
        if bhi==blo: continue
        if hi==lo+1: jumps.append((hi,bhi-blo)); print("jump",hi,bhi-blo,flush=True); continue
        mids.append((lo,blo,hi,bhi,(lo+hi)//2))
    if not mids: break
    vals=bals([m[4] for m in mids])
    segs=[]
    for (lo,blo,hi,bhi,mid),bm in zip(mids,vals):
        segs.append((lo,blo,mid,bm)); segs.append((mid,bm,hi,bhi))
    print("round",rnd,"segs",len(segs),"jumps",len(jumps),flush=True)
jumps.sort()
print("jump blocks:",jumps,flush=True)
json.dump({"B0":B0,"B1":B1,"jumps":jumps}, open("q106/inflow_jumps.json","w"), indent=2)
DS="https://bsc-dataseed.binance.org"
def batch_ds(calls):
    payload=[{"jsonrpc":"2.0","id":i,"method":m,"params":p} for i,(m,p) in enumerate(calls)]
    for attempt in range(12):
        p=subprocess.run(["curl","-s","--max-time","120","-H","Content-Type: application/json","-d",json.dumps(payload),DS],capture_output=True,text=True)
        try:
            dd=json.loads(p.stdout); m={x["id"]:x for x in dd}
            return [m[j].get("result") for j in range(len(calls))]
        except Exception: time.sleep(3+attempt*3)
    raise RuntimeError("fail")
TR="0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
def topic_addr(t): return "0x"+t[26:].lower()
inflows=[]
for bn,delta in jumps:
    blk=batch_ds([("eth_getBlockByNumber",[hex(bn),True])])[0]
    ts=int(blk["timestamp"],16)
    hashes=[tx["hash"] for tx in blk["transactions"]]
    found=[]
    for i in range(0,len(hashes),10):
        rcs=batch_ds([("eth_getTransactionReceipt",[h]) for h in hashes[i:i+10]])
        for h,rc in zip(hashes[i:i+10],rcs):
            for l in rc["logs"]:
                if l["address"].lower()==TOK.lower() and l["topics"][0]==TR and topic_addr(l["topics"][2])==TRE.lower():
                    found.append({"block":bn,"tx":h,"from":topic_addr(l["topics"][1]),"value_raw":str(int(l["data"],16)),"timestamp_utc":ts})
    s=sum(int(f["value_raw"]) for f in found)
    print("block",bn,"delta",delta,"found sum",s,"n",len(found),flush=True)
    inflows.extend(found)
json.dump(inflows, open("q106/inflow_logs.json","w"), indent=2)
tot=sum(int(f["value_raw"]) for f in inflows)
print("TOTAL inflow raw",tot,"expected",B1-B0,"match",tot==B1-B0)
