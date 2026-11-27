# Goal: the pbt-devnet-1 article — "Migrating Ethereum's state live, in an afternoon, on half the recommended hardware"

Rewrite `~/dev/articles/pbt-devnet-1-migration/` on the final dataset (through 2026-10-30 22:00, fork included) as a figure-first article whose thesis is: the migration is done, it ran under a load mainnet cannot produce, on half the hardware EIP-7870 recommends, in an afternoon by self-conversion, with the chain never losing finality and every failure being plumbing that was fixed during the devnet.

- Shared understanding: `facts.md` (23 accepted facts; f07/f14 amended per Anon).
- Execution plan: `plan.md` (approved 2026-10-31 via Plannotator; skeleton of 14 sections, 21 data figures + 2 diagrams, three gated rounds).
- Interview and facts provenance: `interview-result.json`, `facts-result.json`.

## Done condition

Round 2 (all 23 figures generated from `make_figures.py`, reviewed and approved as a captions-only page) and round 3 (the writeup, approved) are both gated green in Plannotator; `check.py` passes (word count 2,200–2,800, every figure referenced exists, headings in the agreed order, exact title, no dataset link, quoted numbers ⊂ `figures/numbers.json`); `build_site.py` renders `index.html`; the ethresear.ch version and the X thread draft exist next to the article; the vault records the outcome. Nothing is deployed or posted until Anon says so.
