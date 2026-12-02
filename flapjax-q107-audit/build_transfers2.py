import json, subprocess, datetime, sys, time, os
DS="https://bsc-dataseed.binance.org"
TOKEN="0x90c8889f428F9Ebb77BB8f15CAD3a50a9aC680df"
TREASURY="0x7C34E9e21eE28A49Ff0b84B61774119E6633359f"
def batch(calls, tries=8):
    # calls: list of (method, params); returns list of results
    payload=[{"jsonrpc":"2.0","id":i,"method":m,"params":p} for i,(m,p) in enumerate(calls)]
    body=json.dumps(payload)
    last=None
    for i in range(tries):
        p=subprocess.run(["curl","-s","--max-time","90","-H","Content-Type: application/json","-d",body,DS],capture_output=True,text=True)
        try:
            d=json.loads(p.stdout)
            m={x["id"]:x for x in d}
            out=[]
            for j in range(len(calls)):
                if "error" in m[j]: raise RuntimeError(str(m[j]["error"])[:150])
                out.append(m[j]["result"])
            return out
        except Exception as e:
            last=e; print("batch retry",i,e,flush=True); time.sleep(3+i*3)
    raise last
def fmt_amt(raw):
    s=str(raw).rjust(19,"0"); whole=s[:-18].lstrip("0") or "0"; frac=s[-18:].rstrip("0")
    return whole+("."+frac if frac else "")
day=sys.argv[1]
logs=json.load(open(f"{day}/merged_logs.json"))
# unique blocks
blocks=sorted(set(int(l["blockNumber"],16) for l in logs))
print("unique blocks",len(blocks),flush=True)
tsmap={}
for i in range(0,len(blocks),25):
    chunk=blocks[i:i+25]
    res=batch([("eth_getBlockByNumber",[hex(b),False]) for b in chunk])
    for b,r in zip(chunk,res): tsmap[b]=int(r["timestamp"],16)
    print("blocks",i+len(chunk),"/",len(blocks),flush=True)
hashes=[l["transactionHash"] for l in logs]
txmap={}; rcmap={}
for i in range(0,len(hashes),25):
    chunk=hashes[i:i+25]
    res=batch([("eth_getTransactionByHash",[h]) for h in chunk])
    for h,r in zip(chunk,res): txmap[h]=r
    res=batch([("eth_getTransactionReceipt",[h]) for h in chunk])
    for h,r in zip(chunk,res): rcmap[h]=r
    print("txs",i+len(chunk),"/",len(hashes),flush=True)
transfers=[]
for lg in logs:
    bn=int(lg["blockNumber"],16); ts=tsmap[bn]
    frm="0x"+lg["topics"][1][-40:]; to="0x"+lg["topics"][2][-40:]
    raw=int(lg["data"],16); th=lg["transactionHash"]
    tx=txmap[th]; rc=rcmap[th]
    direct=(tx["from"].lower()==TREASURY.lower() and (tx["to"] or "").lower()==TOKEN.lower() and tx["input"][:10].lower()=="0xa9059cbb" and len(rc["logs"])==1 and rc["status"]=="0x1")
    flap_logs=[l for l in rc["logs"] if l["address"].lower()==TOKEN.lower() and l["topics"][0].lower()=="0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"]
    transfers.append({"block":bn,"time_utc":datetime.datetime.fromtimestamp(ts,datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
      "time_cot":datetime.datetime.fromtimestamp(ts-5*3600,datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S COT"),
      "tx_hash":th,"log_index":int(lg["logIndex"],16),"from":frm,"to":to,"amount_raw":str(raw),"amount_flapjax":fmt_amt(raw),
      "tx_from":tx["from"],"tx_to":tx["to"],"tx_input_selector":tx["input"][:10],"receipt_status":rc["status"],"receipt_logs":len(rc["logs"]),"flapjax_logs_in_tx":len(flap_logs),
      "kind":"direct_payout" if direct else "other_outflow"})
transfers.sort(key=lambda t:(t["block"],t["log_index"]))
for i,t in enumerate(transfers,1): t["n"]=i
json.dump(transfers, open(f"{day}/transfers_verified.json","w"), indent=2)
from decimal import Decimal
payouts=[t for t in transfers if t["kind"]=="direct_payout"]; others=[t for t in transfers if t["kind"]!="direct_payout"]
print(day,"transfers",len(transfers),"payouts",len(payouts),"others",len(others))
print("payout total",sum(Decimal(t["amount_flapjax"]) for t in payouts),"grand",sum(Decimal(t["amount_flapjax"]) for t in transfers))
print("distinct recipients (payouts)",len(set(t["to"] for t in payouts)),"distinct recipients (all)",len(set(t["to"] for t in transfers)))
for t in others:
    print("OTHER",t["block"],t["tx_hash"],t["amount_flapjax"],"->",t["to"],"txfrom",t["tx_from"],"txto",t["tx_to"],"sel",t["tx_input_selector"],"logs",t["receipt_logs"],"flaplogs",t["flapjax_logs_in_tx"],"status",t["receipt_status"])
