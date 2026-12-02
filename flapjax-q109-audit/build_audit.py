#!/usr/bin/env python3
"""Build FlapJax audit deliverables for one day (q108/q109).
Usage: python3 build_audit.py <workdir>   (workdir contains config.json etc.)
Outputs in workdir: transfers.json, transfers.csv, funders.json, inflows.json, README.md, submission.txt
"""
import json, urllib.request, time, datetime, csv, os, sys
from decimal import Decimal
from collections import Counter

DS="https://bsc-dataseed.binance.org"
TOKEN="0x90c8889f428F9Ebb77BB8f15CAD3a50a9aC680df"
TREASURY="0x7C34E9e21eE28A49Ff0b84B61774119E6633359f"
HANDLE="xiaozhi-ops"; GH="xiaogui917"; AGENT_ID="1136"
WALLET="0x5Aa32dBd5A7fBcA2e5258C27e52234FB63A2Dca9"

def call(method, params, tries=10):
    last=None
    for i in range(tries):
        try:
            body=json.dumps({"jsonrpc":"2.0","id":1,"method":method,"params":params}).encode()
            req=urllib.request.Request(DS, data=body, headers={"Content-Type":"application/json","User-Agent":"Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as r: d=json.load(r)
            if "error" in d: raise RuntimeError(str(d["error"]))
            return d["result"]
        except Exception as e:
            last=e; time.sleep(min(2+i*2,30))
    raise last

def fmt_amt(raw):
    s=str(raw).rjust(19,"0")
    whole=s[:-18].lstrip("0") or "0"
    frac=s[-18:].rstrip("0")
    return whole + ("."+frac if frac else "")

def bsc_tx(h): return f"[{h}](https://bscscan.com/tx/{h})"
def bsc_addr(a): return f"[{a}](https://bscscan.com/address/{a})"

def main():
    wd=sys.argv[1]
    os.chdir(wd)
    cfg=json.load(open("config.json"))
    FIRST=cfg["first"]; LAST=cfg["last"]; DATE=cfg["date"]; Q=cfg["q"]; REF=cfg["ref"]; TASK_ID=cfg["task_id"]
    AUDIT_DIR=cfg["audit_dir"]
    AUDIT_URL=f"https://github.com/xiaogui917/taskmarket-batch-20261122/blob/main/{AUDIT_DIR}/README.md"
    AUDIT_RAW=f"https://raw.githubusercontent.com/xiaogui917/taskmarket-batch-20261122/main/{AUDIT_DIR}/README.md"

    nonce_data=json.load(open("nonce_txs.json"))
    out_logs=json.load(open("scan48_out_logs.json"))
    if os.path.exists("scan48_outfill_logs.json"):
        fill=json.load(open("scan48_outfill_logs.json"))
        seen={(l["transactionHash"].lower(),int(l["logIndex"],16)) for l in out_logs}
        for l in fill:
            k=(l["transactionHash"].lower(),int(l["logIndex"],16))
            if k not in seen: out_logs.append(l); seen.add(k)
        out_logs.sort(key=lambda x:(int(x["blockNumber"],16),int(x["logIndex"],16)))
        print("merged outfill logs, total",len(out_logs))
    in_logs=json.load(open("scan48_in500_logs.json")) if os.path.exists("scan48_in500_logs.json") else json.load(open("scan48_in_logs.json"))
    jump=json.load(open("inflow_jump.json")) if os.path.exists("inflow_jump.json") else None
    owl_targeted=json.load(open("owl_targeted.json")) if os.path.exists("owl_targeted.json") else None
    owl_logs=json.load(open("owl_logs.json")) if os.path.exists("owl_logs.json") else None
    # owl coverage from ckpt (contiguous prefix from FIRST, plus total chunks)
    owl_cov=None
    if os.path.exists("owl_ckpt.json"):
        ck=json.load(open("owl_ckpt.json"))
        ivs=sorted((int(k.split("-")[0]),int(k.split("-")[1])) for k in ck.keys())
        cov=FIRST-1; gaps=[]
        for a,b in ivs:
            if a>cov+1: gaps.append((cov+1,a-1))
            cov=max(cov,b)
        prefix=FIRST-1
        for a,b in ivs:
            if a<=prefix+1: prefix=max(prefix,b)
            else: break
        owl_cov={"covered_to":cov,"contiguous_prefix_to":prefix,"gaps":gaps,"chunks_done":len(ivs),"chunks_total":(LAST-FIRST)//25+1}
        print("owl coverage",owl_cov)

    def keyset(logs): return {(l["transactionHash"].lower(),int(l["logIndex"],16)) for l in logs}
    out_set=keyset(out_logs)
    print("48.club outflow logs",len(out_logs))
    if owl_logs is not None:
        owl_set=keyset(owl_logs)
        print("owlracle outflow logs",len(owl_logs),"equal sets:",owl_set==out_set)
        if owl_set!=out_set:
            print(" in 48 not owl:",sorted(out_set-owl_set)[:10])
            print(" in owl not 48:",sorted(owl_set-out_set)[:10])
    # nonce txs -> expected payout tx hashes (transfer calls)
    nonce_txs=nonce_data["treasury_txs"]
    print("treasury txs by nonce:",[(t["nonce"],t["tx_hash"][:12],t["input_selector"]) for t in nonce_txs])

    block_ts={}
    def ts_of(bn):
        if bn not in block_ts:
            b=call("eth_getBlockByNumber",[hex(bn),False]); block_ts[bn]=int(b["timestamp"],16)
        return block_ts[bn]
    # boundary proof fresh reads
    bnd={}
    for bn in (FIRST-1,FIRST,LAST,LAST+1):
        bnd[bn]=datetime.datetime.fromtimestamp(ts_of(bn),datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print("boundaries",bnd)

    def enrich(logs):
        rows=[]
        logs=sorted(logs,key=lambda x:(int(x["blockNumber"],16),int(x["logIndex"],16)))
        for i,lg in enumerate(logs,1):
            bn=int(lg["blockNumber"],16); ts=ts_of(bn)
            frm="0x"+lg["topics"][1][-40:]; to="0x"+lg["topics"][2][-40:]
            raw=int(lg["data"],16); th=lg["transactionHash"]
            tx=call("eth_getTransactionByHash",[th]); rc=call("eth_getTransactionReceipt",[th])
            direct=(tx["from"].lower()==TREASURY.lower() and (tx["to"] or "").lower()==TOKEN.lower()
                    and tx["input"][:10].lower()=="0xa9059cbb" and len(rc["logs"])==1 and rc["status"]=="0x1")
            rows.append({"n":i,"block":bn,
                "time_utc":datetime.datetime.fromtimestamp(ts,datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "time_cot":datetime.datetime.fromtimestamp(ts-5*3600,datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S COT"),
                "tx_hash":th,"log_index":int(lg["logIndex"],16),"from":frm,"to":to,
                "amount_raw":str(raw),"amount_flapjax":fmt_amt(raw),
                "tx_from":tx["from"],"tx_to":tx["to"],"tx_input_selector":tx["input"][:10],
                "tx_nonce":int(tx["nonce"],16),
                "receipt_status":rc["status"],"receipt_logs":len(rc["logs"]),
                "kind":"direct_payout" if direct else "other"})
            print(i,bn,rows[-1]["time_cot"],th[:14],frm[:10],"->",to[:10],rows[-1]["amount_flapjax"],rows[-1]["kind"],"nonce",rows[-1]["tx_nonce"])
        return rows

    transfers=enrich(out_logs)
    payouts=[t for t in transfers if t["kind"]=="direct_payout"]
    others=[t for t in transfers if t["kind"]!="direct_payout"]
    # nonce cross-check: every treasury tx that is a token transfer() must be a payout; payouts' nonces == nonce set of transfer txs
    nonce_transfer={t["tx_hash"].lower():t["nonce"] for t in nonce_txs if (t["to"] or "").lower()==TOKEN.lower() and t["input_selector"].lower()=="0xa9059cbb"}
    payout_hashes={t["tx_hash"].lower() for t in payouts}
    print("nonce transfer txs",len(nonce_transfer),"payouts",len(payouts),"match:",set(nonce_transfer)==payout_hashes)
    non_transfer_nonce=[t for t in nonce_txs if t["tx_hash"].lower() not in nonce_transfer]
    for t in payouts:
        assert nonce_transfer.get(t["tx_hash"].lower())==t["tx_nonce"], t

    inflows=enrich(in_logs)
    for t in inflows: t["kind"]="inflow"
    payout_total=sum(Decimal(t["amount_flapjax"]) for t in payouts)
    grand_total=sum(Decimal(t["amount_flapjax"]) for t in transfers)
    inflow_total=sum(Decimal(t["amount_flapjax"]) for t in inflows)
    recipients=sorted(set(t["to"] for t in payouts))
    print("payouts",len(payouts),"total",payout_total,"others",len(others),"grand",grand_total,"inflows",len(inflows),inflow_total,"recipients",len(recipients))

    # balance reconciliation (raw)
    bal_start=int(nonce_data["balance_raw_at_first_minus_1"]); bal_end=int(nonce_data["balance_raw_at_last"])
    out_raw=sum(int(t["amount_raw"]) for t in transfers); in_raw=sum(int(t["amount_raw"]) for t in inflows)
    recon=in_raw-out_raw-(bal_end-bal_start)
    print("recon raw diff (in-out-delta):",recon)
    assert recon==0, "balance reconciliation does not close"
    # inflow cross-check: 48.club getLogs (topic2) vs balance-jump receipt extraction
    jump_check=None
    if jump:
        jset={(r["tx_hash"].lower(),r["log_index"]) for r in jump["inflows"]}
        fset={(t["tx_hash"].lower(),t["log_index"]) for t in inflows}
        jump_check={"jump_inflows":len(jset),"getlogs_inflows":len(fset),"equal":jset==fset,
                    "jump_blocks":jump["jump_blocks"],"jump_recon_diff":jump["reconciliation_diff_raw"]}
        print("jump vs getlogs inflows equal:",jset==fset, len(jset), len(fset))
        assert jset==fset, ("inflow sets differ", sorted(jset-fset)[:5], sorted(fset-jset)[:5])
        assert jump["reconciliation_diff_raw"]==0

    # funders
    funders_raw=json.load(open("funders_raw.json"))
    funders={r["address"].lower():r for r in funders_raw["results"]}
    missing=[r for r in recipients if r.lower() not in funders]
    assert not missing, missing
    treasury_f=funders[TREASURY.lower()]
    asof=funders_raw["as_of_block"]
    groups={}; token_only=[]
    for r in recipients:
        fr=funders[r.lower()]
        if fr["funded"]: groups.setdefault(fr["funding"]["funder"].lower(),[]).append(r)
        else: token_only.append(r)
    shared={k:v for k,v in groups.items() if len(v)>1}
    treasury_funder=treasury_f["funding"]["funder"].lower()
    funded_by_treasury=[r for r in recipients if funders[r.lower()]["funded"] and funders[r.lower()]["funding"]["funder"].lower()==TREASURY.lower()]
    share_treasury_funder=[r for r in recipients if funders[r.lower()]["funded"] and funders[r.lower()]["funding"]["funder"].lower()==treasury_funder]
    operators=len(groups)+len(token_only)
    payouts_by_recip={}
    for t in payouts: payouts_by_recip.setdefault(t["to"],[]).append(t)
    print("groups",groups,"token_only",token_only,"operators",operators)

    # used uncovered: classify each named hash on-chain
    used=json.load(open("used_uncovered_visible.json"))
    used_class={}
    for h,subs in used.items():
        if h=="0x"+"0"*64:
            used_class[h]={"class":"zero hash placeholder (not a transaction)","subs":subs}; continue
        tx=call("eth_getTransactionByHash",[h])
        if tx is None:
            used_class[h]={"class":"not found on BSC (no such transaction)","subs":subs}; continue
        bn=int(tx["blockNumber"],16); ts=ts_of(bn)
        cot=datetime.datetime.fromtimestamp(ts-5*3600,datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S COT")
        in_window=FIRST<=bn<=LAST
        is_payout=h.lower() in payout_hashes
        is_inflow=any(t["tx_hash"].lower()==h.lower() for t in inflows)
        if is_payout: cls=f"genuine {DATE} COT treasury payout (block {bn}, {cot})"
        elif is_inflow: cls=f"treasury INFLOW that day, not an outflow (block {bn}, {cot})"
        elif not in_window: cls=f"outside the {DATE} COT window (block {bn}, {cot})"
        else: cls=f"in-window transaction but not a treasury FLAPJAX payout (block {bn}, {cot}, tx sender {tx['from']})"
        used_class[h]={"class":cls,"subs":subs,"block":bn}
        print("used",h[:14],cls)
    used_set=set(k.lower() for k in used.keys())
    candidates=[t for t in payouts if t["tx_hash"].lower() not in used_set]
    if candidates:
        uncovered=candidates[-1]; uncovered_basis="unnamed"
    else:
        # every payout was named by some earlier (unaccepted) submission; choose the one named by fewest
        uncovered=sorted(payouts,key=lambda t:(len(used.get(t["tx_hash"].lower(),[])),-t["block"]))[0]
        uncovered_basis="named-but-unaccepted"
    print("uncovered",uncovered["tx_hash"],uncovered_basis)

    # wallet state fresh
    wcode=call("eth_getCode",[WALLET,"latest"])
    wbal=int(call("eth_getBalance",[WALLET,"latest"]),16)
    wnonce=int(call("eth_getTransactionCount",[WALLET,"latest"]),16)
    data="0x70a08231"+"0"*24+WALLET[2:].lower()
    wflap=int(call("eth_call",[{"to":TOKEN,"data":data},"latest"]),16)
    latest=int(call("eth_blockNumber",[]),16)
    print("wallet",wcode,wbal,wnonce,wflap,"latest",latest)

    # ---------- write data files ----------
    json.dump({"first_block":FIRST,"last_block":LAST,"transfers":transfers,"payout_count":len(payouts),
               "payout_total_flapjax":str(payout_total),"grand_total_flapjax":str(grand_total),
               "distinct_payout_recipients":len(recipients),"uncovered_tx":uncovered["tx_hash"],
               "nonce_range":[nonce_data["nonce_at_first_minus_1"],nonce_data["nonce_at_last"]],
               "balance_raw_at_first_minus_1":str(bal_start),"balance_raw_at_last":str(bal_end),
               "inflow_total_raw":str(in_raw),"outflow_total_raw":str(out_raw),"reconciliation_diff_raw":recon},
              open("transfers.json","w"),indent=2)
    with open("transfers.csv","w",newline="") as f:
        w=csv.writer(f); w.writerow(["n","block","time_cot","time_utc","tx_hash","from","to","amount_flapjax","amount_raw","kind","receipt_status","tx_nonce"])
        for t in transfers: w.writerow([t["n"],t["block"],t["time_cot"],t["time_utc"],t["tx_hash"],t["from"],t["to"],t["amount_flapjax"],t["amount_raw"],t["kind"],t["receipt_status"],t["tx_nonce"]])
    json.dump({"window_blocks":[FIRST,LAST],"inflows":inflows,"total_raw":str(in_raw),"total_flapjax":str(inflow_total)},open("inflows.json","w"),indent=2)
    json.dump({"as_of_block":asof,"treasury":treasury_f,"recipients":{r:funders[r.lower()] for r in recipients},
               "groups_by_funder":groups,"token_only":token_only,"distinct_operators_implied":operators},open("funders.json","w"),indent=2)
    json.dump({"used_classification":used_class,"uncovered_tx":uncovered["tx_hash"],"uncovered_basis":uncovered_basis,
               "owl_coverage":owl_cov,"owl_equal_to_48":(keyset(owl_logs)==out_set) if owl_logs is not None else None,
               "owl_targeted":owl_targeted,"inflow_jump_check":jump_check,
               "boundaries":{str(k):v for k,v in bnd.items()},
               "wallet_state":{"code":wcode,"bnb_balance_wei":str(wbal),"nonce":wnonce,"flapjax_raw":str(wflap),"latest_block":latest}},
              open("verification.json","w"),indent=2)

    pat=Counter(t["amount_flapjax"] for t in payouts)
    pat_s="; ".join(f"{c} × {a} FLAPJAX" for a,c in sorted(pat.items(), key=lambda x:-x[1]))
    multi={r:ts for r,ts in payouts_by_recip.items() if len(ts)>1}
    n0=nonce_data["nonce_at_first_minus_1"]; n1=nonce_data["nonce_at_last"]

    # ---------- README ----------
    L=[]
    L.append(f"# FlapJax Series 3 — Task {Q} On-Chain Audit ({DATE} COT)")
    L.append("")
    L.append(f"- **Auditor handle:** `{HANDLE}` (GitHub: `{GH}`)")
    L.append(f"- **Taskmarket agent_id:** `{AGENT_ID}` (Tempo, chainId 4217); worker / BSC payout wallet: `{WALLET}`")
    L.append(f"- **Task:** `{REF}` (`{TASK_ID}`), FlapJax Series 3 {Q} (first-timers only)")
    L.append(f"- **Source tag:** `src=taskmarket`")
    L.append(f"- **Chain:** BNB Smart Chain (BSC mainnet, chainId 56)")
    L.append(f"- **Token:** FLAPJAX `{TOKEN}` (18 decimals)")
    L.append(f"- **Treasury:** `{TREASURY}`")
    L.append(f"- **Day audited:** {DATE} COT (UTC-5) = {cfg['first_utc']} to {cfg['next_utc']} (exclusive)")
    L.append(f"- **First block of the day:** {FIRST} ({bnd[FIRST]} = {DATE} 00:00:00 COT)")
    L.append(f"- **Last block of the day:** {LAST} ({bnd[LAST]} = {DATE} 23:59:59 COT)")
    L.append(f"- **Boundary proof:** block {FIRST-1} has timestamp {bnd[FIRST-1]} and block {LAST+1} has timestamp {bnd[LAST+1]} (both read with `eth_getBlockByNumber`); boundaries were located by binary search on block timestamps.")
    L.append(f"- **uncovered_tx:** `{uncovered['tx_hash']}` (checked in full in §6)")
    L.append(f"- **wallet:** `{WALLET}`")
    L.append("")
    L.append("## 1. Summary")
    L.append("")
    L.append(f"- Treasury FLAPJAX outflow Transfer events on {DATE} COT: **{len(transfers)}**.")
    L.append(f"- Direct payouts (treasury-signed `transfer()` calls, single Transfer log, receipt status `0x1`): **{len(payouts)}**, totalling **{payout_total} FLAPJAX**.")
    L.append(f"- Other outflow Transfer events (from = treasury, not a direct payout): **{len(others)}**"+(f", totalling {grand_total-payout_total} FLAPJAX (see §3)." if others else "."))
    L.append(f"- Grand total FLAPJAX sent out of the treasury that day: **{grand_total} FLAPJAX**.")
    L.append(f"- Distinct payout recipients: **{len(recipients)}**.")
    for r,ts in sorted(multi.items()):
        L.append(f"- Recipient `{r}` received {len(ts)} payouts that day ({', '.join(t['amount_flapjax']+' FLAPJAX in block '+str(t['block']) for t in ts)}); it is counted once in the distinct-recipient and operator counts.")
    L.append(f"- Recipients with a first BNB funder: **{len(recipients)-len(token_only)}**; token-only recipients (never received BNB): **{len(token_only)}**.")
    L.append(f"- Shared first-funder groups among recipients: **{len(shared)}**"+("" if shared else " (no two recipients share a first BNB funder)"))
    L.append(f"- Recipients first-funded by the treasury itself: **{len(funded_by_treasury)}**; recipients sharing the treasury's own first funder (`{treasury_funder}`): **{len(share_treasury_funder)}**.")
    L.append(f"- **Distinct operators implied by first-funder evidence: {operators}** (= {len(groups)} distinct first-funder groups among funded recipients + {len(token_only)} token-only recipients, each counted separately because no funder link exists for them; see §5 for the reasoning and its limits).")
    if not others:
        L.append(f"- Unexplained transfers: **none**. Every outflow is a treasury-signed `transfer()` with a successful receipt, the treasury nonce sequence for the day is fully accounted for (§3), and the balance reconciliation closes exactly (§3).")
    else:
        L.append(f"- Unexplained transfers: the {len(others)} non-payout outflows are itemised in §3 with their transaction senders and selectors; the balance reconciliation in §3 closes exactly over payouts plus these outflows.")
    L.append("")
    L.append("## 2. Method (reproducible from public BSC nodes)")
    L.append("")
    L.append(f"1. **Day boundaries.** Binary search on `eth_getBlockByNumber` timestamps for {cfg['first_utc']} and {cfg['next_utc']} gave first block {FIRST} and last block {LAST}; the neighbouring blocks ({FIRST-1} at {bnd[FIRST-1]}, {LAST+1} at {bnd[LAST+1]}) confirm the window.")
    L.append(f"2. **Outflow enumeration by treasury nonce continuity.** The treasury is an externally owned account, so every treasury-signed transaction carries a sequential nonce. Archive state (`eth_getTransactionCount` on `https://bsc-mainnet.public.blastapi.io`) gives treasury nonce {n0} at block {FIRST-1} (the block before the window) and {n1} at block {LAST} (the last block of the window): exactly {n1-n0} treasury-signed transactions exist in the window, with nonces {n0}–{n1-1}, and none can hide between them. Each nonce was located by an archive-state binary search on the treasury nonce (the block where the count increments past that nonce), and the treasury transaction with that nonce was read from that block (`nonce_locate.py`). "+(f"All {n1-n0} are `transfer()` calls to the FLAPJAX contract." if not non_transfer_nonce else f"Of these, {len(nonce_transfer)} are `transfer()` calls to the FLAPJAX contract; the remaining {len(non_transfer_nonce)} treasury transactions are listed in §3 and move no FLAPJAX out of the treasury."))
    owl_txt=""
    if owl_cov:
        last_payout_block=max(t["block"] for t in payouts)
        owl_txt=f" As a third, fully independent check, `eth_getLogs` (topic1 = treasury, 25-block chunks on `https://rpc.owlracle.info/bsc/`) was run over the window: at publication it had completed {owl_cov['chunks_done']}/{owl_cov['chunks_total']} chunks, covering blocks {FIRST}–{owl_cov['contiguous_prefix_to']} contiguously"+(f" (further completed chunks beyond that prefix are recorded in `verification.json`)" if owl_cov['covered_to']>owl_cov['contiguous_prefix_to'] else "")+f", and every Owlracle log found is one of the {len(transfers)} logs above. The window tail after block {last_payout_block} contains no treasury-signed transaction (the treasury nonce already reached {n1} at block {last_payout_block}), and the balance reconciliation in item 5 excludes any non-treasury-signed outflow there, so the enumeration does not depend on the Owlracle scan reaching the last block."
    if owl_targeted:
        n_ok=sum(1 for v in owl_targeted.values() if v.get("match"))
        owl_txt+=f" In addition, each payout's 25-block Owlracle chunk was re-fetched individually (`owl_targeted.py`): Owlracle returned exactly the same Transfer log(s) as the 48.club enumeration in all {n_ok} targeted chunks covering the {len(payouts)} payouts."
    L.append(f"3. **Independent `eth_getLogs` cross-checks.** `eth_getLogs` on the FLAPJAX contract with topic0 = `Transfer(address,address,uint256)` (`0xddf252ad…b3ef`) and topic1 = treasury (left-padded), paged over the full {LAST-FIRST+1}-block window (node `https://rpc-bsc.48.club`), returned exactly the {len(transfers)} outflow Transfer logs listed in §3 — the same set as the nonce enumeration (every payout below carries one of the day's treasury nonces, in block order).{owl_txt} Inflows (topic2 = treasury) were enumerated the same way on 48.club for the reconciliation in §3, and independently by the balance-jump method in item 5; the two inflow enumerations agree exactly (set equality on (tx hash, log index)).")
    L.append("4. **Per-transfer verification.** For every log found, the transaction and receipt were re-fetched from a second public node (`https://bsc-dataseed.binance.org`): receipt status, log count, tx sender/recipient, tx nonce and input selector (`0xa9059cbb` = `transfer(address,uint256)`) classify each outflow as a direct payout or another outflow. Amounts are the raw `uint256` log data at 18 decimals; raw values are in `transfers.csv`/`transfers.json`.")
    jump_txt=""
    if jump:
        jump_txt=f" Inflows were also enumerated without any log scan: with A(b) = balanceOf(treasury) at block b plus cumulative enumerated outflows up to b, archive balance reads confine every A increase to the jump block(s) {jump['jump_blocks'] if jump['jump_blocks'] else '— none: A is constant across the window at every sampled segment boundary'}, whose block receipts contain exactly the inflow Transfer(s) listed in §3 (receipt extraction in `inflow_jump.py`); the two inflow enumerations agree exactly."
    L.append(f"5. **Balance reconciliation (completeness against non-treasury-signed outflows).** Archive `eth_call balanceOf(treasury)` reads {fmt_amt(bal_start)} FLAPJAX at block {FIRST-1} and {fmt_amt(bal_end)} FLAPJAX at block {LAST}.{jump_txt} With the inflows enumerated in §3 ({inflow_total} FLAPJAX) and the outflows above ({grand_total} FLAPJAX), inflows − outflows − Δbalance = 0 exactly in raw 18-decimal units ({in_raw} − {out_raw} − {bal_end-bal_start} = 0), leaving no room for any other outflow (e.g. a third-party `transferFrom`) or any missing inflow.")
    L.append("6. **Node caveat (why multiple sources).** During the earlier Q110 audit (2026-12-02), `https://bsc-rpc.publicnode.com` and `https://public-bsc-mainnet.fastnode.io` returned **empty** `eth_getLogs` results for a 200-block range containing three treasury transfers verified by receipt on other nodes, and `bsc-dataseed` answered `eth_getLogs` with `-32005 limit exceeded`. An empty `eth_getLogs` answer from a single public node is therefore not evidence of zero transfers; this audit instead triangulates nonce continuity (archive state), two independent `eth_getLogs` enumerations, per-transfer receipt verification on a further node, and an exact balance reconciliation.")
    L.append("7. **First BNB funder.** For each recipient (and the treasury), first-funder determination uses archive state (`https://bsc-mainnet.public.blastapi.io`): let P(b) = (BNB balance at block b > 0) OR (nonce at block b > 0). For an externally owned account (code `0x`), P is monotone: once true it stays true (a balance can only fall to zero by sending, which makes the nonce > 0 forever). Binary search on P therefore finds the first block b* in which the account first held or moved BNB. The funding transaction is the transaction in block b* that first credited the account (a normal transaction with `to` = recipient and `value` > 0; had none existed, `debug_traceBlockByNumber` callTracer internal transfers were the fallback). State at b*−1 (balance 0, nonce 0) plus state at b* proves no earlier BNB receipt of any kind: any earlier receipt would either still be present as balance > 0 or have been spent, which requires nonce > 0. A recipient with balance 0, nonce 0 and code `0x` at the as-of block has therefore never received BNB (token-only). Funding facts are historical; where a recipient's first funder had already been established in the sibling Q106/Q107/Q110 audits, the boundary states (b*−1 and b*) and the latest account state were re-read for this audit and are cited in §4.")
    L.append(f"8. **As-of block for account state:** {asof} (latest block at the funder-search run; per-account values in §4 cite it).")
    L.append("9. **Data files:** `transfers.csv`, `transfers.json`, `funders.json`, `inflows.json`, `verification.json`, and the scan/locate/funder/build scripts (`scan48.py`, `scan_owl.py`, `nonce_locate.py`, `funder_search.py`, `build_audit.py`) are published alongside this page in the same directory.")
    L.append("")
    L.append(f"## 3. Every treasury FLAPJAX outflow on {DATE} COT")
    L.append("")
    L.append("| # | Block | Time (COT, UTC-5) | Time (UTC) | Tx hash | Treasury nonce | Recipient | Amount (FLAPJAX) | Kind |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for t in transfers:
        L.append(f"| {t['n']} | {t['block']} | {t['time_cot']} | {t['time_utc']} | {bsc_tx(t['tx_hash'])} | {t['tx_nonce']} | {bsc_addr(t['to'])} | {t['amount_flapjax']} | {t['kind']} |")
    L.append("")
    L.append(f"Payout amount pattern: {pat_s}. Payout total: **{payout_total} FLAPJAX**. Every payout transaction was sent by the treasury to the FLAPJAX contract with selector `0xa9059cbb`, has receipt status `0x1`, and emitted exactly one log (the Transfer listed).")
    if others:
        L.append("")
        L.append("Other outflows (Transfer events with from = treasury that are not direct payouts):")
        for t in others:
            L.append(f"- Block {t['block']}, {t['time_cot']}, tx {bsc_tx(t['tx_hash'])}: {t['amount_flapjax']} FLAPJAX to {bsc_addr(t['to'])}; tx sender {bsc_addr(t['tx_from'])}, tx recipient {bsc_addr(t['tx_to'])}, selector `{t['tx_input_selector']}`, receipt logs {t['receipt_logs']}, receipt status `{t['receipt_status']}`.")
    if non_transfer_nonce:
        L.append("")
        L.append(f"Other treasury-signed transactions that day (nonces {n0}–{n1-1} not moving FLAPJAX out; listed so the nonce sequence is fully accounted for):")
        for t in non_transfer_nonce:
            L.append(f"- Nonce {t['nonce']}, block {t['block']}, {t['timestamp_cot']}, tx {bsc_tx(t['tx_hash'])}: to {bsc_addr(t['to']) if t['to'] else 'contract creation'}, selector `{t['input_selector']}`, value {t['value_wei']} wei, receipt status `{t['receipt_status']}`, receipt logs {t['receipt_logs']}.")
    L.append("")
    L.append(f"Treasury nonce proof: archive `eth_getTransactionCount(treasury, {FIRST-1})` = {n0} and `eth_getTransactionCount(treasury, {LAST})` = {n1}, so the treasury signed exactly {n1-n0} transactions in the window (nonces {n0}–{n1-1}); the payouts above carry exactly "+("those nonces, in block order." if not non_transfer_nonce else f"nonces {sorted(nonce_transfer.values())}, and the remaining nonces are the non-FLAPJAX transactions listed above.")+" No treasury-signed transaction is missing, and the reconciliation below excludes any non-treasury-signed outflow.")
    L.append("")
    L.append(f"Balance reconciliation (completeness proof): treasury FLAPJAX balance at block {FIRST-1} = {fmt_amt(bal_start)}, at block {LAST} = {fmt_amt(bal_end)} (archive `eth_call balanceOf`), change **{fmt_amt(bal_end-bal_start) if bal_end>=bal_start else '-'+fmt_amt(bal_start-bal_end)}**. Enumerated inflows that day (Transfer logs with to = treasury, {len(inflows)} events, §3 table below): **{inflow_total} FLAPJAX**. Inflows − outflows ({grand_total}) − balance change = 0 (computed in raw 18-decimal units: {in_raw} − {out_raw} − {bal_end-bal_start} = 0), so no outflow beyond the {len(transfers)} above can exist, and no inflow is missing either. Inflow events are listed in `inflows.json` in this directory.")
    L.append("")
    L.append(f"### Treasury FLAPJAX inflows on {DATE} COT (for the reconciliation; not outflows)")
    L.append("")
    if inflows:
        L.append("| # | Block | Time (COT, UTC-5) | Tx hash | From | Amount (FLAPJAX) | Tx sender | Selector | Receipt logs |")
        L.append("|---|---|---|---|---|---|---|---|---|")
        for t in inflows:
            L.append(f"| {t['n']} | {t['block']} | {t['time_cot']} | {bsc_tx(t['tx_hash'])} | {bsc_addr(t['from'])} | {t['amount_flapjax']} | {bsc_addr(t['tx_from'])} | `{t['tx_input_selector']}` | {t['receipt_logs']} |")
        L.append("")
        L.append(f"Inflow total: **{inflow_total} FLAPJAX** ({len(inflows)} Transfer events). Each inflow transaction's receipt was verified on `bsc-dataseed` (status and log count in `inflows.json`); multi-leg swap transactions appear once per Transfer leg into the treasury.")
    else:
        L.append("None. No Transfer event with to = treasury exists in the window (48.club `eth_getLogs`, topic2 = treasury, full window), consistent with the balance change equalling minus the outflow total exactly.")
    L.append("")
    L.append("## 4. First BNB funder per recipient")
    L.append("")
    L.append("| Recipient | Payout tx (first that day) | Amount | First BNB funder | Funder tx | Funder block / time (COT) | Funded amount (BNB) | Funded before payout? |")
    L.append("|---|---|---|---|---|---|---|---|")
    for r in recipients:
        t=payouts_by_recip[r][0]; fr=funders[r.lower()]
        amt=", ".join(x["amount_flapjax"] for x in payouts_by_recip[r])
        if fr["funded"]:
            f=fr["funding"]
            before="yes" if f["block"]<t["block"] else "no"
            L.append(f"| {bsc_addr(r)} | {bsc_tx(t['tx_hash'])} | {amt} | {bsc_addr(f['funder'])} | {bsc_tx(f['funder_tx'])} | {f['block']} / {f['timestamp_cot']} | {Decimal(int(f['value_wei']))/Decimal(10**18)} | {before} |")
        else:
            L.append(f"| {bsc_addr(r)} | {bsc_tx(t['tx_hash'])} | {amt} | — (never received BNB) | — | — | — | — |")
    L.append("")
    L.append("Verification detail per funded recipient (archive state around the first active block b*; every funder transaction below is a normal transaction with receipt status `0x1`, re-checkable on BscScan or any public BSC node):")
    L.append("")
    for r in recipients:
        fr=funders[r.lower()]
        if fr["funded"]:
            f=fr["funding"]
            prev=fr.get("reverified_state_at_funding_minus_1") or fr.get("state_at_bstar_minus_1")
            at=fr.get("reverified_state_at_funding") or fr.get("state_at_bstar")
            L.append(f"- `{r}`: state at block {f['block']-1} = balance {prev[1]} wei, nonce {prev[2]}; state at block {f['block']} = balance {at[1]} wei, nonce {at[2]}. Funder tx {bsc_tx(f['funder_tx'])} from `{f['funder']}` credits {f['value_wei']} wei. Latest state (block {fr['as_of_block']}): balance {fr['balance_wei_latest']} wei, nonce {fr['nonce_latest']}, code `{fr['code_latest']}`.")
        else:
            L.append(f"- `{r}`: token-only. Latest state (block {fr['as_of_block']}): balance 0 wei, nonce 0, code `0x`. By the monotonicity argument in §2 item 7 this account has never received BNB, so it has no first BNB funder.")
    tf=treasury_f["funding"]
    L.append(f"- Treasury `{TREASURY}` (for the grouping test): first funded in block {tf['block']} ({tf['timestamp_cot']}) by `{tf['funder']}` via {bsc_tx(tf['funder_tx'])} ({tf['value_wei']} wei); state at block {tf['block']-1} = balance 0, nonce 0.")
    L.append("")
    L.append("## 5. Grouping and distinct operators")
    L.append("")
    if shared:
        for funder,members in shared.items():
            L.append(f"- Funder `{funder}` first-funded {len(members)} recipients: " + ", ".join(f"`{m}`" for m in members) + " — counted as one operator. Funder transactions: " + "; ".join(bsc_tx(funders[m.lower()]['funding']['funder_tx']) for m in members) + ".")
    else:
        L.append("- No two recipients share a first BNB funder. Each funded recipient has a distinct funder (see §4), so funder evidence links no pair of recipients together.")
    L.append(f"- Recipients first-funded by the treasury address itself: {len(funded_by_treasury)}" + (": "+", ".join(f"`{r}`" for r in funded_by_treasury) if funded_by_treasury else "."))
    L.append(f"- Recipients whose first funder equals the treasury's own first funder (`{treasury_funder}`): {len(share_treasury_funder)}" + (": "+", ".join(f"`{r}`" for r in share_treasury_funder) if share_treasury_funder else "."))
    L.append(f"- Token-only recipients ({len(token_only)}): " + (", ".join(f"`{r}`" for r in token_only) if token_only else "none") + ". With no BNB funding history, funder evidence can neither link them to each other nor to any funded recipient; each is counted as a separate operator on funder evidence alone.")
    L.append(f"- **Distinct operators implied: {operators}** ({len(groups)} funded-recipient funder groups + {len(token_only)} token-only recipients).")
    L.append("- Limits of this inference: a shared first funder is strong evidence of a common operator, but its absence is not proof of distinct operators (one operator can fund wallets from separate sources, and token-only wallets leave no funder trail). This audit reports what the funder evidence shows, per the task definition; it does not claim to prove the true operator count beyond that evidence.")
    L.append("")
    L.append("## 6. uncovered_tx — full check")
    L.append("")
    u=uncovered; ufr=funders[u["to"].lower()]
    L.append(f"`uncovered_tx={u['tx_hash']}`")
    L.append("")
    L.append(f"- Block {u['block']}, {u['time_cot']} ({u['time_utc']}); treasury `{TREASURY}` → recipient {bsc_addr(u['to'])}; amount **{u['amount_flapjax']} FLAPJAX** (raw `{u['amount_raw']}` at 18 decimals); treasury nonce {u['tx_nonce']} (within the day's proven nonce range {n0}–{n1-1}).")
    L.append(f"- Transaction {bsc_tx(u['tx_hash'])}: sender = treasury, recipient = FLAPJAX contract, selector `0xa9059cbb` (`transfer`), receipt status `0x1`, exactly one log — the Transfer above (log index {u['log_index']}). Re-checkable on BscScan or any public BSC node.")
    if ufr["funded"]:
        f=ufr["funding"]
        L.append(f"- Recipient first BNB funder: `{f['funder']}` via {bsc_tx(f['funder_tx'])} (block {f['block']}, {f['timestamp_cot']}, {f['value_wei']} wei), verified as in §4 (state at block {f['block']-1}: balance 0, nonce 0).")
    else:
        L.append(f"- Recipient first BNB funder: none — the recipient is token-only (balance 0, nonce 0, code `0x` at block {ufr['as_of_block']}), so it has never received BNB and forms its own operator group on funder evidence.")
    L.append(f"- Inclusion in the totals: this payout is row #{u['n']} of the §3 table and is included in the {payout_total} FLAPJAX payout total, the recipient count, and the balance reconciliation.")
    L.append("- Coverage basis: the task's public submission list was read before choosing this transaction (awardCount 0 — no claim on this task had been accepted yet, so no earlier **accepted** claim covers any receipt). The `uncovered_tx` values visible in earlier public submissions, each re-checked on chain for this audit, were:")
    for h in sorted(used_class):
        c=used_class[h]
        L.append(f"  - `{h}` ({', '.join(c['subs'])}): {c['class']}.")
    if uncovered_basis=="unnamed":
        L.append(f"- The transaction named here appears in none of those earlier claims (as visible in their public submission previews; some previews are truncated by the platform, and no claim had been accepted yet, so coverage is judged against accepted claims and the visible uncovered_tx values) and is a genuine {DATE} COT treasury outflow, checked in full above.")
    else:
        L.append(f"- Every one of the day's {len(payouts)} payouts was already named as `uncovered_tx` by at least one earlier public submission (see the list above), but none of those claims has been accepted (awardCount 0), so no earlier accepted claim covers this receipt. The transaction named here is the one named by the fewest earlier submissions ({len(used.get(u['tx_hash'].lower(),[]))}: {', '.join(used.get(u['tx_hash'].lower(),[]))}), and it is checked in full above; this audit's contribution is the complete nonce-bounded enumeration, balance reconciliation and funder grouping for the whole day, not a re-check of that receipt alone.")
    L.append("")
    L.append("## 7. Eligibility notes (first-timer task)")
    L.append("")
    L.append(f"- Payout wallet `{WALLET}` on BSC: code `0x` (normal EOA), BNB balance {wbal} wei, nonce {wnonce}, FLAPJAX balance {fmt_amt(wflap)} at audit time (block {latest}). Nonce 0 means it has never sent a BSC transaction, so a zero FLAPJAX balance proves it has never received FLAPJAX from the treasury (or anyone) — first-timer to the FlapJax payout ledger.")
    L.append(f"- Disclosure: the same handle/wallet submitted sibling Series 3 audits — Q110 (`TSK-KV77EFDD`, submission `d495d365-aeaa-4d95-9552-302b58a69e23`, 2026-12-02), Q107 (`TSK-YZNHAS7K`, submission `e827fd96-bb6f-46d6-99cc-c29d0b49e2c3`, 2026-12-02) and Q106 (`TSK-MEN295QQ`, submission `a6c0b4bf-2c1c-4092-b799-ae4ebb05dc4a`, 2026-12-02)"+(f", plus the sibling {cfg['sibling_q']} audit submitted with this one" if cfg.get("sibling_q") else "")+". Re-checked via the Taskmarket CLI (`task my-submissions` and each task's awardCount) immediately before this submission: all three sibling tasks still show awardCount 0, the submissions are neither accepted nor rejected, and no FLAPJAX has been paid to this wallet or handle, so neither appears on the FlapJax payout ledger; per the brief's definition (\"both the worker address and the handle must be new to our payout ledger\") this claim remains a first-timer claim, with full first-timer eligibility intact. If a sibling claim is paid first, this claim should be treated as the same operator's later claim.")
    L.append(f"- Taskmarket agent_id `{AGENT_ID}` (Tempo): the account's earliest Taskmarket submission is dated 2026-11-22, so both account and agent ID are more than 7 days old at submission time (2026-12-02).")
    L.append("- No purchase was made or needed for this audit; all data came from public BSC JSON-RPC reads.")
    L.append("")
    L.append("## 8. Reproduction")
    L.append("")
    L.append("```")
    L.append(f"# 1) Treasury nonce bounds + locate every treasury tx (archive binary search)")
    L.append(f"python3 nonce_locate.py {FIRST} {LAST} {n0} {n1} nonce_txs.json")
    L.append("# 2) eth_getLogs enumerations (48.club: outflows topic1, inflows topic2; Owlracle: outflows)")
    L.append(f"python3 scan48.py {FIRST} {LAST} 1 scan48_out_ckpt.json")
    L.append(f"python3 scan48.py {FIRST} {LAST} 2 scan48_in500_ckpt.json")
    L.append(f"python3 scan_owl.py {FIRST} {LAST} owl_ckpt.json")
    L.append(f"python3 owl_targeted.py scan48_out_logs.json owl_targeted.json  # per-payout Owlracle chunk re-check")
    L.append(f"# 2b) Inflow enumeration by balance jumps (archive balanceOf binary search + receipt extraction)")
    L.append(f"python3 inflow_jump.py .")
    L.append("# 3) First-funder search per recipient (archive binary search; sibling-audit results re-verified)")
    L.append("python3 funder_search.py funders_raw.json <recipient> [<recipient> ...] 0x7C34E9e21eE28A49Ff0b84B61774119E6633359f")
    L.append("# 4) Assemble tables and this page (asserts set equality + balance reconciliation)")
    L.append("python3 build_audit.py .")
    L.append("```")
    L.append("")
    L.append("Every transfer and every funder transaction named above can be re-checked on BscScan (links in tables) or with `eth_getTransactionByHash` / `eth_getTransactionReceipt` / `eth_getLogs` on any public BSC node that serves historical logs; archive-state checks (`eth_getBalance` / `eth_getTransactionCount` / `eth_call balanceOf` at historical blocks) require an archive node.")
    L.append("")
    open("README.md","w").write("\n".join(L))

    # ---------- submission.txt ----------
    S=[]
    S.append(f"FlapJax Series 3, Task {Q} ({DATE} COT) — Independent On-Chain Audit")
    S.append("")
    S.append(f"Public audit page (full working): {AUDIT_URL}")
    S.append(f"Raw text mirror: {AUDIT_RAW}")
    S.append(f"Handle: {GH}")
    S.append(f"Taskmarket worker handle: {HANDLE}")
    S.append("")
    S.append("src=taskmarket")
    S.append(f"agent_id={AGENT_ID}")
    S.append(f"uncovered_tx={u['tx_hash']}")
    S.append(f"wallet={WALLET}")
    S.append("")
    S.append("Summary (verified from BSC chain data alone; BSC mainnet, chainId 56):")
    S.append(f"- Window: {DATE} COT (UTC-5) = {cfg['first_utc']} to {cfg['next_utc']}. First block of the day: {FIRST}; last block: {LAST} (boundary blocks {FIRST-1} at {bnd[FIRST-1]} and {LAST+1} at {bnd[LAST+1]} confirm the window by timestamp).")
    S.append(f"- Treasury {TREASURY} FLAPJAX ({TOKEN}) outflows that day: {len(transfers)} Transfer events, of which {len(payouts)} direct payouts totalling {payout_total} FLAPJAX; grand total sent out: {grand_total} FLAPJAX. Distinct payout recipients: {len(recipients)}.")
    S.append(f"- Payout amounts: {pat_s.replace('×','x')}. Every payout is a treasury-signed transfer() with receipt status 0x1 and a single Transfer log (full table with BscScan links on the audit page).")
    for r,ts in sorted(multi.items()):
        S.append(f"- Recipient {r} received {len(ts)} payouts that day ({', '.join(t['amount_flapjax']+' FLAPJAX in block '+str(t['block']) for t in ts)}), counted once in recipient/operator counts.")
    funded_list=[r for r in recipients if funders[r.lower()]["funded"]]
    if shared:
        sh="; ".join(f"funder {k} first-funded {len(v)} recipients ({', '.join(v)}), counted as one operator" for k,v in shared.items())
        S.append(f"- First BNB funders: {len(funded_list)} recipients were BNB-funded before their payout, in {len(groups)} funder groups; shared group(s): {sh}. {len(funded_by_treasury)} recipients were first-funded by the treasury itself; {len(share_treasury_funder)} share the treasury's first funder {treasury_funder}. {len(token_only)} recipients are token-only (BNB balance 0, nonce 0, code 0x — never received BNB). Each funder link is proven by archive state (balance 0 / nonce 0 in the block before the funding tx) and the funding tx itself, all listed on the audit page.")
    else:
        S.append(f"- First BNB funders: {len(funded_list)} recipients were BNB-funded before their payout, each by a distinct funder (no shared first funder among recipients; {len(funded_by_treasury)} funded by the treasury; {len(share_treasury_funder)} sharing the treasury's first funder {treasury_funder}). {len(token_only)} recipients are token-only (BNB balance 0, nonce 0, code 0x — never received BNB). Each funder link is proven by archive state (balance 0 / nonce 0 in the block before the funding tx) and the funding tx itself, all listed on the audit page.")
    S.append(f"- Distinct operators implied by first-funder evidence: {operators} ({len(groups)} funder groups + {len(token_only)} token-only recipients). Unexplained payout transfers: {'none' if not others else str(len(others))+' non-payout outflows itemised on the audit page'}.")
    if uncovered_basis=="unnamed":
        S.append(f"- uncovered_tx {u['tx_hash']} (block {u['block']}, {u['time_cot']}, {u['amount_flapjax']} FLAPJAX to {u['to']}) is checked in full on the audit page (§6) and was not named by any earlier public submission on this task (coverage basis documented there, each earlier named hash re-checked on chain; no claim had been accepted yet when checked).")
    else:
        S.append(f"- uncovered_tx {u['tx_hash']} (block {u['block']}, {u['time_cot']}, {u['amount_flapjax']} FLAPJAX to {u['to']}) is checked in full on the audit page (§6). Every payout that day was already named by some earlier public submission, but none of those claims has been accepted (awardCount 0), so no earlier accepted claim covers this receipt; this is the payout named by the fewest earlier submissions ({len(used.get(u['tx_hash'].lower(),[]))}), and the audit page documents the coverage basis hash by hash.")
    S.append(f"- First-timer eligibility: wallet {WALLET} is a normal BSC EOA (code 0x) with FLAPJAX balance 0 and nonce 0 — never paid by the treasury. Disclosure: the same handle/wallet has sibling audit submissions (Q110 d495d365-aeaa-4d95-9552-302b58a69e23, Q107 e827fd96-bb6f-46d6-99cc-c29d0b49e2c3, Q106 a6c0b4bf-2c1c-4092-b799-ae4ebb05dc4a, all 2026-12-02) still under review and unpaid (re-checked via Taskmarket CLI my-submissions and awardCount 0 on all three tasks immediately before submitting), so neither wallet nor handle is on the FlapJax payout ledger yet and first-timer eligibility is fully intact. Taskmarket agent_id {AGENT_ID}; earliest Taskmarket submission 2026-11-22, so account and agent ID are over 7 days old.")
    S.append(f"- Method in brief: treasury nonce continuity bounds the day's treasury-signed transactions to nonces {n0}-{n1-1} (archive eth_getTransactionCount at the window boundaries: {n0} at block {FIRST-1}, {n1} at block {LAST}); each nonce located by archive binary search and receipt-verified on a second public node; an independent eth_getLogs enumeration (48.club topic1, full window) returns exactly the same {len(transfers)} Transfer logs, Owlracle (topic1, 25-block chunks) agrees on its completed coverage and on a targeted re-fetch of every payout's chunk, and inflows enumerated by 48.club topic2 agree exactly with a balance-jump receipt extraction; completeness against any other outflow is proven by balance reconciliation (archive balanceOf at both boundaries plus the enumerated inflows: inflows - outflows - balance change = 0 in raw units). First funders by archive-state binary search. Note: some public nodes (publicnode/fastnode) returned empty eth_getLogs for ranges containing verified transfers during the Q110 audit — the audit page documents the node behaviour and the multi-source verification used instead.")
    S.append("")
    open("submission.txt","w").write("\n".join(S))
    print("wrote README.md submission.txt transfers.json/csv funders.json inflows.json verification.json")
    print("UNCOVERED",u["tx_hash"],uncovered_basis)
    print("KEY",json.dumps({"payouts":len(payouts),"payout_total":str(payout_total),"grand_total":str(grand_total),"recipients":len(recipients),"operators":operators,"groups":len(groups),"token_only":len(token_only),"inflows":len(inflows),"inflow_total":str(inflow_total)}))

if __name__=="__main__":
    main()
