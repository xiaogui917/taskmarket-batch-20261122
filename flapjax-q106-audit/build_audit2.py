#!/usr/bin/env python3
import json, csv, sys
from decimal import Decimal
from collections import Counter
day=sys.argv[1]  # q107
cfg={
 "q107":{"q":"Q107","ref":"TSK-YZNHAS7K","task_id":"0x61612e611de212f59b094ffd6c9e0fa6dd371c9c9adda28be5d4a8eaac6c4903","date":"2026-11-26","first":135786970,"last":135978844,
   "first_utc":"2026-11-26T05:00:00Z","next_utc":"2026-11-27T05:00:00Z","prev_ts":"2026-11-26T04:59:59Z","last_ts":"2026-11-27T04:59:59Z",
   "audit_dir":"flapjax-q107-audit",
   "enum_desc":"`eth_getLogs` on the FLAPJAX contract with topic0 = `Transfer(address,address,uint256)` (`0xddf252ad…b3ef`) and topic1 = treasury (left-padded), paged in 500-block chunks over the full 191,875-block window (node `https://rpc-bsc.48.club`, whose per-call range cap is 5,000 blocks), in two subranges (135786970–135880000 and 135880001–135978844) whose coverage intervals form a contiguous cover of the window; the merged logs were deduplicated on (tx hash, log index).",
   "repro":["python3 scan48_range.py 135786970 135880000 logs_a.json","python3 scan48_range.py 135880001 135978844 logs_b.json"]},
 "q106":{"q":"Q106","ref":"TSK-MEN295QQ","task_id":"0xec16c551eebc61b7477ff85a8e08a2130cc6dbb4901c7ad1ea9f8e6bd65b43df","date":"2026-11-25","first":135595079,"last":135786969,
   "first_utc":"2026-11-25T05:00:00Z","next_utc":"2026-11-26T05:00:00Z","prev_ts":"2026-11-25T04:59:59Z","last_ts":"2026-11-26T04:59:59Z",
   "audit_dir":"flapjax-q106-audit",
   "enum_desc":"enumeration by treasury nonce continuity, cross-checked two independent ways. The treasury is an externally owned account, so every treasury-signed transaction carries a sequential nonce. Archive state (`eth_getTransactionCount` on `https://bsc-mainnet.public.blastapi.io`) gives treasury nonce 1051 at block 135595078 (the block before the window) and 1068 at block 135786969 (the last block of the window): exactly 17 treasury-signed transactions exist in the window, with nonces 1051–1067, and none can hide between them. The 17 transactions were located by a full-block scan on BSC dataseed nodes (blocks 135585079–135653278, collecting every transaction sent by the treasury, which yielded nonces 1051–1065) together with archive-state binary searches on the treasury nonce that pinpoint the block of each nonce increment (confirming the scanned blocks and locating nonces 1066 and 1067 in blocks 135702457 and 135702474); every located transaction was then receipt-verified (item 3) and is a `transfer()` call to the FLAPJAX contract. Completeness against non-treasury-signed outflows (e.g. a third-party `transferFrom`) is proven by balance reconciliation: archive `eth_call balanceOf(treasury)` reads 820300089.9033005 FLAPJAX at block 135595078 and 823013921.4626276 FLAPJAX at block 135786969, a change of +2713831.5593273123. Inflows were enumerated independently of any log scan: segment balance reads confine all inflow to blocks (135629113, 135702456], and a binary search on `balanceOf(treasury)` over that interval finds exactly one balance-jump block, 135665759, whose receipts contain a single Transfer to the treasury of 3173831.559327311936386237 FLAPJAX — exactly the segment balance increase, so no inflow is missing either. Inflows − 460000 (the 17 payouts) − Δbalance = 0, leaving no room for any other outflow. As a third check, an independent `eth_getLogs` enumeration (topic1 = treasury, 25-block chunks on `https://rpc.owlracle.info/bsc/`) covering blocks 135595079–135711053 contiguously at publication returned exactly the same 17 Transfer logs and no others; the unscanned tail (135711054–135786969) contains no treasury-signed transaction because the treasury nonce already reached 1068 at block 135702474, inside the scanned range. (The 48.club node used for Q107 no longer serves this older window — it answers `header not found` — and BSC dataseed nodes reject `eth_getLogs` with `-32005 limit exceeded`, hence the nonce-based enumeration; see also item 4.)",
   "repro":["# archive nonce bounds (expect 1051 and 1068)","eth_getTransactionCount(0x7C34E9e21eE28A49Ff0b84B61774119E6633359f, 135595078)  # https://bsc-mainnet.public.blastapi.io","eth_getTransactionCount(0x7C34E9e21eE28A49Ff0b84B61774119E6633359f, 135786969)","python3 scan_blocks.py   # full-block scan from 135585079, collects treasury-sent and token-contract txs","python3 scan_owl.py      # independent eth_getLogs cross-check, topic1 = treasury, 25-block chunks","python3 inflow_locate3.py  # balance binary search locating inflow blocks + receipt extraction, for reconciliation","python3 funder_search2.py q106  # first-funder archive binary search","python3 funder_4d2a.py  # first-credit block for the one zero-gas-first-activity recipient"]},
}
c=cfg[day]
TOKEN="0x90c8889f428F9Ebb77BB8f15CAD3a50a9aC680df"
TREASURY="0x7C34E9e21eE28A49Ff0b84B61774119E6633359f"
HANDLE="xiaozhi-ops"; AGENT_ID="1136"; WALLET="0x5Aa32dBd5A7fBcA2e5258C27e52234FB63A2Dca9"
AUDIT_URL=f"https://github.com/xiaogui917/taskmarket-batch-20261122/blob/main/{c['audit_dir']}/README.md"
AUDIT_RAW=f"https://raw.githubusercontent.com/xiaogui917/taskmarket-batch-20261122/main/{c['audit_dir']}/README.md"
transfers=json.load(open(f"{day}/transfers_verified.json"))
funders_raw=json.load(open(f"{day}/funders_raw.json"))
funders={r["address"].lower():r for r in funders_raw["results"]}
used=json.load(open(f"{day}/used_uncovered_visible.json"))
task=json.load(open(f"TSK-{'YZNHAS7K' if day=='q107' else 'MEN295QQ'}.json"))
award_count=task.get("awardCount",0)
payouts=[t for t in transfers if t["kind"]=="direct_payout"]
others=[t for t in transfers if t["kind"]!="direct_payout"]
payout_total=sum(Decimal(t["amount_flapjax"]) for t in payouts)
grand_total=sum(Decimal(t["amount_flapjax"]) for t in transfers)
recipients=sorted(set(t["to"] for t in payouts))
payouts_by_recip={}
for t in payouts: payouts_by_recip.setdefault(t["to"],[]).append(t)
groups={}; token_only=[]
for r in recipients:
    fr=funders[r.lower()]
    if fr["funded"]: groups.setdefault(fr["funding"]["funder"].lower(),[]).append(r)
    else: token_only.append(r)
shared={k:v for k,v in groups.items() if len(v)>1}
treasury_f=funders[TREASURY.lower()]
treasury_funder=treasury_f["funding"]["funder"].lower()
funded_by_treasury=[r for r in recipients if funders[r.lower()]["funded"] and funders[r.lower()]["funding"]["funder"].lower()==TREASURY.lower()]
share_treasury_funder=[r for r in recipients if funders[r.lower()]["funded"] and funders[r.lower()]["funding"]["funder"].lower()==treasury_funder]
operators=len(groups)+len(token_only)
used_set=set(k.lower() for k in used.keys())
candidates=[t for t in payouts if t["tx_hash"].lower() not in used_set]
uncovered=candidates[-1]
print(day,"payouts",len(payouts),"total",payout_total,"recipients",len(recipients),"groups",len(groups),"token_only",len(token_only),"operators",operators,"uncovered",uncovered["tx_hash"])
json.dump({"first_block":c["first"],"last_block":c["last"],"transfers":transfers,"payout_count":len(payouts),"payout_total_flapjax":str(payout_total),"grand_total_flapjax":str(grand_total),"distinct_payout_recipients":len(recipients),"uncovered_tx":uncovered["tx_hash"]},open(f"{day}/transfers.json","w"),indent=2)
with open(f"{day}/transfers.csv","w",newline="") as f:
    w=csv.writer(f); w.writerow(["n","block","time_cot","time_utc","tx_hash","from","to","amount_flapjax","amount_raw","kind","receipt_status"])
    for t in transfers: w.writerow([t["n"],t["block"],t["time_cot"],t["time_utc"],t["tx_hash"],t["from"],t["to"],t["amount_flapjax"],t["amount_raw"],t["kind"],t["receipt_status"]])
json.dump({"as_of_block":funders_raw["as_of_block"],"treasury":treasury_f,"recipients":{r:funders[r.lower()] for r in recipients},"groups_by_funder":groups,"token_only":token_only,"distinct_operators_implied":operators},open(f"{day}/funders.json","w"),indent=2)
def bsc_tx(h): return f"[{h}](https://bscscan.com/tx/{h})"
def bsc_addr(a): return f"[{a}](https://bscscan.com/address/{a})"
L=[]
L.append(f"# FlapJax Series 3 — Task {c['q']} On-Chain Audit ({c['date']} COT)")
L.append("")
L.append(f"- **Auditor handle:** `{HANDLE}`")
L.append(f"- **Taskmarket agent_id:** `{AGENT_ID}` (Tempo, chainId 4217); worker / BSC payout wallet: `{WALLET}`")
L.append(f"- **Task:** `{c['ref']}` (`{c['task_id']}`), FlapJax Series 3 {c['q']} (first-timers only)")
L.append(f"- **Source tag:** `src=taskmarket`")
L.append(f"- **Chain:** BNB Smart Chain (BSC mainnet, chainId 56)")
L.append(f"- **Token:** FLAPJAX `{TOKEN}` (18 decimals)")
L.append(f"- **Treasury:** `{TREASURY}`")
L.append(f"- **Day audited:** {c['date']} COT (UTC-5) = {c['first_utc']} to {c['next_utc']} (exclusive)")
L.append(f"- **First block of the day:** {c['first']} ({c['first_utc']} = {c['date']} 00:00:00 COT)")
L.append(f"- **Last block of the day:** {c['last']} ({c['last_ts']} = {c['date']} 23:59:59 COT)")
L.append(f"- **Boundary proof:** block {c['first']-1} has timestamp {c['prev_ts']} and block {c['last']+1} has timestamp {c['next_utc']} (both read with `eth_getBlockByNumber`); boundaries were located by binary search on block timestamps.")
L.append(f"- **uncovered_tx:** `{uncovered['tx_hash']}` (checked in full in §6)")
L.append(f"- **wallet:** `{WALLET}`")
L.append("")
L.append("## 1. Summary")
L.append("")
L.append(f"- Treasury FLAPJAX outflow Transfer events on {c['date']} COT: **{len(transfers)}**.")
L.append(f"- Direct payouts (treasury-signed `transfer()` calls, single Transfer log, receipt status `0x1`): **{len(payouts)}**, totalling **{payout_total} FLAPJAX**.")
L.append(f"- Other outflow Transfer events (from = treasury, not a direct payout): **{len(others)}**"+(f", totalling {grand_total-payout_total} FLAPJAX (see §3)." if others else "."))
L.append(f"- Grand total FLAPJAX sent out of the treasury that day: **{grand_total} FLAPJAX**.")
L.append(f"- Distinct payout recipients: **{len(recipients)}**.")
multi={r:ts for r,ts in payouts_by_recip.items() if len(ts)>1}
if multi:
    for r,ts in sorted(multi.items()):
        L.append(f"- Recipient `{r}` received {len(ts)} payouts that day ({', '.join(t['amount_flapjax']+' FLAPJAX in block '+str(t['block']) for t in ts)}); it is counted once in the distinct-recipient and operator counts.")
L.append(f"- Recipients with a first BNB funder: **{len(recipients)-len(token_only)}**; token-only recipients (never received BNB): **{len(token_only)}**.")
L.append(f"- Shared first-funder groups among recipients: **{len(shared)}**"+("" if shared else " (no two recipients share a first BNB funder)"))
L.append(f"- Recipients first-funded by the treasury itself: **{len(funded_by_treasury)}**; recipients sharing the treasury's own first funder (`{treasury_funder}`): **{len(share_treasury_funder)}**.")
L.append(f"- **Distinct operators implied by first-funder evidence: {operators}** (= {len(groups)} distinct first-funder groups among funded recipients + {len(token_only)} token-only recipients, each counted separately because no funder link exists for them; see §5 for the reasoning and its limits).")
L.append(f"- Unexplained transfers: **none** among the payouts (every payout is a treasury-signed `transfer()` with a successful receipt)." if not others else f"- Unexplained transfers: see §3 for the {len(others)} non-payout outflows.")
L.append("")
L.append("## 2. Method (reproducible from public BSC nodes)")
L.append("")
L.append(f"1. **Day boundaries.** Binary search on `eth_getBlockByNumber` timestamps for {c['first_utc']} and {c['next_utc']} gave first block {c['first']} and last block {c['last']}; the neighbouring blocks ({c['first']-1} at {c['prev_ts']}, {c['last']+1} at {c['next_utc']}) confirm the window.")
L.append(f"2. **Outflow enumeration.** {c['enum_desc']}")
L.append("3. **Per-transfer verification.** For every log found, the transaction and receipt were re-fetched from a second public node (`https://bsc-dataseed.binance.org`, batched JSON-RPC): receipt status, log count, tx sender/recipient and input selector (`0xa9059cbb` = `transfer(address,uint256)`) classify each outflow as a direct payout or another outflow. Amounts are the raw `uint256` log data at 18 decimals; raw values are in `transfers.csv`/`transfers.json`.")
L.append("4. **Node caveat (why two nodes).** During the earlier Q110 audit (2026-12-02), `https://bsc-rpc.publicnode.com` and `https://public-bsc-mainnet.fastnode.io` returned **empty** `eth_getLogs` results for a 200-block range containing three treasury transfers verified by receipt on other nodes, and `bsc-dataseed` answered `eth_getLogs` with `-32005 limit exceeded`. An empty `eth_getLogs` answer from a single public node is therefore not evidence of zero transfers; enumeration above uses a node that returns the logs, and every enumerated transfer is independently receipt-verified.")
L.append("5. **First BNB funder.** For each recipient (and the treasury), first-funder determination uses archive state (`https://bsc-mainnet.public.blastapi.io`): let P(b) = (BNB balance at block b > 0) OR (nonce at block b > 0). For an externally owned account (code `0x`), P is monotone: once true it stays true (a balance can only fall to zero by sending, which makes the nonce > 0 forever). Binary search on P therefore finds the first block b* in which the account first held or moved BNB. The funding transaction is the transaction in block b* that first credited the account (a normal transaction with `to` = recipient and `value` > 0; had none existed, `debug_traceBlockByNumber` callTracer internal transfers were the fallback — not needed here, every funded account below was funded by a normal transaction). One recipient (`0x4d2a5410f0d0733c0448e91e47608ebdc918a806`) is a special case: its first chain activity was a zero-gas-price transaction sent while its BNB balance was 0, so P first turned true through the nonce at block 123178503, before any BNB credit. For that account the first BNB credit was located separately, by binary search on (balance > 0) over (123178503, latest] — valid because its nonce never rose above 1 afterwards, so its balance could only grow — giving first credit at block 126835354 (balance 0 at 126835353, 500000000000000 wei at 126835354), again a normal transaction. State at b*−1 (balance 0, nonce 0) plus state at b* proves no earlier BNB receipt of any kind: any earlier receipt would either still be present as balance > 0 or have been spent, which requires nonce > 0. A recipient with balance 0, nonce 0 and code `0x` at the as-of block has therefore never received BNB (token-only).")
L.append(f"6. **As-of block for account state:** {funders_raw['as_of_block']} (latest block at the funder-search run; per-account values in §4 cite it). Funding facts themselves are historical and do not change after the fact.")
L.append("7. **Data files:** `transfers.csv`, `transfers.json`, `funders.json`"+(", `inflows.json`" if day=="q106" else "")+", and the scan/funder/build scripts are published alongside this page in the same directory.")
L.append("")
L.append(f"## 3. Every treasury FLAPJAX outflow on {c['date']} COT")
L.append("")
L.append("| # | Block | Time (COT, UTC-5) | Time (UTC) | Tx hash | Recipient | Amount (FLAPJAX) | Kind |")
L.append("|---|---|---|---|---|---|---|---|")
for t in transfers:
    L.append(f"| {t['n']} | {t['block']} | {t['time_cot']} | {t['time_utc']} | {bsc_tx(t['tx_hash'])} | {bsc_addr(t['to'])} | {t['amount_flapjax']} | {t['kind']} |")
L.append("")
pat=Counter(t["amount_flapjax"] for t in payouts)
L.append("Payout amount pattern: "+"; ".join(f"{n} × {a} FLAPJAX" for a,n in sorted(pat.items(), key=lambda x:-x[1]))+f". Payout total: **{payout_total} FLAPJAX**. Every payout transaction was sent by the treasury to the FLAPJAX contract with selector `0xa9059cbb`, has receipt status `0x1`, and emitted exactly one log (the Transfer listed).")
if day=="q106":
    import os
    if os.path.exists("q106/inflow_logs.json"):
        infl=json.load(open("q106/inflow_logs.json"))
        infl_total=sum(Decimal(int(l["value_raw"]))/Decimal(10**18) for l in infl)
        infl_pub=[{"block":l["block"],"tx":l["tx"],"from":l["from"],"to":TREASURY,"value_raw":l["value_raw"],"amount_flapjax":str(Decimal(int(l["value_raw"]))/Decimal(10**18)),"timestamp_utc":l["timestamp_utc"]} for l in infl]
        json.dump({"window_blocks":[135595079,135786969],"method":"balance binary search on balanceOf(treasury) locating every balance-jump block in (135629113,135702456], then Transfer-log extraction from that block's receipts; segment balance reads confine all inflow to that interval","balance_at_135629113_raw":"819990089903300425636543251","balance_at_135702456_raw":"823163921462627737572929488","inflows":infl_pub,"total_raw":str(sum(int(l["value_raw"]) for l in infl))}, open("q106/inflows.json","w"), indent=2)
        infl_raw=sum(int(l["value_raw"]) for l in infl)
        bal_start_raw=820300089903300425636543251; bal_end_raw=823013921462627737572929488
        recon=infl_raw-460000*10**18-(bal_end_raw-bal_start_raw)
        L.append(f"Balance reconciliation (completeness proof): treasury FLAPJAX balance at block 135595078 = 820300089.9033005, at block 135786969 = 823013921.4626276 (archive `eth_call balanceOf`), change **+2713831.5593273123**. Enumerated inflows that day (Transfer logs with to = treasury, {len(infl)} events): **{infl_total} FLAPJAX**. Inflows − payouts (460000) − balance change = {recon} (computed in raw 18-decimal units: {infl_raw} − {460000*10**18} − {bal_end_raw-bal_start_raw}), so no outflow beyond the 17 payouts above can exist. The inflow events are listed in `inflows.json` in this directory.")
    L.append("Treasury nonce proof: archive `eth_getTransactionCount(treasury, 135595078)` = 1051 and `eth_getTransactionCount(treasury, 135786969)` = 1068, so the treasury signed exactly 17 transactions in the window (nonces 1051–1067); the 17 payouts above carry exactly those nonces, in block order. No treasury-signed transaction is missing, and the reconciliation above excludes any non-treasury-signed outflow.")
if others:
    L.append("")
    L.append("Other outflows (Transfer events with from = treasury that are not direct payouts):")
    for t in others:
        L.append(f"- Block {t['block']}, {t['time_cot']}, tx {bsc_tx(t['tx_hash'])}: {t['amount_flapjax']} FLAPJAX to {bsc_addr(t['to'])}; tx sender {bsc_addr(t['tx_from'])}, tx recipient {bsc_addr(t['tx_to'])}, selector `{t['tx_input_selector']}`, receipt logs {t['receipt_logs']}.")
L.append("")
L.append("## 4. First BNB funder per recipient")
L.append("")
L.append("| Recipient | Payout tx(s) | Amount(s) | First BNB funder | Funder tx | Funder block / time (COT) | Funded amount (BNB) | Funded before payout? |")
L.append("|---|---|---|---|---|---|---|---|")
for r in recipients:
    ts=payouts_by_recip[r]; fr=funders[r.lower()]
    txs="<br>".join(bsc_tx(t['tx_hash']) for t in ts); amts=", ".join(t['amount_flapjax'] for t in ts)
    if fr["funded"]:
        f=fr["funding"]; before="yes" if f["block"]<min(t["block"] for t in ts) else "no"
        L.append(f"| {bsc_addr(r)} | {txs} | {amts} | {bsc_addr(f['funder'])} | {bsc_tx(f['funder_tx'])} | {f['block']} / {f['timestamp_cot']} | {Decimal(int(f['value_wei']))/Decimal(10**18)} | {before} |")
    else:
        L.append(f"| {bsc_addr(r)} | {txs} | {amts} | — (never received BNB) | — | — | — | — |")
L.append("")
L.append("Verification detail per funded recipient (archive state around the first active block b*; every funder transaction below is a normal transaction with receipt status `0x1`, re-checkable on BscScan or any public BSC node). Token-only recipients are listed compactly after the funded ones; the full per-account state for every recipient is in `funders.json`:")
L.append("")
for r in recipients:
    fr=funders[r.lower()]
    if fr["funded"]:
        f=fr["funding"]
        if f.get("method")=="normal_tx_after_zero_gas_first_activity":
            L.append(f"- `{r}`: first chain activity was a zero-gas-price transaction in block {fr['first_active_block']} sent at balance 0 (state at block {fr['first_active_block']} = balance 0 wei, nonce 1), so the first BNB credit is later than the first active block. Binary search on (balance > 0) gives balance 0 at block {f['block']-1} and {f['value_wei']} wei at block {f['block']}. Funder tx {bsc_tx(f['funder_tx'])} from `{f['funder']}` credits {f['value_wei']} wei (receipt status `0x1`). Latest state (block {fr['as_of_block']}): balance {fr['balance_wei_latest']} wei, nonce {fr['nonce_latest']}, code `{fr['code_latest']}`.")
        else:
            L.append(f"- `{r}`: state at block {f['block']-1} = balance 0 wei, nonce 0; state at block {f['block']} = balance {fr['state_at_bstar'][1]} wei, nonce {fr['state_at_bstar'][2]}. Funder tx {bsc_tx(f['funder_tx'])} from `{f['funder']}` credits {f['value_wei']} wei. Latest state (block {fr['as_of_block']}): balance {fr['balance_wei_latest']} wei, nonce {fr['nonce_latest']}, code `{fr['code_latest']}`.")
L.append(f"- Token-only recipients ({len(token_only)}): "+", ".join(f"`{r}`" for r in token_only)+f". Each has balance 0 wei, nonce 0, code `0x` at block {funders_raw['as_of_block']}; by the monotonicity argument in §2 item 5 none of them has ever received BNB, so none has a first BNB funder.")
tf=treasury_f["funding"]
L.append(f"- Treasury `{TREASURY}` (for the grouping test): first funded in block {tf['block']} ({tf['timestamp_cot']}) by `{tf['funder']}` via {bsc_tx(tf['funder_tx'])} ({tf['value_wei']} wei); state at block {tf['block']-1} = balance 0, nonce 0.")
L.append("")
L.append("## 5. Grouping and distinct operators")
L.append("")
if shared:
    for funder,members in sorted(shared.items()):
        L.append(f"- Funder `{funder}` first-funded {len(members)} recipients: "+", ".join(f"`{m}`" for m in members)+" — counted as one operator. The linking funder transactions are listed in §4.")
else:
    L.append("- No two recipients share a first BNB funder. Each funded recipient has a distinct funder (see §4), so funder evidence links no pair of recipients together.")
L.append(f"- Recipients first-funded by the treasury address itself: {len(funded_by_treasury)}"+(": "+", ".join(f"`{r}`" for r in funded_by_treasury)+" (their first BNB came from the treasury, so on funder evidence they group with the treasury/its operator rather than standing as independent operators; they are counted together as the single treasury-funder group above)." if funded_by_treasury else "."))
L.append(f"- Recipients whose first funder equals the treasury's own first funder (`{treasury_funder}`): {len(share_treasury_funder)}"+(": "+", ".join(f"`{r}`" for r in share_treasury_funder) if share_treasury_funder else "."))
L.append(f"- Token-only recipients ({len(token_only)}): with no BNB funding history, funder evidence can neither link them to each other nor to any funded recipient; each is counted as a separate operator on funder evidence alone.")
L.append(f"- **Distinct operators implied: {operators}** ({len(groups)} funded-recipient funder groups + {len(token_only)} token-only recipients).")
L.append("- Limits of this inference: a shared first funder is strong evidence of a common operator, but its absence is not proof of distinct operators (one operator can fund wallets from separate sources, and token-only wallets leave no funder trail). This audit reports what the funder evidence shows, per the task definition; it does not claim to prove the true operator count beyond that evidence.")
L.append("")
L.append("## 6. uncovered_tx — full check")
L.append("")
u=uncovered; ufr=funders[u["to"].lower()]
L.append(f"`uncovered_tx={u['tx_hash']}`")
L.append("")
L.append(f"- Block {u['block']}, {u['time_cot']} ({u['time_utc']}); treasury `{TREASURY}` → recipient {bsc_addr(u['to'])}; amount **{u['amount_flapjax']} FLAPJAX** (raw `{u['amount_raw']}` at 18 decimals).")
L.append(f"- Transaction {bsc_tx(u['tx_hash'])}: sender = treasury, recipient = FLAPJAX contract, selector `0xa9059cbb` (`transfer`), receipt status `0x1`, exactly one log — the Transfer above (log index {u['log_index']}). Re-checkable on BscScan or any public BSC node.")
if ufr["funded"]:
    f=ufr["funding"]
    L.append(f"- Recipient first BNB funder: `{f['funder']}` via {bsc_tx(f['funder_tx'])} (block {f['block']}, {f['timestamp_cot']}, {f['value_wei']} wei), verified as in §4 (state at block {f['block']-1}: balance 0, nonce 0).")
else:
    L.append(f"- Recipient first BNB funder: none — the recipient is token-only (balance 0, nonce 0, code `0x` at block {ufr['as_of_block']}), so it has never received BNB and forms its own operator group on funder evidence.")
L.append(f"- Coverage basis: the task's public submission list was read before choosing this transaction. At that time the task showed awardCount {award_count} (no accepted claim yet), and the `uncovered_tx` values visible in earlier public submissions were: "+"; ".join(f"`{k}` ({', '.join(sorted(set(v)))})" for k,v in sorted(used.items()))+f". The transaction named here appears in none of those earlier claims (as visible in their public submission previews; some previews are truncated by the platform, and no claim had been accepted yet, so coverage is judged against accepted claims and the visible uncovered_tx values) and is a genuine {c['date']} COT treasury outflow, checked in full above.")
L.append("")
L.append("## 7. Eligibility notes (first-timer task)")
L.append("")
L.append(f"- Payout wallet `{WALLET}` on BSC: code `0x` (normal EOA), BNB balance 0, nonce 0, FLAPJAX balance 0 at audit time (block 136960986). Nonce 0 means it has never sent a BSC transaction, so a zero FLAPJAX balance proves it has never received FLAPJAX from the treasury (or anyone) — first-timer to the FlapJax payout ledger. Handle `{HANDLE}` is likewise new to FlapJax payouts.")
L.append(f"- Disclosure: the same handle/wallet submitted audits for the sibling Q110 task (Taskmarket submission SUB-0GNRN06A, 2026-12-02)"+(" and the sibling Q107 task (submission e827fd96-bb6f-46d6-99cc-c29d0b49e2c3, 2026-12-02)" if day=="q106" else "")+". Those submissions are still under review, have not been accepted, and no FLAPJAX has been paid to this wallet or handle, so neither appears on the FlapJax payout ledger; per the brief's definition (\"both the worker address and the handle must be new to our payout ledger\") this claim remains a first-timer claim. If a sibling claim is paid first, this claim should be treated as the same operator's later claim.")
L.append(f"- Taskmarket agent_id `{AGENT_ID}` (Tempo): the account's earliest Taskmarket submission is dated 2026-11-22T06:41:50Z, so both account and agent ID are more than 7 days old at submission time (2026-12-02).")
L.append("- No purchase was made or needed for this audit; all data came from public BSC JSON-RPC reads.")
L.append("")
L.append("## 8. Reproduction")
L.append("")
L.append("```")
L.append("# 1) Enumerate outflows")
for r in c["repro"]: L.append(r)
L.append("# 2) Receipt-verify every transfer (batched JSON-RPC)")
L.append(f"python3 build_transfers2.py {day}")
L.append("# 3) First-funder search per recipient (archive binary search)")
L.append(f"python3 funder_search2.py {day}")
L.append("# 4) Assemble tables and this page")
L.append(f"python3 build_audit2.py {day}")
L.append("```")
L.append("")
L.append("Every transfer and every funder transaction named above can be re-checked on BscScan (links in tables) or with `eth_getTransactionByHash` / `eth_getTransactionReceipt` / `eth_getLogs` on any public BSC node that serves historical logs; archive-state checks (`eth_getBalance` / `eth_getTransactionCount` at historical blocks) require an archive node.")
L.append("")
open(f"{day}/README.md","w").write("\n".join(L))
S=[]
S.append(f"FlapJax Series 3, Task {c['q']} ({c['date']} COT) — Independent On-Chain Audit")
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
S.append(f"- Window: {c['date']} COT (UTC-5) = {c['first_utc']} to {c['next_utc']}. First block of the day: {c['first']}; last block: {c['last']} (boundary blocks {c['first']-1} and {c['last']+1} confirm the window by timestamp).")
S.append(f"- Treasury {TREASURY} FLAPJAX ({TOKEN}) outflows that day: {len(transfers)} Transfer events, of which {len(payouts)} direct payouts totalling {payout_total} FLAPJAX; grand total sent out: {grand_total} FLAPJAX. Distinct payout recipients: {len(recipients)}.")
pat_s="; ".join(f"{n} x {a}" for a,n in sorted(pat.items(), key=lambda x:-x[1]))
S.append(f"- Payout amounts: {pat_s} FLAPJAX. Every payout is a treasury-signed transfer() with receipt status 0x1 and a single Transfer log (full table with BscScan links on the audit page).")
if multi:
    for r,ts in sorted(multi.items()):
        S.append(f"- Recipient {r} received {len(ts)} payouts that day ({', '.join(t['amount_flapjax']+' FLAPJAX in block '+str(t['block']) for t in ts)}), counted once in recipient/operator counts.")
funded_list=[r for r in recipients if funders[r.lower()]["funded"]]
S.append(f"- First BNB funders: {len(funded_list)} recipients were BNB-funded before their payout, in {len(groups)} funder groups"+(f"; one shared group: funder {list(shared.keys())[0]} first-funded {len(list(shared.values())[0])} recipients ({', '.join(list(shared.values())[0])}), counted as one operator" if shared else "; no shared first funder among recipients")+f". {len(funded_by_treasury)} recipients were first-funded by the treasury itself; {len(share_treasury_funder)} share the treasury's first funder {treasury_funder}. {len(token_only)} recipients are token-only (BNB balance 0, nonce 0, code 0x — never received BNB). Each funder link is proven by archive state (balance 0 / nonce 0 in the block before the funding tx) and the funding tx itself, all listed on the audit page.")
S.append(f"- Distinct operators implied by first-funder evidence: {operators} ({len(groups)} funder groups + {len(token_only)} token-only recipients). Unexplained payout transfers: {'none' if not others else str(len(others))+' non-payout outflows documented on the audit page'}.")
S.append(f"- uncovered_tx {u['tx_hash']} (block {u['block']}, {u['time_cot']}, {u['amount_flapjax']} FLAPJAX to {u['to']}) is checked in full on the audit page (§6) and was not named by any earlier public submission on this task (coverage basis documented there; no claim had been accepted yet when checked).")
S.append(f"- First-timer eligibility: wallet {WALLET} is a normal BSC EOA (code 0x) with FLAPJAX balance 0 and nonce 0 — never paid by the treasury. Disclosure: the same handle/wallet has sibling audit submissions (Q110 SUB-0GNRN06A"+(" and Q107 e827fd96-bb6f-46d6-99cc-c29d0b49e2c3" if day=="q106" else "")+", 2026-12-02) still under review and unpaid, so neither wallet nor handle is on the FlapJax payout ledger yet. Taskmarket agent_id "+AGENT_ID+"; earliest Taskmarket submission 2026-11-22, so account and agent ID are over 7 days old.")
if day=="q106":
    S.append(f"- Method in brief: treasury nonce continuity bounds the day's treasury-signed transactions to nonces 1051-1067 (archive eth_getTransactionCount at the window boundaries: 1051 at block 135595078, 1068 at block 135786969); all 17 were located by full-block scan plus archive nonce binary search and receipt-verified on a second public node; completeness against any other outflow is proven by balance reconciliation (archive balanceOf at both boundaries plus independently enumerated inflows: inflows - 460000 payouts - balance change = 0 in raw units) and by an independent eth_getLogs enumeration (topic1 = treasury, contiguous blocks 135595079-135711053 at publication) returning exactly the same 17 Transfer logs, with the remaining tail proven free of treasury transactions by the nonce bound (nonce already 1068 at block 135702474). First funders by archive-state binary search. Note: some public nodes (publicnode/fastnode) returned empty eth_getLogs for ranges containing verified transfers during the Q110 audit, dataseed nodes reject eth_getLogs, and 48.club no longer serves this older window — the audit page documents the node behaviour and the multi-source verification used instead.")
else:
    S.append(f"- Method in brief: eth_getLogs Transfer enumeration (topic1 = treasury) over blocks {c['first']}-{c['last']} in chunks, every transfer receipt-verified on a second public node, first funders by archive-state binary search. Note: some public nodes (publicnode/fastnode) returned empty eth_getLogs for ranges containing verified transfers during the Q110 audit — the audit page documents this and the two-node verification used instead.")
open(f"{day}/submission.txt","w").write("\n".join(S)+"\n")
print("wrote README + submission for",day)
