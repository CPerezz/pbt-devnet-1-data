# Goal: devnets page — pbt-devnet-1

Add a `devnets/` section to the PBT site whose first entry, `devnets/pbt-devnet-1/`, is an interactive data summary of the terminated devnet built the benchmarks way (hand-rolled SVG sections on a nine-day clock, JSON under `uploads/devnets/pbt-devnet-1/`, provenance on every number), with short context-first copy and a conclusions block (self-conversion as the default and the end of snapshots, hardware far below EIP-7870, the fork as the easy part, geth's post-fork cost as client work).

- Shared understanding: `facts.md` (22 facts, all accepted 2026-11-02).
- Execution plan: `plan.md` (approved 2026-11-02).

## Done when

All 22 facts hold on the rendered page: `uploads/devnets/check.py` passes, the browser smoke (sections rendered, every `.num` resolves, no console errors, 1280 px and 390 px) passes, the page and index are on a feature branch with an open PR and a local preview, and the vault records the outcome. Nothing merged or deployed until Anon says so.
