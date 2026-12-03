# Reproducing the ethresearch post

[post.md](post.md) is the complete draft. Its five numbered figures are generated from the checked-in archive. Every figure has both PNG and SVG exports. The code does not download sources, regenerate the archive, or open `data/pbt-devnet-1.duckdb`.

From the repository root:

```sh
python3 -m venv report/.venv
report/.venv/bin/python -m pip install -r report/requirements.txt
report/.venv/bin/python report/generate.py
```

The entry point resolves paths from its own location. It also works from another working directory. It builds DuckDB views in memory and performs the shared calculations in `analysis.py`. It then calls `plots.py` and refreshes marked Markdown tables in `post.md`. Finally, it checks figure links and numerical invariants. Figures use Seaborn styling and statistical plotting. Matplotlib handles the process diagram, annotations, layout and export. No notebook or pre-existing database is required. The virtual environment and plotting caches are ignored by `report/.gitignore`.

For an optional audit export of the actual inputs to plots and tables:

```sh
report/.venv/bin/python report/generate.py --summary /tmp/pbt-report-results.json
```

This JSON is an output, never an input. The printed analysis SHA-256 can be compared between runs. Source provenance is independent of the changing report commit. Missing observations remain null in the export and appear as em dashes or gaps in the report.

## Source revision and evidence

The archive and its derivation/query sources are from commit `a30fae98aa266c5bf20d5057956427aaced4b3e9` of [CPerezz/pbt-devnet-1-data](https://github.com/CPerezz/pbt-devnet-1-data/tree/a30fae98aa266c5bf20d5057956427aaced4b3e9). The report plan was supplied separately. The exact report queries live in `analysis.py`. There are no external report SQL files or persisted query tables.

The main local evidence is:

| Evidence | Files | Use |
| --- | --- | --- |
| Run and phase ledger | `data/derived/runs.parquet`, `phases.parquet`, `markers.parquet`, `lifecycle.parquet`, `derive_ledger.py`, `queries/a1_runs.sql`, `a2_phases.sql`, `c0_states.sql` | Clocks, builds, anchor metadata, phase boundaries and endpoint provenance |
| Engine API calls | `data/raw/xatu/execution_engine_new_payload/*.parquet` | Canonical execution chain, successful processing times and response statuses |
| Workload | `data/raw/rpc/headers.parquet`, `bal_summary.parquet`, `boundaries.json`, `data/raw/mainnet/*/*.parquet` | Block payload intensity, sampled BAL writes/reads and mainnet reference windows |
| Resources | `data/derived/resources.parquet`, `internals.parquet`, `derive_metrics.py` | EL and host CPU, memory, physical device IO, pressure, datadir/input size and coverage |
| Correctness and availability | `data/raw/watch/watch_samples.parquet`, `data/derived/roots.parquet`, `network_events.parquet`, `failures.parquet` | Shared-hash root samples, finality observations, incidents and recovery |
| Host configuration | `data/raw/hosts/*.json` | Actual EL limits, CPU affinity, image/flags and host capacity at the 27 October snapshot |
| Coverage | `data/validation.json`, `data/MANIFEST.json` | Source queries, archive windows and known gaps |

The website was reviewed as an analysis reference at [PR #9 revision caca34c1411d31df945c9cacce2728c724b147a1](https://github.com/CPerezz/pbt-website/tree/caca34c1411d31df945c9cacce2728c724b147a1). The review focused on `testing/mainnet-rehearsal/` and `offline-migration/`. Its exported headline values are not report inputs.

Deployment sources were reviewed at [glamsterdam-devnets revision ffa525d66772c9e80dfa44b664a7d29da9d828b3](https://github.com/ethpandaops/glamsterdam-devnets/tree/ffa525d66772c9e80dfa44b664a7d29da9d828b3). These include the `pbt-1` inventory, per-client/host variables, metadata, Spamoor values and experiment/incident notes. These external sources are cited in the post and are not needed for local regeneration.

## Definitions and analysis choices

All timestamps and axes are UTC. Memory and disk use binary GiB (`bytes / 2**30`). Gas uses decimal Mgas (`gas / 1e6`). Latency is milliseconds. CPU is busy core equivalents. All nine hosts had 16 vCPU and about 125.8 GiB physical RAM. EL containers had eight-core CPU quotas and affinity to CPUs 0–7, with 16 or 32 GiB memory limits. These are container resource limits, not small physical hosts.

[EIP-7870](https://eips.ethereum.org/EIPS/eip-7870) recommends 32 GB for a full node and 64 GB for an attester. These recommendations cover EL and CL together. Those whole-node recommendations are not directly comparable to an EL container cap on a 125.8 GiB host. The pinned [Spamoor deployment](https://github.com/ethpandaops/glamsterdam-devnets/blob/ffa525d66772c9e80dfa44b664a7d29da9d828b3/kubernetes-archive/pbt-1/spamoor/values.yaml) and initial calibration notes do not establish the final runtime submission rates. Included transaction counts cannot reconstruct them.

Consensus genesis is 22 October 2026 09:00 UTC. Individual EL deployments have separate timestamps in the ledger. Live load onset is 26 October 11:09 UTC, and activation is 29 October 09:00 UTC. The chain ends at 30 October 14:11:48 UTC. Later telemetry covers shutdown and cleanup. It does not indicate continued chain production. Imports use anchor N=24,453,558. Counted self-conversions use P=24,503,830 (Geth), 24,534,182 (Nethermind), and 24,535,469 (Besu). Completion markers independently supply 355,192,957 accounts, 1,822,676,261 storage slots and 3,551,663,466 PBT leaves at N.

**Clocks.** Waiting runs from deployment to migration start. Core runs from migration start to the completed tree. It includes only the verification actually performed in that run. Replay runs from tree completion to the observed or inferred caught-up endpoint. Total time is core+replay. Deployment-to-head also includes waiting. Snapshot production, distribution and download before importer start are excluded from the migration clock. The run table retains each build and anchor. Timing differences are not presented as isolated effects of method or RAM. Failed/superseded attempts and the old Besu reference are kept separate. Erigon is a dual commitment observation. Its initial construction history cannot be reconstructed from this archive.

**Catch-up evidence.** Besu can supply explicit caught-up log markers. Other endpoints generally come from the first monitor sample within two blocks of head. A sample gap over five minutes makes that endpoint an upper bound. Nethermind self-conversion's 27 October 05:31 endpoint is inferred from CPU/disk activity during a monitor gap. It is not a direct replay-cursor observation. The stored `synced_source` text is retained in the shared analysis results.

**Chain selection.** Starting with raw VALID payloads, select the greatest execution height. Break ties by the number of distinct reporting sentries, then hash. Walk its parents backwards, requiring consecutive heights. This reproduces the reviewed website's connected-chain selection. It contains 54,420 blocks at 24,503,960–24,558,379. It retains one branch out of 54,706 distinct VALID candidate hashes. Payload gas/transaction values are checked for agreement among VALID reports. A header supplies the preceding first live block, 24,503,959. The workload table therefore contains 54,421 live blocks. Header-era historical statistics are samples, not a complete synthetic replay corpus. Synthetic gas/transaction means cover 509 sampled blocks. BAL means cover a separate 504 sampled blocks out of the 50,400-block range.

**Mainnet selection.** `SELECT DISTINCT` removes exact repeated rows. The recent window then retains the final 50,400 heights, from 26,258,032 through 26,308,431. It does not average the overlapping raw extracts. The pre-fork window contains 50,000 blocks. These choices reduce 150,800 raw reference rows to 100,400 selected rows. Storage writes come from canonical state diffs. Mainnet read counts are unavailable. XEN means here include all selected blocks. The website's featured XEN comparison filters to at least 150 Mgas. The all-block and high-gas summaries answer different questions.

**Latency and statuses.** The report adapts the queries in `d1_latency`. It does not use that view directly because its percentiles mix VALID and non-VALID replies. Successful latency uses the earliest VALID call per node and canonical block hash. Event timestamp/status/duration break ties. The website keeps the earliest call of any status and then filters VALID. This report admits 36 later VALID responses whose first call was non-VALID.

First-response status counts (`n_total`, `n_first_valid`, `n_syncing`, `n_accepted`, `n_invalid`, `n_error`, `n_other`) have their own denominator. Later successful calls can move into another phase or build group. A group's successful-latency `n` therefore need not be a subset of its first-response denominator. `raw_status_totals` retains all canonical-chain calls, including retries. `metadata.raw_call_statuses` also includes off-chain hashes. Missing calls are not counted as fast or non-VALID responses.

Build changes and phase changes are handled separately. Intervals split at XEN load, activation and one hour after activation. Later observations are labelled post-fork/recovery. Figure 3 and its table show one build per node/phase/workload. They select the build with the largest first-response sample count. The build string breaks ties. Both gas subsets use that build. All builds remain in the optional JSON export. The `>=50 Mgas` subset is a selection on gas, not storage writes. It does not create a matched experiment or establish causal overhead. Aggregate Mgas/s is `sum(gas)/sum(VALID response durations)` rather than wall-time chain throughput. Engine response time does not measure end-to-end propagation, inclusion or slot performance. State-access means come from stratified BAL samples. Absent reads in mainnet reference files are missing, not zero.

**Resources and storage.** EL CPU and memory are distinct from host CPU and host available memory. Means/p95 use available 30-second observations. The series displays ten-minute mean CPU and peak memory. The resource table's coverage is the fraction of the observed node-exporter grid with the relevant EL metric. Phase resource records additionally expose duration-based coverage. Missing observations are not filled. Short CPU counter differences exceed the configuration snapshot's eight-core quota in 311 of 195,601 non-null samples. Their cause is not established. The report therefore avoids interpreting instantaneous peaks as quota compliance. All three Geths later show 64 GiB limits. Recovery is outside the original cap comparison.

RSS, working set, cache and total cgroup usage have different meanings. Total usage relative to the cap is the relevant observed cgroup pressure indicator. Host OOM counter increments have 30-second resolution. Attributing them requires corroborating restart/log evidence. JVM heap OOMs are reported separately. Physical `vda` traffic includes other host activity and is not EL-only traffic. Rates originate in nonnegative counter deltas. Reset deltas are null. Integration requires consecutive grid samples separated by at most 60 seconds. It also requires a non-null previous rate for the metric. The initial interval is clipped to the run/phase boundary. The calculation does not extrapolate across outages. Separate coverage gives integrated seconds divided by the full run duration.

The datadir baseline is the latest non-null scrape strictly before run start and no more than two hours old. The peak covers start through recorded catch-up. Size values are collected repeatedly. The exporter's underlying disk scans update roughly every 30 minutes. A recent scrape can therefore contain an older size, and brief peaks can be missed. This definition includes replay. It does not treat the existing core-window scratch metric as total space needs. Some rerun/self baselines already contain a previous PBT. Input files are listed separately, including retained files from earlier imports. These are observed mount sizes rather than minimum required inputs per method. Peak inputs and peak datadir need not be simultaneous. Post-fork cleanup is a separate observation.

Detailed disk and physical IO summaries use the same calculations as Figure 5:

<!-- table:disk -->

| Run | Baseline/peak GiB | Extra GiB | Input peak GiB | Min free GiB | Physical read/write GiB | IO coverage |
| --- | --- | --- | --- | --- | --- | --- |
| besu-1/import | 1,131.7/1,451.8 | 320.1 | 162.8 | 537.3 | 885.4/879.3 | 99.9% |
| besu-1/self | 1,158.0/1,384.9 | 226.9 | 162.8 | 541.1 | 523.9/505.5 | 99.9% |
| besu-2/import | 1,142.8/1,407.1 | 264.3 | 162.8 | 597.3 | 818.1/938.4 | 99.9% |
| geth-1/import | 1,386.0/1,595.6 | 209.7 | 162.8 | 678.2 | 1,446.4/2,216.3 | 99.9% |
| geth-2/import | 1,324.8/1,567.4 | 242.7 | 162.8 | 743.2 | 1,011.7/2,196.3 | 99.9% |
| geth-3/self | 1,224.1/1,628.7 | 404.6 | 62.3 | 772.6 | 1,091.0/1,760.6 | 100.0% |
| nethermind-1/import | 1,317.6/1,551.4 | 233.8 | 162.8 | 455.9 | 1,798.7/1,544.3 | 100.0% |
| nethermind-1/self | 1,559.4/1,755.5 | 196.1 | 162.8 | 203.0 | 939.0/1,455.2 | 100.0% |
| nethermind-2/import | 1,158.9/1,843.2 | 684.3 | 162.8 | 229.1 | 1,288.2/2,419.6 | 99.9% |

<!-- /table:disk -->

**Correctness, activation and recovery.** Root comparisons require at least two participating roots and one shared block hash. There are 1,478 samples over 1,128 distinct heights, with no observed divergence. These include 83 historical-replay samples over 78 heights and 1,395 live samples over 1,050 heights. All 10,027 root-bearing monitor rows at live heights match the selected chain's block hash.

Per-node participation and monitor gaps limit the claim. Every node is retained in activation results even if its first successful post-fork observation is absent. Post-fork blocks are classified by the selected payload's first network observation. Per-node acceptance uses that node's successful response timestamp. Finalization of the fork means the first observed finalized checkpoint at or beyond epoch 1,575. A checkpoint event received after 09:00 UTC is not sufficient. Validation gaps measure time between successive observed VALID payload responses. They do not imply that every intervening second was process downtime. Raw failure/restart evidence supplies the interpretation.

Detailed activation observations retain every node:

<!-- table:activation -->

| Node | First VALID post-fork (UTC) | Post-fork VALID blocks | Post-fork host OOM increments |
| --- | --- | --- | --- |
| besu-1 | 2026-10-29T09:00:00.158000Z | 7,278 | none recorded |
| besu-2 | 2026-10-29T09:00:00.167000Z | 7,278 | none recorded |
| erigon-1 | 2026-10-29T09:00:00.164000Z | 6,725 | none recorded |
| erigon-2 | 2026-10-29T09:00:00.121000Z | 6,314 | none recorded |
| geth-1 | 2026-10-29T09:00:00.195000Z | 6,571 | 1 |
| geth-2 | 2026-10-29T09:00:00.159000Z | 994 | 1 |
| geth-3 | 2026-10-29T09:00:00.174000Z | 6,583 | 1 |
| nethermind-1 | 2026-10-29T09:00:00.166000Z | 7,278 | none recorded |
| nethermind-2 | 2026-10-29T09:00:00.171000Z | 7,278 | none recorded |

<!-- /table:activation -->

## Payload processing results

### Full migration period before activation

The TLDR uses one median per node. It pools individual successful responses over preparation, BAL replay and caught-up dual-tree operation before 29 October 09:00 UTC. It includes all block sizes, builds and workloads within those stages. It does not average phase medians or select a dominant build. The range across nodes is **34–180 ms** over 376,732 node/payload observations. Erigon contributes only its documented dual-tree intervals. The summary excludes MPT-only baselines, failed-attempt and shadow-stopped intervals, and activation/recovery. The exact query is `_migration_latency` in `analysis.py`. The optional JSON export includes both all-block and ≥50 Mgas results.

<!-- table:migration_latency -->

| Node | VALID n | Median ms | p95 ms | p99 ms |
| --- | --- | --- | --- | --- |
| besu-1 | 43,173 | 167.0 | 296.0 | 410.0 |
| besu-2 | 46,323 | 172.0 | 281.0 | 373.0 |
| erigon-1 | 29,365 | 162.0 | 317.0 | 425.0 |
| erigon-2 | 29,646 | 180.0 | 450.0 | 647.5 |
| geth-1 | 46,941 | 110.0 | 241.0 | 340.0 |
| geth-2 | 46,708 | 108.0 | 199.0 | 279.0 |
| geth-3 | 46,865 | 116.0 | 231.0 | 313.0 |
| nethermind-1 | 40,941 | 42.0 | 105.0 | 124.0 |
| nethermind-2 | 46,770 | 34.0 | 67.0 | 79.0 |

<!-- /table:migration_latency -->

### Dual-tree operation under XEN

The table compares pre-fork, caught-up dual-tree operation under XEN. Each node uses the same dominant build and gas subsets as Figure 3. Successful response time excludes idle time. Mgas/s is a processing-time ratio rather than sustained wall-time throughput.

<!-- table:latency -->

| Node / gas subset | Build | VALID n | Median ms | p95 ms | p99 ms | Mgas/s |
| --- | --- | --- | --- | --- | --- | --- |
| besu-1 / all | cc56425 | 14,753 | 141.0 | 247.0 | 305.0 | 970.9 |
| besu-1 / ≥50 Mgas | cc56425 | 8,073 | 185.0 | 270.0 | 333.0 | 1,010.1 |
| besu-2 / all | cd2e227 | 20,780 | 144.0 | 282.0 | 355.0 | 908.3 |
| besu-2 / ≥50 Mgas | cd2e227 | 11,445 | 196.0 | 310.0 | 382.0 | 935.6 |
| erigon-1 / all | fb9da7fd | 14,953 | 203.0 | 334.0 | 440.0 | 687.0 |
| erigon-1 / ≥50 Mgas | fb9da7fd | 8,182 | 258.0 | 387.0 | 462.0 | 727.5 |
| erigon-2 / all | fb9da7fd | 14,678 | 257.0 | 501.0 | 678.0 | 508.5 |
| erigon-2 / ≥50 Mgas | fb9da7fd | 8,032 | 331.0 | 579.4 | 742.7 | 543.2 |
| geth-1 / all | 91b1f422 | 13,210 | 166.0 | 266.0 | 380.9 | 858.6 |
| geth-1 / ≥50 Mgas | 91b1f422 | 7,232 | 203.0 | 302.0 | 464.4 | 904.3 |
| geth-2 / all | 91b1f422 | 13,231 | 135.0 | 229.0 | 303.0 | 1,047.4 |
| geth-2 / ≥50 Mgas | 91b1f422 | 7,243 | 164.0 | 253.0 | 391.6 | 1,107.4 |
| geth-3 / all | 91b1f422 | 13,220 | 166.0 | 254.0 | 372.0 | 857.7 |
| geth-3 / ≥50 Mgas | 91b1f422 | 7,237 | 206.0 | 286.0 | 451.6 | 906.6 |
| nethermind-1 / all | f609f2fd | 14,008 | 73.0 | 111.0 | 125.0 | 1,966.9 |
| nethermind-1 / ≥50 Mgas | f609f2fd | 7,706 | 91.0 | 116.0 | 131.0 | 2,104.5 |
| nethermind-2 / all | f4e29519 | 20,776 | 47.0 | 73.0 | 84.0 | 3,101.1 |
| nethermind-2 / ≥50 Mgas | f4e29519 | 11,443 | 59.0 | 77.0 | 88.0 | 3,258.8 |

<!-- /table:latency -->

## Limitations

This is one nine-node rehearsal. Client builds evolved, attempts restarted, state was restored, and operators intervened. It is not a controlled client benchmark, a hardware-minimum study, or measured mainnet migration time. The synthetic catch-up window and XEN workload are labelled explicitly. They are not described as representative mainnet traffic. Final included transactions cannot reconstruct configured submission rates. The pinned Spamoor daemon configuration and initial calibration notes do not establish the final runtime scenario rates.

Container telemetry starts late. Client-specific execution metrics have outages. The monitor has about 39 hours of gaps. BALs are sampled. RPC headers end before activation. Erigon preparation is incomplete. Post-fork results use Xatu/log evidence. Raw mainnet reference duplicates and devnet branches need explicit selection rather than arbitrary aggregation. The separate `data/raw/bench/` eight-core/32 GiB mainnet experiment is excluded.

## Tested environment and completion checks

Tested on macOS arm64 with Python 3.15.2. `requirements.txt` records the installed analysis/plotting packages. These are DuckDB 2.0.1, pandas 3.1.2, PyArrow 26.0.1, NumPy 2.5.5, Seaborn 0.13.2, and Matplotlib 3.11.2. It also records their plotting/date dependencies. The dependencies may require a newer Python/macOS than other environments. The exact tested environment is the reproducibility reference.

The generation checks cover summed run durations, valid sample counts, percentile ordering, the five local PNG links and corresponding SVGs, and unfinished placeholders. Final verification compares analysis hashes and exported artifacts across regeneration. It inspects each PNG at reading size. It also compares SHA-256 hashes of all 3,086 archive files before and after the work. The archive is an immutable input.
