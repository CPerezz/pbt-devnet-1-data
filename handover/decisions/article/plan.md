# pbt-devnet-1 article — plan (round 1 of 3: skeleton + figure list)

Facts: `facts.md` (23, f07/f14 amended). Source of every number: the final catalog `~/dev/pbt-devnet-1-watch/report/data/pbt-devnet-1.duckdb` (10-22 08:00 → 10-30 22:00, 64 views). Output: `~/dev/articles/pbt-devnet-1-migration/` (`pbt-devnet-1-migration.md`, `make_figures.py`, `figures/`), site via `build_site.py`.

**Three gated rounds.** This document is round 1. Round 2 = every figure and diagram generated, reviewed as a captions-only page. Round 3 = the writeup. Nothing is published.

## Thesis, in the reader's order

Done → under a load mainnet cannot produce → on half the hardware → in an afternoon (self-conversion) → with the chain never noticing → with the failures being plumbing, fixed during the devnet → here is what a node needs.

## Skeleton (≈2,500 words; budget per section)

| # | Section (H2) | Argument it carries | Figures | Words |
|---|---|---|---|---|
| 0 | Title + standfirst | "Migrating Ethereum's state live, in an afternoon, on half the recommended hardware". Standfirst: 16 GiB caps vs EIP-7870's 32/64 GB; 2 h 41 m to the head by self-conversion; one root on nine nodes at the fork, 34,391 comparisons, 0 divergences. | F1 (hero) | 80 |
| 1 | What happened | Nine nodes, four clients, three methods, nine days, one fork. The lifecycle every node went through, with measured durations: build 2–5 h → verify 40–50 min → replay minutes–4 h → two trees 1–7 days → fork → window 19 min → disposal. | D1, F2 | 230 |
| 2 | A load mainnet cannot produce | Three eras vs mainnet on four axes; 3–3.5× mainnet's gas every hour; XEN's 193-Mgas blocks back-to-back, impossible under EIP-1559's base fee; the synthetic replay window at 6.6× mainnet's writes. spamoor named as the generator. | F3, F4 | 200 |
| 3 | Half the recommended hardware | Caps vs EIP-7870; measured peak datadir vs 4 TB; the anticipated numbers in text (see "Baseline" below) and the fact that self-conversion was never benchmarked before. | F5 | 200 |
| 4 | Two ways to build the tree | Import (snapshot + preimages, verify against block N, replay a week) vs self-conversion (own flat state at P, verify, replay minutes). erigon's dual commitment outside both. | D2 | 120 |
| 5 | Snapshot import | Best 16 GiB import per client: phases, where the time goes, replay as the tax (52–58 k blocks), verification coverage. Closes with the likely consequence of the results: the import path is probably going away in favour of self-conversion only — no snapshot to produce, distribute, verify or consume, no anchor to wait on, less to specify and operate. | F6 | 170 |
| 6 | Self-conversion | Best 16 GiB self-conversion per client: 2 h 41 m geth and Besu, 5 h 01 m Nethermind (scan 2.3× slower than its import stream); replay of 880–1,479 blocks in minutes; what each client verifies. **My read** (opinion): not just the default path but likely the only one worth keeping — simpler for the spec, the clients and the operators. | F7 | 180 |
| 7 | Best run, per client and method | The 3 × 2 matrix on 16 GiB: tree verified in, head in, blocks replayed, peak memory share, verification (check 1 / check 2 / head agreement), OOM kills during the run. | F8 | 120 |
| 8 | Performance while migrating, and the replay | Block processing per MGas by state (one tree / migrating / replaying / two trees / under load / binary only); BAL-replay throughput per client and era, "a day of mainnet catches up in N minutes"; import vs self by snapshot age. | F9, F10, F11 | 260 |
| 9 | Two trees at the head | The fixed slice: erigon's +46 % per MGas single→dual baseline; geth/Nethermind/Besu two-tree cost before and under the load; the memory slice (Nethermind 3 GiB of RocksDB index, geth ~1 GiB). | F12 | 120 |
| 10 | The fork | All nine on one root at 24,551,102, 100 % participation, 0 missed slots at the boundary; first post-fork blocks per client; window closed at +19 min; disposal: geth −354–376 GiB, Besu −216–222, Nethermind −7–9, erigon −2–3; memory 24 h after; **plainly**: binary-only block cost per client — Nethermind/Besu/erigon as fast or faster, geth 3× slower today (client work, not design). | F13, F14 | 260 |
| 11 | What broke, and what we fixed | Framing per f13 (first time at scale, under a load beyond mainnet, none a migration failure: no wrong root, no lost state, every replay resumed). Per class with fix and recovery time: geth fork-day OOM (per-access DB read + 256 MiB cgo buffer + in-kv journal → #80/#81) and the unrecoverable datadir (#79, #82, #83, #85; geth-2 recovered **through BAL replay**, 1 h 17 m from start to head); Nethermind replay OOMs (28 on 10-23, every one resumed, replay still 1 h 49 m; memory-budget build `f609f2fd`); Besu heap OOM in backward sync and the batched BAL catch-up (`76a88a11`: replay 16 h → 2 h); geth profiler leak (#78); erigon SIGSEGVs (new builds 10-22) and the 10-29 builder issue (new build 10-30), one line. Post-fix: geth-1/3 at head within 30 s of a restart, geth-2 attesting, nine on one root to the end. | F15 | 320 |
| 12 | What a node needs: RAM and disk | RAM per client and phase, OOM intervals excluded; composition; **16 GiB worked on every client, 32 GB is comfortable, the goal is to guarantee 16** (observability took part of it: #78). Disk: peak datadir (self 1.39/1.63/1.76 TiB; import 1.6–2.1 incl. the 163 GB package), bytes written 1.5–2.4 TiB per migration, disposal gives back 360/220/9/3 GiB. | F16, F17, F18, F19 | 260 |
| 13 | The network never noticed | Missed slots track non-validating nodes (r 0.98); finality continued every day, incl. 7/9 validating after the fork and 6/9 on 10-22 evening (worst finality distance 7 epochs, non-migration causes); reorg depth 1 except sentry artifacts; 1,876 heights / 34,391 comparisons / 0 divergences. | F20 | 170 |
| 14 | What I take from it · Before mainnet · If you run a node | Takeaways (5 bullets, one of them: self-conversion only, drop the import path). Before mainnet: check 2 on every client; dispose only after a persisted post-fork state; geth's block cost; Nethermind's disk reclaim. Operator box as F21 (self-conversion steps only). Thanks to ethPandaOps and the client teams. | F21 | 200 |

Total ≈ 2,890 budgeted → written to 2,200–2,800 (f04). No dataset link (f19).

## Baseline for "anticipated" (section 3, text only; f07)

Verified in the vault today:
- EIP-7870: 32 GB full node / 64 GB attester, 4 TB NVMe. Devnet: 16 GiB caps on five nodes, 32 on four; 2.3 TB disks; peak datadir ≤ 1.76 TiB for self-conversion.
- geth, before the speed-up rounds (projects/pbt-convert-speedup, 2026-10-12): a full offline conversion projected at **≈ 17 h** with 4 workers; the import measured at **2 h 43 m** on the bench box. Measured on the devnet: self-conversion **2 h 39 m build / 2 h 41 m to the head** on a 16 GiB node that kept validating 100-Mgas blocks.
- Honest nuance to keep: by 10-17 the bench box (`stateless-bloatnet-benchmarks`, idle, 8 pinned cores / 32 GB) imported a mainnet-sized state in **1 h 19–1 h 27 m**; the devnet's 16 GiB geth import took 2 h 15 m of build while validating under 3× load. So the time argument is "an idle benchmark box vs a 16 GiB validating node: 1.7× — not the 10× a smaller machine would suggest", and the hardware argument carries the headline. erigon's offline `convert-pbt` at ~109 h on mainnet is the other anchor.
- Self-conversion was never benchmarked before the devnet (true: rounds 1–5 benchmarked convert/import offline and the online import).

## Figures (21 data figures + 2 diagrams), all from `make_figures.py`

Every figure: CRT theme, full caption with the reading, numbers written to `figures/numbers.json`. "rework" = existing function kept, data extended to the final window and the fork; "new" = new function.

| ID | File | Shows | Data | Status |
|---|---|---|---|---|
| F1 | f1-scoreboard | Hero. One row per best 16 GiB run (geth-1 import, geth-3 self, nethermind-1 import, nethermind-1 self, besu-1 import, besu-1 self) + erigon-1/2 (dual): method, tree verified in, head in, peak anon % (build → replay), root checks, fork crossed ✓, disk released. | a1_runs, a2_phases, e1_memory, roots, n1_fork | rework f1 |
| D1 | d1-lifecycle | Diagram: build → verify → replay → two trees → fork → window → disposal, with the measured ranges under each step and where each client's verification sits. | a2_phases, n1_fork | new |
| F2 | f2-timeline | Per-node timeline 10-22 → 10-30 14:11: build (solid), replay (hatched), two trees (line), deaths (red), the fork, window close, disposal, binary-only tail. | runs, lifecycle, failures, n1_fork | rework f2 |
| F3 | f3-load-vs-mainnet | Three eras vs mainnet: gas, txs, storage writes, contract creates per block; XEN full vs empty blocks. | j1_workload, workload_mainnet | rework f4 |
| F4 | f4-throughput | Gas/s and tx/s per hour vs mainnet, through the fork; XEN and fork lines. | workload_devnet, workload_mainnet | rework f5 |
| F5 | f5-hardware | EIP-7870 vs the devnet: memory caps, disk size **and measured peak datadir per client**, CPU. | hosts, f1_disk, resources | rework f6 |
| D2 | d2-two-methods | Diagram: import vs self-conversion as data flows (refresh of old F3: snapshot 163 GB + preimages → verify → write → replay 52–58 k; own flat state at P → build → verify → replay 880–1,479). | — | refresh f3 |
| F6 | f6-import-phases | Best 16 GiB import per client: hours by phase (U1–U6) + replay tail; verification highlighted. | a2_phases, a1_runs | new (from f7) |
| F7 | f7-self-phases | Best 16 GiB self-conversion per client, same scale as F6. | a2_phases, a1_runs | new (from f7) |
| F8 | f8-best-run-matrix | 3 × 2 table-figure: tree verified in, head in, blocks replayed, peak anon %, verification coverage, OOM kills during the run, build (commit). | a1_runs, e1_memory, k1_failures, p1_builds | new |
| F9 | f9-processing-by-state | Median newPayload ms/MGas on full blocks per client and state: one tree (erigon), migrating, replaying, two trees, two trees under load, **binary only (post-fork)**. | d1_latency, blocks_node, c0_states | rework f13 |
| F10 | f10-replay-rate | BAL-replay throughput per client and era (blocks/s, storage writes/s) + "a day of mainnet in N minutes" (scaled by mainnet's 833 writes/block). | d2_replay, d3_replay_by_era, workload_mainnet | new |
| F11 | f11-import-vs-self | Measured 16 GiB runs (top) and modelled time-to-head on mainnet vs snapshot age (bottom), per client. | a1_runs, j2_projection | rework f8 |
| F12 | f12-processing-timeline | Hourly median newPayload on full blocks per client through the fork; migration bands, XEN line, fork line. | blocks_node | rework f14 |
| F13 | f13-fork-crossing | 2-minute medians −2 h → +6 h around binaryTrieTime per node (gap-aware) + inset: first 10 post-fork blocks median/max per client. | blocks_node, n1_fork | new (from report G19) |
| F14 | f14-after-the-fork | Per client: disk released by the disposal; RSS 24 h before vs 24 h after; binary-only vs MPT block cost (pre/post medians). | n1_fork, blocks_node | new |
| F15 | f15-failures | Failure ledger: per client, each kind (OOM kill, JVM OOM, SIGSEGV, crash loop, replay stall) on the week's timeline, recovery time as bar length, fix annotated (PR / build). | k2_recovery, failures, lifecycle | new |
| F16 | f16-machines-by-period | Per node and period (building, replaying, two trees, under load, binary only): busy cores, disk busy %, IO wait %, p95 anon % (OOM intervals excluded). | g1_phase_resources, c1_run_resources | rework f9 |
| F17 | f17-memory-timeline | Anon % of cap, 10-min peaks, whole devnet through the fork, per client panel; OOM ticks; XEN and fork lines. | resources, failures | rework f10 |
| F18 | f18-memory-composition | What the memory is made of on one 16 GiB node per client (runtime-reported stacks vs anon). | internals, resources | keep f11 |
| F19 | f19-disk | Per client: peak datadir during the migration vs 2.3 TB host vs 4 TB EIP-7870; bytes written (build/replay); disk released at disposal. | f1_disk, n1_fork | rework f12 |
| F20 | f20-network | Missed slots/h attributed to non-validating nodes, participation, finality distance (network-wide, sentry artifacts removed) through the fork; VALID share per node. | h1_network_hourly, h2_node_hourly, h3_missed_attribution, network_events | rework f15 |
| F21 | f21-operator-box | Table-figure: RAM (16 worked / 32 comfortable), disk headroom per client, bytes written, hours per method, the self-conversion steps. | derived from the above | new |

Dropped from the old set: none of the old content is lost; old F3 → D2, old F9/F10/F11/F12 → F16–F19.

## Steps

1. **Catalog additions (report/, committed to the dataset repo):** `queries/n2_postfork_cost.sql` (binary-only vs MPT block cost per client, VALID, > 150 Mgas, 14 h windows), `queries/h4_finality_network.sql` (finality distance and reorg depth from the majority of healthy sentries, discarding a sentry whose own head lags), `queries/d4_replay_mainnet_minutes.sql` (replay rate scaled to mainnet writes). Verify: `catalog.py --check`; each view returns rows for all nine hosts.
2. **make_figures.py:** rework/new per the table; `figures/numbers.json` collects every quoted number (keyed by figure and label). Verify: `make_figures.py` exit 0, 23 SVGs, numbers.json present; eyeball every SVG.
3. **Round 2 gate:** `goals/pbt-devnet-1-article/figures-review.md` = the 23 figures with captions only → `plannotator annotate --gate`. Revise until approved.
4. **Writeup:** rewrite `pbt-devnet-1-migration.md` to the skeleton (title, standfirst, 14 sections, captions from round 2, "My read", takeaways, before-mainnet list, operator box; teams in text, individuals next to linked PRs; thanks to ethPandaOps; no dataset link). Verify with `goals/pbt-devnet-1-article/check.py`: word count 2,200–2,800; every `![](figures/…)` exists; headings in the agreed order; title string; no "pbt-devnet-1-data"; numbers quoted in the text ⊂ numbers.json (spot-check list).
5. **Round 3 gate:** `plannotator annotate pbt-devnet-1-migration.md --gate`.
6. **Derivatives:** `pbt-devnet-1-migration.ethresearch.md` (absolute figure URLs, same text), `x/thread.md` (8–10 posts from the takeaways), `build_site.py` → `index.html`; vault write-back (project page, results page pointers, session log). Not deployed, not posted.

## Risks and notes

- The time baseline is weaker than the hardware one (bench import 1 h 20 m idle vs 2 h 15 m on a validating 16 GiB node). Written honestly as above; the headline stays on hardware + self-conversion + the fork.
- Failure framing B ("none related to the migration itself") is Anon's call; the per-failure text keeps the facts (the fork-day OOM was in the follower's state-access path) so a reader of the PRs finds no contradiction.
- geth-2's binary-only cost rests on 365 blocks (its last 3 h); geth-1/3's 14 h are on the pre-fix build. Both stated.
- Nethermind's disk after disposal: "not reclaimed in the 29 h the chain kept running after the fork" — a measurement, not a claim about its design.
- Network metrics from xatu sentries contain local artifacts (a resyncing node reports a 575-deep "reorg", a stale finalized checkpoint); the new view takes the majority view.
- Word budget: figures carry the comparison; prose only where it argues. Captions are full sentences and count toward the words.
