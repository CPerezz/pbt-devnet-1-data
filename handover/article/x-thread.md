# X thread — pbt-devnet-1 (draft, not posted)

Images: `figures/<name>.png`. Post 1 carries the link to the web version.

---

**1/** Nine nodes, four clients, moved a mainnet-sized state from the Merkle-Patricia trie to the binary tree while the chain ran at 3× mainnet's load, on 16 GiB where EIP-7870 says 32–64 GB.

At the fork, all nine stood on one root. 34,391 root comparisons, zero divergences.

What the data says 🧵

📎 https://cperezz.github.io/articles/pbt-devnet-1-migration/
🖼 f1-scoreboard.png

**2/** The load: 7.7–8.7 Mgas/s sustained for nine days, 3.1–3.5× mainnet. Under the XEN pattern, 193-Mgas blocks writing ~2,000 storage slots and creating 222 contracts each, every other block near-empty.

EIP-1559 would never allow that shape on mainnet. Every migration time below was measured on a node validating it.

🖼 f3-load-vs-mainnet.png

**3/** The hardware: EIP-7870 recommends 32 GB (64 for an attester) and a 4 TB disk. Five of the devnet's execution containers were capped at 16 GiB, four at 32.

Peak datadir during a self-conversion, chain history included: 1.35–1.71 TiB. CPU: 3–5 of 16 cores while building.

🖼 f5-hardware.png

**4/** Two ways to build the tree.

Import: a 163 GB snapshot+preimages package produced elsewhere, verified against block N, then a week of blocks replayed from their access lists (52–58 k here).

Self-conversion: the node scans its own flat state, builds, and replays the few hundred blocks produced meanwhile.

🖼 d2-two-methods.png

**5/** Self-conversion, 16 GiB: geth-3 and besu-1 had a verified tree in 2h39m and were at the head in 2h42m / 2h41m. Replays: 2–3 minutes.

Imports reached the head in 3h59m–6h03m; half of that was the replay.

An afternoon, with the preimage file as the only input.

🖼 f7-self-phases.png

**6/** My read: the import path is likely going away. With a self-conversion this fast there is nothing left to produce, distribute, verify or consume, no anchor to wait on, and less to specify and operate.

The breakeven for geth is a 1.2-day-old snapshot. For Besu the import never wins.

🖼 f11-import-vs-self.png

**7/** The fork (10-29 09:00 UTC, block 24,551,102): one root, 100 % participation, no missed slot at the boundary. Window closed 19 min later.

The disposal gave back 354–376 GiB per geth node, 216–222 per Besu node.

🖼 f14-after-the-fork.png

**8/** Plainly: on the binary tree alone, Nethermind processes a full block in 0.7× the time it took with two trees under load, Besu 0.9–1.0×, erigon 0.9–1.2×, geth 2.6–3.1×.

That is geth's code path today, not the design. The clearest piece of client work the devnet left behind.

🖼 f9-processing-by-state.png

**9/** Things broke, none of it the migration: no wrong root, no lost state, no replay that could not resume.

What broke was plumbing: a geth post-fork memory bug and an unrecoverable restart path (#79–#85, fixed in 30 h), Nethermind replay OOMs (memory-budget build), Besu's replay (batched: 10× faster), erigon builds.

🖼 f15-failures.png

**10/** For operators: 16 GiB worked on every client, 32 GB is comfortable. 0.5–2.5 TiB written per migration; disk is about endurance, not size.

The network: 99 % of missed slots fell in hours with a node down; finality paused once, 58 min on fork day, five nodes out at once. It never broke.

Thanks @ethPandaOps and the geth, Nethermind, Besu and erigon teams.

🖼 f21-operator-box.png
