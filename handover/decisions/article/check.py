#!/usr/bin/env python3
"""Acceptance checks for the pbt-devnet-1 article (plan step 4). Exit 1 on any failure."""
import json
import os
import re
import sys

ART = os.path.expanduser("~/dev/articles/pbt-devnet-1-migration")
MD = os.path.join(ART, "pbt-devnet-1-migration.md")
TITLE = "Migrating Ethereum's state live, in an afternoon, on half the recommended hardware"
HEADINGS = ["What happened", "A load mainnet cannot produce", "Half the recommended hardware", "Two ways to build the tree",
            "Snapshot import", "Self-conversion", "The best run", "Performance while migrating", "Two trees at the head",
            "The fork", "What broke", "What a node needs", "The network never noticed", "What I take from it"]
FIGS = ["f1-scoreboard", "d1-lifecycle", "f2-timeline", "f3-load-vs-mainnet", "f4-throughput", "f5-hardware", "d2-two-methods",
        "f6-import-phases", "f7-self-phases", "f8-best-run-matrix", "f9-processing-by-state", "f10-replay-rate", "f11-import-vs-self",
        "f12-processing-timeline", "f13-fork-crossing", "f14-after-the-fork", "f15-failures", "f16-machines-by-state",
        "f17-memory-timeline", "f18-memory-composition", "f19-disk", "f20-network", "f21-operator-box"]
# Numbers the prose quotes that must match figures/numbers.json (figure, key, rendering in the text).
SPOT = [("f1", "pairwise_comparisons", "34,391"), ("f1", "divergences", "zero divergences"), ("f1", "sampled_heights", "1,478"),
        ("f4", "mgas_s_before_load", "7.7"), ("f4", "mgas_s_under_load", "8.7"), ("f4", "mgas_s_after_fork", "7.2"),
        ("f6-import-phases", "geth-1/import t_core", "2h15m"), ("f6-import-phases", "geth-1/import t_total", "6h03m"),
        ("f6-import-phases", "nethermind-1/import t_core", "2h11m"), ("f6-import-phases", "nethermind-1/import t_total", "3h59m"),
        ("f6-import-phases", "besu-1/import t_core", "3h31m"), ("f6-import-phases", "besu-1/import t_total", "6h01m"),
        ("f7-self-phases", "geth-3/self t_core", "2h39m"), ("f7-self-phases", "geth-3/self t_total", "2h42m"),
        ("f7-self-phases", "besu-1/self t_total", "2h41m"), ("f7-self-phases", "nethermind-1/self t_core", "4h57m"),
        ("f7-self-phases", "nethermind-1/self t_total", "5h01m"),
        ("f14", "geth-1 disk_released_gib", "376"), ("f14", "geth-3 disk_released_gib", "354"), ("f14", "besu-1 disk_released_gib", "216"),
        ("f20", "missed", "4,497"), ("f20", "longest_finality_gap_min", "58"), ("f20", "worst_finality_lag_epochs", "twelve epochs"),
        ("f20", "missed_with_all_nine_validating", "59 slots")]

fails = []
md = open(MD).read()
if not md.startswith(f"# {TITLE}\n"):
    fails.append("title")
prose = re.sub(r"!\[.*?\]\(.*?\)", "", md, flags=re.S)
words = len(prose.split())
caps = re.findall(r"!\[(.*?)\]\(figures/([^)]+)\)", md, re.S)
cap_words = sum(len(c.split()) for c, _ in caps)
if not 2200 <= words <= 2800:
    fails.append(f"prose words {words} outside 2,200–2,800")
files = [f for _, f in caps]
if [os.path.splitext(f)[0] for f in files] != FIGS:
    fails.append(f"figure order/set: {files}")
for f in files:
    if not os.path.exists(os.path.join(ART, "figures", f)):
        fails.append(f"missing {f}")
h2 = re.findall(r"^## (.+)$", md, re.M)
if len(h2) != len(HEADINGS) or any(not h.startswith(p) for h, p in zip(h2, HEADINGS)):
    fails.append(f"headings: {h2}")
if "pbt-devnet-1-data" in md:
    fails.append("dataset repo mentioned")
if "ethPandaOps" not in md:
    fails.append("ethPandaOps not thanked")
num = json.load(open(os.path.join(ART, "figures", "numbers.json")))
for fig, key, text in SPOT:
    v = num.get(fig, {}).get(key)
    if v is None:
        fails.append(f"numbers.json lacks {fig}/{key}")
    elif text not in md:
        fails.append(f"text lacks {text!r} ({fig}/{key} = {v})")
    else:
        digits = re.sub(r"[^0-9]", "", text)
        if digits and digits not in re.sub(r"[^0-9]", "", str(v)) and text.split()[0] not in ("zero", "twelve"):
            fails.append(f"{text!r} ≠ numbers.json {fig}/{key} = {v}")
print(f"prose {words} words · captions {cap_words} words in {len(caps)} figures · {len(h2)} sections")
for f in fails:
    print("FAIL", f)
sys.exit(1 if fails else 0)
