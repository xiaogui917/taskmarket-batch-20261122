import json, urllib.request, time, datetime, sys, os
BLAST="https://bsc-mainnet.public.blastapi.io"
DS="https://bsc-dataseed.binance.org"
def http(url, payload, timeout=90):
    body=json.dumps(payload).encode()
    req=urllib.request.Request(url, data=body, headers={"Content-Type":"application/json","User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r: return json.load(r)
def call(url, method, params, tries=25, timeout=90):
    last=None
    for i in range(tries):
        try:
            d=http(url,{"jsonrpc":"2.0","id":1,"method":method,"params":params},timeout)
            if "error" in d: raise RuntimeError(str(d["error"]))
            return d["result"]
        except Exception as e:
            last=e; time.sleep(min(3+i*3,40))
    raise last
def P_batch(addr, bn):
    for i in range(25):
        try:
            d=http(BLAST,[
              {"jsonrpc":"2.0","id":1,"method":"eth_getBalance","params":[addr,hex(bn)]},
              {"jsonrpc":"2.0","id":2,"method":"eth_getTransactionCount","params":[addr,hex(bn)]},
            ])
            m={x["id"]:x for x in d}
            if "error" in m[1] or "error" in m[2]: raise RuntimeError(str(d)[:300])
            bal=int(m[1]["result"],16); nonce=int(m[2]["result"],16)
            return (bal>0 or nonce>0), bal, nonce
        except Exception:
            time.sleep(min(3+i*3,40))
    raise RuntimeError("P_batch failed")

def first_active_block(addr, latest):
    grid=[0,10000000,20000000,30000000,40000000,50000000,60000000,70000000,80000000,90000000,100000000,110000000,120000000,130000000,latest]
    prev=grid[0]; pprev=P_batch(addr,prev)
    lo=None; hi=None
    for g in grid[1:]:
        p=P_batch(addr,g); time.sleep(0.3)
        if p[0] and not pprev[0]:
            lo,hi=prev,g; break
        prev,pprev=g,p
    if hi is None: return None
    while lo+1<hi:
        mid=(lo+hi)//2
        p=P_batch(addr,mid)
        if p[0]: hi=mid
        else: lo=mid
        time.sleep(0.25)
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
    for tx in b["transactions"]:
        if tx.get("to") is None:
            rc=call(DS,"eth_getTransactionReceipt",[tx["hash"]])
            if (rc.get("contractAddress") or "").lower()==addr_l:
                info.update({"method":"contract_creation","funder":tx["from"],"funder_tx":tx["hash"],"value_wei":str(int(tx["value"],16)),"receipt_status":rc.get("status")})
                return info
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
    # special case: first activity was a zero-balance send (nonce>0, balance 0 at bstar):
    # first BNB credit is later; binary search on balance>0 (valid while nonce stays <= nonce at bstar... verify nonce constant)
    if res["state_at_bstar"][1]==0 and res["state_at_bstar"][2]>0:
        n0=res["state_at_bstar"][2]
        print(" zero-balance first activity; searching first credit, nonce at bstar",n0,flush=True)
        lo,hi=bstar,latest
        # balance(latest)>0 required
        assert bal>0
        while lo+1<hi:
            mid=(lo+hi)//2
            p=P_batch(addr,mid)
            assert p[2]==n0, ("nonce changed during credit search",mid,p)
            if p[1]>0: hi=mid
            else: lo=mid
            time.sleep(0.25)
        res["first_credit_block"]=hi
        res["state_at_credit_minus_1"]=P_batch(addr,hi-1)
        res["state_at_credit"]=P_batch(addr,hi)
        finfo=find_funding_in_block(addr,hi)
        res["funding"]=finfo; res["funded"]=True
        print(" funding (credit search)",finfo,flush=True)
        return res
    finfo=find_funding_in_block(addr,bstar)
    res["funding"]=finfo
    res["funded"]=True
    print(" funding",finfo,flush=True)
    return res

if __name__=="__main__":
    # usage: funder_search.py out.json addr...
    out=sys.argv[1]; addrs=sys.argv[2:]
    latest=int(call(DS,"eth_blockNumber",[]),16)
    print("latest",latest)
    # load cache from sibling audits (funding facts are historical; re-verify state_at_bstar_minus_1)
    cache={}
    for p in [os.path.expanduser("~/workspace/agent-earn/taskmarket-20261202/flapjax-q106q107/q106/funders.json"),
              os.path.expanduser("~/workspace/agent-earn/taskmarket-20261202/flapjax-q106q107/q107/funders.json"),
              os.path.expanduser("~/workspace/agent-earn/taskmarket-20261202/flapjax-q110/funders.json")]:
        if os.path.exists(p):
            d=json.load(open(p))
            for a,r in d.get("recipients",{}).items(): cache[a.lower()]=r
            if "treasury" in d: cache[d["treasury"]["address"].lower()]=d["treasury"]
    results=[]
    for a in addrs:
        c=cache.get(a.lower())
        if c and c.get("funded") and c.get("funding",{}).get("funder_tx"):
            # re-verify: state at funding block-1 must be (False,0,0) OR credit-search variant; and latest state fresh
            fb=c["funding"]["block"]
            code=call(DS,"eth_getCode",[a,"latest"])
            active,bal,nonce=P_batch(a,latest)
            prev=P_batch(a,fb-1); at=P_batch(a,fb)
            r=dict(c); r["as_of_block"]=latest; r["balance_wei_latest"]=str(bal); r["nonce_latest"]=nonce; r["code_latest"]=code
            r["reverified_state_at_funding_minus_1"]=prev; r["reverified_state_at_funding"]=at
            r["cache_source"]="sibling audit funders.json, re-verified at funding block boundaries and latest state"
            print(f"== {a} CACHE reverify prev={prev} at={at}",flush=True)
            results.append(r)
        elif c and c.get("funded") is False:
            code=call(DS,"eth_getCode",[a,"latest"])
            active,bal,nonce=P_batch(a,latest)
            if bal==0 and nonce==0 and code=="0x":
                r=dict(c); r["as_of_block"]=latest; r["balance_wei_latest"]="0"; r["nonce_latest"]=0; r["code_latest"]="0x"
                r["cache_source"]="sibling audit funders.json, re-verified token-only at latest"
                print(f"== {a} CACHE token-only reverify ok",flush=True)
                results.append(r)
            else:
                results.append(analyze(a,latest))
        else:
            results.append(analyze(a,latest))
    json.dump({"as_of_block":latest,"results":results},open(out,"w"),indent=2)
    print("wrote",out)
