# Post plan

**Post title:** Migrating Ethereum's state live, in an afternoon, on half the recommended hardware

## Purpose and writing approach

Write an ethresearch post explaining what the rehearsal tested, how migration behaved while the chain kept running, and what the results imply for node operators and further testing. Target roughly 2,500–3,500 words, with detailed run records and methodology linked separately.

The final deliverables are a Markdown post, the Python code that generates every plot used in it, and the generated figures, all committed inside `report/`. Keep report-specific analysis, dependencies and reproduction instructions there as well. Read the existing archive in `data/` as input; do not duplicate or modify it for the report.

Use the author's previous posts as the style reference:

- [From 60M to 200M: simulating Glamsterdam’s fee market](https://ethresear.ch/t/25957): open with the practical question, define the experiment, and explain the result before introducing detailed methodology.
- [State growth scenarios and the impact of repricings](https://ethresear.ch/t/23476): make the motivation explicit, use descriptive section titles, and connect measured resource costs to their implications.
- [An analysis of attestation timings in a 6-s slot](https://ethresear.ch/t/23016): define timing metrics carefully, explain figures in the surrounding prose, and put sample limitations beside the affected findings.

Use connected explanatory paragraphs and a measured first-person plural voice: what we tested, what we observe, and what we can infer. Introduce each figure with the question it answers, then explain its main pattern and limitations. Use tables for exact comparisons and selective bold emphasis for key findings. Keep a short TL;DR; avoid turning the post into a dashboard tour or a sequence of headline claims. Acknowledgements should name only confirmed contributors.

Use [the rehearsal report in PR #9](https://github.com/CPerezz/pbt-website/pull/9) for content and figure inspiration. The reviewed source is revision `caca34c1411d31df945c9cacce2728c724b147a1`, particularly `testing/mainnet-rehearsal/` and `offline-migration/`. Recompute numerical claims from this repository before including them. The website adds analysis beyond the existing SQL views, including chain selection and latency filtering; identify those differences rather than copying headline values.

## Proposed post structure

### Opening and TL;DR

Start with the practical question: can nodes prepare a complete PBT, catch up, and switch commitments while continuing to process live blocks, and what resources does this require?

Introduce `pbt-devnet-1` (`glamsterdam-pbt-1`) as one nine-node rehearsal observed on 22–30 October 2026. Briefly state the scope: four execution clients, two conversion routes, dual-tree operation, and fork activation. Populate three or four quantitative takeaways after validating the analysis: conversion time to the head, live processing during conversion and dual-tree operation, resource requirements, and activation/recovery. Put incidents alongside completion results so that eventual success does not imply uninterrupted operation.

### 1. What is PBT, and how does offline migration work?

Give a short explanation of Partitioned Binary Tree state commitments and the motivation for replacing the Merkle-Patricia trie. Link the [tree proposal, EIP-8297](https://eips.ethereum.org/EIPS/eip-8297), and [migration proposal, EIP-8347](https://eips.ethereum.org/EIPS/eip-8347); check their applicable revisions before drafting technical details.

Explain the process in order:

1. Select an anchor state and obtain the original keys needed for conversion and verification (preimages).
2. Build PBT from local state, or import a supplied snapshot.
3. Verify the converted state against the anchor's canonical MPT commitment. Distinguish snapshot internal consistency from verification against the node's own chain.
4. Apply block access lists (BALs) to bring PBT from the anchor to the current head while live MPT processing continues.
5. Maintain both trees and compare PBT shadow roots across clients.
6. Switch the canonical commitment at the activation fork; explain retention of MPT for reorgs across activation.

Clarify that “offline” describes conversion outside consensus, while the chain continues running. Also distinguish Erigon's measured `hex+bin` dual commitment mode from a protocol-level online overlay migration.

**Figure 1:** two parallel tracks: live MPT processing and PBT preparation → verification → BAL catch-up → dual-tree processing → activation. Show self-conversion and import as alternative preparation routes.

Separate the proposal's shared-anchor explanation from the actual rehearsal: imports use N, whereas the counted self-conversions use later node-specific anchors P.

### 2. What were the goals of the rehearsal?

Frame the goals as questions to evaluate, checking the original deployment notes before calling them formally agreed success criteria:

- Do independently implemented clients produce matching PBT commitments at shared heights?
- How long do self-conversion and snapshot import take, including verification and catch-up?
- Can nodes continue validating live blocks during preparation and replay?
- What is the additional processing and resource cost of maintaining both trees?
- How do 16 and 32 GiB EL memory limits affect completion and reliability?
- Does activation work across the client set, and what failures and recovery paths appear?

Explain that this is a rehearsal with evolving builds and operator interventions, rather than a controlled client benchmark or a hardware-minimum study.

### 3. How was the devnet set up?

Use a compact setup table and a workload paragraph. Facts already documented in [the repository README](../README.md):

- Nine EL nodes: three Geth, two Nethermind, two Besu, two Erigon; Lighthouse on every node.
- Identical DigitalOcean hosts: 16 vCPU, Xeon Gold 6548N, approximately 125.8 GiB host RAM, and a 2.31 TiB ext4 disk. Distinguish host RAM from EL container limits; do not describe these as 16/32 GiB hosts.
- EL memory caps: 16 GiB on geth-1/geth-3/nethermind-1/besu-1/erigon-2; 32 GiB on geth-2/nethermind-2/besu-2/erigon-1. Besu heap settings are 8/24 GiB respectively.
- Imports at N = 24,453,558; self-conversion anchors at 24,503,830 (Geth), 24,534,182 (Nethermind), and 24,535,469 (Besu).
- At N: approximately 355.19 million accounts, 1.82 billion storage slots, and 3.55 billion PBT leaves.
- Mainnet history through block 24,350,000, followed by bloat created for earlier Glamsterdam benchmarking. This bloat predated the migration rehearsal and was not created specifically for it. The synthetic replay window N+1 through 24,503,958 contains 50,400 blocks, approximately 100 Mgas and 5,500 storage writes per block.
- Live chain starts at block 24,503,959, with CL genesis on 22 October at 09:00 UTC and 12-second slots. XEN-style load begins at block 24,530,322 on 26 October at 11:09 UTC.
- PBT activation is 29 October at 09:00 UTC. The last chain block is 24,558,379 on 30 October at 14:11:48 UTC; telemetry continues later.

Report measured transactions/block, gas/block, storage writes and reads for the replay window, average mainnet load and XEN load. Explain why gas alone does not describe tree-update work. Do not compare these Glamsterdam workloads, which target a 200 Mgas limit, with mainnet windows operating under the Osaka 60 Mgas limit.

Verify load-generator settings, gas limit, validator distribution and client flags against configuration records; do not infer configured transaction arrival rates from included transactions or filtered log volume. The report links the original deployment at revision `ffa525d66772c9e80dfa44b664a7d29da9d828b3` of [ethpandaops/glamsterdam-devnets](https://github.com/ethpandaops/glamsterdam-devnets/tree/ffa525d66772c9e80dfa44b664a7d29da9d828b3), including the `pbt-1` inventory, metadata and Spamoor configuration.

**Table 1:** node, client/build, EL cap, method, anchor and interventions. **Table 2:** workload eras with sample counts and state-access intensity.

### 4. How long did PBT conversion take?

Define the clocks before comparing runs:

- Waiting time: deployment to conversion start.
- Build time: conversion start to completed tree, including the verification performed by that run.
- Replay time: completed tree to caught up with the moving head.
- Total conversion time: build plus replay; deployment-to-head also includes waiting.

Compare self-conversion with import within each client first, then discuss the 16/32 GiB import runs. Include anchor height, build and completion evidence in the supporting table. Explain how snapshot age and the much heavier synthetic replay window can outweigh a faster import phase. Self-conversion uses later anchors and sometimes different builds, so differences cannot be attributed solely to method.

**Figure 3:** stacked build and replay times per counted conversion run, with verification phases shown separately where useful. Label inferred or upper-bound catch-up endpoints. Keep old-build reference runs and failed/superseded attempts visibly distinct from the primary comparison.

Discuss construction versus verification costs using the phase ledger; avoid assuming all implementations perform identical checks. Treat Erigon as a dual-tree observation, since the archive lacks a documented initial construction history for erigon-1.

Optional appendix: anchor-age scenarios using `j2_projection`, with explicit replay-rate assumptions and sensitivity to synthetic versus live replay. These are modelled scenarios, not measured mainnet conversion times. Snapshot production, distribution and download time must be identified as included or excluded from each reported clock.

### 5. How did block processing behave during conversion and dual-tree operation?

Compare pre-fork MPT-only, build, BAL replay and caught-up dual-tree intervals per node. Split dual-tree operation before and after the XEN load. Keep fork and recovery periods separate.

Use successful `engine_newPayload` processing times (VALID), median/p95/p99, sample counts and aggregate Mgas/s. Report SYNCING/ACCEPTED/INVALID responses and downtime separately: a quick non-VALID response is not fast block validation. Compare similar gas and state-access workloads; show all-block results and a clearly labelled large-block subset (the linked report uses at least 50 Mgas).

**Figure 4:** per-node median and p95 processing times across phases and workloads. If no comparable MPT-only baseline exists, report observed dual-tree performance without claiming a causal percentage overhead. Explain that Engine API response time differs from end-to-end propagation and slot performance.

### 6. What resources did migration require?

Organise this section around the questions an operator needs answered:

- **CPU:** mean/p95 EL cores during construction, verification, replay and dual-tree processing. Show host busy cores separately; use pressure and phase activity to discuss possible bottlenecks.
- **Memory:** peak/p95 RSS, working set/cache, cgroup usage relative to the cap, and OOM events. RSS headroom alone does not measure distance to a cgroup OOM. Separate JVM heap failures from cgroup kills and host memory availability.
- **Disk:** baseline and peak datadir size, additional space, conversion input files, minimum free space, read/write volume and throughput, IOPS and IO pressure. Distinguish physical device traffic from EL-only traffic. Show post-fork cleanup separately.

**Figure 5:** aligned CPU and memory time series with conversion/replay boundaries and incidents. **Figure 6:** baseline datadir plus peak extra usage per run, with input files listed separately. A compact table should give the exact resource summaries and coverage.

Base disk growth on a clearly defined pre-run measurement and run peak. Do not equate the existing build-window scratch metric with total temporary disk needs. Datadir samples are roughly 30 minutes apart, so measured peaks may miss brief spikes.

## Repository deliverables and reproducible plotting

Use the following layout, creating the implementation files as the analysis and post are developed:

```text
report/
├── ethresearch-post-plan.md   # this plan
├── post.md                   # complete ethresearch post with relative figure links
├── README.md                 # environment setup, regeneration and methodology
├── requirements.txt          # report dependencies, including plotting libraries
├── generate.py               # one entry point for analysis and all figures
├── analysis.py               # shared data loading, filtering and summary calculations
├── plots.py                  # Python figure generation and shared plot styling
└── figures/                  # generated numbered PNGs, plus SVG versions
```

`post.md` is the complete post intended for ethresearch, retaining the writing approach above. Embed plots with relative links such as `![PBT conversion build and replay times](figures/03-conversion-times.png)` and explain units, filters and uncertainty in captions or adjacent prose. Keep comparison tables directly in the Markdown. The existing `data/` archive supplies the inputs; calculate summaries in memory without separate report queries or tables folders.

Implement the plotting pipeline in Python using DuckDB for archive queries and Seaborn for statistical plots and shared visual styling. Use the underlying Matplotlib API only where needed for annotations, layout, saving figures or the process diagram. Generate Figure 1's process diagram in Python too, so all numbered figures can be recreated from source. Keep consistent client colours, readable labels and sizing, UTC time axes, and visible gaps in time series. Produce PNGs suitable for ethresearch uploads and SVGs for later editing or export. Commit both the code and the figures referenced by the post.

Document these intended commands from the repository root in `report/README.md`:

```sh
python3 -m venv report/.venv
report/.venv/bin/python -m pip install -r report/requirements.txt
report/.venv/bin/python report/generate.py
```

Exclude the virtual environment and transient caches from version control. The generator should resolve input/output paths relative to its own location, read local Parquet/JSON inputs without network access, and build any required query views in memory. It should not require an existing generated DuckDB catalog or rewrite the archive. Record tested dependency versions in the report requirements and documentation.

Keep filtering, phase definitions, units and aggregation in shared Python analysis functions, with any necessary SQL embedded in the code. Derive plot data and Markdown table values from the same calculations, so captions, prose and figures can be checked against a common source. Avoid manually transcribing plot values or using a notebook as a required execution step. Document the input revision, relevant source files, analysis parameters and definitions of inferred endpoints in `report/README.md`.

Completion checks:

- One documented command regenerates every figure used in `post.md` from the checked-in archive.
- Every local figure link in the Markdown resolves, and every plot has its generating code in `report/`.
- Counts, durations, units, phase boundaries and headline values agree across the post, tables and plots; missing data stays distinguishable from zero.
- Inspect exported figures at their intended reading size for clipped labels, legibility, consistent legends and honest comparison scales.
- Re-run generation to confirm stable numerical outputs, and verify that it leaves input data unchanged.

## Evidence and analysis work before drafting

| Post component | Starting evidence in this repo | Required checks or additions |
|---|---|---|
| Setup and workload | `README.md`, `data/raw/hosts/`, `data/raw/rpc/boundaries.json`, `j1_workload` | Confirm historical builds/flags in logs; obtain pinned load and validator configuration; retain BAL sample counts |
| Conversion and catch-up | `a1_runs`, `a2_phases`, `a3_effective`, `d2_replay`, `d3_replay_by_era`, `r1_compare` | Check start/end markers, status and `synced_source`; distinguish observed, inferred and upper-bound endpoints |
| Live and dual-tree processing | `blocks_node`, `c0_states`, `d1_latency`, `i1_state_compare` | Recompute VALID-only percentiles; split at activation/build changes; compare matched workloads and show sample counts |
| CPU, memory and disk | `resources`, `internals`, `c1_run_resources`, `e1_memory`, `f1_disk`, `g1_phase_resources` | Verify coverage, units, attribution, counter resets and integration across gaps; define pre-run disk baseline |
| Correctness and activation | `roots`, `l1_roots`, `n1_fork`, `network_events`, `h1_network_hourly`, `h2_node_hourly` | Verify shared block hashes, coverage, first acceptance, finalization and incident windows |
| Failures and interventions | `failures`, `k1_failures`, `k2_recovery`, `p1_builds`, raw EL/CL/ad-hoc logs | Corroborate cause where possible; otherwise report observed symptoms and recovery without causal claims |

Before quoting results:

1. Run the documented DuckDB workflow from the repository root with UTC timestamps. Record the source commit and exact queries used for every table/figure. Python's current environment lacks DuckDB; no numerical result queries have been executed for this plan.
2. Review existing view semantics. `d1_latency` includes non-VALID responses in its latency percentiles; `c0_states` splits at load onset but not at activation; `n1_fork` omits nodes with no observed successful post-fork validation. Adapt report queries instead of assuming these views directly give the desired comparison.
3. Reproduce the linked report's canonical-chain and mainnet-window deduplication choices where needed. Explain any numerical differences from the website or README rather than silently selecting a preferred number.
4. Carry forward coverage limitations: late container metrics, execution-metric outages, approximately 39 hours of monitor gaps, sampled BALs, inferred Nethermind self catch-up, undocumented Erigon preparation, and RPC headers ending before activation. Use post-fork Xatu/log evidence for later periods.
5. Keep the separate 8-core/32 GiB mainnet benchmark in `data/raw/bench/` outside the devnet comparison unless presented as a separately labelled experiment.
6. Implement the analysis and plotting pipeline under `report/`, then generate publication-ready figures with Seaborn into `report/figures/` and include comparison tables directly in the post. Draft the complete post in `report/post.md` in the author's question → method → observation → interpretation style, embedding those figures with relative links. Write the TL;DR last, once all headline numbers and caveats are settled.
7. Finish `report/README.md` and `report/requirements.txt`, run the regeneration and completion checks above, and commit the post, Python sources, reproduction instructions and figures together.

The present deliverable is the post plan. Numerical result extraction, figures and the full post are subsequent work.
