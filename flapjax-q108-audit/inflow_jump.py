import json, urllib.request, time, sys, datetime
TOKEN="0x90c8889f428F9Ebb77BB8f15CAD3a50a9aC680df"
TREASURY="0x7C34E9e21eE28A49Ff0b84B61774119E6633359f"
BLAST="https://bsc-mainnet.public.blastapi.io"; DS="https://bsc-dataseed.binance.org"
# usage: inflow_jump.py workdir
wd=sys.argv[1]
cfg=json.load(open(f"{wd}/config.json")); FIRST=cfg["first"]; LAST=cfg["last"]
nonce=json.load(open(f"{wd}/nonce_txs.json"))
out_logs=json.load(open(f"{wd}/scan48_out_logs.json"))
def call(url,method,params,tries=25,timeout=90):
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
def bal(bn):
    if bn not in _cache:
        data="0x70a08231"+"0"*24+TREASURY[2:].lower()
        _cache[bn]=int(call(BLAST,"eth_call",[{"to":TOKEN,"data":data},hex(bn)]),16)
        time.sleep(0.3)
    return _cache[bn]
# outflows by block (from 48 getLogs topic1)
out_by_block={}
for l in out_logs:
    bn=int(l["blockNumber"],16); out_by_block[bn]=out_by_block.get(bn,0)+int(l["data"],16)
out_blocks=sorted(out_by_block)
def cum_out(bn):  # outflows in (FIRST-1, bn]
    return sum(v for b,v in out_by_block.items() if b<=bn)
def A(bn): return bal(bn)+cum_out(bn)
print("bal start",bal(FIRST-1),"bal end",bal(LAST),"A start",A(FIRST-1),"A end",A(LAST),"net inflow implied",A(LAST)-A(FIRST-1),flush=True)
jump_blocks=[]
def process(lo,hi,depth=0):
    alo,ahi=A(lo),A(hi)
    if ahi<alo:
        print(f"WARNING A decreased {lo}->{hi}: {alo}->{ahi} (possible non-enumerated outflow)",flush=True)
    if hi-lo<=1:
        if ahi!=alo: jump_blocks.append(hi)
        return
    mid=(lo+hi)//2
    amid=A(mid)
    if amid<alo or amid>ahi and ahi>=alo:
        print(f"note A mid out of range {lo},{mid},{hi}: {alo},{amid},{ahi}",flush=True)
    # accept segment when A is equal at lo/mid/hi and segment is small enough that
    # a cancelling in/out pair would have to fit between sampled points; the final
    # raw reconciliation plus the independent getLogs inflow scan close the loop.
    if alo==amid==ahi and hi-lo<=8192:
        return
    process(lo,mid,depth+1); process(mid,hi,depth+1)
process(FIRST-1,LAST)
jump_blocks=sorted(set(jump_blocks))
print("jump blocks",jump_blocks,flush=True)
# extract Transfer logs (to or from treasury) from receipts of jump blocks + outflow blocks
def block_transfers(bn):
    blk=call(DS,"eth_getBlockByNumber",[hex(bn),True])
    ts=int(blk["timestamp"],16)
    rows=[]
    # batch receipts
    txs=blk["transactions"]
    # batched JSON-RPC in groups of 50
    receipts={}
    for i in range(0,len(txs),50):
        group=txs[i:i+50]
        payload=[{"jsonrpc":"2.0","id":j,"method":"eth_getTransactionReceipt","params":[tx["hash"]]} for j,tx in enumerate(group)]
        for attempt in range(15):
            try:
                body=json.dumps(payload).encode()
                req=urllib.request.Request(DS,data=body,headers={"Content-Type":"application/json","User-Agent":"Mozilla/5.0"})
                with urllib.request.urlopen(req,timeout=120) as r: d=json.load(r)
                for item in d:
                    if "error" in item: raise RuntimeError(str(item["error"])[:150])
                    receipts[group[item["id"]]["hash"]]=item["result"]
                break
            except Exception as e:
                if attempt==14: raise
                time.sleep(min(3+attempt*3,30))
    TT="0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
    for tx in txs:
        rc=receipts[tx["hash"]]
        for l in rc["logs"]:
            if l["address"].lower()==TOKEN.lower() and len(l["topics"])>=3 and l["topics"][0].lower()==TT:
                frm="0x"+l["topics"][1][-40:]; to="0x"+l["topics"][2][-40:]
                if frm.lower()==TREASURY.lower() or to.lower()==TREASURY.lower():
                    rows.append({"block":bn,"timestamp_utc":datetime.datetime.fromtimestamp(ts,datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "tx_hash":tx["hash"],"log_index":int(l["logIndex"],16),"from":frm,"to":to,"amount_raw":str(int(l["data"],16)),
                        "tx_from":tx["from"],"tx_to":tx["to"],"receipt_status":rc["status"]})
    return rows
all_rows=[]
for bn in sorted(set(jump_blocks+out_blocks)):
    rows=block_transfers(bn)
    print("block",bn,"treasury transfers",len(rows),flush=True)
    all_rows.extend(rows)
inflows=[r for r in all_rows if r["to"].lower()==TREASURY.lower()]
outflows=[r for r in all_rows if r["from"].lower()==TREASURY.lower()]
in_raw=sum(int(r["amount_raw"]) for r in inflows); out_raw=sum(int(r["amount_raw"]) for r in outflows)
bal_start=bal(FIRST-1); bal_end=bal(LAST)
recon=in_raw-out_raw-(bal_end-bal_start)
print("inflows",len(inflows),in_raw,"outflows(from jump+out blocks)",len(outflows),out_raw,"recon diff",recon,flush=True)
out={"window":[FIRST,LAST],"jump_blocks":jump_blocks,"balance_raw_at_first_minus_1":str(bal_start),"balance_raw_at_last":str(bal_end),
     "inflows":inflows,"outflows_at_checked_blocks":outflows,"inflow_total_raw":str(in_raw),"outflow_total_raw_checked":str(out_raw),
     "reconciliation_diff_raw":recon,"balance_cache":{str(k):str(v) for k,v in sorted(_cache.items())}}
json.dump(out,open(f"{wd}/inflow_jump.json","w"),indent=2)
print("wrote inflow_jump.json")
