# FlapJax Series 3 — Task Q108 On-Chain Audit (2026-11-29 COT)

- **Auditor handle:** `xiaozhi-ops` (GitHub: `xiaogui917`)
- **Taskmarket agent_id:** `1136` (Tempo, chainId 4217); worker / BSC payout wallet: `0x5Aa32dBd5A7fBcA2e5258C27e52234FB63A2Dca9`
- **Task:** `TSK-354PF97G` (`0x00a67f89be7a1bff6694aabbbab2ceb853f0dbc57455513cf086fb876c5f217a`), FlapJax Series 3 Q108 (first-timers only)
- **Source tag:** `src=taskmarket`
- **Chain:** BNB Smart Chain (BSC mainnet, chainId 56)
- **Token:** FLAPJAX `0x90c8889f428F9Ebb77BB8f15CAD3a50a9aC680df` (18 decimals)
- **Treasury:** `0x7C34E9e21eE28A49Ff0b84B61774119E6633359f`
- **Day audited:** 2026-11-29 COT (UTC-5) = 2026-11-29T05:00:00Z to 2026-11-30T05:00:00Z (exclusive)
- **First block of the day:** 136362707 (2026-11-29T05:00:00Z = 2026-11-29 00:00:00 COT)
- **Last block of the day:** 136554651 (2026-11-30T04:59:59Z = 2026-11-29 23:59:59 COT)
- **Boundary proof:** block 136362706 has timestamp 2026-11-29T04:59:59Z and block 136554652 has timestamp 2026-11-30T05:00:00Z (both read with `eth_getBlockByNumber`); boundaries were located by binary search on block timestamps.
- **uncovered_tx:** `0xe10191e29119be81e5822290e44979b0ea782c816d18ff59f393f9cb01ef3a8a` (checked in full in §6)
- **wallet:** `0x5Aa32dBd5A7fBcA2e5258C27e52234FB63A2Dca9`

## 1. Summary

- Treasury FLAPJAX outflow Transfer events on 2026-11-29 COT: **8**.
- Direct payouts (treasury-signed `transfer()` calls, single Transfer log, receipt status `0x1`): **8**, totalling **175000 FLAPJAX**.
- Other outflow Transfer events (from = treasury, not a direct payout): **0**.
- Grand total FLAPJAX sent out of the treasury that day: **175000 FLAPJAX**.
- Distinct payout recipients: **8**.
- Recipients with a first BNB funder: **2**; token-only recipients (never received BNB): **6**.
- Shared first-funder groups among recipients: **0** (no two recipients share a first BNB funder)
- Recipients first-funded by the treasury itself: **1**; recipients sharing the treasury's own first funder (`0x5ba434b40be6cfc7033bf8d4545320fa609a4268`): **0**.
- **Distinct operators implied by first-funder evidence: 8** (= 2 distinct first-funder groups among funded recipients + 6 token-only recipients, each counted separately because no funder link exists for them; see §5 for the reasoning and its limits).
- Unexplained transfers: **none**. Every outflow is a treasury-signed `transfer()` with a successful receipt, the treasury nonce sequence for the day is fully accounted for (§3), and the balance reconciliation closes exactly (§3).

## 2. Method (reproducible from public BSC nodes)

1. **Day boundaries.** Binary search on `eth_getBlockByNumber` timestamps for 2026-11-29T05:00:00Z and 2026-11-30T05:00:00Z gave first block 136362707 and last block 136554651; the neighbouring blocks (136362706 at 2026-11-29T04:59:59Z, 136554652 at 2026-11-30T05:00:00Z) confirm the window.
2. **Outflow enumeration by treasury nonce continuity.** The treasury is an externally owned account, so every treasury-signed transaction carries a sequential nonce. Archive state (`eth_getTransactionCount` on `https://bsc-mainnet.public.blastapi.io`) gives treasury nonce 1193 at block 136362706 (the block before the window) and 1202 at block 136554651 (the last block of the window): exactly 9 treasury-signed transactions exist in the window, with nonces 1193–1201, and none can hide between them. Each nonce was located by an archive-state binary search on the treasury nonce (the block where the count increments past that nonce), and the treasury transaction with that nonce was read from that block (`nonce_locate.py`). Of these, 8 are `transfer()` calls to the FLAPJAX contract; the remaining 1 treasury transactions are listed in §3 and move no FLAPJAX out of the treasury.
3. **Independent `eth_getLogs` cross-checks.** `eth_getLogs` on the FLAPJAX contract with topic0 = `Transfer(address,address,uint256)` (`0xddf252ad…b3ef`) and topic1 = treasury (left-padded), paged over the full 191945-block window (node `https://rpc-bsc.48.club`), returned exactly the 8 outflow Transfer logs listed in §3 — the same set as the nonce enumeration (every payout below carries one of the day's treasury nonces, in block order). In addition, each payout's 25-block Owlracle chunk was re-fetched individually (`owl_targeted.py`): Owlracle returned exactly the same Transfer log(s) as the 48.club enumeration in all 8 targeted chunks covering the 8 payouts. Inflows (topic2 = treasury) were enumerated the same way on 48.club for the reconciliation in §3, and independently by the balance-jump method in item 5; the two inflow enumerations agree exactly (set equality on (tx hash, log index)).
4. **Per-transfer verification.** For every log found, the transaction and receipt were re-fetched from a second public node (`https://bsc-dataseed.binance.org`): receipt status, log count, tx sender/recipient, tx nonce and input selector (`0xa9059cbb` = `transfer(address,uint256)`) classify each outflow as a direct payout or another outflow. Amounts are the raw `uint256` log data at 18 decimals; raw values are in `transfers.csv`/`transfers.json`.
5. **Balance reconciliation (completeness against non-treasury-signed outflows).** Archive `eth_call balanceOf(treasury)` reads 831359163.7725220469459476 FLAPJAX at block 136362706 and 847235098.058042743969280707 FLAPJAX at block 136554651. Inflows were also enumerated without any log scan: with A(b) = balanceOf(treasury) at block b plus cumulative enumerated outflows up to b, archive balance reads confine every A increase to the jump block(s) [136529773], whose block receipts contain exactly the inflow Transfer(s) listed in §3 (receipt extraction in `inflow_jump.py`); the two inflow enumerations agree exactly. With the inflows enumerated in §3 (16050934.285520697023333107 FLAPJAX) and the outflows above (175000 FLAPJAX), inflows − outflows − Δbalance = 0 exactly in raw 18-decimal units (16050934285520697023333107 − 175000000000000000000000 − 15875934285520697023333107 = 0), leaving no room for any other outflow (e.g. a third-party `transferFrom`) or any missing inflow.
6. **Node caveat (why multiple sources).** During the earlier Q110 audit (2026-12-02), `https://bsc-rpc.publicnode.com` and `https://public-bsc-mainnet.fastnode.io` returned **empty** `eth_getLogs` results for a 200-block range containing three treasury transfers verified by receipt on other nodes, and `bsc-dataseed` answered `eth_getLogs` with `-32005 limit exceeded`. An empty `eth_getLogs` answer from a single public node is therefore not evidence of zero transfers; this audit instead triangulates nonce continuity (archive state), two independent `eth_getLogs` enumerations, per-transfer receipt verification on a further node, and an exact balance reconciliation.
7. **First BNB funder.** For each recipient (and the treasury), first-funder determination uses archive state (`https://bsc-mainnet.public.blastapi.io`): let P(b) = (BNB balance at block b > 0) OR (nonce at block b > 0). For an externally owned account (code `0x`), P is monotone: once true it stays true (a balance can only fall to zero by sending, which makes the nonce > 0 forever). Binary search on P therefore finds the first block b* in which the account first held or moved BNB. The funding transaction is the transaction in block b* that first credited the account (a normal transaction with `to` = recipient and `value` > 0; had none existed, `debug_traceBlockByNumber` callTracer internal transfers were the fallback). State at b*−1 (balance 0, nonce 0) plus state at b* proves no earlier BNB receipt of any kind: any earlier receipt would either still be present as balance > 0 or have been spent, which requires nonce > 0. A recipient with balance 0, nonce 0 and code `0x` at the as-of block has therefore never received BNB (token-only). Funding facts are historical; where a recipient's first funder had already been established in the sibling Q106/Q107/Q110 audits, the boundary states (b*−1 and b*) and the latest account state were re-read for this audit and are cited in §4.
8. **As-of block for account state:** 136979963 (latest block at the funder-search run; per-account values in §4 cite it).
9. **Data files:** `transfers.csv`, `transfers.json`, `funders.json`, `inflows.json`, `verification.json`, and the scan/locate/funder/build scripts (`scan48.py`, `scan_owl.py`, `nonce_locate.py`, `funder_search.py`, `build_audit.py`) are published alongside this page in the same directory.

## 3. Every treasury FLAPJAX outflow on 2026-11-29 COT

| # | Block | Time (COT, UTC-5) | Time (UTC) | Tx hash | Treasury nonce | Recipient | Amount (FLAPJAX) | Kind |
|---|---|---|---|---|---|---|---|---|
| 1 | 136374576 | 2026-11-29 01:29:02 COT | 2026-11-29T06:29:02Z | [0x40364c8cd3601339557768d8132f8dfea357d22877f2526572151f9f05d17856](https://bscscan.com/tx/0x40364c8cd3601339557768d8132f8dfea357d22877f2526572151f9f05d17856) | 1193 | [0xe6457e50401d46aedb1b6a219c504720cd72ac28](https://bscscan.com/address/0xe6457e50401d46aedb1b6a219c504720cd72ac28) | 20000 | direct_payout |
| 2 | 136374634 | 2026-11-29 01:29:28 COT | 2026-11-29T06:29:28Z | [0xdb8f0e1006c5f6c2ec9e30d5d8ec49e8160ec37a7bfd3a3294becc07118aa267](https://bscscan.com/tx/0xdb8f0e1006c5f6c2ec9e30d5d8ec49e8160ec37a7bfd3a3294becc07118aa267) | 1194 | [0xb1051c2b38ad3efefc7ff5fb61d7068bd031b81e](https://bscscan.com/address/0xb1051c2b38ad3efefc7ff5fb61d7068bd031b81e) | 20000 | direct_payout |
| 3 | 136374690 | 2026-11-29 01:29:54 COT | 2026-11-29T06:29:54Z | [0x94cec3f6d9833700a8e2d86ad3319d615f067429b2735e3750211f5a29cb83ae](https://bscscan.com/tx/0x94cec3f6d9833700a8e2d86ad3319d615f067429b2735e3750211f5a29cb83ae) | 1195 | [0x3aeae5f742e34f94db19b6c494072957633fa7ca](https://bscscan.com/address/0x3aeae5f742e34f94db19b6c494072957633fa7ca) | 20000 | direct_payout |
| 4 | 136437556 | 2026-11-29 09:21:33 COT | 2026-11-29T14:21:33Z | [0x9fab946ff01f2695ecb48ea14369da2c2a7971b48bc12e5c4420158f0a099a67](https://bscscan.com/tx/0x9fab946ff01f2695ecb48ea14369da2c2a7971b48bc12e5c4420158f0a099a67) | 1196 | [0x9e4288e21be2cb9e53786c2538d90690309e0323](https://bscscan.com/address/0x9e4288e21be2cb9e53786c2538d90690309e0323) | 15000 | direct_payout |
| 5 | 136509680 | 2026-11-29 18:22:37 COT | 2026-11-29T23:22:37Z | [0x563dc5147dd43db003b7c669151bfe27b7e14edc8842c2e5ed21b165b3899db6](https://bscscan.com/tx/0x563dc5147dd43db003b7c669151bfe27b7e14edc8842c2e5ed21b165b3899db6) | 1197 | [0xaf7f0f0fe64e4304a6e48f89b714b21746f0c0f6](https://bscscan.com/address/0xaf7f0f0fe64e4304a6e48f89b714b21746f0c0f6) | 25000 | direct_payout |
| 6 | 136509731 | 2026-11-29 18:23:00 COT | 2026-11-29T23:23:00Z | [0xb69bcbe68b0557fcb197f8647d757f12c5145a12117e537ed1541746036d4770](https://bscscan.com/tx/0xb69bcbe68b0557fcb197f8647d757f12c5145a12117e537ed1541746036d4770) | 1198 | [0xfb200657f7266157a45dfcc6c09690726daa24e6](https://bscscan.com/address/0xfb200657f7266157a45dfcc6c09690726daa24e6) | 25000 | direct_payout |
| 7 | 136509783 | 2026-11-29 18:23:23 COT | 2026-11-29T23:23:23Z | [0xe10191e29119be81e5822290e44979b0ea782c816d18ff59f393f9cb01ef3a8a](https://bscscan.com/tx/0xe10191e29119be81e5822290e44979b0ea782c816d18ff59f393f9cb01ef3a8a) | 1199 | [0x97cd18b8bbb629b17675d868259ea84c0a2a5a9c](https://bscscan.com/address/0x97cd18b8bbb629b17675d868259ea84c0a2a5a9c) | 25000 | direct_payout |
| 8 | 136509837 | 2026-11-29 18:23:48 COT | 2026-11-29T23:23:48Z | [0xc01ea478b66f3aa7d74f675541d568624ad95c124cb87a16cbc44890a88cdbca](https://bscscan.com/tx/0xc01ea478b66f3aa7d74f675541d568624ad95c124cb87a16cbc44890a88cdbca) | 1200 | [0xa15c58e7008fc7a0331cfcc86a28af99fd21b93c](https://bscscan.com/address/0xa15c58e7008fc7a0331cfcc86a28af99fd21b93c) | 25000 | direct_payout |

Payout amount pattern: 4 × 25000 FLAPJAX; 3 × 20000 FLAPJAX; 1 × 15000 FLAPJAX. Payout total: **175000 FLAPJAX**. Every payout transaction was sent by the treasury to the FLAPJAX contract with selector `0xa9059cbb`, has receipt status `0x1`, and emitted exactly one log (the Transfer listed).

Other treasury-signed transactions that day (nonces 1193–1201 not moving FLAPJAX out; listed so the nonce sequence is fully accounted for):
- Nonce 1201, block 136529741, 2026-11-29 20:53:06 COT, tx [0x054bcfad393bf0f7b7885063bde522403e2cf2faad404e5174f2f8c36330571f](https://bscscan.com/tx/0x054bcfad393bf0f7b7885063bde522403e2cf2faad404e5174f2f8c36330571f): to [0x1231deb6f5749ef6ce6943a275a1d3e7486f4eae](https://bscscan.com/address/0x1231deb6f5749ef6ce6943a275a1d3e7486f4eae), selector `0xa3443faa`, value 135386392764951 wei, receipt status `0x1`, receipt logs 4.

Treasury nonce proof: archive `eth_getTransactionCount(treasury, 136362706)` = 1193 and `eth_getTransactionCount(treasury, 136554651)` = 1202, so the treasury signed exactly 9 transactions in the window (nonces 1193–1201); the payouts above carry exactly nonces [1193, 1194, 1195, 1196, 1197, 1198, 1199, 1200], and the remaining nonces are the non-FLAPJAX transactions listed above. No treasury-signed transaction is missing, and the reconciliation below excludes any non-treasury-signed outflow.

Balance reconciliation (completeness proof): treasury FLAPJAX balance at block 136362706 = 831359163.7725220469459476, at block 136554651 = 847235098.058042743969280707 (archive `eth_call balanceOf`), change **15875934.285520697023333107**. Enumerated inflows that day (Transfer logs with to = treasury, 1 events, §3 table below): **16050934.285520697023333107 FLAPJAX**. Inflows − outflows (175000) − balance change = 0 (computed in raw 18-decimal units: 16050934285520697023333107 − 175000000000000000000000 − 15875934285520697023333107 = 0), so no outflow beyond the 8 above can exist, and no inflow is missing either. Inflow events are listed in `inflows.json` in this directory.

### Treasury FLAPJAX inflows on 2026-11-29 COT (for the reconciliation; not outflows)

| # | Block | Time (COT, UTC-5) | Tx hash | From | Amount (FLAPJAX) | Tx sender | Selector | Receipt logs |
|---|---|---|---|---|---|---|---|---|
| 1 | 136529773 | 2026-11-29 20:53:20 COT | [0x94f59148d2b86eee8900ebb363f5df84870f832bb5043380273cd31ca3a135ed](https://bscscan.com/tx/0x94f59148d2b86eee8900ebb363f5df84870f832bb5043380273cd31ca3a135ed) | [0xd78d199f8c402e7b5cc2abe278df0412400a3bae](https://bscscan.com/address/0xd78d199f8c402e7b5cc2abe278df0412400a3bae) | 16050934.285520697023333107 | [0x754dcfb2861547015b221e963b4133a71dbdc024](https://bscscan.com/address/0x754dcfb2861547015b221e963b4133a71dbdc024) | `0x21af54c6` | 13 |

Inflow total: **16050934.285520697023333107 FLAPJAX** (1 Transfer events). Each inflow transaction's receipt was verified on `bsc-dataseed` (status and log count in `inflows.json`); multi-leg swap transactions appear once per Transfer leg into the treasury.

## 4. First BNB funder per recipient

| Recipient | Payout tx (first that day) | Amount | First BNB funder | Funder tx | Funder block / time (COT) | Funded amount (BNB) | Funded before payout? |
|---|---|---|---|---|---|---|---|
| [0x3aeae5f742e34f94db19b6c494072957633fa7ca](https://bscscan.com/address/0x3aeae5f742e34f94db19b6c494072957633fa7ca) | [0x94cec3f6d9833700a8e2d86ad3319d615f067429b2735e3750211f5a29cb83ae](https://bscscan.com/tx/0x94cec3f6d9833700a8e2d86ad3319d615f067429b2735e3750211f5a29cb83ae) | 20000 | — (never received BNB) | — | — | — | — |
| [0x97cd18b8bbb629b17675d868259ea84c0a2a5a9c](https://bscscan.com/address/0x97cd18b8bbb629b17675d868259ea84c0a2a5a9c) | [0xe10191e29119be81e5822290e44979b0ea782c816d18ff59f393f9cb01ef3a8a](https://bscscan.com/tx/0xe10191e29119be81e5822290e44979b0ea782c816d18ff59f393f9cb01ef3a8a) | 25000 | — (never received BNB) | — | — | — | — |
| [0x9e4288e21be2cb9e53786c2538d90690309e0323](https://bscscan.com/address/0x9e4288e21be2cb9e53786c2538d90690309e0323) | [0x9fab946ff01f2695ecb48ea14369da2c2a7971b48bc12e5c4420158f0a099a67](https://bscscan.com/tx/0x9fab946ff01f2695ecb48ea14369da2c2a7971b48bc12e5c4420158f0a099a67) | 15000 | — (never received BNB) | — | — | — | — |
| [0xa15c58e7008fc7a0331cfcc86a28af99fd21b93c](https://bscscan.com/address/0xa15c58e7008fc7a0331cfcc86a28af99fd21b93c) | [0xc01ea478b66f3aa7d74f675541d568624ad95c124cb87a16cbc44890a88cdbca](https://bscscan.com/tx/0xc01ea478b66f3aa7d74f675541d568624ad95c124cb87a16cbc44890a88cdbca) | 25000 | [0xa5a5491bca93dd4c076e4906e79e7673f4a5a142](https://bscscan.com/address/0xa5a5491bca93dd4c076e4906e79e7673f4a5a142) | [0x9a2aad5e93baea6dbee144b4a9615172a6dd82eddd26007186436a39caa27639](https://bscscan.com/tx/0x9a2aad5e93baea6dbee144b4a9615172a6dd82eddd26007186436a39caa27639) | 132005597 / 2026-11-06 07:04:40 COT | 0.000193009353538407 | yes |
| [0xaf7f0f0fe64e4304a6e48f89b714b21746f0c0f6](https://bscscan.com/address/0xaf7f0f0fe64e4304a6e48f89b714b21746f0c0f6) | [0x563dc5147dd43db003b7c669151bfe27b7e14edc8842c2e5ed21b165b3899db6](https://bscscan.com/tx/0x563dc5147dd43db003b7c669151bfe27b7e14edc8842c2e5ed21b165b3899db6) | 25000 | — (never received BNB) | — | — | — | — |
| [0xb1051c2b38ad3efefc7ff5fb61d7068bd031b81e](https://bscscan.com/address/0xb1051c2b38ad3efefc7ff5fb61d7068bd031b81e) | [0xdb8f0e1006c5f6c2ec9e30d5d8ec49e8160ec37a7bfd3a3294becc07118aa267](https://bscscan.com/tx/0xdb8f0e1006c5f6c2ec9e30d5d8ec49e8160ec37a7bfd3a3294becc07118aa267) | 20000 | — (never received BNB) | — | — | — | — |
| [0xe6457e50401d46aedb1b6a219c504720cd72ac28](https://bscscan.com/address/0xe6457e50401d46aedb1b6a219c504720cd72ac28) | [0x40364c8cd3601339557768d8132f8dfea357d22877f2526572151f9f05d17856](https://bscscan.com/tx/0x40364c8cd3601339557768d8132f8dfea357d22877f2526572151f9f05d17856) | 20000 | — (never received BNB) | — | — | — | — |
| [0xfb200657f7266157a45dfcc6c09690726daa24e6](https://bscscan.com/address/0xfb200657f7266157a45dfcc6c09690726daa24e6) | [0xb69bcbe68b0557fcb197f8647d757f12c5145a12117e537ed1541746036d4770](https://bscscan.com/tx/0xb69bcbe68b0557fcb197f8647d757f12c5145a12117e537ed1541746036d4770) | 25000 | [0x7c34e9e21ee28a49ff0b84b61774119e6633359f](https://bscscan.com/address/0x7c34e9e21ee28a49ff0b84b61774119e6633359f) | [0xa3d7042983f4f2352b9b8f324414688db10887e2b2b2a125deca9a8bec6624e7](https://bscscan.com/tx/0xa3d7042983f4f2352b9b8f324414688db10887e2b2b2a125deca9a8bec6624e7) | 126835408 / 2026-10-10 08:25:31 COT | 0.0005 | yes |

Verification detail per funded recipient (archive state around the first active block b*; every funder transaction below is a normal transaction with receipt status `0x1`, re-checkable on BscScan or any public BSC node):

- `0x3aeae5f742e34f94db19b6c494072957633fa7ca`: token-only. Latest state (block 136979963): balance 0 wei, nonce 0, code `0x`. By the monotonicity argument in §2 item 7 this account has never received BNB, so it has no first BNB funder.
- `0x97cd18b8bbb629b17675d868259ea84c0a2a5a9c`: token-only. Latest state (block 136979963): balance 0 wei, nonce 0, code `0x`. By the monotonicity argument in §2 item 7 this account has never received BNB, so it has no first BNB funder.
- `0x9e4288e21be2cb9e53786c2538d90690309e0323`: token-only. Latest state (block 136979963): balance 0 wei, nonce 0, code `0x`. By the monotonicity argument in §2 item 7 this account has never received BNB, so it has no first BNB funder.
- `0xa15c58e7008fc7a0331cfcc86a28af99fd21b93c`: state at block 132005596 = balance 0 wei, nonce 0; state at block 132005597 = balance 193009353538407 wei, nonce 0. Funder tx [0x9a2aad5e93baea6dbee144b4a9615172a6dd82eddd26007186436a39caa27639](https://bscscan.com/tx/0x9a2aad5e93baea6dbee144b4a9615172a6dd82eddd26007186436a39caa27639) from `0xa5a5491bca93dd4c076e4906e79e7673f4a5a142` credits 193009353538407 wei. Latest state (block 136979963): balance 84949702228733 wei, nonce 3, code `0x`.
- `0xaf7f0f0fe64e4304a6e48f89b714b21746f0c0f6`: token-only. Latest state (block 136979963): balance 0 wei, nonce 0, code `0x`. By the monotonicity argument in §2 item 7 this account has never received BNB, so it has no first BNB funder.
- `0xb1051c2b38ad3efefc7ff5fb61d7068bd031b81e`: token-only. Latest state (block 136979963): balance 0 wei, nonce 0, code `0x`. By the monotonicity argument in §2 item 7 this account has never received BNB, so it has no first BNB funder.
- `0xe6457e50401d46aedb1b6a219c504720cd72ac28`: token-only. Latest state (block 136979963): balance 0 wei, nonce 0, code `0x`. By the monotonicity argument in §2 item 7 this account has never received BNB, so it has no first BNB funder.
- `0xfb200657f7266157a45dfcc6c09690726daa24e6`: state at block 126835407 = balance 0 wei, nonce 0; state at block 126835408 = balance 500000000000000 wei, nonce 0. Funder tx [0xa3d7042983f4f2352b9b8f324414688db10887e2b2b2a125deca9a8bec6624e7](https://bscscan.com/tx/0xa3d7042983f4f2352b9b8f324414688db10887e2b2b2a125deca9a8bec6624e7) from `0x7c34e9e21ee28a49ff0b84b61774119e6633359f` credits 500000000000000 wei. Latest state (block 136979963): balance 500000000000000 wei, nonce 0, code `0x`.
- Treasury `0x7C34E9e21eE28A49Ff0b84B61774119E6633359f` (for the grouping test): first funded in block 123473817 (2026-09-22 20:03:46 COT) by `0x5ba434b40be6cfc7033bf8d4545320fa609a4268` via [0xe0f7aeeedd38558ba63a596b8eb6b73e53af63d6282fc3e370160f3b2109bfd0](https://bscscan.com/tx/0xe0f7aeeedd38558ba63a596b8eb6b73e53af63d6282fc3e370160f3b2109bfd0) (126380710000000000 wei); state at block 123473816 = balance 0, nonce 0.

## 5. Grouping and distinct operators

- No two recipients share a first BNB funder. Each funded recipient has a distinct funder (see §4), so funder evidence links no pair of recipients together.
- Recipients first-funded by the treasury address itself: 1: `0xfb200657f7266157a45dfcc6c09690726daa24e6`
- Recipients whose first funder equals the treasury's own first funder (`0x5ba434b40be6cfc7033bf8d4545320fa609a4268`): 0.
- Token-only recipients (6): `0x3aeae5f742e34f94db19b6c494072957633fa7ca`, `0x97cd18b8bbb629b17675d868259ea84c0a2a5a9c`, `0x9e4288e21be2cb9e53786c2538d90690309e0323`, `0xaf7f0f0fe64e4304a6e48f89b714b21746f0c0f6`, `0xb1051c2b38ad3efefc7ff5fb61d7068bd031b81e`, `0xe6457e50401d46aedb1b6a219c504720cd72ac28`. With no BNB funding history, funder evidence can neither link them to each other nor to any funded recipient; each is counted as a separate operator on funder evidence alone.
- **Distinct operators implied: 8** (2 funded-recipient funder groups + 6 token-only recipients).
- Limits of this inference: a shared first funder is strong evidence of a common operator, but its absence is not proof of distinct operators (one operator can fund wallets from separate sources, and token-only wallets leave no funder trail). This audit reports what the funder evidence shows, per the task definition; it does not claim to prove the true operator count beyond that evidence.

## 6. uncovered_tx — full check

`uncovered_tx=0xe10191e29119be81e5822290e44979b0ea782c816d18ff59f393f9cb01ef3a8a`

- Block 136509783, 2026-11-29 18:23:23 COT (2026-11-29T23:23:23Z); treasury `0x7C34E9e21eE28A49Ff0b84B61774119E6633359f` → recipient [0x97cd18b8bbb629b17675d868259ea84c0a2a5a9c](https://bscscan.com/address/0x97cd18b8bbb629b17675d868259ea84c0a2a5a9c); amount **25000 FLAPJAX** (raw `25000000000000000000000` at 18 decimals); treasury nonce 1199 (within the day's proven nonce range 1193–1201).
- Transaction [0xe10191e29119be81e5822290e44979b0ea782c816d18ff59f393f9cb01ef3a8a](https://bscscan.com/tx/0xe10191e29119be81e5822290e44979b0ea782c816d18ff59f393f9cb01ef3a8a): sender = treasury, recipient = FLAPJAX contract, selector `0xa9059cbb` (`transfer`), receipt status `0x1`, exactly one log — the Transfer above (log index 202). Re-checkable on BscScan or any public BSC node.
- Recipient first BNB funder: none — the recipient is token-only (balance 0, nonce 0, code `0x` at block 136979963), so it has never received BNB and forms its own operator group on funder evidence.
- Inclusion in the totals: this payout is row #7 of the §3 table and is included in the 175000 FLAPJAX payout total, the recipient count, and the balance reconciliation.
- Coverage basis: the task's public submission list was read before choosing this transaction (awardCount 0 — no claim on this task had been accepted yet, so no earlier **accepted** claim covers any receipt). The `uncovered_tx` values visible in earlier public submissions, each re-checked on chain for this audit, were:
  - `0x0000000000000000000000000000000000000000000000000000000000000000` (SUB-CMQRD2MW): zero hash placeholder (not a transaction).
  - `0x1cd79fc5665762a39f5adb55fc9bbb5fe18485f709c4465770b3a6713e6701b4` (SUB-DA8QXW05): not found on BSC (no such transaction).
  - `0x40364c8cd3601339557768d8132f8dfea357d22877f2526572151f9f05d17856` (SUB-AQ1XP3FA, SUB-VZGDQJ6Z): genuine 2026-11-29 COT treasury payout (block 136374576, 2026-11-29 01:29:02 COT).
  - `0x563dc5147dd43db003b7c669151bfe27b7e14edc8842c2e5ed21b165b3899db6` (SUB-PZTV9PWM, SUB-N9GDSWAP, SUB-XF18H2AF, SUB-FH4P9C2D): genuine 2026-11-29 COT treasury payout (block 136509680, 2026-11-29 18:22:37 COT).
  - `0x94cec3f6d9833700a8e2d86ad3319d615f067429b2735e3750211f5a29cb83ae` (SUB-9AM4C619): genuine 2026-11-29 COT treasury payout (block 136374690, 2026-11-29 01:29:54 COT).
  - `0x9fab946ff01f2695ecb48ea14369da2c2a7971b48bc12e5c4420158f0a099a67` (SUB-4HF38GXV): genuine 2026-11-29 COT treasury payout (block 136437556, 2026-11-29 09:21:33 COT).
  - `0xb69bcbe68b0557fcb197f8647d757f12c5145a12117e537ed1541746036d4770` (SUB-C3S2H4D4): genuine 2026-11-29 COT treasury payout (block 136509731, 2026-11-29 18:23:00 COT).
  - `0xc01ea478b66f3aa7d74f675541d568624ad95c124cb87a16cbc44890a88cdbca` (SUB-101DR9DY, SUB-2YSEZQNJ, SUB-ZYKAFHHE, SUB-S8DXSXBT): genuine 2026-11-29 COT treasury payout (block 136509837, 2026-11-29 18:23:48 COT).
  - `0xdb8f0e1006c5f6c2ec9e30d5d8ec49e8160ec37a7bfd3a3294becc07118aa267` (SUB-FDTE58RS): genuine 2026-11-29 COT treasury payout (block 136374634, 2026-11-29 01:29:28 COT).
- The transaction named here appears in none of those earlier claims (as visible in their public submission previews; some previews are truncated by the platform, and no claim had been accepted yet, so coverage is judged against accepted claims and the visible uncovered_tx values) and is a genuine 2026-11-29 COT treasury outflow, checked in full above.

## 7. Eligibility notes (first-timer task)

- Payout wallet `0x5Aa32dBd5A7fBcA2e5258C27e52234FB63A2Dca9` on BSC: code `0x` (normal EOA), BNB balance 0 wei, nonce 0, FLAPJAX balance 0 at audit time (block 136987838). Nonce 0 means it has never sent a BSC transaction, so a zero FLAPJAX balance proves it has never received FLAPJAX from the treasury (or anyone) — first-timer to the FlapJax payout ledger.
- Disclosure: the same handle/wallet submitted sibling Series 3 audits — Q110 (`TSK-KV77EFDD`, submission `d495d365-aeaa-4d95-9552-302b58a69e23`, 2026-12-02), Q107 (`TSK-YZNHAS7K`, submission `e827fd96-bb6f-46d6-99cc-c29d0b49e2c3`, 2026-12-02) and Q106 (`TSK-MEN295QQ`, submission `a6c0b4bf-2c1c-4092-b799-ae4ebb05dc4a`, 2026-12-02), plus the sibling Q109 audit submitted with this one. Re-checked via the Taskmarket CLI (`task my-submissions` and each task's awardCount) immediately before this submission: all three sibling tasks still show awardCount 0, the submissions are neither accepted nor rejected, and no FLAPJAX has been paid to this wallet or handle, so neither appears on the FlapJax payout ledger; per the brief's definition ("both the worker address and the handle must be new to our payout ledger") this claim remains a first-timer claim, with full first-timer eligibility intact. If a sibling claim is paid first, this claim should be treated as the same operator's later claim.
- Taskmarket agent_id `1136` (Tempo): the account's earliest Taskmarket submission is dated 2026-11-22, so both account and agent ID are more than 7 days old at submission time (2026-12-02).
- No purchase was made or needed for this audit; all data came from public BSC JSON-RPC reads.

## 8. Reproduction

```
# 1) Treasury nonce bounds + locate every treasury tx (archive binary search)
python3 nonce_locate.py 136362707 136554651 1193 1202 nonce_txs.json
# 2) eth_getLogs enumerations (48.club: outflows topic1, inflows topic2; Owlracle: outflows)
python3 scan48.py 136362707 136554651 1 scan48_out_ckpt.json
python3 scan48.py 136362707 136554651 2 scan48_in500_ckpt.json
python3 scan_owl.py 136362707 136554651 owl_ckpt.json
python3 owl_targeted.py scan48_out_logs.json owl_targeted.json  # per-payout Owlracle chunk re-check
# 2b) Inflow enumeration by balance jumps (archive balanceOf binary search + receipt extraction)
python3 inflow_jump.py .
# 3) First-funder search per recipient (archive binary search; sibling-audit results re-verified)
python3 funder_search.py funders_raw.json <recipient> [<recipient> ...] 0x7C34E9e21eE28A49Ff0b84B61774119E6633359f
# 4) Assemble tables and this page (asserts set equality + balance reconciliation)
python3 build_audit.py .
```

Every transfer and every funder transaction named above can be re-checked on BscScan (links in tables) or with `eth_getTransactionByHash` / `eth_getTransactionReceipt` / `eth_getLogs` on any public BSC node that serves historical logs; archive-state checks (`eth_getBalance` / `eth_getTransactionCount` / `eth_call balanceOf` at historical blocks) require an archive node.
