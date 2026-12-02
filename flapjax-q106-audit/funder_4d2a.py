import json, subprocess, time
BLAST="https://bsc-mainnet.public.blastapi.io"
def batch(calls,url=BLAST):
    payload=[{"jsonrpc":"2.0","id":i,"method":m,"params":p} for i,(m,p) in enumerate(calls)]
    for attempt in range(16):
        p=subprocess.run(["curl","-s","--max-time","90","-H","Content-Type: application/json","-d",json.dumps(payload),url],capture_output=True,text=True)
        try:
            dd=json.loads(p.stdout)
            if isinstance(dd,dict) and "error" in dd: time.sleep(4+attempt*3); continue
            m={x["id"]:x for x in dd}
            if all(m[j].get("result") is not None for j in range(len(calls))): return [m[j]["result"] for j in range(len(calls))]
            time.sleep(4+attempt*3)
        except Exception: time.sleep(4+attempt*3)
    raise RuntimeError("fail")
R="0x4d2a5410f0d0733c0448e91e47608ebdc918a806"
latest=int(batch([("eth_blockNumber",[])])[0],16)
lo,hi=123178503,latest
print("latest",latest,flush=True)
while hi-lo>1:
    mid=(lo+hi)//2
    b=int(batch([("eth_getBalance",[R,hex(mid)])])[0],16)
    if b>0: hi=mid
    else: lo=mid
    print("lo",lo,"hi",hi,flush=True)
print("first credit block",hi)
json.dump({"addr":R,"first_credit_block":hi}, open("q106/funder_4d2a.json","w"))
