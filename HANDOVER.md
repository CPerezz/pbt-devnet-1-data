# Handover: the pbt-devnet-1 data, and the article and page built on it

You are taking over the data behind two unpublished pieces of work, and the two pieces themselves. The data comes from
**pbt-devnet-1**, the ethPandaOps devnet `glamsterdam-pbt-1` (2026-10-22 → 10-30). On it, nine execution clients moved
their state from the Merkle-Patricia trie (MPT) to the binary tree of EIP-8347 / EIP-8297 while the chain kept running.
The two pieces:

- the article *Migrating Ethereum's state live, in an afternoon, on half the recommended hardware*, with an
  ethresear.ch version and an X thread draft: [CPerezz/articles#1](https://github.com/CPerezz/articles/pull/1);
- the PBT site's devnets page, *pbt-devnet-1 in numbers*: [CPerezz/pbt-website#8](https://github.com/CPerezz/pbt-website/pull/8).

Carlos (@CPerezz) built the dataset, the article and the page. He hands them to your user, who will keep improving and
changing them. Your first job is to rebuild the chain from the dataset's tables to every published number and picture,
and to prove that it reproduces what the two pull requests show. After that, make the changes your user asks for
without breaking that chain.

Read in this order: this file; `README.md` (every file, column and view of the dataset); then the record in
`handover/decisions/` for whatever you are about to change.

## 1. What exists, and where

| What | Where | State on 2026-11-27 |
|---|---|---|
| Dataset: raw pulls, derived tables, SQL views, the pipeline that built them | `CPerezz/pbt-devnet-1-data` (public since its creation on 2026-10-28), `main` @ `a30fae9` | final; data window 2026-10-22 08:00 → 10-30 22:00 UTC |
| This handover: report builders, the article's figure script, the X thread draft, decision records | the same repository, branch `handover` | this file |
| Article | `CPerezz/articles`, PR #1, branch `pbt-devnet-1-migration` @ `2766afd` | open; not merged, not posted |
| Devnets page | `CPerezz/pbt-website`, PR #8, branch `feat/devnets-pbt-devnet-1` @ `f515e3e` | open, mergeable; not deployed |
| Dev-box copy | `stateless-bloatnet-benchmarks:/data/pbt-devnet-1/` (Teleport) | mirror of the 10-27 pull, synced 10-28 and not refreshed after the final pull (not checked since): **not the final data, do not use it** |
| The devnet, its RPC endpoints and its hosts | — | gone since 2026-10-30 |

Branch `handover` is `main` plus what only existed on Carlos's laptop:
- `svgkit.py`, `logos.json`, `charts_timing.py`, `charts_resources.py`, `charts_network.py`, `diagrams.py`,
  `build_report.py`: the chart kit and the internal report (on `main` they are git-ignored);
- `handover/article/make_figures.py`: the script that draws every article figure (kept out of the public articles
  repository on purpose) and `handover/article/x-thread.md` (the X thread draft);
- `handover/decisions/`: what was decided and why: `data-plan/plan.md` (sources, run rules, what was dropped),
  `article/` and `devnets-page/` (the brief, the accepted facts, the interview answers, the plan; the article's
  figure review and acceptance check; the page's JSON data contract).

`main` is the dataset as Carlos meant to publish it. Keep the handover material on this branch, unless your user and
Carlos decide otherwise.

## 2. Set up

Three scripts hard-code their paths (`make_figures.py`, `export_site.py`, the site's `uploads/devnets/check.py`), so
use this layout:

```bash
mkdir -p ~/dev/pbt-devnet-1-watch && cd ~/dev/pbt-devnet-1-watch
git clone -b handover https://github.com/CPerezz/pbt-devnet-1-data.git report     # ~1.7 GB with its history
cd ~/dev
git clone -b pbt-devnet-1-migration https://github.com/CPerezz/articles.git
git clone -b feat/devnets-pbt-devnet-1 https://github.com/CPerezz/pbt-website.git
cp ~/dev/pbt-devnet-1-watch/report/handover/article/make_figures.py ~/dev/articles/pbt-devnet-1-migration/
cd ~/dev/pbt-devnet-1-watch/report
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python catalog.py         # rebuilds data/pbt-devnet-1.duckdb (views only); git then shows it modified:
                                    # commit it only when a view changed
```

You need Python ≥ 3.11 (built on 3.14 with duckdb 2.0, pyarrow 26, pandas 3.1) and `rsvg-convert` (librsvg) for the
PNGs. `panda` is needed only to fetch data again (section 3). All three repositories are public, so cloning needs no
access. To push to the dataset repository, accept Carlos's collaborator invitation; for the other two, a fork is enough.

Then prove that the chain reproduces what the pull requests show:

```bash
cd ~/dev/articles/pbt-devnet-1-migration
~/dev/pbt-devnet-1-watch/report/.venv/bin/python make_figures.py      # all 23 figures + figures/numbers.json
git status --short figures/                                           # no SVG and no numbers.json may change
python3 ~/dev/pbt-devnet-1-watch/report/handover/decisions/article/check.py      # the article's acceptance check
cd ~/dev/pbt-devnet-1-watch/report && .venv/bin/python export_site.py --check     # rewrites the page's JSON, checks 53 numbers
cd ~/dev/pbt-website && git status --short && python3 uploads/devnets/check.py  # nothing changed; the gate prints ok
```

`make_figures.py` imports `catalog`, `svgkit`, `charts_timing` and `charts_resources` from the report directory, which
is why the chart kit lives on this branch. PNGs depend on the renderer and on the fonts installed: the SVGs ask for IBM
Plex Mono with monospace fallbacks, and the committed PNGs were made where it was not installed. So PNGs may differ on
your machine; the SVGs and `numbers.json` are the contract. On 2026-11-27 this whole block ran clean from a fresh clone.

## 3. Where the data came from, and how to fetch it again

Every pull went through the `panda` CLI (ethPandaOps), version 0.39, with a local server. `common.py` has the three
calls:

```bash
panda clickhouse query-raw clickhouse-raw "<sql>"
panda -o json prometheus query-range devnets '<promql>' --start 2026-10-22T08:00:00Z --end … --step 30s
panda -o json ethnode exec-rpc glamsterdam-pbt-1 <instance> <method> '<json params>'
```

Set panda up with `panda init`, which starts a local server in Docker and logs in through ethPandaOps. Datasource
names may have changed since 0.39, so check them with `panda datasources`. If it lists nothing, or says a module is
"not enabled", the server's login has expired: run `panda auth login`.

| Data (raw dir) | Source | Pulled by | Fetch again? |
|---|---|---|---|
| Container logs (`logs/`) | ClickHouse `external.otel_logs` | `pull_logs.py` | Yes: the TTL was 365 days when we checked on 10-27, so until about 2027-10 |
| Beacon and engine events (`xatu/`) | ClickHouse database `glamsterdam-pbt-1` (xatu) | `pull_xatu.py` | Unknown: check before you rely on it |
| Metrics (`prom/`) | Prometheus datasource `devnets`, `network="glamsterdam-pbt-1"` | `pull_prom.py` | Unknown: check |
| Mainnet comparison (`mainnet/`) | ClickHouse `default.canonical_execution_*` | `pull_mainnet.py` | Yes |
| Headers and BALs (`rpc/`) | devnet RPC via `panda ethnode` | `pull_rpc.py` | **No**: the devnet is gone. The pull ended 10-27 |
| Host snapshots (`hosts/`) | read-only SSH to the hosts | `pull_hosts.py` | **No**: the hosts are gone. Snapshot of 10-27 |
| Our 1-minute monitor (`watch/`) | a monitor on Carlos's laptop | `pull_watch.py` | **No**: its source stays on Carlos's laptop; use this repository's copy |
| Mainnet migration benchmark (`bench/`) | our benchmark rounds on a separate box | `pull_bench.py` | **No**: its source stays on Carlos's laptop; use this repository's copy |

What panda still holds has not been checked since the final pull on 2026-10-30; on 11-27 Carlos's panda login had
expired. Before you depend on a fetch, check: take a raw file's `.meta.json`, turn its `sql` into a `count()` with the
same `WHERE`, run it through panda and compare with `rows`. Do this for the first and the last chunk of a source.

To fetch again:
- **One file.** Its `.meta.json` holds the exact SQL or PromQL and the window. Run it through the same panda call.
- **A whole source.** Run the pull with `WIN_END=2026-10-30T22:00:00Z`; without it the window ends at
  min(now, 2026-10-31 09:00) and differs from the published one. Then rebuild:
  `manifest.py` → `derive_logs.py` → `derive_ledger.py` → `derive_metrics.py` → `catalog.py`. The pulls skip files
  already on disk (logs and Prometheus re-fetch a chunk an earlier, shorter window cut short), so delete a file and its
  `.meta.json` to fetch it again.
- **Different filters** (a log line we dropped, a metric family we did not keep): edit `EL_NOISE` in `common.py`,
  `INFRA`/`CL_KEEP` in `pull_logs.py`, `COLUMNS` in `pull_xatu.py` or `KEEP` in `pull_prom.py`.

Traps in this data:
- Logs are keyed by `ResourceAttributes['network']`, `['host.name']` (= `lighthouse-<host>`) and `['container.name']`.
  In xatu, `meta_client_name` is `ethpandaops/devnets/glamsterdam-pbt-1-lighthouse-<host>`.
- xatu delivers numbers as strings: cast them. `beacon_api_slot` rejects `FINAL`.
- Mainnet `canonical_execution_*` tables hold exact duplicate rows in some block ranges. `pull_mainnet.py` counts
  distinct keys, but its `balance_diffs`, `nonce_diffs` and `slot_events` count `(tx, internal_index)`, and duplicate
  copies renumber `internal_index`, so those three columns can be inflated. Nothing downstream uses them.
- SQL that starts with a `--` comment needs `--` before the datasource argument.
- Every timestamp is UTC. In DuckDB, `SET TimeZone='UTC'` first.

## 4. What we kept, and what we left out

The full reasoning is in `handover/decisions/data-plan/plan.md` (§2 which runs count, §5 the discard list, §6 what was
collected). Carlos approved it on 2026-10-27. In short:

**Kept:**
- every EL log line except transaction spam and peer chatter, with hourly counts of the dropped lines as a load
  indicator;
- Lighthouse lines at CRIT/ERRO/WARN and lines about the execution engine;
- every line of the operators' ad-hoc containers (restores, image builds, profiling);
- the xatu engine and beacon event tables;
- Prometheus families that bear on the migration (host, container, client internals, Lighthouse head and finality);
- sampled headers and BALs; mainnet per-block workload;
- the monitor's samples and events; benchmark phases; host configuration.

**Left out, and why:**
- Lighthouse metrics and most beacon/validator logs: consensus-layer chatter with no migration signal.
- xatu gossip tables: unrelated.
- 86 % of EL lines (13.3 GB): spamoor's transaction submissions.
- Sidecar containers (nginx, vector, xatu-sentry…): infrastructure.
- Unrelated metric families: listed in plan §5 X6.
- Fine-grained metrics of dropped attempts: they keep one ledger row each.
- erigon's pre-PBT trouble in detail: it was a client bug before the migration.
- Raw mainnet diffs: per-block counts were enough.

**Changed during execution:**
- **BALs are a sample, not every block:** 1 in 100 of the synthetic window, 1 in 50 live, 1 in 20 under the load
  (1,540 summaries, 154 full). A synthetic-window BAL is about 1.9 MB, so every block would have meant ~130 GB.
  Per-era figures are sample means.
- **RPC data and host snapshots end on 10-27:** the devnet was gone at the final pull. Post-fork per-block figures
  come from xatu.

**Which runs count:** per node and method, the latest run that reached the head. Attempts that restarted from scratch
keep one row in the ledger (`runs.parquet` status `failed` or `superseded`). besu-2's first run, on an old build, is
kept only as a `reference`. erigon is its own method (online dual commitment), with no migration time.

**Not in the repository:**
- `data/raw/prom_hosts/`: 7.9 MB of fork-day OOM evidence (profiles, 1-second memory samples), on Carlos's laptop.
- The monitor's own raw files: they hold credentials that were never redacted. They must never be published.
- Earlier monitor charts, now superseded.
- Credentials found in the data (a Nethermind push-gateway URL with its token, a Seq API key, `user:pass@` in URLs)
  were replaced at ingestion by `common.redact()`.

## 5. How the numbers became pictures

```mermaid
flowchart LR
  P["panda: ClickHouse, Prometheus, ethnode"] --> PU["pull_*.py"] --> R["data/raw"]
  R --> DV["derive_*.py"] --> D["data/derived"]
  D --> C["catalog.py + queries/*.sql = pbt-devnet-1.duckdb"]
  C --> MF["make_figures.py"] --> A["articles: figures/*.svg, *.png, numbers.json"]
  C --> EX["export_site.py"] --> J["pbt-website: uploads/devnets/pbt-devnet-1/*.json"]
  J --> JS["devnets/pbt-devnet-1/*.js draw SVG in the browser"]
  A -.->|"numbers.json, checked by export_site"| EX
  C --> RB["charts_*.py + diagrams.py, then build_report.py"] --> H["pbt-devnet-1-report.html, internal"]
```

Every number on both pages comes out of the catalog through code. The text quotes only numbers that are in
`figures/numbers.json`; the article's `check.py` enforces a list of them. Some values are typed in, not queried. If the
data changes, re-derive these first:
- in both scripts: `VERIFY` (what each run verified, read from the clients' logs), `BIN_START` (when each geth ran a
  fixed build after the fork) and `FIXES` (which fix answered which failure, from the project log);
- in `make_figures.py`: `MAINNET` (mainnet's per-block means, from `workload_mainnet`);
- in `export_site.py`: `PAUSE` (the finality pause, read off `h4_finality_network`) and mainnet's 30.4 Mgas per 12 s.

**Article figures:** `make_figures.py`. It uses the CRT theme of `svgkit.py` (green on black, IBM Plex Mono, 940×372)
and writes each figure as an SVG and a 2× PNG through `rsvg-convert`. Each figure also records the numbers it quotes
into `numbers.json`. Run one figure with `make_figures.py f13`. Plan and figure list: `handover/decisions/article/plan.md`.
The views below are the ones the script queries; plan §Figures lists what each figure was meant to show.

| Figure | Views it queries |
|---|---|
| f1-scoreboard (the hero) | r1_compare, e1_memory, roots, l1_roots, n1_fork |
| d1-lifecycle (diagram) | a1_runs, a2_phases, n1_fork |
| f2-timeline | a1_runs, c0_states, h2_node_hourly |
| f3-load-vs-mainnet | workload_devnet, workload_mainnet |
| f4-throughput | workload_devnet |
| f5-hardware | a1_runs, resources |
| d2-two-methods (diagram) | — |
| f6-import-phases, f7-self-phases | a1_runs, a2_phases |
| f8-best-run-matrix | r1_compare |
| f9-processing-by-state | blocks_node, c0_states |
| f10-replay-rate | d4_replay_mainnet_minutes |
| f11-import-vs-self | j2_projection (+ `charts_timing.g18`) |
| f12-processing-timeline | a1_runs, blocks_node |
| f13-fork-crossing | blocks_node, n1_fork |
| f14-after-the-fork | n1_fork, n2_postfork_cost |
| f15-failures | failures, k2_recovery |
| f16-machines-by-state | c0_states, failures, resources |
| f17-memory-timeline | a1_runs, failures, resources (+ `charts_resources.panel_x`) |
| f18-memory-composition | internals, resources (+ `charts_resources.panel_x`) |
| f19-disk | a1_runs, c1_run_resources, resources, n1_fork |
| f20-network | h1_network_hourly, h2_node_hourly, h4_finality_network |
| f21-operator-box | a1_runs, c1_run_resources, resources |

**Article text and its versions:** `pbt-devnet-1-migration.md` is the source. `python3 build_site.py` (in
`~/dev/articles`, stdlib only) renders it into `index.html`. The ethresear.ch version is the same text with each figure
as `![Figure N](https://cperezz.github.io/articles/pbt-devnet-1-migration/figures/<name>.png)` followed by its caption
in italics on its own line. Those URLs resolve only once PR #1 is merged and GitHub Pages has deployed. The X thread
(10 posts) is written by hand from the takeaways. Edit any of them and update the other two.

**Devnets page:** `export_site.py` writes seven JSON files: sorted keys, `indent=1`, so the output is deterministic.
Each file names the views behind it in `_views`. The JSON shapes are in
`handover/decisions/devnets-page/data-contract.md`. The page draws its own SVG in the browser: plain ES modules, one per
section, on top of `benchmarks/bench.js` and `devnets/pbt-devnet-1/kit.js`, with no chart library. Every number is an
`<a class=num>` that links to its JSON file and names the view on hover. `export_site.py --check` compares its numbers
with the article's `numbers.json`. The site's `uploads/devnets/check.py` is the publish gate: no local paths, no name of
the dataset repository, the keys each section needs, JSON ≤ 1.5 MB, and a byte-identical re-export. It skips the
re-export silently when `~/dev/pbt-devnet-1-watch/report/.venv` is missing.

| JSON | Views (its `_views`) |
|---|---|
| devnet.json | boundaries, rpc_headers, a1_runs, p1_builds, roots, l1_roots, workload_devnet, workload_mainnet |
| timeline.json | runs, c0_states, h2_node_hourly, failures, k2_recovery, p1_builds |
| methods.json | a1_runs, a2_phases, c1_run_resources, failures, j2_projection |
| validating.json | c0_states, blocks_node, n2_postfork_cost, a1_runs, d4_replay_mainnet_minutes |
| cost.json | c0_states, resources, failures, c1_run_resources, n1_fork |
| fork.json | blocks_node, n1_fork, n2_postfork_cost, network, watch_samples |
| network.json | h1_network_hourly, h2_node_hourly, h4_finality_network, failures, k2_recovery |

**Internal report:** never published. To build it, run `charts_timing.py`, `charts_resources.py`, `charts_network.py`
and `diagrams.py`, then `build_report.py`. They write charts G1–G19 and diagrams D1–D4 into `charts/`, in the report's
black theme, and then `pbt-devnet-1-report.html` (1.9 MB, 23 figures, 39 tables). It is the widest view of the
analysis (plan §8–§9). Read it before you look for a new angle.

Colours are fixed per node and client (`svgkit.NODE`, `CLIENT_COLOR`), and phases use one taxonomy across all clients:
U0 wait, U1 keys/preimages, U2 leaves/scan, U3 build + write, U4 code, U5 check 2, U6 read-back/commit, U7 replay.
Verification phases are green in both themes; construction is blue/purple in the article's and warm in the report's.

## 6. How we portrayed it, and why

These were Carlos's decisions, recorded in the interview answers and accepted facts under `handover/decisions/`.
Change one only with your user's agreement, and tell Carlos.

**The article** is a figure-first argument, not a report. Its thesis: the migration is done. It ran under a load mainnet
cannot produce, on half the hardware EIP-7870 recommends, in an afternoon by self-conversion. What broke was plumbing,
and it was fixed during the devnet.
- **Best runs:** only the 16 GiB runs (the harder case) count as best runs. 32 GiB runs appear only in cross-client
  comparisons.
- **Hero:** the scoreboard (f1), one row per best run plus the two erigons, ending at the fork.
- **Baseline:** EIP-7870 for hardware. For time, the earlier geth benchmarks: convert projected at ~17 h, import 2 h 43 m.
  Self-conversion had never been benchmarked before the devnet.
- **Memory:** "16 GiB worked on every client, 32 GB is comfortable, the goal is to guarantee 16". Part of the memory
  went to observability (geth's heap-profiler leak, CPerezz/go-ethereum#78).
- **Disk:** the measured peak datadir per client, not the host's disk size.
- **Load:** three eras (before the XEN load, under it, the synthetic replay window) against mainnet on four axes, plus
  one sentence on why EIP-1559 forbids that shape on mainnet. The load generator is named (spamoor) and described by
  its measured shape, without scenario names.
- **Failures:** "none related to the migration itself": no wrong root, no lost state, every replay resumed. Each comes
  with the PR or build that fixed it. Carlos chose that wording knowing it can be argued for the fork-day geth OOM,
  which sat in the follower's code path.
- **erigon:** in steady-state, fork and network comparisons only, never in migration time. Its builder issue gets one
  line.
- **geth after the fork:** said plainly, in the fork section with a per-client table: on the binary tree alone geth
  processes a full block 2.6–3.1× slower than it did with two trees, while Nethermind, Besu and erigon are as fast or
  faster. This is client work, not a design limit.
- **Corrections Carlos made in review:**
  - Never write "agreement at the head" as something a node checks. A Nethermind or Besu self-converted tree has no
    in-client check until the fork's header. The cross-node root comparison is our own sampling, and the text calls it
    that.
  - Finality *paused once* (fork day, 58 minutes, five of nine nodes out at once) and *never broke*. Do not write "no
    finality was lost".
- **Credits:** teams in the text; people only next to a linked PR or build; ethPandaOps thanked at the end.
- **First person:** the article is written in Carlos's first person ("What I take from it"). Settle authorship with him
  before you rewrite it in another voice.
- **No link to the dataset.** Neither the article nor the page links or names the dataset repository.

**The page** is "a data summary of a terminated devnet, not an article".
- **Sections:** ten, in order: intro, timeline, methods, validating, cost, fork, network + what broke, setup,
  conclusions, provenance. Each has a context-first explain paragraph, one interactive SVG, a stats strip and at most
  three sentences.
- **Interaction:** one nine-day clock drives the timeline, memory and network charts; everything else is static with
  hover.
- **Methods:** the six 16 GiB runs, with a toggle that adds the three 32 GiB imports, and a snapshot-age slider for the
  import-vs-self breakeven.
- **erigon:** appears wherever the whole network is measured, never in methods.
- **Conclusions:** these and no others: self-conversion becomes the default and the snapshot path likely goes away;
  the hardware needed is far below EIP-7870; the fork is the easy part; geth's post-fork cost is client work, not
  design; the chain never noticed, except one 58-minute pause; what broke was plumbing. Then a "before mainnet" list and
  an "if you run a node" box.

## 7. Caveats to keep visible

- The monitor slept about 39 h in 16 gaps. It is the only source of geth's and Nethermind's replay cursors and of the
  cross-node root samples.
- nethermind-1's 10-27 self-import replay end (05:31) is an inference from CPU and disk activity.
- nethermind-1's `713979e7` import ran without its preimage file: no preimage check, no check 2.
- Container metrics (cadvisor) start late on 10-22. Prometheus covers 94 % of besu-1's execution series and 84 % of
  erigon-2's (`data/validation.json`).
- Nobody logged how erigon-1's `hex+bin` datadir was produced (10-25 06:06–06:26).
- The import-vs-self breakeven (`j2_projection`) is a model with few live-rate samples for geth and Nethermind (3–4).
- `README.md` says 24 analysis views. There are 27: `d4_replay_mainnet_minutes`, `h4_finality_network` and
  `n2_postfork_cost` came later and are missing from its table.

## 8. Open threads

- Both pull requests are open and wait for Carlos's review. Merging deploys: GitHub Pages serves `main` of both sites.
  Nothing has been posted to ethresear.ch or X.
- The dataset repository is public, branch `handover` included. Linking it from the article or the page is Carlos's
  decision; today neither does.
- Open questions in the data: why erigon's binary domain stops and does not resume on restart; how erigon-1's
  `hex+bin` datadir was built; what Nethermind's `nethermind_bal_catch_up_blocks` metric means.

## 9. How to work

- Change the data or a view: run `catalog.py`, then `make_figures.py`, `export_site.py --check`, both checks of
  section 2, and the site's gate. Commit each repository's regenerated files with the change that caused them.
- Never type a number into the text or a page module. Add it to the figure or export code, and quote it from
  `numbers.json` or the JSON.
- Never publish anything from the hosts or the monitor's raw files.
- Stop and ask your user when:
  - a regenerated number differs from the published one and you cannot say why;
  - panda returns fewer rows than a file's `.meta.json` records (the source has expired; the repository is then the
    only copy);
  - a decision in section 6 looks wrong for what you are asked to do.
