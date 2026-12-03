#!/usr/bin/env python3
"""Recompute the report from local inputs; run from any working directory.

The optional --summary is an audit export, not an input to regeneration.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("MPLCONFIGDIR", str(HERE / ".mplconfig"))
os.environ.setdefault("XDG_CACHE_HOME", str(HERE / ".cache"))
os.environ.setdefault("SOURCE_DATE_EPOCH", "1796256000")


def number(value, digits=2):
    """Keep missing values visibly different from zero."""
    return "—" if value is None else f"{value:,.{digits}f}"


def table(headers, rows):
    def line(cells):
        return "| " + " | ".join(str(c).replace("|", "\\|").replace("\n", " ") for c in cells) + " |"
    return "\n".join([line(headers), line(["---"] * len(headers)), *(line(r) for r in rows)])


def build_label(value):
    hashes = re.findall(r"(?:0x)?([0-9a-f]{7,40})(?=$|[-/])", str(value or ""))
    return hashes[-1][:9] if hashes else str(value or "unrecorded")[:12]


def report_tables(data):
    """All table cells are taken from the same calculations as the figures."""
    tables = {}
    runs = [r for r in data["runs"] if r["status"] in ("valid", "reference") and r["method"] in ("import", "self")]
    tables["runs"] = table(
        ["Run (EL GiB)", "Build / anchor", "Core h", "Replay h", "Total h", "Head evidence"],
        [[f'{r["run_id"]} ({r["cap_gib"]})' + (" [old build]" if r["status"] == "reference" else ""),
          f'{r["build"]} / {int(r["anchor_block"]):,}', number(r["core_h"]), number(r["replay_h"]), number(r["total_h"]),
          r.get("endpoint_kind", "unobserved")]
         for r in runs])
    tables["workloads"] = table(
        ["Window", "Gas/tx block samples", "State-access samples", "Mgas/block", "Tx/block", "Storage writes/block", "Storage reads/block"],
        [[("Mainnet " if r["chain"] == "mainnet" else "") + r["period"],
          number(r["blocks"], 0), number(r["bal_samples"], 0), number(r["mgas"], 2),
          number(r["txs"], 1), number(r["slot_writes"], 1), number(r["slot_reads"], 1)]
         for r in data["workloads"] if r["period"] != "bloat (pre-anchor)"])
    resource_rows = [r for r in data["disk"] if r["status"] == "valid"]
    tables["resources"] = table(
        ["Run", "EL cores mean/p95", "Host cores mean/p95", "RSS p95/peak GiB", "Usage peak GiB", "CPU/memory coverage"],
        [[r["run_id"], f'{number(r["cpu_mean"])}/{number(r["cpu_p95"])}',
          f'{number(r["host_cpu_mean"])}/{number(r["host_cpu_p95"])}',
          f'{number(r["rss_p95_gib"])}/{number(r["rss_peak_gib"])}', number(r["usage_peak_gib"]),
          f'{number(100*r["cpu_samples"]/r["samples"], 1)}%/{number(100*r["memory_samples"]/r["samples"], 1)}%']
         for r in resource_rows])
    tables["disk"] = table(
        ["Run", "Baseline/peak GiB", "Extra GiB", "Input peak GiB", "Min free GiB", "Physical read/write GiB", "IO coverage"],
        [[r["run_id"], f'{number(r["baseline_gib"], 1)}/{number(r["peak_gib"], 1)}', number(r["extra_gib"], 1),
          number(r["input_peak_gib"], 1), number(r["free_min_gib"], 1),
          f'{number(r["physical_read_gib"], 1)}/{number(r["physical_written_gib"], 1)}',
          f'{number(100*r["io_covered_seconds"]/r["duration_s"], 1)}%' if r["io_covered_seconds"] is not None else "—"]
         for r in resource_rows])
    # The plotted dominant build selection is retained for this comparison.
    latency = [r for r in data["latency_plot"] if r["phase"] == "Dual tree" and r["workload"] == "XEN load"]
    tables["latency"] = table(
        ["Node / gas subset", "Build", "VALID n", "Median ms", "p95 ms", "p99 ms", "Mgas/s"],
        [[r["host"] + (" / all" if r["subset"] == "all" else " / ≥50 Mgas"), build_label(r["build"]), number(r["n"], 0),
          number(r["median_ms"], 1), number(r["p95_ms"], 1), number(r["p99_ms"], 1), number(r["mgas_per_s"], 1)]
         for r in latency])
    tables["migration_latency"] = table(
        ["Node", "VALID n", "Median ms", "p95 ms", "p99 ms"],
        [[r["host"], number(r["n"], 0), number(r["median_ms"], 1),
          number(r["p95_ms"], 1), number(r["p99_ms"], 1)]
         for r in data["migration_latency"] if r["subset"] == "all"])
    tables["activation"] = table(
        ["Node", "First VALID post-fork (UTC)", "Post-fork VALID blocks", "Post-fork host OOM increments"],
        [[r["host"], r["first_valid_postfork"] or "unobserved", number(r["postfork_valid"], 0),
          number(r["postfork_oom_kills"], 0) if r["postfork_oom_kills"] is not None else "none recorded"] for r in data["activation"]])
    return tables


def update_tables(post, tables):
    content = post.read_text()
    for name, value in tables.items():
        start, end = f"<!-- table:{name} -->", f"<!-- /table:{name} -->"
        pattern = re.escape(start) + r".*?" + re.escape(end)
        if start in content:
            content, count = re.subn(pattern, lambda _: start + "\n\n" + value + "\n\n" + end, content, flags=re.S)
            if count != 1:
                raise ValueError(f"Expected one table block for {name}, got {count}")
    post.write_text(content)


def validate(data, post):
    for run in data["runs"]:
        if run.get("core_h") is not None and run.get("replay_h") is not None:
            assert abs(run["core_h"] + run["replay_h"] - run["total_h"]) < 1e-8, run["run_id"]
    for row in data["latency"]:
        assert sum(row.get(k, 0) for k in ("n_first_valid", "n_syncing", "n_accepted", "n_invalid", "n_error", "n_other")) == row["n_total"], row
        if row["n"]:
            assert row["median_ms"] <= row["p95_ms"] <= row["p99_ms"], row
    for row in data["migration_latency"]:
        assert row["median_ms"] <= row["p95_ms"] <= row["p99_ms"], row
    for row in data["disk"]:
        if row["baseline_gib"] is not None:
            assert abs(row["peak_gib"] - row["baseline_gib"] - row["extra_gib"]) < 1e-8, row["run_id"]
        if row["io_covered_seconds"] is not None:
            assert 0 <= row["io_covered_seconds"] <= row["duration_s"] + 1e-6, row["run_id"]
    grouped = {}
    for row in data["latency"]:
        grouped.setdefault((row["host"], row["phase"], row["workload"], row["build"]), {})[row["subset"]] = row
    for rows in grouped.values():
        if "all" in rows and "large" in rows:
            assert rows["large"]["n"] <= rows["all"]["n"]
    content = post.read_text()
    links = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", content)
    local = [link for link in links if not re.match(r"https?://", link)]
    assert len(local) == 5, f"Expected five numbered figures, found {len(local)}"
    for link in local:
        path = post.parent / link
        assert path.is_file(), f"Missing figure: {path}"
        assert path.with_suffix(".svg").is_file(), f"Missing SVG: {path}"
    assert not re.search(r"\b(?:TODO|TBD|PLACEHOLDER)\b", content), "Unfinished post placeholder"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", type=Path, help="Optional JSON export of the shared calculations")
    args = parser.parse_args()
    from analysis import analyze
    from plots import make_figures

    data = analyze()
    make_figures(data, HERE / "figures")
    tables = report_tables(data)
    update_tables(HERE / "post.md", tables)
    update_tables(HERE / "README.md", tables)
    validate(data, HERE / "post.md")
    encoded = json.dumps(data, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    digest = hashlib.sha256(encoded.encode()).hexdigest()
    if args.summary:
        args.summary.resolve().write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    print(f"Generated five figures (PNG + SVG); validated post links and numerical invariants.")
    print(f"Analysis SHA-256: {digest}")


if __name__ == "__main__":
    main()
