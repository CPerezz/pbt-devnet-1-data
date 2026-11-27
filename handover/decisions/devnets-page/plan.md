# Devnets page — plan

Facts: `facts.md` (22, all accepted). Site conventions: `benchmarks/` (plain HTML + ES-module sections, `bench.js` helpers, `bench.css` tokens, hand-rolled SVG, data under `uploads/<page>/`, GitHub Pages from `main`). Data: the post-mortem catalog (`~/dev/pbt-devnet-1-watch/report/data/pbt-devnet-1.duckdb`, 67 views) and the article's `make_figures.py` queries, which already encode every number.

## Approach

One data export, one page kit, ten section modules, three registration points.

1. **Data** — `report/export_site.py` (in the catalog repo) queries the views and writes seven JSON files into `pbt-website/uploads/devnets/pbt-devnet-1/`. Deterministic (sorted keys, fixed rounding). Nothing on the site queries DuckDB.
2. **Kit** — `devnets/pbt-devnet-1/kit.js` adds to `bench.js` what the devnet needs: a data base URL, `num(text, file, view)` (link to the JSON, hover names file + catalog view), `term()` over the bench glossary plus devnet terms, a nine-day `dayControls(clock)` with a date readout, lane/heat-grid/tooltip helpers shared by the sections, node metadata (client, cap, colour, order). `bench.js` gets one additive change: `export const GLOSSARY`.
3. **Page** — `devnets/pbt-devnet-1/index.html` (own meta/OG block, one empty `<section>` per block) + `main.js` registry (loads `devnet.json`, builds the nine-day `Clock`, imports the ten modules in parallel, failure-isolated, `reveal()`).
4. **Index + home** — `devnets/index.html` card list; home nav link + third tile with a mini timeline in `home.js`.
5. **Gates** — `uploads/devnets/check.py` (files referenced exist, no local paths, byte-identical re-export when the catalog is reachable) and a browser smoke (sections rendered, every `.num` href resolves, no console errors, 1280 px and 390 px screenshots).

## The data files (`uploads/devnets/pbt-devnet-1/`)

| File | Contents | Views | Size target |
|---|---|---|---|
| `devnet.json` | window, fork (time, block, window close), chain end, nodes (host, client, cap, method(s), builds), hosts spec, EIP-7870 reference, stats strip (heights, comparisons, divergences, Mgas/s by era), load eras vs mainnet, hourly Mgas/s and tx/s | `a1_runs`, `l1_roots`/`roots`, `j1_workload`, `workload_*`, `p1_builds`, `n1_fork`, `hosts` | 60 KB |
| `timeline.json` | per node: phase spans (build + verify, replay) with start/end, two-trees span, one-tree span; failures (kind, ts, recovered_at); build deploys; XEN and fork times | `a2_phases`, `lifecycle`, `k1_failures`, `k2_recovery`, `p1_builds` | 30 KB |
| `methods.json` | per run: cap, method, phases (name, start_h, end_h), blocks replayed, t_core, t_total, peak mem build → replay, verification, OOM kills in run; projection per client (import hours vs snapshot age 0–40 d, self hours, breakeven) | `a1_runs`, `a2_phases`, `c1_run_resources`, `j2_projection`, `d2_replay` | 40 KB |
| `validating.json` | host × state: ms/MGas, ms/block, n (states: one tree, migrating, replaying, two trees, two trees + load, binary only on the fixed builds); hourly median newPayload per node (full blocks); replay rates per run (live, synthetic, minutes per mainnet day) | `c0_states`, `blocks_node`, `n2_postfork_cost`, `d4_replay_mainnet_minutes` | 120 KB |
| `cost.json` | host × state: cores busy, disk busy, IO wait, mem p95 (OOM minutes excluded); memory % of cap per node at 10-min peaks; OOM ticks; per 16 GiB run: peak datadir, written build/replay, released at fork | `g1_phase_resources`, `resources`, `c1_run_resources`, `f1_disk`, `n1_fork` | 250 KB |
| `fork.json` | per node 2-min medians −2 h → +6 h (null where down); first ten blocks per node (p50, max); disposal disk released; RSS 24 h before/after; ms per full block two trees + load → binary only | `blocks_node`, `n1_fork`, `n2_postfork_cost` | 60 KB |
| `network.json` | hourly: participation, nodes validating, finality distance, missed slots, VALID share per node; the pause (from/to, epochs, participation); failure ledger with fixes (kind, host, ts, recovery, fix label, link) | `h1_network_hourly`, `h2_node_hourly`, `h4_finality_network`, `k1_failures`, `k2_recovery`, FIXES list | 120 KB |

Total ≈ 0.7 MB. Every number the page shows comes from one of these files; `num()` carries the file and the view.

## Sections (`devnets/pbt-devnet-1/<id>.js`, in order)

Each module: `export default async (root, ctx)`; `secHead(title, explain)` → widget → stats strip → ≤ 3 sentences. `ctx = { data(file), base, clock, nodes, T0, T1, FORK, XEN }`.

| # | id | Widget (hand-rolled SVG) | Interaction | Stats strip / reading |
|---|---|---|---|---|
| 1 | `intro` | Hero: `pbt-devnet-1` + chips (TERMINATED 2026-10-30 14:11 UTC · 2026-10-22 → 10-30 · 9 nodes · 4 clients · 3 methods · 1 fork); flow diagram: mainnet state bloated to 3.55 B leaves → 9 nodes (3 geth, 2 Nethermind, 2 Besu, 2 erigon; import / self / dual) → one root at 24,551,102 | `countUp` on the big numbers, `scramble` on the root; agenda cards scroll to sections | one root at the fork · 34,391 comparisons · 0 divergences · 16 GiB caps · 2h41m self-conversion to head · 3.1–3.5× mainnet's gas |
| 2 | `timeline` | Nine lanes, 10-22 08:00 → 10-30 14:11; segments build+verify (solid), replay (hatched), two trees (thin), one tree (green); markers OOM / JVM OOM / SIGSEGV / stall / new build; XEN + fork lines | the nine-day Clock cursor (`dayControls`: ▶, scrubber, date readout, 1 s ≈ 3.3 h); hover on segments/markers | 6 migrations on 16 GiB + 3 on 32 · 2 dual commitments · fork crossed by 9/9; reading: two nodes migrated twice (import 10-22/23, self 10-27 under load) |
| 3 | `methods` | Phase bars in hours per run (same scale), 16 GiB default + "add 32 GiB" toggle; best-run matrix (3 × 2); breakeven chart with an age slider (0–40 d): import time-to-head per client vs the flat self line, breakeven marker per client | toggle, slider, hover per phase | tree verified 2h11m–3h31m (import) / 2h39m–4h57m (self); head 3h59m–6h03m / 2h41m–5h01m; blocks replayed 52–58 k vs 0.9–1.5 k; breakeven geth 1.2 d, Besu never, Nethermind ~33 d. Reading: what each method needs (package + anchor + week of replay vs the preimage file) |
| 4 | `validating` | Heat grid client × state (ms/MGas) with the ms/block ratio column; hourly processing timeline per client (4 panels, migration bands, XEN/fork lines); replay-rate bars with "a day of mainnet in N min" | hover cells / points / bars | migrating +6–40 % per MGas; two trees +24–46 % (erigon's baseline); after the fork geth 2.6–3.1×, Nethermind 0.7×, Besu 0.9–1.0×, erigon 0.9–1.2×; replay 6–33 blk/s → 4–19 min per mainnet day |
| 5 | `cost` | Machines-by-state grid (cores / disk busy / IO wait / mem p95) per node; memory-vs-cap lines per client following the Clock, OOM ticks, 64 GiB cap note; disk bars per 16 GiB run (peak datadir vs 2.3 TB / 4 TB; written build+replay; released) | Clock cursor with value readout; hover | 3–5 of 16 cores building, ~1 after; memory the only shortage and only on 16 GiB; peak datadir 1.35–1.71 TiB; 0.5–2.5 TiB written; 216–376 GiB back |
| 6 | `fork` | 2-min medians −2 h → +6 h per node (gaps = down), window-close marker at +19 min; first ten blocks per node (p50 / max); after-the-fork trio per node: disk released, RSS before → after, ms per block two trees + load → binary only (ratio coloured) | hover | all nine on one root, 100 % participation, 0 missed slots at the boundary; Nethermind 47–50 ms first blocks, geth 0.7–1.1 s; geth 2.6–3.1× (plainly: client work, not design) |
| 7 | `network` | Top: participation + nodes validating; middle: finality distance (red > 2) + missed slots; bottom: VALID share per node per hour; all on the Clock. Below: failure ledger table (kind dot, node, time, time to VALID, fix + PR link) | Clock; hover; ledger rows hover to the timeline marker | 4,497 of 59,200 slots missed, 99 % in hours with a node down (r 0.98), 59 with all nine up; no reorg beyond single sentries; finality paused once, 58 min, five nodes out. Ledger framing: plumbing, none a migration failure |
| 8 | `setup` | Host card (16 vCPU, 125.8 GiB, 2.31 TiB) and caps per node vs EIP-7870 bars; clients + builds chips per node; methods pipeline (three rows of chips + arrows); load table: three shapes vs mainnet (gas, txs, writes, creates per block) + sustained Mgas/s | hover on chips | 16 GiB ×5, 32 GiB ×4 vs 32/64 GB; 2.3 TB vs 4 TB; XEN 193 Mgas blocks, 2.3× mainnet's writes, every other block near-empty (EIP-1559 would not allow it); 7.7 / 8.7 / 7.2 Mgas/s |
| 9 | `conclusions` | Six takeaway cards (bold lead-in + the number); "before mainnet" list; "if you run a node" budget box (memory, disk, writes, time, CPU, six self-conversion steps) | — | per f15 |
| 10 | `provenance` | Chain diagram: central logs · Prometheus · xatu · RPC → catalog → the seven JSON files (chips linking to each, with the views behind them); "not in" list | hover names views | RPC and host snapshots end 10-27; erigon's own migration path not instrumented; roots sampled by our watch, not by the nodes |

Glossary (devnet terms added to the bench set): anchor block, preimages, BAL replay, check 1, check 2, self-conversion, two trees, binaryTrieTime, the window, disposal, participation, finality distance, XEN load, synthetic window, full block (≥ 50 Mgas).

## Steps

1. **Export script and data.** `report/export_site.py` → the seven files; a `--check` mode writes to a temp dir and diffs. Verify: files exist, sizes within target, spot-check 10 numbers against `articles/pbt-devnet-1-migration/figures/numbers.json` (same catalog, same numbers).
2. **Kit + skeleton.** `bench.js` (export `GLOSSARY`), `kit.js`, `main.js`, `index.html` with meta/OG, `devnets.css` (lanes, heat grid, slider, ledger, chips; tokens from `bench.css`). Verify: page loads with empty sections, no console errors.
3. **Idiom sections first: `intro`, `timeline`** (sets the lane/clock/tooltip idiom the others copy). Verify in the browser: clock plays, hover works, reduced motion static.
4. **Remaining eight sections**, delegated in one batch to subagents against the kit + data contracts (methods, validating | cost, fork | network, setup | conclusions, provenance); I integrate and review each visually against the idiom. Verify: every section renders its SVG; every `.num` resolves.
5. **Index + home + OG.** `devnets/index.html` card; home nav + tile + `home.js` mini timeline (nine lanes from `timeline.json`); `og.png` from a 1200×630 render of the hero. Verify: home grid at 1280 / 390 px.
6. **Gates.** `uploads/devnets/check.py`; browser smoke at 1280 and 390 px (screenshots for the review); fix overflow/tooltips.
7. **Deliver.** Branch `feat/devnets-pbt-devnet-1` off `origin/main`, PR, local preview (`python3 -m http.server`), Plannotator gate on the rendered page if wanted; vault write-back (`projects/pbt-devnet-1.md`, session log). Not merged.

## Risks / notes

- `bench.js` `DATA` is benchmarks-bound; the kit passes its own base — no change to the benchmarks page beyond the glossary export.
- The nine-day clock covers 714,660 s; `Clock`'s range step is 15 s (47 k steps) — fine; speed ≈ 12,000 s/s plays the devnet in a minute.
- Fork-day cost for geth-2 rests on ~400 blocks (last 3 h on #83); stated in the fork section as on the article.
- Data volume: memory at 10-min peaks (9 × 1.2 k points) and 2-min fork medians (9 × 240) keep `cost.json` + `fork.json` under 320 KB.
- No dataset repo link or name anywhere (f16); `check.py` greps for it and for local paths.
- Copy stays short: explain paragraph ≤ 2 sentences, reading ≤ 3; the numbers live in the widgets and strips.
