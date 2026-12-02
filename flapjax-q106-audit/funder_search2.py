import json, subprocess, datetime, sys, time
BLAST="https://bsc-mainnet.public.blastapi.io"
DS="https://bsc-dataseed.binance.org"
def batch(url,calls,tries=8):
    payload=[{"jsonrpc":"2.0","id":i,"method":m,"params":p} for i,(m,p) in enumerate(calls)]
    body=json.dumps(payload)
    last=None
    for i in range(tries):
        p=subprocess.run(["curl","-s","--max-time","120","-H","Content-Type: application/json","-d",body,url],capture_output=True,text=True)
        try:
            d=json.loads(p.stdout)
            m={x["id"]:x for x in d}
            out=[]
            for j in range(len(calls)):
                if "error" in m[j]: raise RuntimeError(str(m[j]["error"])[:150])
                out.append(m[j]["result"])
            return out
        except Exception as e:
            last=e; print("batch retry",i,str(e)[:120],flush=True); time.sleep(3+i*3)
    raise last
def P_batch(pairs):
    # pairs: list of (addr, bn) -> list of (active, bal, nonce)
    calls=[]
    for a,b in pairs:
        calls.append(("eth_getBalance",[a,hex(b)])); calls.append(("eth_getTransactionCount",[a,hex(b)]))
    res=batch(BLAST,calls)
    out=[]
    for i in range(len(pairs)):
        bal=int(res[2*i],16); nonce=int(res[2*i+1],16)
        out.append((bal>0 or nonce>0, bal, nonce))
    return out
day=sys.argv[1]
transfers=json.load(open(f"{day}/transfers_verified.json"))
recipients=sorted(set(t["to"] for t in transfers if t["kind"]=="direct_payout"))
TREASURY="0x7C34E9e21eE28A49Ff0b84B61774119E6633359f"
addrs=recipients+[TREASURY]
latest=int(batch(DS,[("eth_blockNumber",[])])[0],16)
print("latest",latest,"addrs",len(addrs),flush=True)
# latest state: balance, nonce, code in batches of 20 addrs (60 calls)
state={}
for i in range(0,len(addrs),20):
    chunk=addrs[i:i+20]
    calls=[]
    for a in chunk:
        calls.append(("eth_getBalance",[a,hex(latest)])); calls.append(("eth_getTransactionCount",[a,hex(latest)])); calls.append(("eth_getCode",[a,hex(latest)]))
    res=batch(BLAST,calls)
    for j,a in enumerate(chunk):
        state[a.lower()]={"address":a,"as_of_block":latest,"balance_wei_latest":str(int(res[3*j],16)),"nonce_latest":int(res[3*j+1],16),"code_latest":res[3*j+2]}
    print("state",i+len(chunk),"/",len(addrs),flush=True)
funded=[]; token_only=[]
for a in addrs:
    s=state[a.lower()]
    if int(s["balance_wei_latest"])==0 and s["nonce_latest"]==0 and s["code_latest"]=="0x":
        s.update({"funded":False,"funder":None,"note":"EOA with zero BNB balance and zero nonce at as-of block; never received BNB (any receipt would persist, as sending requires nonce>0)"})
        token_only.append(a)
    else:
        funded.append(a)
print("token_only",len(token_only),"funded/active",len(funded),flush=True)
# binary search first active block for funded, batched rounds
# grid coarse: probe at 10M steps to bracket, batched per grid point across addrs
grid=[0,10000000,20000000,30000000,40000000,50000000,60000000,70000000,80000000,90000000,100000000,110000000,120000000,130000000,latest]
brackets={}
active=list(funded)
prev={a:0 for a in active}
for g in grid[1:]:
    if not active: break
    res=P_batch([(a,g) for a in active])
    nxt=[]
    for a,p in zip(active,res):
        if p[0]:
            brackets[a]=(prev[a],g)
        else:
            prev[a]=g; nxt.append(a)
    active=nxt
    print("grid",g,"bracketed",len(brackets),"remaining",len(active),flush=True)
# binary refine rounds
while True:
    todo=[a for a,(lo,hi) in brackets.items() if lo+1<hi]
    if not todo: break
    mids=[(a,(brackets[a][0]+brackets[a][1])//2) for a in todo]
    res=P_batch(mids)
    for (a,mid),p in zip(mids,res):
        lo,hi=brackets[a]
        if p[0]: brackets[a]=(lo,mid)
        else: brackets[a]=(mid,hi)
    print("binary round, todo",len(todo),flush=True)
bstar={a:hi for a,(lo,hi) in brackets.items()}
# states at bstar-1 and bstar
res=P_batch([(a,bstar[a]-1) for a in funded]); res2=P_batch([(a,bstar[a]) for a in funded])
for a,p1,p2 in zip(funded,res,res2):
    state[a.lower()]["first_active_block"]=bstar[a]
    state[a.lower()]["state_at_bstar_minus_1"]=list(p1)
    state[a.lower()]["state_at_bstar"]=list(p2)
# funding tx in block bstar: fetch blocks (full) via DS batch of 5
def find_funding(addr,bn,block):
    ts=int(block["timestamp"],16)
    info={"block":bn,"timestamp_utc":datetime.datetime.fromtimestamp(ts,datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
          "timestamp_cot":datetime.datetime.fromtimestamp(ts-5*3600,datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S COT"),
          "miner":block.get("miner"),"tx_count":len(block["transactions"])}
    al=addr.lower()
    for tx in block["transactions"]:
        if (tx.get("to") or "").lower()==al and int(tx["value"],16)>0:
            rc=batch(DS,[("eth_getTransactionReceipt",[tx["hash"]])])[0]
            info.update({"method":"normal_tx","funder":tx["from"],"funder_tx":tx["hash"],"value_wei":str(int(tx["value"],16)),"receipt_status":rc.get("status")})
            return info
    for tx in block["transactions"]:
        if tx.get("to") is None:
            rc=batch(DS,[("eth_getTransactionReceipt",[tx["hash"]])])[0]
            if (rc.get("contractAddress") or "").lower()==al:
                info.update({"method":"contract_creation","funder":tx["from"],"funder_tx":tx["hash"],"value_wei":str(int(tx["value"],16)),"receipt_status":rc.get("status")})
                return info
    # internal via callTracer on blast
    try:
        tr=batch(BLAST,[("debug_traceBlockByNumber",[hex(bn),{"tracer":"callTracer"}])])[0]
        hits=[]
        def walk(node,txhash):
            if isinstance(node,dict):
                to=(node.get("to") or "").lower(); val=node.get("value","0x0")
                try: v=int(val,16) if isinstance(val,str) else int(val)
                except: v=0
                if to==al and v>0 and node.get("type") in ("CALL","CREATE","CREATE2","SELFDESTRUCT",None):
                    hits.append({"from":node.get("from"),"to":node.get("to"),"value_wei":str(v),"type":node.get("type"),"tx":txhash})
                for c in node.get("calls",[]) or []: walk(c,txhash)
        if isinstance(tr,list):
            for entry in tr: walk(entry.get("result",entry), entry.get("txHash"))
        if hits:
            h=hits[0]; info.update({"method":"internal_callTracer","funder":h["from"],"funder_tx":h["tx"],"value_wei":h["value_wei"],"call_type":h["type"],"all_hits":hits}); return info
        info.update({"method":"internal_not_found_in_trace"}); return info
    except Exception as e:
        info.update({"method":"trace_failed","error":str(e)[:300]}); return info
for i in range(0,len(funded),4):
    chunk=funded[i:i+4]
    blocks=batch(DS,[("eth_getBlockByNumber",[hex(bstar[a]),True]) for a in chunk])
    for a,blk in zip(chunk,blocks):
        finfo=find_funding(a,bstar[a],blk)
        state[a.lower()]["funding"]=finfo; state[a.lower()]["funded"]=True
        print("funded",a,finfo.get("method"),finfo.get("funder"),finfo.get("funder_tx"),flush=True)
json.dump({"as_of_block":latest,"results":[state[a.lower()] for a in addrs]}, open(f"{day}/funders_raw.json","w"), indent=2)
print("saved funders_raw")
