# Migrating Ethereum's state live, in an afternoon, on half the recommended hardware

Work is underway to replace Ethereum’s Merkle-Patricia trie (MPT) with the Partitioned Binary Tree (PBT). The new structure described in [EIP-8297](https://eips.ethereum.org/EIPS/eip-8297) aims to reduce state proof sizes and make future upgrades easier. However, this change requires a state migration. All the existing accounts, storage and code must be moved to the new tree.

For this, we propose the offline migration specified in [EIP-8347](https://eips.ethereum.org/EIPS/eip-8347). While a node builds the PBT tree, the chain continues producing blocks and validating them against the MPT. The node must apply those changes to the new tree and catch up with the head. It then maintains both trees until the new commitment becomes active. This is where the "offline" concept comes from. The node keeps using the MPT as normal, while maintaining the PBT offline.

In this report, we analyze a devnet that ran from 22 to 30 October 2026. It used the Glamsterdam spec and state derived from mainnet. The devnet included four execution clients: Geth, Besu, Nethermind and Erigon. We tested two ways of preparing the new tree, followed by a long period of dual-tree processing. The results and figures can be [reproduced from this repository](https://github.com/CPerezz/pbt-devnet-1-data/blob/main/report/README.md).

### TL;DR

- The PBT conversion took **roughly 3–6 hours**, including updating the new state to the chain head.
- The chain kept producing blocks while nodes built and maintained both trees. Before the PBT fork activation, per-node median `engine_newPayload` response times were **34–180 ms** for `VALID` responses.
- Clients produced **matching state roots at 1,128 sampled block heights**. All nine nodes successfully crossed the PBT fork.

This rehearsal showed that **migrating to PBT is feasible on mainnet**, even for lower-resource nodes and under transaction loads slightly higher than average mainnet. **Hardening and testing work** remains, but this is a **very positive result** toward showing that the migration can be performed live without stopping the chain.

## How does offline migration work?

The Partitioned Binary Tree (PBT) replaces Ethereum’s Merkle-Patricia trie (MPT) with a binary tree containing accounts, storage and chunked code. The layout aims to reduce witness sizes and proving costs. [EIP-8297](https://eips.ethereum.org/EIPS/eip-8297) describes the tree, while [EIP-8347](https://eips.ethereum.org/EIPS/eip-8347) describes the migration.

The migration starts from a finalized anchor block whose MPT commitment is already known. The node then goes through the following steps:

1. **Prepare the PBT.** Obtain the original account and storage keys, or preimages. Then convert the local state or import a supplied snapshot.
2. **Verify the result.** Check the PBT’s internal consistency and reconstruct the anchor’s MPT commitment. The second check connects the converted state to the node’s own chain. Recomputing the PBT root and matching the supplied value only checks internal consistency.
3. **Catch up.** Apply block access lists (BALs) from the anchor onwards while the node continues processing live blocks with MPT.
4. **Maintain both trees.** Once PBT reaches the head, update both trees and compare shadow PBT roots across clients. MPT continues to be used for block validation until the fork.
5. **Activate PBT.** Switch the canonical commitment at the fork. Retain MPT until finalization so the node can handle a reorg across activation.

![Live processing alongside PBT preparation and activation](https://raw.githubusercontent.com/CPerezz/pbt-devnet-1-data/main/report/figures/01-migration-process.png)

## How was the devnet set up?

The [experiment](https://github.com/ethpandaops/glamsterdam-devnets/blob/ffa525d66772c9e80dfa44b664a7d29da9d828b3/md/pbt-1-experiment.md) tested PBT preparation, catch-up, root agreement and activation while the chain kept running. There were three Geth nodes and two nodes for Nethermind, Besu and Erigon. Every node ran Lighthouse, with 256 validators per node and 2,304 in total.

All hosts were identical DigitalOcean machines with 16 vCPUs and a Xeon Gold 6548N. Each had approximately 125.8 GiB RAM and a 2.31 TiB ext4 disk. Each EL container was limited to **eight CPUs** and **16 or 32 GiB** of memory. The [deployment configuration](https://github.com/ethpandaops/glamsterdam-devnets/tree/ffa525d66772c9e80dfa44b664a7d29da9d828b3/ansible/inventories/pbt-1) and archived container records describe these settings.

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

After the anchor, we had a heavy I/O window of 50,400 blocks. This is what the nodes importing the snapshot had to replay. Consensus genesis followed, with two distinct windows that nodes needed to process while maintaining both trees. First came normal load targeting average mainnet operation, followed by a XEN-style load that stressed the state tree. This is a known stress case on mainnet for state access.

![Chain eras and measured workload intensity](https://raw.githubusercontent.com/CPerezz/pbt-devnet-1-data/main/report/figures/02-workload-summary.png)

## PBT conversion time depends on the anchor and replay workload

The PBT conversion has two main parts. First, the node builds the new tree from the anchor and verifies it is correct. This can be done by self-conversion or snapshot import. We call this the **build** phase. Second, the node applies block access lists (BALs) to the new tree until it reaches the chain head. We call this the **replay** phase. The following plot shows build and replay time for each run.

![Build and replay times for PBT conversion runs](https://raw.githubusercontent.com/CPerezz/pbt-devnet-1-data/main/report/figures/03-conversion-times.png)

Self-conversion performed much better than initially expected. In Geth and Besu, self-conversion took less time in total than the import route. Replay explains much of this variation. Geth-1 imported at the anchor block and spent 3.80 hours replaying the storage-heavy synthetic range. Geth-3 started much later, at block 24,503,830, and caught up in about three minutes despite slightly longer build work. Besu showed the same broad pattern, while Nethermind did not. Anchor age and the intervening workload can therefore matter more than build speed alone.

Some completed runs followed unsuccessful attempts. Nethermind resumed replay after memory failures, while Besu’s earlier imports included Java heap exhaustion. Clients had to deploy fixes in flight, which then resulted in successful conversion. Figure 3 shows only these successful conversions.

## Live block processing during migration

Another important question is whether the chain can keep producing blocks and nodes can validate them throughout the migration. To answer this, we measured how long the EL took to return `VALID` to the consensus client for successful `engine_newPayload` responses.

The plot below shows the median and 95th percentile for blocks using at least 50 Mgas.

![Successful payload processing by node, conversion route and workload](https://raw.githubusercontent.com/CPerezz/pbt-devnet-1-data/main/report/figures/04-validation-times.png)

The chain kept producing blocks and nodes kept validating them while building PBT and maintaining both trees, including under the heavier XEN load. Across all plotted nodes and phases, both median and p95 processing times remained below one second.

Under the average mainnet load, dual-tree processing was generally comparable to—and often faster than—the conversion phase. XEN increased processing times on every node relative to the average-load dual-tree period, but p95 remained below 600 ms. Because builds, workloads and conversion routes differed, these trends do not isolate the overhead of maintaining two trees.

Detailed results are available in the [supporting table](https://github.com/CPerezz/pbt-devnet-1-data/blob/main/report/README.md#payload-processing-results).

## CPU and memory use

How about resources? The following plot shows CPU and memory use across the migration and activation. CPU is measured in core equivalents, while memory is the total counted against the container limit.

![Execution CPU and memory with phase boundaries and incidents](https://raw.githubusercontent.com/CPerezz/pbt-devnet-1-data/main/report/figures/05-resources.png)

CPU was not the main constraint during conversion and catch-up. Nodes used **2.05–3.85 cores on average** out of their eight-core allowance. Demand varied by phase and generally fell once conversion and replay completed.

Memory was tighter. Several runs reached their container limit, and Nethermind-1 recorded host OOM-kill increments while operating under a 16 GiB cap. This was later fixed with a client release.

The Geth traces change after activation. All three nodes suffered OOM kills under their initial 16 or 32 GiB limits. During recovery, we deployed new Geth builds and raised their memory limits to 64 GiB. This is why the plotted caps and memory use rise above the initial limits. We discuss the incident further below.

## Additional disk space during PBT conversion

Nodes need additional room for the new tree and any intermediate files. We take the last available data directory size before a run and compare it with the largest size observed during the migration. The plot below shows this baseline and increase, with conversion inputs on a separate axis.

![Datadir baseline and additional peak space through PBT conversion](https://raw.githubusercontent.com/CPerezz/pbt-devnet-1-data/main/report/figures/06-disk-space.png)

The datadir grew by **196–684 GiB** across the main runs. Snapshot imports also used about **163 GiB** of separate input storage. The main takeaway is that operators need several hundred GiB of headroom beyond the existing datadir for the migration.

These values are observed peaks, not minimum hardware requirements. Some runs already contained a previous PBT or retained input files, and the roughly 30-minute sampling interval may miss brief spikes.

## Root agreement, activation and recovery

Alongside performance, we compared PBT roots at shared block hashes. Across historical replay and live blocks, **1,478 comparison samples covering 1,128 distinct heights had no divergent roots**. Each sample included between two and nine nodes. Participation varied, and monitoring gaps prevent extending this result to every client at every block.

All nine nodes returned `VALID` for the first PBT payload at 09:00 UTC on 29 October. The two 16 GiB Geth nodes then suffered OOM kills within roughly four minutes, followed later by the 32 GiB node. Recovery used changed builds and, eventually, measured 64 GiB limits on all three. Each Besu and Nethermind node processed 7,278 successful post-fork payloads, compared with 994 for Geth-2. The [incident report](https://github.com/ethpandaops/glamsterdam-devnets/blob/ffa525d66772c9e80dfa44b664a7d29da9d828b3/md/pbt-1-activation-incident-2026-10-29.md) describes the Geth startup and Erigon commitment-step recovery problems.

## Assumptions and limitations

- **This is one rehearsal.** Builds changed, operators restarted attempts, and some nodes restored state. The results do not establish client rankings or minimum hardware requirements.
- **The workload is specific to this devnet.** Synthetic replay and XEN stress exercise different state-access patterns from ordinary mainnet traffic. The separate 8-core/32 GiB mainnet benchmark is excluded.
- **Telemetry is incomplete.** Container metrics start late, execution metrics have outages, and the monitor has about 39 hours of gaps. BALs are sampled, Nethermind self catch-up is inferred, and Erigon preparation is incompletely documented. RPC headers end before activation. Later processing uses Xatu and logs.

## Reproducing the analysis

The chain ended at block 24,558,379 on 30 October at 14:11:48 UTC, with telemetry continuing later. The analysis follows a connected execution chain and takes the first successful response per node and block hash. The [code and methodology](https://github.com/CPerezz/pbt-devnet-1-data/blob/main/report/README.md) document selection, coverage and phase boundaries. The code regenerates all six figures and comparison tables from the archive.
