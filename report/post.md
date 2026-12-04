# Migrating Ethereum's state live, in an afternoon, on half the recommended hardware

Work is underway to replace Ethereum’s Merkle-Patricia trie (MPT) with the Partitioned Binary Tree (PBT). The new structure described in [EIP-8297](https://eips.ethereum.org/EIPS/eip-8297) aims to reduce state proof sizes and make future upgrades easier. However, this change requires a state migration. All the existing accounts, storage and code must be moved to the new tree.

For this, we propose the offline migration specified in [EIP-8347](https://github.com/ethereum/EIPs/blob/66daa41124581e4e839e89d71eb06b6cd4b1f9b8/EIPS/eip-8347.md). While a node builds the PBT tree, the chain continues producing blocks and validating them against the MPT. The node must apply those changes to the new tree and catch up with the head. It then maintains both trees until the new commitment becomes active. This is where the "offline" concept comes from. The node keeps using the MPT as normal, while maintaining the PBT offline.

In this report, we analyze a devnet that ran from 22 to 30 October 2026. It used the Glamsterdam spec and state derived from mainnet. The devnet included four execution clients: Geth, Besu, Nethermind and Erigon. We tested two ways of preparing the new tree, followed by a long period of dual-tree processing.

### TLDR

- The PBT conversion took **roughly 3–6 hours**, including updating the new state to the chain head.
- The chain kept producing blocks while nodes built and maintained both trees. Before the PBT fork activation, per-node median `engine_newPayload` response times were **34–180 ms** for `VALID` responses.
- Clients produced **matching state roots at 1,128 sampled block heights**. All nine nodes sucessfully crossed the PBT fork.

This rehearsal showed that **migrating to PBT is feasible on mainnet**, even for lower-resource nodes and under slightly higher transaction loads than the average mainnet. There is still **hardening and testing work** that neds to be done, however, this is a **very positive result** towards showing that the migration can be done live, without stopping the chain.

## How does offline migration work?

The Partitioned Binary Tree (PBT) replaces Ethereum’s Merkle-Patricia trie (MPT) with a binary tree containing accounts, storage and chunked code. The layout aims to reduce witness sizes and proving costs. [EIP-8297](https://github.com/ethereum/EIPs/blob/57474d392627f777d41ac2140a82d7208b9c262f/EIPS/eip-8297.md) describes the tree, while [EIP-8347](https://github.com/ethereum/EIPs/blob/66daa41124581e4e839e89d71eb06b6cd4b1f9b8/EIPS/eip-8347.md) describes the migration.

The migration starts from a finalised anchor block whose MPT commitment is already known. The node then goes through the following steps:

1. **Prepare the PBT.** Obtain the original account and storage keys, or preimages. Then convert the local state or import a supplied snapshot.
2. **Verify the result.** Check the PBT’s internal consistency and reconstruct the anchor’s MPT commitment. The second check connects the converted state to the node’s own chain. Recomputing the PBT root and matching the supplied value only checks internal consistency.
3. **Catch up.** Apply block access lists (BALs) from the anchor onwards while the node continues processing live blocks with MPT.
4. **Maintain both trees.** Once PBT reaches the head, update both trees and compare shadow PBT roots across clients. MPT continues to be used for block validation until the fork.
5. **Activate PBT.** Switch the canonical commitment at the fork. Retain MPT until finalization so the node can handle a reorg across activation.

![Live processing alongside PBT preparation and activation](figures/01-migration-process.png)

## How was the devnet set up?

The [experiment](https://github.com/ethpandaops/glamsterdam-devnets/blob/ffa525d66772c9e80dfa44b664a7d29da9d828b3/md/pbt-1-experiment.md) tested PBT preparation, catch-up, root agreement and activation while the chain kept running. There were three Geth nodes and two nodes for Nethermind, Besu and Erigon. Every node ran Lighthouse, with 256 validators per node and 2,304 in total.

All hosts were identical DigitalOcean machines with 16 vCPU and a Xeon Gold 6548N. Each had approximately 125.8 GiB RAM and a 2.31 TiB ext4 disk. Each EL container was limited to **eight CPUs** and **16 or 32 GiB** of memory. The [deployment configuration](https://github.com/ethpandaops/glamsterdam-devnets/tree/ffa525d66772c9e80dfa44b664a7d29da9d828b3/ansible/inventories/pbt-1) and archived container records describe these settings.

In the rehearsal, snapshot imports started from the same anchor block, **N = 24,453,558**. Self-conversions used later states already available on each node. This changes how many blocks the new tree must replay before reaching the head.

| Node | Initial EL memory limit | Preparation route | Changes during the rehearsal |
| --- | --- | --- | --- |
| geth-1 | 16 GiB | Import at N | Post-fork recovery build and higher memory limit |
| geth-2 | 32 GiB | Import at N | Rebuilt startup path and higher memory limit after activation |
| geth-3 | 16 GiB | Self-convert at 24,503,830 | Post-fork recovery build and higher memory limit |
| nethermind-1 | 16 GiB | Import at N and self-convert at 24,534,182 | Import retries and later build changes |
| nethermind-2 | 32 GiB | Import at N | Later build change |
| besu-1 | 16 GiB | Import at N and self-convert at 24,535,469 | Failed imports and datadir restore before self-conversion |
| besu-2 | 32 GiB | Import at N | Old-build run followed by rerun |
| erigon-1 | 32 GiB | `hex+bin` | Post-fork recovery and incomplete preparation history |
| erigon-2 | 16 GiB | `hex+bin` | Stopped attempts and post-fork recovery |

Erigon ran in `hex+bin` mode, maintaining both commitments. We include it in the block-processing and resource comparisons. Its preparation history is incomplete, so we cannot report a comparable conversion time.

### Live chain workload

The [network configuration](https://github.com/ethpandaops/glamsterdam-devnets/tree/ffa525d66772c9e80dfa44b664a7d29da9d828b3/network-configs/pbt-1/metadata) used 12-second slots and a 200 Mgas limit, with a 100 Mgas target, which is the default for the upcoming Glamsterdam fork.

The chain inherited mainnet history through block 24,350,000. Its state was later bloated for earlier Glamsterdam benchmarking, before this migration rehearsal started. The bloat was therefore inherited test state, not work created specifically for the rehearsal.

After the anchor, we had a heavy IO window of 50,400 blocks. This is what the nodes importing the snapshot had to replay. Consensus genesis followed, with two distinct windows that nodes need to process while keeping the dual tree processing. First, we had nomral load targetting average mainnet operation and then a XEN-style load that stressed the state tree. This is a known stress case on mainnet for state access.

![Chain eras and measured workload intensity](figures/02-workload-summary.png)

## PBT conversion time depends on the anchor and replay workload

The PBT conversion has two main parts. First, the nodes builds the new tree from the anchor and verifies it is correct. This can be done by self-conversion of snapshot import. We call this the **build** phase. Second, the node applies block access lists (BALs) to the new tree until it reaches the chain head. We call this the **replay** phase. The following plot shows build and replay time for each run.

![Build and replay times for PBT conversion runs](figures/03-conversion-times.png)

Self-conversion performed much better than initially expected. In Geth and Besu, self-conversion took less time in total than the import route. Replay explains much of this variation. Geth-1 imported at the anchor block and spent 3.80 hours replaying the storage-heavy synthetic range. Geth-3 started much later, at block 24,503,830, and caught up in about three minutes despite slightly longer build work. Besu showed the same broad pattern, while Nethermind did not. Anchor age and the intervening workload can therefore matter more than build speed alone.

Some completed runs followed unsuccessful attempts. Nethermind resumed replay after memory failures, while Besu’s earlier imports included Java heap exhaustion. Clients had to deploy fixes in flight, which then resulted in sucessfull conversion. Figure 3 shows only these sucessfull conversions.

## Live block processing during migration

We compare block-processing times before conversion, during build work and replay, and after PBT caught up. This shows how validation behaved during preparation. We split dual-tree operation at XEN onset, since the workload changed, and show activation and recovery separately.

We measure the duration of successful `engine_newPayload` responses. In other words, this is how long the EL took to return `VALID` to the consensus client. It does not include the full propagation and attestation path. A fast `SYNCING` response is excluded because it does not show that the block was validated.

The plot below shows the median and 95th percentile for each node and phase. Filled markers include all successful blocks. Hollow markers include only blocks using at least 50 Mgas. For each phase and workload, we show the build with the most first-response observations. We use it for both gas subsets.

![Successful payload processing by node, phase and workload](figures/04-validation-times.png)

We can see that nodes continued processing live blocks while preparing PBT. During Geth-1’s import build, the median response took **121 ms** and the 95th percentile took **234 ms**, across 614 successful payloads. Restricting the sample to blocks of at least 50 Mgas raises those values to 128 and 242 ms, across 496 payloads. Nethermind-2’s import build had 942 successful payloads, with a median of 35 ms and a 95th percentile of 64 ms.

After catch-up, the 95th percentile for large blocks under XEN ranged from **77 to 579 ms** across nodes. Geth-1’s import build processed 646 Mgas/s. We calculate this as total gas divided by successful response time. This excludes idle time between blocks, so it does not measure sustainable chain capacity.

The [supporting table](README.md#payload-processing-results) gives the per-node medians, tail timings, sample counts, builds and throughput for these intervals.

The large-block comparison matters because near-empty blocks can lower the overall median. However, filtering on gas still does not match the number of state accesses. Some MPT-only samples are also brief or use earlier builds. These measurements describe processing during migration. They do not isolate the overhead of maintaining two trees.

Successful timings also leave out periods when a node stopped validating. Across all raw calls, including retries and other branches, there were 32,983 `SYNCING`, 27 `ACCEPTED`, 392 `INVALID` and 2,032 `ERROR` responses. We consider the failures and gaps in successful processing alongside the activation results below.

## CPU and memory use

The following plot places resource use on the full migration timeline, including activation. CPU is shown in core equivalents, with EL use separate from host activity. For memory, the solid line shows total cgroup usage. The dashed line is RSS, and the dotted line follows the container limit. The display uses ten-minute mean CPU and peak memory values. Gaps remain visible.

![Execution CPU and memory with phase boundaries and incidents](figures/05-resources.png)

Across the main completed runs, mean EL CPU use over conversion and catch-up ranged from **2.05 to 3.85 cores**. Usage varied by phase. Geth-1, for example, averaged 3.30 cores during leaves/build, 4.68 during its second check, and 1.51 during replay. It averaged 0.32 cores during dual-tree processing under XEN on the later build. Host activity also includes Lighthouse and tooling, which helps explain the difference between the two CPU lines.

The table summarizes the full conversion windows. Coverage indicates how much of the available host sampling grid also has EL CPU or memory data.

| Run | EL cores mean/p95 | Host cores mean/p95 | RSS p95/peak GiB | Usage peak GiB | CPU/memory coverage |
| --- | --- | --- | --- | --- | --- |
| besu-1/import | 3.45/7.42 | 4.03/7.15 | 8.89/9.95 | 16.00 | 99.9%/100.0% |
| besu-1/self | 3.85/8.15 | 4.37/8.69 | 10.89/11.47 | 16.00 | 100.0%/100.0% |
| besu-2/import | 3.20/6.35 | 3.91/6.71 | 21.23/30.49 | 32.00 | 100.0%/100.0% |
| geth-1/import | 2.35/5.79 | 3.40/6.22 | 10.74/11.37 | 16.00 | 86.9%/87.1% |
| geth-2/import | 2.94/7.03 | 4.11/6.43 | 10.39/11.08 | 32.00 | 73.8%/74.0% |
| geth-3/self | 3.78/7.44 | 4.96/6.66 | 8.32/8.52 | 16.00 | 41.2%/41.5% |
| nethermind-1/import | 2.85/6.25 | 4.26/6.09 | 15.43/15.76 | 16.00 | 80.8%/86.7% |
| nethermind-1/self | 2.05/3.75 | 2.85/3.85 | 13.86/14.93 | 16.00 | 81.3%/81.4% |
| nethermind-2/import | 2.57/5.41 | 3.75/5.49 | 28.37/29.36 | 32.00 | 75.2%/75.4% |

Memory use was closer to the assigned limits. Nethermind-1’s import reached **15.76 GiB RSS** under its 16 GiB cap and had 28 host OOM-kill increments during the run. Several other runs reached their cgroup allowance even with lower RSS. This is why RSS alone gives an incomplete picture of memory headroom: total usage also includes other charged memory, such as file cache. Java heap errors are a separate failure, and host OOM counters alone do not identify which process was killed.

The measurements have uneven coverage. For example, Geth-3 has memory data for only 41.5% of its conversion window. Its measured peak may miss earlier usage. Short CPU counter-derived rates also sometimes exceed the configured quota. Their cause is unresolved. The table reports the measured interval statistics rather than adjusting those values to the quota.

## Additional disk space during PBT conversion

A node needs room for the existing state, the new tree, and any intermediate files. We take the last available data directory size before a run. We compare it with the largest size observed through catch-up. The plot below shows this baseline and increase, with conversion inputs on a separate axis.

![Datadir baseline and additional peak space through PBT conversion](figures/06-disk-space.png)

The measured increase ranged from **196 to 684 GiB** across the main runs. Geth-3’s self-conversion added 405 GiB, while Nethermind-2’s import added 684 GiB. Import input mounts held about 163 GiB. Some later self-conversions retained these files. Some baselines also included a previous PBT. Their increases do not describe a fresh MPT-to-dual-tree database.

These are sampled peaks: datadir sizes update roughly every 30 minutes and can miss shorter spikes. They include replay and background database work, as well as PBT building. Physical IO measurements also cover the host’s `vda` device. For example, Geth-1’s write-nodes interval averaged 372 MiB/s of writes and 2,354 IOPS. Mean host IO waiting pressure was 19%.

Disk use fell after activation for some nodes. Geth-1’s last pre-fork datadir was 1,572 GiB, compared with a post-fork minimum of 1,196 GiB. That reduction includes activity over the later interval rather than an instantaneous cleanup measurement. It comes after activation, so it does not reduce the space needed to prepare the tree and reach activation.

## Root agreement, activation and recovery

Alongside performance, we compared PBT roots at shared block hashes. Across historical replay and live blocks, **1,478 comparison samples covering 1,128 distinct heights had no divergent roots**. Each sample included between two and nine nodes. Participation varied, and monitoring gaps prevent extending this result to every client at every block.

All nine nodes returned `VALID` for the first PBT payload at 09:00 UTC on 29 October. The two 16 GiB Geth nodes then suffered OOM kills within roughly four minutes, followed later by the 32 GiB node. Recovery used changed builds and, eventually, measured 64 GiB limits on all three. Each Besu and Nethermind node processed 7,278 successful post-fork payloads, compared with 994 for Geth-2.

Geth-2’s gap between successful responses began on 29 October at 10:12:12 UTC. It ended on 30 October at 11:46:48 UTC. The gap lasted **25 hours and 35 minutes**. This measures the gap in successful responses, rather than exact process downtime. The [incident report](https://github.com/ethpandaops/glamsterdam-devnets/blob/ffa525d66772c9e80dfa44b664a7d29da9d828b3/md/pbt-1-activation-incident-2026-10-29.md) describes the Geth startup and Erigon commitment-step recovery problems.

The first post-fork epoch finalized at 09:12:47 UTC. Later, checkpoint advancement had a gap of **57.6 minutes**, from 12:11:59 to 13:09:35 UTC. Thus, agreement on the first PBT payload was only the start of the activation test. Continued validation and recovery after restart need to work as well.

## Discussion and next steps

The main result is that a node can prepare PBT and catch up while continuing to validate a running chain. In these runs, the time required was measured in hours. However, starting earlier from an older snapshot can create a substantial replay backlog. Comparing import speeds alone misses that part of the migration.

The resource results also show why the full transition matters. Completing preparation within a memory limit does not tell us whether activation and restart will fit within the same limit. The Geth failures make this a concrete requirement for further testing. Similarly, operators need to account for the peak datadir and input files before relying on later cleanup to release space.

The next comparison should hold builds and workloads fixed. Both routes should use matched anchors. Each resource limit should remain in place through activation and restart. We should also test interruptions during verification and replay, along with missing BALs. Other tests should cover reorgs across activation and recovery after MPT cleanup. Continuous collection of shared-hash roots would improve coverage of the periods missed by the monitor.

## Assumptions and limitations

- **This is one rehearsal.** Builds changed, operators restarted attempts, and some nodes restored state. The results do not establish client rankings or minimum hardware requirements.
- **The workload is specific to this devnet.** Synthetic replay and XEN stress exercise different state-access patterns from ordinary mainnet traffic. The separate 8-core/32 GiB mainnet benchmark is excluded.
- **Telemetry is incomplete.** Container metrics start late, execution metrics have outages, and the monitor has about 39 hours of gaps. BALs are sampled, Nethermind self catch-up is inferred, and Erigon preparation is incompletely documented. RPC headers end before activation. Later processing uses Xatu and logs.

## Reproducing the analysis

The chain ended at block 24,558,379 on 30 October at 14:11:48 UTC, with telemetry continuing later. The analysis follows a connected execution chain and takes the first successful response per node and block hash. The [code and methodology](README.md) document selection, coverage and phase boundaries. They also explain differences from the earlier website report. The code regenerates all six figures and comparison tables from the archive.
