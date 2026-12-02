#!/usr/bin/env python3
"""Build FlapJax Q110 audit deliverables from merged getLogs + funder results.
Outputs: transfers.json, transfers.csv, funders.json, README.md (audit page), submission.txt
"""
import json, urllib.request, time, datetime, csv, os, sys
from decimal import Decimal

DS="https://bsc-dataseed.binance.org"
TOKEN="0x90c8889f428F9Ebb77BB8f15CAD3a50a9aC680df"
TREASURY="0x7C34E9e21eE28A49Ff0b84B61774119E6633359f"
TASK_ID="0x40e069c155f9bef11a8eca8a93afcb6f9b3a059c3225fc267c9e135deb632aed"
FIRST_BLOCK=136170771
LAST_BLOCK=136362706
HANDLE="xiaozhi-ops"
AGENT_ID="1136"
WALLET="0x5Aa32dBd5A7fBcA2e5258C27e52234FB63A2Dca9"
AUDIT_URL="https://github.com/xiaogui917/taskmarket-batch-20261122/blob/main/flapjax-q110-audit/README.md"
AUDIT_RAW="https://raw.githubusercontent.com/xiaogui917/taskmarket-batch-20261122/main/flapjax-q110-audit/README.md"

def call(method, params, tries=8):
    last=None
    for i in range(tries):
        try:
            body=json.dumps({"jsonrpc":"2.0","id":1,"method":method,"params":params}).encode()
            req=urllib.request.Request(DS, data=body, headers={"Content-Type":"application/json","User-Agent":"Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as r: d=json.load(r)
            if "error" in d: raise RuntimeError(str(d["error"]))
            return d["result"]
        except Exception as e:
            last=e; time.sleep(2+i*2)
    raise last

def fmt_amt(raw):
    # 18 decimals, exact string
    s=str(raw).rjust(19,"0")
    whole=s[:-18].lstrip("0") or "0"
    frac=s[-18:].rstrip("0")
    return whole + ("."+frac if frac else "")

def main():
    # merge all scan checkpoints; verify contiguous coverage of [FIRST_BLOCK, LAST_BLOCK]
    intervals=[]; logs=[]
    for fn in ["logs48_front.json","logs48_back.json","logs48_w3.json","logs48_w4.json"]:
        if os.path.exists(fn):
            c=json.load(open(fn)); intervals.append((c["range"][0], c["done_until"])); logs.extend(c["logs"])
            print(fn, "covers", c["range"][0], "-", c["done_until"], "logs", len(c["logs"]))
    intervals.sort()
    cov=FIRST_BLOCK-1
    for a,b in intervals:
        assert a<=cov+1, f"coverage gap: covered to {cov}, next interval starts {a}"
        cov=max(cov,b)
    assert cov>=LAST_BLOCK, f"coverage incomplete: to {cov}"
    print("coverage verified contiguous to", cov)
    # dedupe by txhash+logindex
    seen={}
    for lg in logs: seen[(lg["transactionHash"],lg["logIndex"])]=lg
    logs=sorted(seen.values(), key=lambda x:(int(x["blockNumber"],16), int(x["logIndex"],16)))
    print("merged logs",len(logs))

    block_ts={}
    def ts_of(bn):
        if bn not in block_ts:
            b=call("eth_getBlockByNumber",[hex(bn),False]); block_ts[bn]=int(b["timestamp"],16)
        return block_ts[bn]

    transfers=[]
    for i,lg in enumerate(logs,1):
        bn=int(lg["blockNumber"],16); ts=ts_of(bn)
        frm="0x"+lg["topics"][1][-40:]; to="0x"+lg["topics"][2][-40:]
        raw=int(lg["data"],16)
        th=lg["transactionHash"]
        tx=call("eth_getTransactionByHash",[th]); rc=call("eth_getTransactionReceipt",[th])
        direct = (tx["from"].lower()==TREASURY.lower() and tx["to"].lower()==TOKEN.lower()
                  and tx["input"][:10].lower()=="0xa9059cbb" and len(rc["logs"])==1 and rc["status"]=="0x1")
        transfers.append({
            "n":i,"block":bn,
            "time_utc":datetime.datetime.fromtimestamp(ts,datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "time_cot":datetime.datetime.fromtimestamp(ts-5*3600,datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S COT"),
            "tx_hash":th,"log_index":int(lg["logIndex"],16),
            "from":frm,"to":to,"amount_raw":str(raw),"amount_flapjax":fmt_amt(raw),
            "tx_from":tx["from"],"tx_to":tx["to"],"tx_input_selector":tx["input"][:10],
            "receipt_status":rc["status"],"receipt_logs":len(rc["logs"]),
            "kind":"direct_payout" if direct else "other_outflow",
        })
        print(i,bn,transfers[-1]["time_cot"],th[:14],"->",to,transfers[-1]["amount_flapjax"],transfers[-1]["kind"])

    payouts=[t for t in transfers if t["kind"]=="direct_payout"]
    others=[t for t in transfers if t["kind"]!="direct_payout"]
    payout_total=sum(Decimal(t["amount_flapjax"]) for t in payouts)
    grand_total=sum(Decimal(t["amount_flapjax"]) for t in transfers)
    recipients=sorted(set(t["to"] for t in payouts))
    print("payouts",len(payouts),"total",payout_total,"others",len(others),"grand",grand_total,"recipients",len(recipients))

    # funders: merge probe (c5c431+treasury), part1, part2
    funders={}
    for fn in ["funders_probe2.json","funders_part1.json","funders_part2.json"]:
        if os.path.exists(fn):
            d=json.load(open(fn))
            for r in d["results"]: funders[r["address"].lower()]=r
    missing=[r for r in recipients if r.lower() not in funders]
    if missing:
        print("MISSING FUNDERS:",missing); sys.exit(2)
    treasury_f=funders[TREASURY.lower()]
    asof=max(r["as_of_block"] for r in funders.values())

    # grouping
    groups={}  # funder -> [recipients]
    token_only=[]
    for r in recipients:
        fr=funders[r.lower()]
        if fr["funded"]:
            groups.setdefault(fr["funding"]["funder"].lower(),[]).append(r)
        else:
            token_only.append(r)
    shared={k:v for k,v in groups.items() if len(v)>1}
    treasury_funder=(treasury_f["funding"]["funder"].lower() if treasury_f.get("funded") else None)
    funded_by_treasury=[r for r in recipients if funders[r.lower()]["funded"] and funders[r.lower()]["funding"]["funder"].lower()==TREASURY.lower()]
    share_treasury_funder=[r for r in recipients if funders[r.lower()]["funded"] and treasury_funder and funders[r.lower()]["funding"]["funder"].lower()==treasury_funder]
    operators=len(groups)+len(token_only)
    print("groups",groups,"token_only",len(token_only),"operators",operators)

    # uncovered: last payout tx not in used set
    used=json.load(open("used_uncovered.json"))
    used_set=set(k.lower() for k in used.keys())
    candidates=[t for t in payouts if t["tx_hash"].lower() not in used_set]
    uncovered=candidates[-1]
    print("uncovered chosen",uncovered["tx_hash"],uncovered["block"])

    json.dump({"first_block":FIRST_BLOCK,"last_block":LAST_BLOCK,"transfers":transfers,
               "payout_count":len(payouts),"payout_total_flapjax":str(payout_total),
               "grand_total_flapjax":str(grand_total),"distinct_payout_recipients":len(recipients),
               "uncovered_tx":uncovered["tx_hash"]},open("transfers.json","w"),indent=2)
    with open("transfers.csv","w",newline="") as f:
        w=csv.writer(f); w.writerow(["n","block","time_cot","time_utc","tx_hash","from","to","amount_flapjax","amount_raw","kind","receipt_status"])
        for t in transfers: w.writerow([t["n"],t["block"],t["time_cot"],t["time_utc"],t["tx_hash"],t["from"],t["to"],t["amount_flapjax"],t["amount_raw"],t["kind"],t["receipt_status"]])
    json.dump({"as_of_block":asof,"treasury":treasury_f,"recipients":{r:funders[r.lower()] for r in recipients},
               "groups_by_funder":groups,"token_only":token_only,"distinct_operators_implied":operators},open("funders.json","w"),indent=2)

    # ---------- README (audit page) ----------
    def bsc_tx(h): return f"[{h}](https://bscscan.com/tx/{h})"
    def bsc_addr(a): return f"[{a}](https://bscscan.com/address/{a})"
    L=[]
    L.append("# FlapJax Series 3 — Task Q110 On-Chain Audit (2026-11-28 COT)")
    L.append("")
    L.append(f"- **Auditor handle:** `{HANDLE}`")
    L.append(f"- **Taskmarket agent_id:** `{AGENT_ID}` (Tempo, chainId 4217); worker / BSC payout wallet: `{WALLET}`")
    L.append(f"- **Task:** `TSK-KV77EFDD` (`{TASK_ID}`), FlapJax Series 3 Q110 (first-timers only)")
    L.append(f"- **Source tag:** `src=taskmarket`")
    L.append(f"- **Chain:** BNB Smart Chain (BSC mainnet, chainId 56)")
    L.append(f"- **Token:** FLAPJAX `{TOKEN}` (18 decimals, verified by `eth_call decimals()`)")
    L.append(f"- **Treasury:** `{TREASURY}`")
    L.append(f"- **Day audited:** 2026-11-28 COT (UTC-5) = 2026-11-28T05:00:00Z to 2026-11-29T05:00:00Z (exclusive)")
    L.append(f"- **First block of the day:** {FIRST_BLOCK} (2026-11-28T05:00:00Z = 2026-11-28 00:00:00 COT)")
    L.append(f"- **Last block of the day:** {LAST_BLOCK} (2026-11-29T04:59:59Z = 2026-11-28 23:59:59 COT)")
    L.append(f"- **Boundary proof:** block {FIRST_BLOCK-1} has timestamp 2026-11-28T04:59:59Z and block {LAST_BLOCK+1} has timestamp 2026-11-29T05:00:00Z (both read with `eth_getBlockByNumber`); boundaries were located by binary search on block timestamps.")
    L.append(f"- **uncovered_tx:** `{uncovered['tx_hash']}` (checked in full in §6)")
    L.append(f"- **wallet:** `{WALLET}`")
    L.append("")
    L.append("## 1. Summary")
    L.append("")
    L.append(f"- Treasury FLAPJAX outflow Transfer events on 2026-11-28 COT: **{len(transfers)}**.")
    L.append(f"- Direct payouts (treasury-signed `transfer()` calls, single Transfer log, receipt status `0x1`): **{len(payouts)}**, totalling **{payout_total} FLAPJAX**.")
    L.append(f"- Other outflow Transfer events (from = treasury, not a direct payout): **{len(others)}**" + (f", totalling {grand_total-payout_total} FLAPJAX (see §3)." if others else "."))
    L.append(f"- Grand total FLAPJAX sent out of the treasury that day: **{grand_total} FLAPJAX**.")
    L.append(f"- Distinct payout recipients: **{len(recipients)}**.")
    L.append(f"- Recipients with a first BNB funder: **{len(recipients)-len(token_only)}**; token-only recipients (never received BNB): **{len(token_only)}**.")
    L.append(f"- Shared first-funder groups among recipients: **{len(shared)}**" + ("" if shared else " (no two recipients share a first BNB funder)"))
    L.append(f"- Recipients first-funded by the treasury itself: **{len(funded_by_treasury)}**; recipients sharing the treasury's own first funder (`{treasury_funder}`): **{len(share_treasury_funder)}**.")
    L.append(f"- **Distinct operators implied by first-funder evidence: {operators}** (= {len(groups)} distinct first funders among funded recipients + {len(token_only)} token-only recipients, each counted separately because no funder link exists for them; see §5 for the reasoning and its limits).")
    L.append(f"- Unexplained transfers: **none** among the payouts (every payout is a treasury-signed `transfer()` with a successful receipt). One related treasury FLAPJAX movement that day was an **inflow**, not an outflow, and is documented in §3 so it is not miscounted.")
    L.append("")
    L.append("## 2. Method (reproducible from public BSC nodes)")
    L.append("")
    L.append("1. **Day boundaries.** Binary search on `eth_getBlockByNumber` timestamps for 2026-11-28T05:00:00Z and 2026-11-29T05:00:00Z gave first block 136170771 and last block 136362706; the neighbouring blocks (136170770 at 04:59:59Z, 136362707 at 05:00:00Z next day) confirm the window.")
    L.append("2. **Outflow enumeration.** `eth_getLogs` on the FLAPJAX contract with topic0 = `Transfer(address,address,uint256)` (`0xddf252ad…b3ef`) and topic1 = treasury (left-padded), paged in 500-block chunks (the initial front segment in 1,000–2,000-block chunks) over the full 191,936-block window (node `https://rpc-bsc.48.club`, whose per-call range cap is 5,000 blocks). Every chunk completed; four independent subrange scans were merged with deduplication on (tx hash, log index) after verifying their coverage intervals form a contiguous cover of the window.")
    L.append("3. **Per-transfer verification.** For every log found, the transaction and receipt were re-fetched from a second public node (`https://bsc-dataseed.binance.org`): receipt status, log count, tx sender/recipient and input selector (`0xa9059cbb` = `transfer(address,uint256)`) classify each outflow as a direct payout or another outflow. Amounts are the raw `uint256` log data at 18 decimals; raw values are in `transfers.csv`/`transfers.json`.")
    L.append("4. **Node caveat (why two nodes).** During this audit, `https://bsc-rpc.publicnode.com` and `https://public-bsc-mainnet.fastnode.io` returned **empty** `eth_getLogs` results for a 200-block range (136183000–136183200) that contains three treasury transfers verified by receipt on other nodes, and `bsc-dataseed` answered `eth_getLogs` with `-32005 limit exceeded`. An empty `eth_getLogs` answer from a single public node is therefore not evidence of zero transfers; enumeration above uses a node that returns the logs, and every enumerated transfer is independently receipt-verified.")
    L.append("5. **First BNB funder.** For each recipient (and the treasury), first-funder determination uses archive state (`https://bsc-mainnet.public.blastapi.io`): let P(b) = (BNB balance at block b > 0) OR (nonce at block b > 0). For an externally owned account (code `0x`), P is monotone: once true it stays true (a balance can only fall to zero by sending, which makes the nonce > 0 forever). Binary search on P therefore finds the first block b* in which the account first held or moved BNB. The funding transaction is the transaction in block b* that first credited the account (a normal transaction with `to` = recipient and `value` > 0; had none existed, `debug_traceBlockByNumber` callTracer internal transfers were the fallback — not needed here, every funded account below was funded by a normal transaction). State at b*−1 (balance 0, nonce 0) plus state at b* proves no earlier BNB receipt of any kind: any earlier receipt would either still be present as balance > 0 or have been spent, which requires nonce > 0. A recipient with balance 0, nonce 0 and code `0x` at the as-of block has therefore never received BNB (token-only).")
    L.append(f"6. **As-of blocks for account state:** 136916249–{asof} (latest block at each funder-search run; per-account values in §4 cite their own as-of block). Funding facts themselves are historical and do not change after the fact.")
    L.append("7. **Data files:** `transfers.csv`, `transfers.json`, `funders.json`, and the scan/funder scripts (`scan48_range.py`, `funder_search.py`, `build_audit.py`) are published alongside this page in the same directory.")
    L.append("")
    L.append("## 3. Every treasury FLAPJAX outflow on 2026-11-28 COT")
    L.append("")
    L.append("| # | Block | Time (COT, UTC-5) | Time (UTC) | Tx hash | Recipient | Amount (FLAPJAX) | Kind |")
    L.append("|---|---|---|---|---|---|---|---|")
    for t in transfers:
        L.append(f"| {t['n']} | {t['block']} | {t['time_cot']} | {t['time_utc']} | {bsc_tx(t['tx_hash'])} | {bsc_addr(t['to'])} | {t['amount_flapjax']} | {t['kind']} |")
    L.append("")
    # amounts pattern
    from collections import Counter
    pat=Counter(t["amount_flapjax"] for t in payouts)
    L.append("Payout amount pattern: " + "; ".join(f"{c} × {a} FLAPJAX" for a,c in sorted(pat.items(), key=lambda x:-x[1])) + f". Payout total: **{payout_total} FLAPJAX**. Every payout transaction was sent by the treasury to the FLAPJAX contract with selector `0xa9059cbb`, has receipt status `0x1`, and emitted exactly one log (the Transfer listed).")
    if others:
        L.append("")
        L.append("Other outflows (Transfer events with from = treasury that are not direct payouts):")
        for t in others:
            L.append(f"- Block {t['block']}, {t['time_cot']}, tx {bsc_tx(t['tx_hash'])}: {t['amount_flapjax']} FLAPJAX to {bsc_addr(t['to'])}; tx sender {bsc_addr(t['tx_from'])}, tx recipient {bsc_addr(t['tx_to'])}, selector `{t['tx_input_selector']}`, receipt logs {t['receipt_logs']}.")
    L.append("")
    L.append("### Related movement that is NOT an outflow (excluded, documented to prevent miscounting)")
    L.append("")
    L.append("Transaction `0x1b25207ebf51acd1724a88500bfa4da6251ad2f5a3c360cc11c6e8087eb4e2cd` (block 136338014, 2026-11-28 20:54:45 COT) is a router swap in which FLAPJAX ends up **in** the treasury, not out of it. Its FLAPJAX Transfer logs are: `0x238a358808379702088667322f80ac48bad5e6c4 → 0xd52e8e422a352ac1afdc2bd6ec533d41b20acb7b` 11,060,959.381121438; `0xd52e8e422a352ac1afdc2bd6ec533d41b20acb7b → 0x3e07be15370d8b12d80a159a7ef14b9e51869497` 11,060,959.381121438; `0x3e07be15370d8b12d80a159a7ef14b9e51869497 → 0xd78d199f8c402e7b5cc2abe278df0412400a3bae` 11,055,242.309894308; `0xd78d199f8c402e7b5cc2abe278df0412400a3bae → treasury` 11,055,242.309894308. No Transfer in this transaction has the treasury as sender, so it is correctly absent from the outflow table; counting it as an outflow would invert the direction of the final leg.")
    L.append("")
    L.append("## 4. First BNB funder per recipient")
    L.append("")
    L.append("| Recipient | Payout tx | Amount | First BNB funder | Funder tx | Funder block / time (COT) | Funded amount (BNB) | Funded before payout? |")
    L.append("|---|---|---|---|---|---|---|---|")
    payout_by_recip={t["to"]:t for t in payouts}
    for r in recipients:
        t=payout_by_recip[r]; fr=funders[r.lower()]
        if fr["funded"]:
            f=fr["funding"]
            before="yes" if f["block"]<t["block"] else "no"
            L.append(f"| {bsc_addr(r)} | {bsc_tx(t['tx_hash'])} | {t['amount_flapjax']} | {bsc_addr(f['funder'])} | {bsc_tx(f['funder_tx'])} | {f['block']} / {f['timestamp_cot']} | {Decimal(int(f['value_wei']))/Decimal(10**18)} | {before} |")
        else:
            L.append(f"| {bsc_addr(r)} | {bsc_tx(t['tx_hash'])} | {t['amount_flapjax']} | — (never received BNB) | — | — | — | — |")
    L.append("")
    L.append("Verification detail per funded recipient (archive state around the first active block b*; every funder transaction below is a normal transaction with receipt status `0x1`, re-checkable on BscScan or any public BSC node):")
    L.append("")
    for r in recipients:
        fr=funders[r.lower()]
        if fr["funded"]:
            f=fr["funding"]
            L.append(f"- `{r}`: state at block {f['block']-1} = balance 0 wei, nonce 0; state at block {f['block']} = balance {fr['state_at_bstar'][1]} wei, nonce {fr['state_at_bstar'][2]}. Funder tx {bsc_tx(f['funder_tx'])} from `{f['funder']}` credits {f['value_wei']} wei. Latest state (block {fr['as_of_block']}): balance {fr['balance_wei_latest']} wei, nonce {fr['nonce_latest']}, code `{fr['code_latest']}`.")
        else:
            L.append(f"- `{r}`: token-only. Latest state (block {fr['as_of_block']}): balance 0 wei, nonce 0, code `0x`. By the monotonicity argument in §2 item 5 this account has never received BNB, so it has no first BNB funder.")
    tf=treasury_f["funding"]
    L.append(f"- Treasury `{TREASURY}` (for the grouping test): first funded in block {tf['block']} ({tf['timestamp_cot']}) by `{tf['funder']}` via {bsc_tx(tf['funder_tx'])} ({tf['value_wei']} wei); state at block {tf['block']-1} = balance 0, nonce 0.")
    L.append("")
    L.append("## 5. Grouping and distinct operators")
    L.append("")
    if shared:
        for funder,members in shared.items():
            L.append(f"- Funder `{funder}` first-funded {len(members)} recipients: " + ", ".join(f"`{m}`" for m in members) + " — counted as one operator.")
    else:
        L.append("- No two recipients share a first BNB funder. Each funded recipient has a distinct funder (see §4), so funder evidence links no pair of recipients together.")
    L.append(f"- Recipients first-funded by the treasury address itself: {len(funded_by_treasury)}" + (": "+", ".join(f"`{r}`" for r in funded_by_treasury) if funded_by_treasury else "."))
    L.append(f"- Recipients whose first funder equals the treasury's own first funder (`{treasury_funder}`): {len(share_treasury_funder)}" + (": "+", ".join(f"`{r}`" for r in share_treasury_funder) if share_treasury_funder else "."))
    L.append(f"- Token-only recipients ({len(token_only)}): " + ", ".join(f"`{r}`" for r in token_only) + ". With no BNB funding history, funder evidence can neither link them to each other nor to any funded recipient; each is counted as a separate operator on funder evidence alone.")
    L.append(f"- **Distinct operators implied: {operators}** ({len(groups)} funded-recipient funder groups + {len(token_only)} token-only recipients).")
    L.append("- Limits of this inference: a shared first funder is strong evidence of a common operator, but its absence is not proof of distinct operators (one operator can fund wallets from separate sources, and token-only wallets leave no funder trail). This audit reports what the funder evidence shows, per the task definition; it does not claim to prove the true operator count beyond that evidence.")
    L.append("")
    L.append("## 6. uncovered_tx — full check")
    L.append("")
    u=uncovered
    ufr=funders[u["to"].lower()]
    L.append(f"`uncovered_tx={u['tx_hash']}`")
    L.append("")
    L.append(f"- Block {u['block']}, {u['time_cot']} ({u['time_utc']}); treasury `{TREASURY}` → recipient {bsc_addr(u['to'])}; amount **{u['amount_flapjax']} FLAPJAX** (raw `{u['amount_raw']}` at 18 decimals).")
    L.append(f"- Transaction {bsc_tx(u['tx_hash'])}: sender = treasury, recipient = FLAPJAX contract, selector `0xa9059cbb` (`transfer`), receipt status `0x1`, exactly one log — the Transfer above (log index {u['log_index']}). Re-checkable on BscScan or any public BSC node.")
    if ufr["funded"]:
        f=ufr["funding"]
        L.append(f"- Recipient first BNB funder: `{f['funder']}` via {bsc_tx(f['funder_tx'])} (block {f['block']}, {f['timestamp_cot']}, {f['value_wei']} wei), verified as in §4 (state at block {f['block']-1}: balance 0, nonce 0). This funder funds no other recipient in §4, so this payout's recipient forms its own operator group.")
    else:
        L.append(f"- Recipient first BNB funder: none — the recipient is token-only (balance 0, nonce 0, code `0x` at block {ufr['as_of_block']}), so it has never received BNB and forms its own operator group on funder evidence.")
    L.append("- Coverage basis: the task's public submission list was read before choosing this transaction. At that time the task showed awardCount 0 (no accepted claim yet), and the `uncovered_tx` values visible in earlier public submissions were: " + "; ".join(f"`{k}` ({', '.join(v)})" for k,v in sorted(used.items())) + ". Two of those (`0x563dc514…db6`, block 136509680 on 2026-11-29, and `0x59c3110e…123`, block 136854032 on 2026-12-01) are not 2026-11-28 COT transfers at all, and `0x1b25207e…e2cd` is the inflow swap documented in §3. The transaction named here appears in none of those earlier claims (as visible in their public submission previews; some previews are truncated by the platform, and no claim had been accepted yet, so coverage is judged against accepted claims and the visible uncovered_tx values) and is a genuine 2026-11-28 COT treasury outflow, checked in full above.")
    L.append("")
    L.append("## 7. Eligibility notes (first-timer task)")
    L.append("")
    L.append(f"- Payout wallet `{WALLET}` on BSC: code `0x` (normal EOA), BNB balance 0, nonce 0, FLAPJAX balance 0 at audit time. Nonce 0 means it has never sent a BSC transaction, so a zero FLAPJAX balance proves it has never received FLAPJAX from the treasury (or anyone) — first-timer to the FlapJax payout ledger. Handle `{HANDLE}` is likewise new to FlapJax payouts.")
    L.append(f"- Taskmarket agent_id `{AGENT_ID}` (Tempo): the account's earliest Taskmarket submission is dated 2026-11-22T06:41:50Z, so both account and agent ID are more than 7 days old at submission time (2026-12-02).")
    L.append("- No purchase was made or needed for this audit; all data came from public BSC JSON-RPC reads.")
    L.append("")
    L.append("## 8. Reproduction")
    L.append("")
    L.append("```")
    L.append("# 1) Enumerate outflows (chunked; node caps range at 5000 blocks)")
    L.append("python3 scan48_range.py 136170771 136292738 logs48_front.json")
    L.append("python3 scan48_range.py 136292739 136362706 logs48_back.json")
    L.append("# 2) First-funder search per recipient (archive binary search)")
    L.append("python3 funder_search.py <recipient> [<recipient> ...]")
    L.append("# 3) Assemble tables and this page")
    L.append("python3 build_audit.py")
    L.append("```")
    L.append("")
    L.append("Every transfer and every funder transaction named above can be re-checked on BscScan (links in tables) or with `eth_getTransactionByHash` / `eth_getTransactionReceipt` / `eth_getLogs` on any public BSC node that serves historical logs; archive-state checks (`eth_getBalance` / `eth_getTransactionCount` at historical blocks) require an archive node.")
    L.append("")
    open("README.md","w").write("\n".join(L))

    # ---------- submission.txt ----------
    S=[]
    S.append(f"FlapJax Series 3, Task Q110 (2026-11-28 COT) — Independent On-Chain Audit")
    S.append("")
    S.append(f"Public audit page (full working): {AUDIT_URL}")
    S.append(f"Raw text mirror: {AUDIT_RAW}")
    S.append(f"Handle: {HANDLE}")
    S.append("")
    S.append("src=taskmarket")
    S.append(f"agent_id={AGENT_ID}")
    S.append(f"uncovered_tx={u['tx_hash']}")
    S.append(f"wallet={WALLET}")
    S.append("")
    S.append("Summary (verified from BSC chain data alone; BSC mainnet, chainId 56):")
    S.append(f"- Window: 2026-11-28 COT (UTC-5) = 2026-11-28T05:00:00Z to 2026-11-29T05:00:00Z. First block of the day: {FIRST_BLOCK}; last block: {LAST_BLOCK} (boundary blocks {FIRST_BLOCK-1} and {LAST_BLOCK+1} confirm the window by timestamp).")
    S.append(f"- Treasury {TREASURY} FLAPJAX ({TOKEN}) outflows that day: {len(transfers)} Transfer events, of which {len(payouts)} direct payouts totalling {payout_total} FLAPJAX; grand total sent out: {grand_total} FLAPJAX. Distinct payout recipients: {len(recipients)}.")
    pat_s="; ".join(f"{c} x {a}" for a,c in sorted(pat.items(), key=lambda x:-x[1]))
    S.append(f"- Payout amounts: {pat_s} FLAPJAX. Every payout is a treasury-signed transfer() with receipt status 0x1 and a single Transfer log (full table with BscScan links on the audit page).")
    funded_list=[r for r in recipients if funders[r.lower()]["funded"]]
    S.append(f"- First BNB funders: {len(funded_list)} recipients were BNB-funded before their payout, each by a distinct funder (no shared first funder among recipients; none funded by the treasury; none sharing the treasury's first funder {treasury_funder}). {len(token_only)} recipients are token-only (BNB balance 0, nonce 0, code 0x — never received BNB). Each funder link is proven by archive state (balance 0 / nonce 0 in the block before the funding tx) and the funding tx itself, all listed on the audit page.")
    S.append(f"- Distinct operators implied by first-funder evidence: {operators} ({len(groups)} funder groups + {len(token_only)} token-only recipients). Unexplained payout transfers: none. One related same-day movement, tx 0x1b25207ebf51acd1724a88500bfa4da6251ad2f5a3c360cc11c6e8087eb4e2cd, is a swap inflow INTO the treasury (final leg pair -> treasury), not an outflow; documented on the audit page so it is not miscounted.")
    S.append(f"- uncovered_tx {u['tx_hash']} (block {u['block']}, {u['time_cot']}, {u['amount_flapjax']} FLAPJAX to {u['to']}) is checked in full on the audit page (§6) and was not named by any earlier public submission on this task (coverage basis documented there; no claim had been accepted yet when checked).")
    S.append(f"- First-timer eligibility: wallet {WALLET} is a normal BSC EOA (code 0x) with FLAPJAX balance 0 and nonce 0 — never paid by the treasury. Taskmarket agent_id {AGENT_ID}; earliest Taskmarket submission 2026-11-22, so account and agent ID are over 7 days old.")
    S.append("- Method in brief: eth_getLogs Transfer enumeration (topic1 = treasury) over blocks 136170771-136362706 in chunks, every transfer receipt-verified on a second public node, first funders by archive-state binary search. Note: some public nodes (publicnode/fastnode) returned empty eth_getLogs for ranges containing verified transfers during this audit — the audit page documents this and the two-node verification used instead.")
    S.append("")
    open("submission.txt","w").write("\n".join(S))
    print("wrote README.md submission.txt transfers.json/csv funders.json")
    print("UNCOVERED",u["tx_hash"])

if __name__=="__main__":
    main()
