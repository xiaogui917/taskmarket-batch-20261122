# FlapJax Series 3 — Task Q109 On-Chain Audit (2026-11-27 COT)

- **Auditor handle:** `xiaozhi-ops` (GitHub: `xiaogui917`)
- **Taskmarket agent_id:** `1136` (Tempo, chainId 4217); worker / BSC payout wallet: `0x5Aa32dBd5A7fBcA2e5258C27e52234FB63A2Dca9`
- **Task:** `TSK-GB2TQ8M1` (`0x6bb07c34c9770dfc9a4c4a13f728aff2dd90208c46655405763021827e9e45d4`), FlapJax Series 3 Q109 (first-timers only)
- **Source tag:** `src=taskmarket`
- **Chain:** BNB Smart Chain (BSC mainnet, chainId 56)
- **Token:** FLAPJAX `0x90c8889f428F9Ebb77BB8f15CAD3a50a9aC680df` (18 decimals)
- **Treasury:** `0x7C34E9e21eE28A49Ff0b84B61774119E6633359f`
- **Day audited:** 2026-11-27 COT (UTC-5) = 2026-11-27T05:00:00Z to 2026-11-28T05:00:00Z (exclusive)
- **First block of the day:** 135978845 (2026-11-27T05:00:00Z = 2026-11-27 00:00:00 COT)
- **Last block of the day:** 136170770 (2026-11-28T04:59:59Z = 2026-11-27 23:59:59 COT)
- **Boundary proof:** block 135978844 has timestamp 2026-11-27T04:59:59Z and block 136170771 has timestamp 2026-11-28T05:00:00Z (both read with `eth_getBlockByNumber`); boundaries were located by binary search on block timestamps.
- **uncovered_tx:** `0x6e8867341feb6ebec4323924dc86d547a36010488eecd2279fd283a88146a003` (checked in full in §6)
- **wallet:** `0x5Aa32dBd5A7fBcA2e5258C27e52234FB63A2Dca9`

## 1. Summary

- Treasury FLAPJAX outflow Transfer events on 2026-11-27 COT: **5**.
- Direct payouts (treasury-signed `transfer()` calls, single Transfer log, receipt status `0x1`): **5**, totalling **320000 FLAPJAX**.
- Other outflow Transfer events (from = treasury, not a direct payout): **0**.
- Grand total FLAPJAX sent out of the treasury that day: **320000 FLAPJAX**.
- Distinct payout recipients: **3**.
- Recipient `0x8798a99798ac6ae417f8113bc7746b6fc560a873` received 2 payouts that day (100000 FLAPJAX in block 136053835, 50000 FLAPJAX in block 136053895); it is counted once in the distinct-recipient and operator counts.
- Recipient `0xde9a141213462e9bc7bfc9d4d77e9c48b25ca174` received 2 payouts that day (100000 FLAPJAX in block 136085974, 50000 FLAPJAX in block 136086033); it is counted once in the distinct-recipient and operator counts.
- Recipients with a first BNB funder: **0**; token-only recipients (never received BNB): **3**.
- Shared first-funder groups among recipients: **0** (no two recipients share a first BNB funder)
- Recipients first-funded by the treasury itself: **0**; recipients sharing the treasury's own first funder (`0x5ba434b40be6cfc7033bf8d4545320fa609a4268`): **0**.
- **Distinct operators implied by first-funder evidence: 3** (= 0 distinct first-funder groups among funded recipients + 3 token-only recipients, each counted separately because no funder link exists for them; see §5 for the reasoning and its limits).
- Unexplained transfers: **none**. Every outflow is a treasury-signed `transfer()` with a successful receipt, the treasury nonce sequence for the day is fully accounted for (§3), and the balance reconciliation closes exactly (§3).

## 2. Method (reproducible from public BSC nodes)

1. **Day boundaries.** Binary search on `eth_getBlockByNumber` timestamps for 2026-11-27T05:00:00Z and 2026-11-28T05:00:00Z gave first block 135978845 and last block 136170770; the neighbouring blocks (135978844 at 2026-11-27T04:59:59Z, 136170771 at 2026-11-28T05:00:00Z) confirm the window.
2. **Outflow enumeration by treasury nonce continuity.** The treasury is an externally owned account, so every treasury-signed transaction carries a sequential nonce. Archive state (`eth_getTransactionCount` on `https://bsc-mainnet.public.blastapi.io`) gives treasury nonce 1175 at block 135978844 (the block before the window) and 1180 at block 136170770 (the last block of the window): exactly 5 treasury-signed transactions exist in the window, with nonces 1175–1179, and none can hide between them. Each nonce was located by an archive-state binary search on the treasury nonce (the block where the count increments past that nonce), and the treasury transaction with that nonce was read from that block (`nonce_locate.py`). All 5 are `transfer()` calls to the FLAPJAX contract.
3. **Independent `eth_getLogs` cross-checks.** `eth_getLogs` on the FLAPJAX contract with topic0 = `Transfer(address,address,uint256)` (`0xddf252ad…b3ef`) and topic1 = treasury (left-padded), paged over the full 191926-block window (node `https://rpc-bsc.48.club`), returned exactly the 5 outflow Transfer logs listed in §3 — the same set as the nonce enumeration (every payout below carries one of the day's treasury nonces, in block order). As a third, fully independent check, `eth_getLogs` (topic1 = treasury, 25-block chunks on `https://rpc.owlracle.info/bsc/`) was run over the window: at publication it had completed 950/7678 chunks, covering blocks 135978845–136002594 contiguously, and every Owlracle log found is one of the 5 logs above. The window tail after block 136086033 contains no treasury-signed transaction (the treasury nonce already reached 1180 at block 136086033), and the balance reconciliation in item 5 excludes any non-treasury-signed outflow there, so the enumeration does not depend on the Owlracle scan reaching the last block. In addition, each payout's 25-block Owlracle chunk was re-fetched individually (`owl_targeted.py`): Owlracle returned exactly the same Transfer log(s) as the 48.club enumeration in all 5 targeted chunks covering the 5 payouts. Inflows (topic2 = treasury) were enumerated the same way on 48.club for the reconciliation in §3, and independently by the balance-jump method in item 5; the two inflow enumerations agree exactly (set equality on (tx hash, log index)).
4. **Per-transfer verification.** For every log found, the transaction and receipt were re-fetched from a second public node (`https://bsc-dataseed.binance.org`): receipt status, log count, tx sender/recipient, tx nonce and input selector (`0xa9059cbb` = `transfer(address,uint256)`) classify each outflow as a direct payout or another outflow. Amounts are the raw `uint256` log data at 18 decimals; raw values are in `transfers.csv`/`transfers.json`.
5. **Balance reconciliation (completeness against non-treasury-signed outflows).** Archive `eth_call balanceOf(treasury)` reads 820868921.462627737572929488 FLAPJAX at block 135978844 and 820548921.462627737572929488 FLAPJAX at block 136170770. Inflows were also enumerated without any log scan: with A(b) = balanceOf(treasury) at block b plus cumulative enumerated outflows up to b, archive balance reads confine every A increase to the jump block(s) — none: A is constant across the window at every sampled segment boundary, whose block receipts contain exactly the inflow Transfer(s) listed in §3 (receipt extraction in `inflow_jump.py`); the two inflow enumerations agree exactly. With the inflows enumerated in §3 (0 FLAPJAX) and the outflows above (320000 FLAPJAX), inflows − outflows − Δbalance = 0 exactly in raw 18-decimal units (0 − 320000000000000000000000 − -320000000000000000000000 = 0), leaving no room for any other outflow (e.g. a third-party `transferFrom`) or any missing inflow.
6. **Node caveat (why multiple sources).** During the earlier Q110 audit (2026-12-02), `https://bsc-rpc.publicnode.com` and `https://public-bsc-mainnet.fastnode.io` returned **empty** `eth_getLogs` results for a 200-block range containing three treasury transfers verified by receipt on other nodes, and `bsc-dataseed` answered `eth_getLogs` with `-32005 limit exceeded`. An empty `eth_getLogs` answer from a single public node is therefore not evidence of zero transfers; this audit instead triangulates nonce continuity (archive state), two independent `eth_getLogs` enumerations, per-transfer receipt verification on a further node, and an exact balance reconciliation.
7. **First BNB funder.** For each recipient (and the treasury), first-funder determination uses archive state (`https://bsc-mainnet.public.blastapi.io`): let P(b) = (BNB balance at block b > 0) OR (nonce at block b > 0). For an externally owned account (code `0x`), P is monotone: once true it stays true (a balance can only fall to zero by sending, which makes the nonce > 0 forever). Binary search on P therefore finds the first block b* in which the account first held or moved BNB. The funding transaction is the transaction in block b* that first credited the account (a normal transaction with `to` = recipient and `value` > 0; had none existed, `debug_traceBlockByNumber` callTracer internal transfers were the fallback). State at b*−1 (balance 0, nonce 0) plus state at b* proves no earlier BNB receipt of any kind: any earlier receipt would either still be present as balance > 0 or have been spent, which requires nonce > 0. A recipient with balance 0, nonce 0 and code `0x` at the as-of block has therefore never received BNB (token-only). Funding facts are historical; where a recipient's first funder had already been established in the sibling Q106/Q107/Q110 audits, the boundary states (b*−1 and b*) and the latest account state were re-read for this audit and are cited in §4.
8. **As-of block for account state:** 136979615 (latest block at the funder-search run; per-account values in §4 cite it).
9. **Data files:** `transfers.csv`, `transfers.json`, `funders.json`, `inflows.json`, `verification.json`, and the scan/locate/funder/build scripts (`scan48.py`, `scan_owl.py`, `nonce_locate.py`, `funder_search.py`, `build_audit.py`) are published alongside this page in the same directory.

## 3. Every treasury FLAPJAX outflow on 2026-11-27 COT

| # | Block | Time (COT, UTC-5) | Time (UTC) | Tx hash | Treasury nonce | Recipient | Amount (FLAPJAX) | Kind |
|---|---|---|---|---|---|---|---|---|
| 1 | 136013142 | 2026-11-27 04:17:18 COT | 2026-11-27T09:17:18Z | [0xb95a48cb457c3021f8806c62d6dd6196fef8b45941cb8dfb7996e3579e08234e](https://bscscan.com/tx/0xb95a48cb457c3021f8806c62d6dd6196fef8b45941cb8dfb7996e3579e08234e) | 1175 | [0x2f1797b495e4032fc9c9a5c75966ecb1bfa71d2d](https://bscscan.com/address/0x2f1797b495e4032fc9c9a5c75966ecb1bfa71d2d) | 20000 | direct_payout |
| 2 | 136053835 | 2026-11-27 09:22:37 COT | 2026-11-27T14:22:37Z | [0x72aebb0cf5527b02b0fef2b2db164e9b3c751ea3f2ba677e916328fa11c17ba0](https://bscscan.com/tx/0x72aebb0cf5527b02b0fef2b2db164e9b3c751ea3f2ba677e916328fa11c17ba0) | 1176 | [0x8798a99798ac6ae417f8113bc7746b6fc560a873](https://bscscan.com/address/0x8798a99798ac6ae417f8113bc7746b6fc560a873) | 100000 | direct_payout |
| 3 | 136053895 | 2026-11-27 09:23:04 COT | 2026-11-27T14:23:04Z | [0x87cbebacf5d05469da6e7233f3c82c6e6d3a6f25d12274911973a6f5011c8813](https://bscscan.com/tx/0x87cbebacf5d05469da6e7233f3c82c6e6d3a6f25d12274911973a6f5011c8813) | 1177 | [0x8798a99798ac6ae417f8113bc7746b6fc560a873](https://bscscan.com/address/0x8798a99798ac6ae417f8113bc7746b6fc560a873) | 50000 | direct_payout |
| 4 | 136085974 | 2026-11-27 13:23:46 COT | 2026-11-27T18:23:46Z | [0x6e8867341feb6ebec4323924dc86d547a36010488eecd2279fd283a88146a003](https://bscscan.com/tx/0x6e8867341feb6ebec4323924dc86d547a36010488eecd2279fd283a88146a003) | 1178 | [0xde9a141213462e9bc7bfc9d4d77e9c48b25ca174](https://bscscan.com/address/0xde9a141213462e9bc7bfc9d4d77e9c48b25ca174) | 100000 | direct_payout |
| 5 | 136086033 | 2026-11-27 13:24:13 COT | 2026-11-27T18:24:13Z | [0xdd78363159fa22b2e014f03fb370e9e0c2b60695ad78145bc26f82c6b66d1871](https://bscscan.com/tx/0xdd78363159fa22b2e014f03fb370e9e0c2b60695ad78145bc26f82c6b66d1871) | 1179 | [0xde9a141213462e9bc7bfc9d4d77e9c48b25ca174](https://bscscan.com/address/0xde9a141213462e9bc7bfc9d4d77e9c48b25ca174) | 50000 | direct_payout |

Payout amount pattern: 2 × 100000 FLAPJAX; 2 × 50000 FLAPJAX; 1 × 20000 FLAPJAX. Payout total: **320000 FLAPJAX**. Every payout transaction was sent by the treasury to the FLAPJAX contract with selector `0xa9059cbb`, has receipt status `0x1`, and emitted exactly one log (the Transfer listed).

Treasury nonce proof: archive `eth_getTransactionCount(treasury, 135978844)` = 1175 and `eth_getTransactionCount(treasury, 136170770)` = 1180, so the treasury signed exactly 5 transactions in the window (nonces 1175–1179); the payouts above carry exactly those nonces, in block order. No treasury-signed transaction is missing, and the reconciliation below excludes any non-treasury-signed outflow.

Balance reconciliation (completeness proof): treasury FLAPJAX balance at block 135978844 = 820868921.462627737572929488, at block 136170770 = 820548921.462627737572929488 (archive `eth_call balanceOf`), change **-320000**. Enumerated inflows that day (Transfer logs with to = treasury, 0 events, §3 table below): **0 FLAPJAX**. Inflows − outflows (320000) − balance change = 0 (computed in raw 18-decimal units: 0 − 320000000000000000000000 − -320000000000000000000000 = 0), so no outflow beyond the 5 above can exist, and no inflow is missing either. Inflow events are listed in `inflows.json` in this directory.

### Treasury FLAPJAX inflows on 2026-11-27 COT (for the reconciliation; not outflows)

None. No Transfer event with to = treasury exists in the window (48.club `eth_getLogs`, topic2 = treasury, full window), consistent with the balance change equalling minus the outflow total exactly.

## 4. First BNB funder per recipient

| Recipient | Payout tx (first that day) | Amount | First BNB funder | Funder tx | Funder block / time (COT) | Funded amount (BNB) | Funded before payout? |
|---|---|---|---|---|---|---|---|
| [0x2f1797b495e4032fc9c9a5c75966ecb1bfa71d2d](https://bscscan.com/address/0x2f1797b495e4032fc9c9a5c75966ecb1bfa71d2d) | [0xb95a48cb457c3021f8806c62d6dd6196fef8b45941cb8dfb7996e3579e08234e](https://bscscan.com/tx/0xb95a48cb457c3021f8806c62d6dd6196fef8b45941cb8dfb7996e3579e08234e) | 20000 | — (never received BNB) | — | — | — | — |
| [0x8798a99798ac6ae417f8113bc7746b6fc560a873](https://bscscan.com/address/0x8798a99798ac6ae417f8113bc7746b6fc560a873) | [0x72aebb0cf5527b02b0fef2b2db164e9b3c751ea3f2ba677e916328fa11c17ba0](https://bscscan.com/tx/0x72aebb0cf5527b02b0fef2b2db164e9b3c751ea3f2ba677e916328fa11c17ba0) | 100000, 50000 | — (never received BNB) | — | — | — | — |
| [0xde9a141213462e9bc7bfc9d4d77e9c48b25ca174](https://bscscan.com/address/0xde9a141213462e9bc7bfc9d4d77e9c48b25ca174) | [0x6e8867341feb6ebec4323924dc86d547a36010488eecd2279fd283a88146a003](https://bscscan.com/tx/0x6e8867341feb6ebec4323924dc86d547a36010488eecd2279fd283a88146a003) | 100000, 50000 | — (never received BNB) | — | — | — | — |

Verification detail per funded recipient (archive state around the first active block b*; every funder transaction below is a normal transaction with receipt status `0x1`, re-checkable on BscScan or any public BSC node):

- `0x2f1797b495e4032fc9c9a5c75966ecb1bfa71d2d`: token-only. Latest state (block 136979615): balance 0 wei, nonce 0, code `0x`. By the monotonicity argument in §2 item 7 this account has never received BNB, so it has no first BNB funder.
- `0x8798a99798ac6ae417f8113bc7746b6fc560a873`: token-only. Latest state (block 136979615): balance 0 wei, nonce 0, code `0x`. By the monotonicity argument in §2 item 7 this account has never received BNB, so it has no first BNB funder.
- `0xde9a141213462e9bc7bfc9d4d77e9c48b25ca174`: token-only. Latest state (block 136979615): balance 0 wei, nonce 0, code `0x`. By the monotonicity argument in §2 item 7 this account has never received BNB, so it has no first BNB funder.
- Treasury `0x7C34E9e21eE28A49Ff0b84B61774119E6633359f` (for the grouping test): first funded in block 123473817 (2026-09-22 20:03:46 COT) by `0x5ba434b40be6cfc7033bf8d4545320fa609a4268` via [0xe0f7aeeedd38558ba63a596b8eb6b73e53af63d6282fc3e370160f3b2109bfd0](https://bscscan.com/tx/0xe0f7aeeedd38558ba63a596b8eb6b73e53af63d6282fc3e370160f3b2109bfd0) (126380710000000000 wei); state at block 123473816 = balance 0, nonce 0.

## 5. Grouping and distinct operators

- No two recipients share a first BNB funder. Each funded recipient has a distinct funder (see §4), so funder evidence links no pair of recipients together.
- Recipients first-funded by the treasury address itself: 0.
- Recipients whose first funder equals the treasury's own first funder (`0x5ba434b40be6cfc7033bf8d4545320fa609a4268`): 0.
- Token-only recipients (3): `0x2f1797b495e4032fc9c9a5c75966ecb1bfa71d2d`, `0x8798a99798ac6ae417f8113bc7746b6fc560a873`, `0xde9a141213462e9bc7bfc9d4d77e9c48b25ca174`. With no BNB funding history, funder evidence can neither link them to each other nor to any funded recipient; each is counted as a separate operator on funder evidence alone.
- **Distinct operators implied: 3** (0 funded-recipient funder groups + 3 token-only recipients).
- Limits of this inference: a shared first funder is strong evidence of a common operator, but its absence is not proof of distinct operators (one operator can fund wallets from separate sources, and token-only wallets leave no funder trail). This audit reports what the funder evidence shows, per the task definition; it does not claim to prove the true operator count beyond that evidence.

## 6. uncovered_tx — full check

`uncovered_tx=0x6e8867341feb6ebec4323924dc86d547a36010488eecd2279fd283a88146a003`

- Block 136085974, 2026-11-27 13:23:46 COT (2026-11-27T18:23:46Z); treasury `0x7C34E9e21eE28A49Ff0b84B61774119E6633359f` → recipient [0xde9a141213462e9bc7bfc9d4d77e9c48b25ca174](https://bscscan.com/address/0xde9a141213462e9bc7bfc9d4d77e9c48b25ca174); amount **100000 FLAPJAX** (raw `100000000000000000000000` at 18 decimals); treasury nonce 1178 (within the day's proven nonce range 1175–1179).
- Transaction [0x6e8867341feb6ebec4323924dc86d547a36010488eecd2279fd283a88146a003](https://bscscan.com/tx/0x6e8867341feb6ebec4323924dc86d547a36010488eecd2279fd283a88146a003): sender = treasury, recipient = FLAPJAX contract, selector `0xa9059cbb` (`transfer`), receipt status `0x1`, exactly one log — the Transfer above (log index 143). Re-checkable on BscScan or any public BSC node.
- Recipient first BNB funder: none — the recipient is token-only (balance 0, nonce 0, code `0x` at block 136979615), so it has never received BNB and forms its own operator group on funder evidence.
- Inclusion in the totals: this payout is row #4 of the §3 table and is included in the 320000 FLAPJAX payout total, the recipient count, and the balance reconciliation.
- Coverage basis: the task's public submission list was read before choosing this transaction (awardCount 0 — no claim on this task had been accepted yet, so no earlier **accepted** claim covers any receipt). The `uncovered_tx` values visible in earlier public submissions, each re-checked on chain for this audit, were:
  - `0x6e8867341feb6ebec4323924dc86d547a36010488eecd2279fd283a88146a003` (SUB-64GMSP6K, SUB-GDX583S7): genuine 2026-11-27 COT treasury payout (block 136085974, 2026-11-27 13:23:46 COT).
  - `0x72aebb0cf5527b02b0fef2b2db164e9b3c751ea3f2ba677e916328fa11c17ba0` (SUB-Y45FKEH9, SUB-Q429GBAP, SUB-NQ28G96B, SUB-9204BMDT): genuine 2026-11-27 COT treasury payout (block 136053835, 2026-11-27 09:22:37 COT).
  - `0x87cbebacf5d05469da6e7233f3c82c6e6d3a6f25d12274911973a6f5011c8813` (SUB-W3R699H7, SUB-HJ0V07KR): genuine 2026-11-27 COT treasury payout (block 136053895, 2026-11-27 09:23:04 COT).
  - `0xb95a48cb457c3021f8806c62d6dd6196fef8b45941cb8dfb7996e3579e08234e` (SUB-ZVJ0XY6D, SUB-3AQEAXAX): genuine 2026-11-27 COT treasury payout (block 136013142, 2026-11-27 04:17:18 COT).
  - `0xdd78363159fa22b2e014f03fb370e9e0c2b60695ad78145bc26f82c6b66d1871` (SUB-SGTG2F4C, SUB-NFANB22D, SUB-GGEE0FXT, SUB-F0QJY752): genuine 2026-11-27 COT treasury payout (block 136086033, 2026-11-27 13:24:13 COT).
- Every one of the day's 5 payouts was already named as `uncovered_tx` by at least one earlier public submission (see the list above), but none of those claims has been accepted (awardCount 0), so no earlier accepted claim covers this receipt. The transaction named here is the one named by the fewest earlier submissions (2: SUB-64GMSP6K, SUB-GDX583S7), and it is checked in full above; this audit's contribution is the complete nonce-bounded enumeration, balance reconciliation and funder grouping for the whole day, not a re-check of that receipt alone.

## 7. Eligibility notes (first-timer task)

- Payout wallet `0x5Aa32dBd5A7fBcA2e5258C27e52234FB63A2Dca9` on BSC: code `0x` (normal EOA), BNB balance 0 wei, nonce 0, FLAPJAX balance 0 at audit time (block 136986765). Nonce 0 means it has never sent a BSC transaction, so a zero FLAPJAX balance proves it has never received FLAPJAX from the treasury (or anyone) — first-timer to the FlapJax payout ledger.
- Disclosure: the same handle/wallet submitted sibling Series 3 audits — Q110 (`TSK-KV77EFDD`, submission `d495d365-aeaa-4d95-9552-302b58a69e23`, 2026-12-02), Q107 (`TSK-YZNHAS7K`, submission `e827fd96-bb6f-46d6-99cc-c29d0b49e2c3`, 2026-12-02) and Q106 (`TSK-MEN295QQ`, submission `a6c0b4bf-2c1c-4092-b799-ae4ebb05dc4a`, 2026-12-02), plus the sibling Q108 audit submitted with this one. Re-checked via the Taskmarket CLI (`task my-submissions` and each task's awardCount) immediately before this submission: all three sibling tasks still show awardCount 0, the submissions are neither accepted nor rejected, and no FLAPJAX has been paid to this wallet or handle, so neither appears on the FlapJax payout ledger; per the brief's definition ("both the worker address and the handle must be new to our payout ledger") this claim remains a first-timer claim, with full first-timer eligibility intact. If a sibling claim is paid first, this claim should be treated as the same operator's later claim.
- Taskmarket agent_id `1136` (Tempo): the account's earliest Taskmarket submission is dated 2026-11-22, so both account and agent ID are more than 7 days old at submission time (2026-12-02).
- No purchase was made or needed for this audit; all data came from public BSC JSON-RPC reads.

## 8. Reproduction

```
# 1) Treasury nonce bounds + locate every treasury tx (archive binary search)
python3 nonce_locate.py 135978845 136170770 1175 1180 nonce_txs.json
# 2) eth_getLogs enumerations (48.club: outflows topic1, inflows topic2; Owlracle: outflows)
python3 scan48.py 135978845 136170770 1 scan48_out_ckpt.json
python3 scan48.py 135978845 136170770 2 scan48_in500_ckpt.json
python3 scan_owl.py 135978845 136170770 owl_ckpt.json
python3 owl_targeted.py scan48_out_logs.json owl_targeted.json  # per-payout Owlracle chunk re-check
# 2b) Inflow enumeration by balance jumps (archive balanceOf binary search + receipt extraction)
python3 inflow_jump.py .
# 3) First-funder search per recipient (archive binary search; sibling-audit results re-verified)
python3 funder_search.py funders_raw.json <recipient> [<recipient> ...] 0x7C34E9e21eE28A49Ff0b84B61774119E6633359f
# 4) Assemble tables and this page (asserts set equality + balance reconciliation)
python3 build_audit.py .
```

Every transfer and every funder transaction named above can be re-checked on BscScan (links in tables) or with `eth_getTransactionByHash` / `eth_getTransactionReceipt` / `eth_getLogs` on any public BSC node that serves historical logs; archive-state checks (`eth_getBalance` / `eth_getTransactionCount` / `eth_call balanceOf` at historical blocks) require an archive node.
