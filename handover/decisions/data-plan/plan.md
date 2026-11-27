# pbt-devnet-1: migration post-mortem — data and analysis plan

**Status:** draft for review, 2026-10-27 21:40 UTC. **Data window:** 2026-10-22 08:00 → 2026-10-31 09:00 UTC (the PBT fork plus 48 h).
**Network:** ethPandaOps `glamsterdam-pbt-1`: 9 nodes, chain id 1, anchor N = 24,453,558, fork at 10-29 09:00:00 UTC.
**Scope of this document:** which runs count, the phases of each method, every data source we have, what we drop, what we pull, how we analyse it, and the report we build. Nothing has been pulled yet.

---

## 0. Decisions I need from you

| # | Decision | My recommendation |
|---|---|---|
| D1 | The discard list in §5 | ACK as written |
| D2 | Where the dataset lives | dev box `stateless-bloatnet-benchmarks`, at `/data/pbt-devnet-1/`, with a copy of the DuckDB file on the Mac |
| D3 | Format | Parquet files per source plus one DuckDB catalog with views; the pull scripts are idempotent and chunked by host × hour |
| D4 | besu-2 run 1 (old build `39377a2`, 19 h 16 m to the head) | Keep it as an "old build" reference only, outside the main comparisons |
| D5 | erigon | Its own method ("online dual commitment") with its own section. It isn't ranked in time-to-migrate because it has no import step |
| D6 | BALs (needed for the mainnet comparison) | Fetch per-block summary counts for every block N+1 → fork + 48 h; keep the full JSON for 1 block in 100 |
| D7 | Timing | Pull the RPC-only data now, before the devnet is torn down. Pull everything else after 10-31 09:00 |
| D8 | Report format | A single HTML page with charts in our black style and client logos, plus vault pages. A notebook rebuilds every number |

---

## 1. Facts learned while mapping the data (some correct earlier assumptions)

- **The 9 machines have identical hardware.** All are DigitalOcean droplets with 16 vCPU, 125.8 GiB RAM and a 2.36 TB ext4 root disk (`/dev/vda1`).
  - What differs is the container memory cap: 16 GiB on geth-1, geth-3, nethermind-1, besu-1 and erigon-2; 32 GiB on geth-2, nethermind-2, besu-2 and erigon-1.
  - Besu's heap also differs: `-Xmx8g` on besu-1, `-Xmx24g` on besu-2.
  - So every "hardware" comparison is really a memory-cap comparison.
- **The devnet chain is not plain mainnet.** RPC samples by block range:

  | Blocks | Date | Gas limit | Gas used | Txs | Miner / BAL |
  |---|---|---|---|---|---|
  | ≤ 24,300,000 | 01-23 | 60 M | — | 116 | mainnet-like |
  | 24,400,000 – 24,452,000 | — | up to 10¹² | 0 – 900 M | — | miner `0x0…`; synthetic state bloat |
  | 24,453,000 – 24,453,549 | — | — | 29.7 M | 900 | — |
  | N+1 → CL genesis (~50 k blocks, 12 s apart, timestamps from 02-06) | — | 200 M | 100.5 M | 942 | test-key miner `0x7e5f…`; each BAL touches 88 accounts and writes ~5.5 k slots |
  | 24,504,100 (live, after 10-22 09:00) | 10-22 | — | — | — | BAL: 188 accounts, 175 slot writes |
  | XEN load blocks (from 10-26 11:10) | — | — | ~190 M | 900–1,130 | Nethermind counts ~3.4 k SSTOREs per block |

  - Mainnet today writes ~990 storage slots per block (xatu, blocks 26.27 M).
  - The state at N has 3.55 B leaves; our mainnet benchmark state has 3.02 B (≈ +18 %).
- **The central data is complete where our watch had gaps** (eight Mac sleep gaps, ≈ 29 h).
  - EL container logs exist for all 9 hosts from 10-22 08:09, with no empty hour. Retention is 365 days.
  - Prometheus scraped every 30 s and has data from ≤ 10-21.
  - Everything the watch missed is there, e.g. geth's `Writing tree nodes` progress and nethermind-1's 10-27 self-import while the Mac slept.
- **Neither geth nor Nethermind exports a metric or log line for its BAL-replay progress.** The only record is `debug_migrationProgress`, which our watch sampled once a minute. Besu logs every 128-block roll.

---

## 2. Task 1: which runs count

**Rules**
- Per node and method, take the latest run that reached the head.
- Drop attempts that died and restarted from scratch.
- Keep runs that completed despite crashes they resumed from, but flag them.
- A node that used two methods (nethermind-1, besu-1) contributes both, each over its own window only.

### 2.1 Valid runs

T_core runs from the migration start marker to "tree verified and committed". T_total runs from the migration start to binary `synced` at the head. T_wait is deploy → migration start (operational time: restores, chain sync, anchor finality).

| Node | Cap | Method | Build(s) | Analysis window | T_wait | T_core | Replay | T_total | Flags |
|---|---|---|---|---|---|---|---|---|---|
| geth-1 | 16 | snapshot import | `84a12eff9` → `91b1f422` (10-27 12:58) | 10-22 09:38:42 → end | 5 s | 2 h 15 m 15 s | 52,096 blk in 3 h 48 m (3.8 blk/s) | 6 h 03 m 32 s | OOM 10-27 04:52 at steady state (resumed) |
| geth-2 | 32 | snapshot import | same (`91b1f422` from 12:53) | 10-22 10:32:27 → end | <1 s | 2 h 20 m 15 s | 51,906 blk in 2 h 01 m (7.1 blk/s) | 4 h 21 m 52 s | clean |
| geth-3 | 16 | self-convert, P = 24,503,830 | same (`91b1f422` from 12:56) | 10-22 09:51:24 → end | 6 m 06 s | 2 h 39 m 21 s | 1,114 blk in 3 m 12 s | 2 h 42 m 33 s | clean |
| nethermind-1 | 16 | snapshot import | `713979e7` | 10-23 11:55:49 → 10-27 00:29:26 | 15 s | 2 h 11 m 17 s | 57,541 blk in ≈ 1 h 49 m | ≈ 4 h 00 m | **28 OOM kills during the replay** (each resumed); 1 OOM under load 10-26 11:29 |
| nethermind-1 | 16 | self-convert, P = 24,534,182 | `3f29bb53` → `f609f2fd` (10-27 10:17) | 10-27 00:29:26 → end | 26 s | 4 h 57 m 39 s | ≈ 1.5 k blk; end TBD (≤ 06:44) | ≈ 5 h 0x m (TBD) | clean |
| nethermind-2 | 32 | snapshot import | `f4e29519` | 10-22 10:21:06 → end | 11 s | 3 h 42 m 24 s | ≈ 57 m (end ≈ 15:01, from the watch's poll) | ≈ 4 h 40 m | clean |
| besu-1 | 16 (Xmx 8 g) | snapshot import (run 3) | `76a88a11` | 10-23 07:44:31 → 10-27 02:36 | 28 m 28 s | 3 h 31 m 25 s | 57,133 blk in 2 h 30 m (6.3 blk/s) | 6 h 01 m 56 s | operator restart 12:38 added a 2 s roll pause |
| besu-1 | 16 (Xmx 8 g) | self-convert, P = 24,535,469 | `cc564258` | 10-27 02:36:03 → end | 2 h 31 m 25 s (why: TBD) | 2 h 39 m 05 s | 880 blk in 1 m 21 s | 2 h 41 m 15 s | clean |
| besu-2 | 32 (Xmx 24 g) | snapshot import (rerun) | `cd2e2279` | 10-23 13:20:22 → end | 37 m 54 s | 3 h 03 m 07 s | 58,362 blk in 1 h 56 m (8.4 blk/s) | 4 h 59 m 23 s | 2 s roll pause |
| besu-2 *(reference)* | 32 | snapshot import (run 1) | `39377a2` | 10-22 ~10:14 → 10-23 11:49 | — | 3 h 16 m 04 s | ≈ 16 h at ~1 blk/s | ≈ 19 h 16 m | old build, unbatched catch-up |
| erigon-1 | 32 | online dual commitment (`hex+bin`) | `9ac7b462` → `d65d13be` → `7a8c3af1` → `fb9da7fd` | 10-25 06:26 → end | — | n/a | n/a | time to a ready shadow: TBD | — |
| erigon-2 | 16 | online dual commitment | `9ac7b462` → `7a8c3af1` → `fb9da7fd` | 10-25 07:47 → end | — | n/a | n/a | TBD | two earlier shadow attempts stopped |

### 2.2 Dropped attempts

These keep a ledger row only (start, end, cause, phase reached, peak memory):
- **nethermind-1**, attempts 1–9 on `f4e29519`, 10-22 ~10:00 → 10-23 10:54. Nine OOM kills; each import restarted from scratch.
- **besu-1** run 1 on `39377a2`. Import done; the replay ran ~1 blk/s; operator-stopped at 20:27.
- **besu-1** run 2 on `76a88a11`. Two JVM heap OOMs, one of which restarted the import from scratch; operator-stopped mid catch-up at 05:34.
- **erigon-2** shadow attempts A and B, on 10-23 and 10-24. The shadow stopped and the node was starved of BALs.
- **erigon ×2** before PBT, on 10-22: invalid blocks, MDBX SIGSEGVs, a node stuck answering SYNCING.

### 2.3 Failure ledger

| Node | Cgroup OOM kills | JVM heap OOM | Restarted from scratch | Resumed after a crash | Operator stops / redeploys | Builds used |
|---|---|---|---|---|---|---|
| geth-1 | 1 | — | 0 | 1 | 1 | 2 |
| geth-2 | 0 | — | 0 | 0 | 1 | 2 |
| geth-3 | 0 | — | 0 | 0 | 1 | 2 |
| nethermind-1 | **38** (9 import, 28 replay, 1 load) | — | 9 | 29 | 3 | 4 |
| nethermind-2 | 0 | — | 0 | 0 | 1 | 1 |
| besu-1 | 1 | 2 | 1 (+2 operator restarts from a restored datadir) | 2 | 5 | 3 |
| besu-2 | 0 | 0 | 0 | 0 | 1 | 2 |
| erigon-1 | 0 | — | n/a | — | many same-args restarts; 1 SIGSEGV | 9 |
| erigon-2 | 0 | — | n/a | — | many; 2 SIGSEGV; shadow stopped twice | 9 |

Notes on the ledger:
- erigon built invalid blocks before PBT: 8 of 61 in the first hour (erigon-1 3, erigon-2 5), then 4 more on `b4a42b6b`.
- One gap to resolve from the logs: nethermind-1 crashed at 17:42 on 10-22, while its disk was at 3 % free, but no OOM kill was counted then.

---

## 3. Task 2: phases and timestamps

### 3.1 One phase taxonomy for all clients

| Phase | Meaning | geth import | geth self-convert | Nethermind import | Nethermind self-import | Besu import | Besu self-convert |
|---|---|---|---|---|---|---|---|
| U0 wait | deploy → start (anchor finalized / following the head / persisted state ≥ anchor) | `waiting for its anchor` | `waiting for a complete state` | — | — | `waiting for snapshot anchor` | `waiting to follow the head` |
| U1 keys | preimages; self-convert also gets keys from BALs N+1..P | `Verifying preimage file` → `Verified preimage file` | inside the scan | `PBT verify preimages N%` | BAL-key spool (silent) | `step 1/3 reading the preimages` | `preimages from the BALs of … blocks` |
| U2 leaves | stream and check the snapshot / scan own flat state | `Verifying snapshot` → `Verified snapshot consistency` (check 1) | `Converting state` | `PBT import (Account|Code|Storage)` | `PBT self import scan N%` | `step 2/3 checking the PBT root` → `internal PBT consistency OK` | `reading the flat database`, `keys created after` |
| U3 build/write | build the tree and write its nodes | `Writing tree nodes` → `Wrote tree nodes` | `Building/Built the binary tree`, then `Writing tree nodes` | → `PBT rebuild complete` | `PBT import` → `PBT rebuild complete` | `PBT column loaded` | `building the PBT N%` |
| U4 code | verify code | `Verifying code` → `Verified code against its hashes` | same | `(Code)` bar | — | inside step 2 | `codes of N contracts` |
| U5 check 2 | re-derive the MPT root and compare with the header | `Re-deriving merkle state` → `Verified consensus anchoring` | same, against P's root | `PBT verify MPT N%` → `PBT verified …` | **absent** | `step 3/3` → `consensus anchoring OK` | **none in its stage list (to confirm)** |
| U6 commit | read back and commit | `Verified the written state` → `Import complete` | → `Conversion complete` | `Imported the PBT migration anchor` | `Imported the PBT state at P` | `bootstrapped from snapshot` | `self-conversion done` → `bootstrapped from self-conversion` |
| U7 replay | anchor → head | no log; `debug_migrationProgress` cursor | same | no log; RPC cursor | same | `rolled to block` every 128 blocks → `caught up with the head` | same |
| U8 synced | following at the head until the fork | RPC `synced` | | | | | |
| U9 fork | first PBT block, MPT disposal, steady PBT-only state | `Disposing of the merkle state`, … | | | | | |

**erigon** has no U1–U6. Its binary domain is built fresh with the datadir (`hex+bin` needs a new datadir) or offline with `convert-pbt` / `attach-pbt`. Its phases are:
- E1: shadow enabled, catching up;
- E2: shadow at the head and serving `debug_shadowStateRoot`;
- E3: shadow stopped (failure);
- U9: the fork.

Which way the 10-25 shadows were built is still to resolve from the logs.

### 3.2 Phase timestamps already known

All times UTC; durations in parentheses.

| Run | U0 | U1 | U2 | U3 | U4 | U5 | U6 | U7 replay |
|---|---|---|---|---|---|---|---|---|
| geth-1 import (10-22) | 09:38:42 → 09:38:47 | → 09:48:13 (9 m 26 s) | → 10:27:07 (38 m 54 s) | → ~11:03:11 (≈ 36 m) | → 11:07:10 (3 m 59 s) | → 11:47:58 (40 m 46 s) | → 11:54:02 (6 m 04 s) | → 15:42:20 |
| geth-2 import (10-22) | 10:32:27 | → 10:42:48 (10 m 20 s) | → 11:21:33 (38 m 38 s) | → 12:01:22 (≈ 40 m) | → 12:05:16 | → 12:46:44 (41 m 26 s) | → 12:52:42 (5 m 58 s) | → 14:54:19 |
| geth-3 self (10-22) | 09:51:24 → 09:57:30 | (in scan) | scan → 10:27:27 (29 m 57 s) | build → 11:08:44 (41 m 14 s), write → 11:45:57 | → 11:49:38 (3 m 41 s) | → 12:30:59 (41 m 18 s) | → 12:36:51 (5 m 53 s) | → 12:40:04 |
| nethermind-2 import (10-22) | 10:21:06 | 10:21:17 → TBD | TBD | → 13:18:44 | (in U2) | 13:18:48 → 14:03:41 (44 m 53 s) | 14:03:41 | → ≈ 15:01 |
| nethermind-1 import (10-23) | 11:55:49 | TBD | 11:56:05 → | → 14:07:19 | (in U2) | **TBD: complete came only 2 s after rebuild** | 14:07:21 | → 15:56 (28 OOMs) |
| nethermind-1 self (10-27) | 00:29:26 → 00:29:52 | silent | scan from 00:36 | → 05:27:29 | — | — | 05:27:31 | 05:28:57 → ≤ 06:44 (TBD) |
| besu-1 import run 3 (10-23) | 07:44:31 → 08:12:59 | TBD | → 10:53:14 (check 1) | — | — | → 11:44:08 | 11:44:24 | 11:44:41 → 14:14:55 |
| besu-2 rerun (10-23) | 13:20:22 → 13:58:16 | 13:59 → ~14:24 (+24 m unlogged) | 14:48:40 → 16:16:09 | — | — | (+21 m unlogged) 16:37:28 → 17:01:13 | 17:01:23 | 17:01:31 → 18:57:39 |
| besu-1 self (10-27) | 02:36:03 → 05:07:36 | 9 m 33 s | 33 m 43 s + 1 m 37 s | 1 h 45 m 47 s | 8 m 23 s | — | 07:46:58 | 07:47:22 → 07:48:43 |

Everything marked TBD comes from the central EL logs (S1) in step P1. That includes geth's unlogged node-write ends, Nethermind's preimage and check-2 boundaries, and Besu's unlogged gaps.

---

## 4. Task 3.1: data available

| ID | Source (all through `panda` unless noted) | What it holds | Coverage / volume | Notes |
|---|---|---|---|---|
| **S1** | ClickHouse `external.otel_logs` | Every container's stdout per host: `execution`, `beacon`, `validator`, sidecars, ad-hoc operator containers (restores, builds, profiling) | 10-22 08:09 → now; TTL 365 d. EL: 79 M lines / 15 GB raw. CL beacon ≈ 41 M lines per host | Key: `ResourceAttributes['host.name']`, `['container.name']`. All migration milestones are there, including those the watch missed |
| **S2** | ClickHouse `glamsterdam-pbt-1` (xatu raw) | `execution_engine_new_payload` (330 k rows, every block × 9 nodes: `duration_ms`, `status`, `gas_used`, `tx_count`, via the rpc-snooper); `beacon_api_eth_v1_events_block`/`head`/`head_v2`/`block_gossip` (≈ 107 k each); `finalized_checkpoint` (3.6 k); `chain_reorg` (135); `beacon_api_slot` (275 k); `eth_v2_beacon_block` (12 k); ePBS payload events; plus gossip tables (attestation 7 M, payload attestation 7.5 M, data columns 1.4 M, …) | 10-22 09:00 → now | The `canonical_*` tables are empty for this devnet, so there are no BALs or diffs here |
| **S3** | Prometheus `devnets` with `network="glamsterdam-pbt-1"` | Jobs: **execution** (client metrics: geth 938 names, Nethermind 415, Besu 206, erigon 500); **node** (node_exporter: CPU, memory, PSI cpu/io/memory, disk IO per device, filesystem, vmstat incl. `oom_kill`/`pgmajfault`); **cadvisor** (container CPU, memory rss/cache/working set/usage/failcnt, fs reads/writes, network, OOM events, limits); **exporter** (`eth_docker_*` per-container memory incl. anon/file/dirty, page faults, CPU throttling, block IO; **datadir size** `eth_docker_volume_usage_bytes`, a `du` every 30 min; `eth_exe_*` head gas/txs/size and sync); **consensus_node** (Lighthouse, ~700 names); **prometheus** (self) | 30 s scrape, ≤ 10-21 → now | Same series as each host's own Prometheus, without its 2-day retention |
| **S4** | `panda ethnode exec-rpc glamsterdam-pbt-1 <instance>` (live) | `eth_getBlockByNumber` for any block, including pre-genesis history; Nethermind `eth_getBlockAccessList` (nethermind-2 keeps BALs from N+1: pruning cutoff 0; nethermind-1's cutoff is 24,082,816); geth `debug_*` | Until the devnet is torn down | The only source for BAL contents and pre-genesis block stats |
| **S5** | Dora (`dora.glamsterdam-pbt-1`) | Slots, epochs, participation | — | Spot checks only; S2/S3 cover this |
| **S6** | Our watch (local) | 1-minute samples (`debug_migrationProgress` phase and cursor per node, memory, CPU, IO PSI, disk free, sampled shadow roots); 1,139 events; notes; charts | 10-22 10:07 → 10-31; ~29 h of gaps | The only replay-cursor record for geth and Nethermind, and the only root-agreement samples |
| **S7** | Hosts over read-only ssh | `docker inspect` (args, image digests, start times, restart counts), host `oom_kill` counter | live | Kernel logs aren't readable |
| **S8** | Baselines | xatu mainnet `default.canonical_execution_*` (blocks, transactions, storage/balance/nonce diffs, contracts; ~990 slot writes per block at 26.27 M); our PBT mainnet benchmark results `~/dev/pbt-bench-export/round2…10` (import times, memory and disk on the bench box, state 3.02 B leaves); benchmarkoor (not needed) | — | For "devnet vs mainnet" |
| **S9** | Provenance | Client commits and PR messages, ethpandaops image tags, the inventory API, project timeline and notes | — | — |

---

## 5. Task 3.2: data we drop (needs your ACK)

| # | Dropped | Why | What we keep from it |
|---|---|---|---|
| X1 | Lighthouse metrics (`job=consensus_node`, ~96 k series) | CL internals, no migration signal | head slot, sync distance, EL-online/engine-error counters, block import delay |
| X2 | Beacon and validator logs (~370 M lines) | CL chatter | Lines about the execution engine (`el_offline`, upcheck errors, `Failed to update execution head`, payload build failures) and missed proposals |
| X3 | Xatu gossip tables: attestation, payload attestation, data column sidecar, contribution, proposer preferences, payload bids, `get_blobs` | CL/ePBS gossip, unrelated | — |
| X4 | EL log noise: `Submitted transaction`, `Served eth_sendRawTransaction`, Nethermind JSON-RPC errors from spamoor (`already known`, `nonce too high`, `header not found`), `Looking for peers`, `Announced transaction size mismatch`, p2p chatter | 86 % of EL lines (13.3 GB) are spamoor tx submissions | Counts per hour, as a load indicator |
| X5 | Sidecar container logs (nginx-proxy*, cert_issuer, dns_server, vector, xatu-sentry, snooper, cadvisor, inventory web, node_exporter, prometheus) | Infrastructure | **Keep** the ad-hoc operator containers: they record restores, builds and profiling |
| X6 | Prometheus families: `job=prometheus`, `scrape_*`; geth blobpool/p2p/discover/witness/filtermaps/per-method RPC/hashdb/miner prefetch; Nethermind JSON-RPC/shutter/frames/prewarm/precompile/snap; Besu executors/network/peers/rpc/txpool detail; erigon p2p/shutter/caplin/pool/witness/discover/aggregate; node_exporter netstat/sockstat/nf/timex/entropy/cooling/arp/softnet/schedstat | Unrelated to the migration | Peer count, txpool size, RPC request rate |
| X7 | Fine-grained metrics of dropped attempts (§2.2) | Not analysed per phase | One ledger row each, plus peak memory and the phase reached |
| X8 | erigon's pre-PBT trouble (invalid blocks, SIGSEGVs, 10-22 → 10-25) in detail | Pre-PBT client bugs, already in Findings | Ledger rows and counts |
| X9 | Raw mainnet diffs and traces | Only per-block aggregates are needed | Per-block counts |
| X10 | Our captured logs (`data/logs`) | S1 supersedes them | Kept only as provenance |

---

## 6. Task 5: what we collect, and why

| ID | Dataset | From | Grain / window | Why (analyses in §8) | Size |
|---|---|---|---|---|---|
| C1 | **Run and phase ledger** | S1 markers + §2/§3 | one row per run × phase: start, end, duration, counts (leaves, nodes, blocks) | Backbone for A, B, C, D, K | small |
| C2 | **EL logs minus X4** | S1 | every line, 9 hosts, full window | Phase boundaries, progress lines with rates (geth `progress=`/`eta=`, Nethermind % bars with r/s, Besu step %), errors, restarts | ≈ 11 M lines, 1.7 GB raw (~0.3 GB parquet) |
| C3 | **Per-block processing per node** | S2 `execution_engine_new_payload` + C2 per-block lines (geth `Imported new potential chain segment` mgas/elapsed/triediffs/triedirty; Nethermind `Processed … ms` + `Block … MGas | txs | sload | sstore | create`; Besu `Imported #`; erigon) | every block × node | Block latency by phase, MGas/s, the live node's load during migration, cache state | ~1.2 M rows |
| C4 | **Replay progress** | S6 cursors; Besu `rolled to block`; S3/S1 where usable | ~1 min / 128 blocks | Replay throughput (blocks/s, Mgas/s, slots/s) and its decay | small |
| C5 | **Container resources** | S3 cadvisor + `eth_docker_*` | 30 s | Memory tightness, CPU, IO, page faults, OOM events | ~0.5 GB |
| C6 | **Host resources** | S3 node | 30 s | PSI cpu/io/memory, disk util/latency/queue, free space, `oom_kill`, major faults | ~0.6 GB |
| C7 | **Client internals** | S3 execution: geth `system_memory_*`/`system_cpu_*`/`system_disk_*`, `chain_*` timers, `pathdb_*`, `eth_db_chaindata_*` (compaction debt, write delays), `state_*` sizes, `pbt_import_pace/yield_*`, `eth_db_state_pbtancient_size`; Nethermind `nethermind_pbt_*`, `nethermind_db_*{Pbt,Flat,Code}`, node-record buffer, snapshot memory, `dotnet_*`, `jemalloc_*`, block processing time; Besu `jvm_memory_*` pools, `jvm_gc_*`, **`besu_bal_*`** (accounts/slots per BAL), `besu_block_processing_*`; erigon `commitment_*` (shadow folds, round duration, keys, branch IO), `domain_*`, `exec_*`, `db_*`, `chain_tip_mgas_per_sec` | 30 s | Explains what the memory and disk are made of; per-client throughput internals | ~0.8 GB |
| C8 | **Disk footprint** | S3 `eth_docker_volume_usage_bytes` (30 min), `node_filesystem_avail_bytes` (30 s), client DB sizes | 30 s / 30 min | Disk growth per phase, scratch peaks, PBT store size, days-to-full | small |
| C9 | **Network health** | S2 (blocks per slot → missed slots and proposer node; head; finality; reorgs with depth), S3 `eth_con_*`, the kept CL log lines | per slot | Consensus impact of migration events: missed slots, participation, finality lag, `el_offline` | ~0.3 M rows |
| C10 | **Correctness** | S6 root samples and agreement events; anchor roots at N and each P; roots at the last MPT block and the first PBT blocks after the fork | per sample | Agreement timeline, verification coverage, how the fork went | small |
| C11 | **Chain workload** (RPC, **pull now**) | S4: `eth_getBlockByNumber` for blocks N+1 → CL genesis (~50 k; later blocks come from S2); `eth_getBlockAccessList` **summaries for every block** N+1 → fork + 48 h (accounts, slot writes, slot reads, code/balance/nonce changes), full JSON for 1 in 100; one sample every 1,000 blocks over 24.30 M → 24.45 M to show how the state at N was built | per block | Devnet vs mainnet, replay work per block, workload by phase | ~100 k rows + ~1–2 GB of JSON |
| C12 | **Mainnet baseline** | S8 xatu mainnet: per-block gas, tx count, storage-slot writes, new slots (`from_value = 0`), account writes, contract creations for (a) the last 7 days (~50 k blocks) and (b) a window at 24.2 M (before the bloat); plus our benchmark rounds | per block | Load comparison and projections to mainnet | ~100 k rows |
| C13 | **Config and provenance** | S7 `docker inspect` (args, image digest, memory limit, Xmx, start, restart count) at each build change; commit metadata; hardware (`node_dmi`, CPU count, MemTotal, disk sizes) | per container generation | Explains differences between runs | small |
| C14 | **Operator interventions** | S1 ad-hoc containers + notes | per event | Operability and reliability analysis | small |

---

## 7. Storage layout

- Location: `/data/pbt-devnet-1/` on the dev box (D2).
  - `raw/<source>/<host>/<date>.parquet`: S1 logs (C2), S2 tables, S3 series in long format (`ts, host, metric, labels, value`), S4 RPC results.
  - `derived/`: `runs`, `phases`, `blocks_node` (C3), `replay`, `resources_30s` (a wide table per host), `disk`, `network_slots`, `roots`, `workload_devnet`, `workload_mainnet`, `failures`, `interventions`.
  - `pbt-devnet-1.duckdb`: views over everything, plus `queries/*.sql`, one per chart.
  - `MANIFEST.json`: per file, its source query, row count, time bounds and checksum.
- Code lives in `~/dev/pbt-devnet-1-watch/report/`: `pull_*.py` (idempotent, chunked host × hour, resumable), `derive.py`, `charts/` (SVG/PNG in our style), `build_report.py`.
- **Validation:**
  - Every chunk's row count must equal the source's `count()` for the same filter.
  - No host × hour may be missing.
  - The Prometheus sample count per series must be ≥ 95 % of the expected (window / 30 s); gaps are listed.

---

## 8. Task 4: analysis

Each view lists its question, inputs, method and normalisation, charts, and caveats.

### A. Time to migrate (4.3)
- **Question:**
  - How long does each client and method take, phase by phase?
  - How long does it really take once failed attempts count ("effective" vs "best run")?
- **Inputs:** C1, C2, C4.
- **Method:**
  - Measure T_wait, T_core, T_replay and T_total per run, plus wall time from the first attempt to the first root agreement.
  - Show each phase's share of T_core.
  - Separate verification time (check 1 + check 2 + read-back) from construction time.
- **Charts:**
  - G1, a Gantt of every attempt on the 9 nodes;
  - G2, stacked phase bars per valid run;
  - G3, T_total vs memory cap.
- **Caveats:** runs differ in date and load (10-22 had no extra load; 10-27 ran under XEN), in build, and in state size at P (3.60 → 3.61 B leaves).

### B. Self-migration vs snapshot import (4.1)
- **Question:** what does each method cost and buy, per client and overall?
- **Within-host pairs** (the cleanest comparison):
  - nethermind-1, import (10-23) vs self (10-27);
  - besu-1, import run 3 (10-23) vs self (10-27).
- **Cross-host pair:** geth-1/geth-2 (import) vs geth-3 (self).
- **Metrics:**
  - T_core, normalised to leaves/s;
  - replay length (N vs P), which drives T_total;
  - peak and p95 memory as % of cap;
  - disk scratch peak and bytes read/written;
  - CPU and IO PSI;
  - block-processing slowdown during the migration (C3);
  - the inputs each method needs: snapshot + preimages vs preimages + BALs (N+1..P), with sizes;
  - verification coverage, from §3.1 U5. The self-converted root at P is never checked externally; only geth checks it against P's MPT root; Nethermind skips check 2.
- **Model:** T_total ≈ T_core + (blocks behind at start + T_core × block rate) / replay rate. Plot when self-convert wins as the anchor gets older.
- **Charts:** G18 small multiples per client (import vs self); G4 replay-length comparison.

### C. Client vs client (4.2)
- **Comparisons, same method and same cap:**
  - import on 16 GiB: geth-1 / nethermind-1 / besu-1;
  - import on 32 GiB: geth-2 / nethermind-2 / besu-2;
  - self-convert on 16 GiB: geth-3 / nethermind-1 / besu-1.
- **Metrics:** each A, B, D, E, F and K metric side by side.
- **Charts:** a matrix table with colour scales.
- **Maturity:** builds needed during the devnet (geth 2, Nethermind 4, Besu 4, erigon 9) and what each fixed.
- **erigon:** compared on steady-state cost and readiness, not on import.

### D. Throughput (4.4)
- **Import throughput:** preimages/s, leaves/s, nodes written/s, code/s, records/s during check 2, snapshot MB/s, from progress lines with timestamps.
- **Self-convert throughput:** accounts/s and slots/s scanned; the BAL-key spool rate.
- **Replay throughput:**
  - blocks/s, Mgas/s and BAL slot-writes/s (C11 joined with C4);
  - plotted over time and against blocks behind;
  - its decay explained by memory and IO (geth-1 dropped from 21 to 6 blk/s on 16 GiB; geth-2 ran 7.1 blk/s on 32 GiB).
- **Steady-state block processing:**
  - newPayload latency p50/p95/p99 per node and period (before migration, during import, during replay, synced before the load, synced under load);
  - MGas/s.
- **Charts:** G4 replay curves, G5 rate vs blocks behind, G12 latency violins, G13 MGas/s.

### E. How tight memory was
- **Per node:**
  - % of cap over time, with phases shaded;
  - time above 85 % and 95 %;
  - the minimum headroom per phase;
  - OOM markers;
  - `memory.events` max/failcnt.
- **Composition:**
  - geth: Go heap live / garbage / idle / profiler buckets vs caches outside Go;
  - Besu: JVM heap pools and GC vs native;
  - Nethermind: managed memory vs RocksDB index/filter, memtables and the node buffer;
  - erigon: its memory metrics.
- **Findings to anchor this view:**
  - geth's profiler-bucket leak (fixed by PR #78);
  - nethermind-1's 38 OOMs and the fixes that ended them;
  - besu-1's heap OOMs and GC death spiral;
  - the second tree's caches.
- **Charts:** G6 memory % of cap, G7 headroom CDF, G8 composition areas.

### F. Disk
- **Datadir size over time per node:** growth during import (scratch peak), after import, steady growth per day before vs under the XEN load, and growth after the fork (MPT disposal).
- **Headroom:** minimum free space and when it occurred (e.g. nethermind-2's low point on 10-22), and days-to-full at each phase's growth rate.
- **Write amplification:** bytes written per block, and per leaf during import.
- **PBT store size vs MPT size per client:** both trees are on disk until the fork.
- **Charts:** G9 disk free and datadir size, G10 disk IO.

### G. CPU and IO bottlenecks
- Per phase: CPU utilisation (out of 16 vCPU), IO PSI, disk util, latency and queue depth, memory PSI and major faults.
- Classify each phase per client as CPU-, IO- or memory-bound.
- **Chart:** G11, a phase × resource heatmap.

### H. Impact on the live node and on consensus
- Migration happens online, so measure how much the node's block processing slowed (C3) during each phase vs its own baseline.
- Count missed slots, `el_offline` windows and late blocks attributable to each node's migration events (restarts, OOMs, redeploys).
- Track participation and finality lag against those events, plus reorgs.
- **Charts:** G16 network health with events; per-node newPayload status timeline (SYNCING/ACCEPTED vs VALID).

### I. The cost of carrying two trees until the fork
- Steady state after migration vs before:
  - extra memory (geth's second path database caches; Nethermind's PBT DB with ~3.5 GiB of index/filter and memtables);
  - extra disk growth per day;
  - extra block latency.
- **Baselines:**
  - each node's own pre-migration minutes on 10-22 (short);
  - erigon `hex` vs `hex+bin` periods;
  - the post-fork PBT-only state.

### J. Devnet load vs mainnet (4.5)
- **Workload per block:** gas, txs, BAL accounts, slot writes, slot reads and new slots (state growth). Compare:
  - synthetic history N+1→genesis;
  - live blocks before the load;
  - XEN load blocks;
  - mainnet now (7 days) and mainnet at 24.2 M.
- **State size:** devnet at N/P vs mainnet (benchmark state 3.02 B leaves); how the state at N was built (the bloat blocks).
- **Projection to mainnet:**
  - replay work per mainnet block → expected replay rate and catch-up time per client;
  - the steady-state overhead at mainnet load;
  - devnet throughput (16 vCPU droplets) calibrated against our bench-box mainnet runs.
- **Charts:** G14 workload CDFs (devnet phases vs mainnet), G15 state-size bars.

### K. Reliability and operability
- Failures per client and method.
- Restart semantics: what resumes vs what restarts from scratch (geth journals and re-anchor; Nethermind `import reused` vs wipe; Besu resume from base; self-imports can't resume).
- Time to recover after a crash.
- Operator interventions (restores, recreations, flag changes).
- Configuration footguns: `--pbt.import.force`, consumed artifacts, `-Xmx`, roll pause, `--memorylimit`.
- The monitoring gaps we hit.

### L. Correctness and verification coverage
- Root-agreement timeline (G17, a nodes × time heatmap): first agreement per node, the number of comparisons, zero divergences.
- What each method verifies, cryptographically and by agreement, in a table.
- The anchor roots at N and each P.
- What happened at the fork.

### M. The XEN load phase
- Before vs after 10-26 11:10: block time, gas, memory, disk growth, follower lag, latency per client.

### N. Fork activation and MPT disposal (after 10-29 09:00)
- Processing time of the first PBT blocks per client.
- When the MPT disposal ran, and the disk and memory it released.
- Errors or invalid blocks.
- The 48 h of PBT-only steady state vs the dual-tree period.

### O. Memory-cap sensitivity
- 16 vs 32 GiB within each client: geth-1 vs geth-2; nethermind-1 vs nethermind-2 (different builds, flagged); besu-1 vs besu-2 (Xmx 8 vs 24).
- Measure the effect on T_core, replay rate and failures.

### P. Build evolution
- For each build: what it changed and the measured effect. Examples:
  - Besu `39377a2` → `76a88a11`: batched catch-up, ~1 → 8.5 blk/s;
  - Nethermind `f4e29519` → `713979e7`: OOMs during import gone;
  - `3f29bb53`: self-import;
  - `f609f2fd`: memory;
  - geth `91b1f422`: profiler buckets;
  - erigon: the builds that fixed the shadow.

---

## 9. The report

**Format:** a single HTML page, generated. Every number comes from `pbt-devnet-1.duckdb`. The charts are 940×372 with a black theme and client logos.

1. **Executive summary.** A one-page table per client and method: T_total, T_core, replay rate, peak memory % of cap, minimum disk headroom, failures, agreement. Then 5–7 findings and recommendations for mainnet.
2. **Setup.**
   - Diagram D1: how the devnet's chain was built (mainnet → bloat → synthetic window → live → load → fork).
   - Hardware and config table.
   - Clients, builds and methods table.
   - Diagram D2: the three methods (snapshot import, self-convert, online dual commitment) as data flows.
3. **Methodology.** Sources (diagram D4, the data pipeline), the run-selection rules, the phase taxonomy (diagram D3, a phase map per client), definitions, normalisations and caveats.
4. **Runs and reliability.** G1 Gantt, the failure ledger, effective vs best-run time (K, O, P).
5. **Time to migrate.** G2 and G3, phase shares, verification share (A).
6. **Throughput.** G4, G5, G12, G13 (D).
7. **Resources.** Memory (G6, G7, G8: E), disk (G9, G10: F), CPU/IO bottlenecks (G11: G).
8. **Self-migration vs snapshot import** (B, G18).
9. **Client vs client** (C, matrix), including an erigon section.
10. **Devnet load vs mainnet, and projections** (J, G14, G15).
11. **Network health, the second tree's cost, correctness, the fork** (H, I, L, M, N: G16, G17, G19).
12. **Findings and recommendations.**
    - Bugs found and their fixes: the geth profiler-bucket leak; Nethermind's import OOMs and memory; Besu's catch-up batching and heap; erigon's shadow stop and invalid blocks.
    - Config advice: memory caps, `--memorylimit`, `-Xmx`.
    - Spec implications for EIP-8347: verifying self-converted roots, the anchor age vs replay cost trade-off.
    - A mainnet-readiness checklist.
- **Appendices:** data dictionary, SQL/PromQL per chart, one page per node, the full timeline, glossary.

**Charts:**
- G1 Gantt of attempts;
- G2 phase bars;
- G3 T_total vs cap;
- G4 replay curves;
- G5 rate vs blocks behind;
- G6 memory % of cap;
- G7 headroom CDF;
- G8 memory composition;
- G9 disk free / datadir;
- G10 disk IO;
- G11 bottleneck heatmap;
- G12 latency violins;
- G13 MGas/s;
- G14 workload CDFs;
- G15 state size;
- G16 network health;
- G17 root-agreement heatmap;
- G18 import-vs-self small multiples;
- G19 fork-activation latency.

**Diagrams:** D1 chain composition, D2 the three methods, D3 the phase map per client, D4 the data pipeline.

---

## 10. Execution steps

Each step has a verification.

| Step | When | Work | Verify |
|---|---|---|---|
| P0 | now, after your ACK | Pull C11 (blocks + BAL summaries over RPC) and C13 (`docker inspect` snapshot) before any teardown | Block count = range length; BAL counts present for every block; spot-check 5 BALs against `besu_bal_*` |
| P1 | now | Fill every TBD in §2/§3 from S1 markers; resolve how erigon built its shadow; resolve nethermind-1's 17:42 crash, the end of nethermind-1's self replay, and besu-1's 2.5 h wait | Each timestamp cites a log line |
| P2 | after 10-31 09:00 | Pull S1 (C2, the kept CL lines, ad-hoc containers), S2 (C3, C9), S3 (C5–C8) over the full window | MANIFEST counts match the sources; gap list |
| P3 | P2 + 1 d | `derive.py`: ledger, per-block, replay curves, resource rollups | Totals reconcile, e.g. blocks replayed = head − anchor |
| P4 | P3 + 1–2 d | Analyses A–P, charts | Every chart's numbers re-derived from SQL |
| P5 | P4 + 1 d | Report draft, then your review, then vault (project page, a new wiki page `pbt-devnet-1-migration-results`) | — |

## 11. Risks and open questions

- **Teardown:** S4 (RPC) disappears with the devnet, so C11 is pulled first.
- **Replay cursors for geth and Nethermind exist only in our samples,** which have gaps. nethermind-1's 10-27 replay can only be bounded (05:28 → ≤ 06:44) unless the logs show more.
- **Confounders:** runs on different days (the load), different builds, P growing over time, and one network shared by all nodes. Normalise and flag rather than over-interpret.
- **Weak overhead baseline:** only ~40 min on 10-22 before any migration. erigon's `hex` periods and the post-fork period help.
- **Clocks:** log timestamps come from each node; Prometheus, xatu and the watch from other clocks. Align on block numbers where possible.
- **Counter resets** at restarts (e.g. erigon's folds): use `increase()` and reset-aware deltas.
- **Open:** is besu-1 run 1 also wanted as an old-build reference (like besu-2 run 1)? Is the dev box choice (D2) right?
