import json, urllib.request, time, datetime, sys
BLAST="https://bsc-mainnet.public.blastapi.io"
DS="https://bsc-dataseed.binance.org"
def http(url, payload, timeout=90):
    body=json.dumps(payload).encode()
    req=urllib.request.Request(url, data=body, headers={"Content-Type":"application/json","User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r: return json.load(r)
def call(url, method, params, tries=8, timeout=90):
    last=None
    for i in range(tries):
        try:
            d=http(url,{"jsonrpc":"2.0","id":1,"method":method,"params":params},timeout)
            if "error" in d: raise RuntimeError(str(d["error"]))
            return d["result"]
        except Exception as e:
            last=e; time.sleep(2+i*2)
    raise last
def P_batch(addr, bn):
    # returns (active, balance, nonce)
    for i in range(8):
        try:
            d=http(BLAST,[
              {"jsonrpc":"2.0","id":1,"method":"eth_getBalance","params":[addr,hex(bn)]},
              {"jsonrpc":"2.0","id":2,"method":"eth_getTransactionCount","params":[addr,hex(bn)]},
            ])
            m={x["id"]:x for x in d}
            if "error" in m[1] or "error" in m[2]: raise RuntimeError(str(d)[:300])
            bal=int(m[1]["result"],16); nonce=int(m[2]["result"],16)
            return (bal>0 or nonce>0), bal, nonce
        except Exception as e:
            time.sleep(2+i*2)
    raise RuntimeError("P_batch failed")

def first_active_block(addr, latest):
    grid=[0,10000000,20000000,30000000,40000000,50000000,60000000,70000000,80000000,90000000,100000000,110000000,120000000,130000000,latest]
    prev=grid[0]; pprev=P_batch(addr,prev)
    print(f"  grid {prev}: {pprev}",flush=True)
    lo=None; hi=None
    for g in grid[1:]:
        p=P_batch(addr,g); print(f"  grid {g}: {p}",flush=True); time.sleep(0.3)
        if p[0] and not pprev[0]:
            lo,hi=prev,g; break
        prev,pprev=g,p
    if hi is None: return None
    while lo+1<hi:
        mid=(lo+hi)//2
        p=P_batch(addr,mid)
        if p[0]: hi=mid
        else: lo=mid
        time.sleep(0.2)
    return hi

def find_funding_in_block(addr, bn):
    b=call(DS,"eth_getBlockByNumber",[hex(bn),True])
    ts=int(b["timestamp"],16)
    info={"block":bn,"timestamp_utc":datetime.datetime.fromtimestamp(ts,datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
          "timestamp_cot":datetime.datetime.fromtimestamp(ts-5*3600,datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S COT"),
          "miner":b.get("miner"),"tx_count":len(b["transactions"])}
    addr_l=addr.lower()
    for tx in b["transactions"]:
        if (tx.get("to") or "").lower()==addr_l and int(tx["value"],16)>0:
            rc=call(DS,"eth_getTransactionReceipt",[tx["hash"]])
            info.update({"method":"normal_tx","funder":tx["from"],"funder_tx":tx["hash"],"value_wei":str(int(tx["value"],16)),"receipt_status":rc.get("status")})
            return info
    # contract creation?
    for tx in b["transactions"]:
        if tx.get("to") is None:
            rc=call(DS,"eth_getTransactionReceipt",[tx["hash"]])
            if (rc.get("contractAddress") or "").lower()==addr_l:
                info.update({"method":"contract_creation","funder":tx["from"],"funder_tx":tx["hash"],"value_wei":str(int(tx["value"],16)),"receipt_status":rc.get("status")})
                return info
    # internal: debug_traceBlockByNumber callTracer on blast
    try:
        tr=call(BLAST,"debug_traceBlockByNumber",[hex(bn),{"tracer":"callTracer"}],tries=3,timeout=180)
        hits=[]
        def walk(node, txhash):
            if isinstance(node,dict):
                to=(node.get("to") or "").lower()
                val=node.get("value","0x0")
                try: v=int(val,16) if isinstance(val,str) else int(val)
                except: v=0
                if to==addr_l and v>0 and node.get("type") in ("CALL","CREATE","CREATE2","SELFDESTRUCT",None):
                    hits.append({"from":node.get("from"),"to":node.get("to"),"value_wei":str(v),"type":node.get("type"),"tx":txhash})
                for c in node.get("calls",[]) or []: walk(c,txhash)
        if isinstance(tr,list):
            for entry in tr:
                walk(entry.get("result",entry), entry.get("txHash"))
        if hits:
            h=hits[0]
            info.update({"method":"internal_callTracer","funder":h["from"],"funder_tx":h["tx"],"value_wei":h["value_wei"],"call_type":h["type"],"all_hits":hits})
            return info
        info.update({"method":"internal_not_found_in_trace","trace_entries":len(tr) if isinstance(tr,list) else str(type(tr))})
        return info
    except Exception as e:
        info.update({"method":"trace_failed","error":str(e)[:300]})
        return info

def analyze(addr, latest):
    print(f"== {addr}",flush=True)
    code=call(DS,"eth_getCode",[addr,"latest"])
    active,bal,nonce=P_batch(addr,latest)
    res={"address":addr,"as_of_block":latest,"balance_wei_latest":str(bal),"nonce_latest":nonce,"code_latest":code}
    print(" latest state",res,flush=True)
    if bal==0 and nonce==0 and code=="0x":
        res.update({"funded":False,"funder":None,"note":"EOA with zero BNB balance and zero nonce at as-of block; never received BNB (any receipt would persist, as sending requires nonce>0)"})
        return res
    bstar=first_active_block(addr,latest)
    res["first_active_block"]=bstar
    if bstar is None:
        res.update({"funded":None,"note":"P(latest) true but no grid transition found (inconsistent)"}); return res
    res["state_at_bstar_minus_1"]=P_batch(addr,bstar-1)
    res["state_at_bstar"]=P_batch(addr,bstar)
    print(" bstar",bstar,res["state_at_bstar_minus_1"],res["state_at_bstar"],flush=True)
    finfo=find_funding_in_block(addr,bstar)
    res["funding"]=finfo
    res["funded"]=True
    print(" funding",finfo,flush=True)
    return res

if __name__=="__main__":
    latest=int(call(DS,"eth_blockNumber",[]),16)
    print("latest",latest)
    addrs=sys.argv[1:]
    out=[]
    for a in addrs:
        out.append(analyze(a,latest))
    json.dump({"as_of_block":latest,"results":out},open("funder_probe_results.json","w"),indent=2)
    print(json.dumps(out,indent=2))
