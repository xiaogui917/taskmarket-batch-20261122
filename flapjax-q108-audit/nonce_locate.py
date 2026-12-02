import json, urllib.request, time, sys, datetime
TREASURY="0x7C34E9e21eE28A49Ff0b84B61774119E6633359f"
TOKEN="0x90c8889f428F9Ebb77BB8f15CAD3a50a9aC680df"
BLAST="https://bsc-mainnet.public.blastapi.io"; DS="https://bsc-dataseed.binance.org"
# args: first last n0 n1 out  (nonces n0..n1-1)
FIRST,LAST,N0,N1,OUT=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]),sys.argv[5]
def call(url,method,params,tries=12,timeout=90):
    last=None
    for i in range(tries):
        try:
            body=json.dumps({"jsonrpc":"2.0","id":1,"method":method,"params":params}).encode()
            req=urllib.request.Request(url,data=body,headers={"Content-Type":"application/json","User-Agent":"Mozilla/5.0"})
            with urllib.request.urlopen(req,timeout=timeout) as r: d=json.load(r)
            if "error" in d: raise RuntimeError(str(d["error"])[:200])
            return d["result"]
        except Exception as e:
            last=e; time.sleep(min(3+i*3,40))
    raise last
_cache={}
def nonce(bn):
    if bn not in _cache:
        _cache[bn]=int(call(BLAST,"eth_getTransactionCount",[TREASURY,hex(bn)]),16)
        time.sleep(0.35)
    return _cache[bn]
def bal(bn):
    data="0x70a08231"+"0"*24+TREASURY[2:].lower()
    return int(call(BLAST,"eth_call",[{"to":TOKEN,"data":data},hex(bn)]),16)
assert nonce(FIRST-1)==N0, (nonce(FIRST-1),N0)
assert nonce(LAST)==N1, (nonce(LAST),N1)
print("nonce bounds ok",N0,N1,flush=True)
results=[]
for n in range(N0,N1):
    # smallest block b in [FIRST,LAST] with nonce(b) > n
    lo,hi=FIRST-1,LAST
    assert nonce(lo)<=n and nonce(hi)>n
    while lo+1<hi:
        mid=(lo+hi)//2
        if nonce(mid)>n: hi=mid
        else: lo=mid
    b=hi
    assert nonce(b-1)==n and nonce(b)==n+1, (n,b,nonce(b-1),nonce(b))
    blk=call(DS,"eth_getBlockByNumber",[hex(b),True])
    ts=int(blk["timestamp"],16)
    hits=[tx for tx in blk["transactions"] if tx["from"].lower()==TREASURY.lower() and int(tx["nonce"],16)==n]
    assert len(hits)==1, (n,b,len(hits))
    tx=hits[0]
    rc=call(DS,"eth_getTransactionReceipt",[tx["hash"]])
    results.append({"nonce":n,"block":b,"timestamp_utc":datetime.datetime.fromtimestamp(ts,datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
      "timestamp_cot":datetime.datetime.fromtimestamp(ts-5*3600,datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S COT"),
      "tx_hash":tx["hash"],"to":tx["to"],"value_wei":str(int(tx["value"],16)),"input_selector":tx["input"][:10],"input":tx["input"],
      "receipt_status":rc["status"],"receipt_logs":len(rc["logs"])})
    print(n,b,results[-1]["timestamp_cot"],tx["hash"],"to",tx["to"],tx["input"][:10],"status",rc["status"],"logs",len(rc["logs"]),flush=True)
out={"first_block":FIRST,"last_block":LAST,"nonce_at_first_minus_1":N0,"nonce_at_last":N1,
     "balance_raw_at_first_minus_1":str(bal(FIRST-1)),"balance_raw_at_last":str(bal(LAST)),
     "treasury_txs":results,"nonce_cache":{str(k):v for k,v in sorted(_cache.items())}}
json.dump(out,open(OUT,"w"),indent=2)
print("wrote",OUT,"bal_start",out["balance_raw_at_first_minus_1"],"bal_end",out["balance_raw_at_last"],flush=True)
