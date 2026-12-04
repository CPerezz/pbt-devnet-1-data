"""Publication figures for the rehearsal report.

All selection, units, phases and aggregation are supplied by ``analysis.analyze``.
This module only lays out the resulting records.  PNGs and editable SVGs are
written together, with deterministic SVG identifiers and no embedded dates.
"""
from __future__ import annotations

from pathlib import Path
import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Patch
import numpy as np
import pandas as pd
import seaborn as sns


CLIENT_COLORS = {
    "geth": "#0072B2",
    "nethermind": "#D55E00",
    "besu": "#009E73",
    "erigon": "#CC79A7",
}
HOSTS = ["geth-1", "geth-2", "geth-3", "nethermind-1", "nethermind-2", "besu-1", "besu-2", "erigon-1", "erigon-2"]
CLIENT_NAMES = {"geth": "Geth", "nethermind": "Nethermind", "besu": "Besu", "erigon": "Erigon"}
ACTIVATION = pd.Timestamp("2026-10-29 09:00:00", tz="UTC")
LOAD = pd.Timestamp("2026-10-26 11:09:00", tz="UTC")


def style() -> None:
    sns.set_theme(context="paper", style="whitegrid", font="DejaVu Sans", font_scale=1.15)
    plt.rcParams.update({
        "figure.facecolor": "white", "axes.facecolor": "white",
        "axes.titleweight": "bold", "axes.labelcolor": "#30343B",
        "text.color": "#20242B", "grid.alpha": .28, "grid.linewidth": .6,
        "axes.spines.top": False, "axes.spines.right": False,
        "svg.fonttype": "none", "svg.hashsalt": "pbt-devnet-1-report",
        "savefig.facecolor": "white", "savefig.dpi": 180,
    })


def _save(fig, output: Path, name: str) -> None:
    output.mkdir(parents=True, exist_ok=True)
    fig.savefig(output / f"{name}.png", bbox_inches="tight", pad_inches=.20, metadata={"Software": "pbt-devnet-1 report"})
    fig.savefig(output / f"{name}.svg", bbox_inches="tight", pad_inches=.20, metadata={"Date": None, "Creator": "pbt-devnet-1 report"})
    # Matplotlib emits trailing spaces in multiline SVG path attributes.
    # Normalize them so generated sources pass the repository whitespace check.
    svg = output / f"{name}.svg"
    svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n")
    plt.close(fig)


def _client(host: str) -> str:
    return host.split("-")[0].lower()


def _color(host: str) -> str:
    return CLIENT_COLORS.get(_client(host), "#6B7280")


def _finite(value) -> bool:
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _light(color, amount=.56):
    rgb = np.array(matplotlib.colors.to_rgb(color))
    return tuple(rgb + (1 - rgb) * amount)


def _box(ax, x, y, w, h, label, *, face="#ECF0F4", edge="#65717E", size=11):
    p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.045,rounding_size=0.10",
                      facecolor=face, edgecolor=edge, linewidth=1.2)
    ax.add_patch(p)
    ax.text(x + w/2, y + h/2, label, ha="center", va="center", fontsize=size, linespacing=1.35)


def _arrow(ax, a, b, **kwargs):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=13,
                               linewidth=1.3, color="#65717E", **kwargs))


def process_diagram(data: dict, output: Path) -> None:
    fig, ax = plt.subplots(figsize=(14.5, 5.2))
    ax.set(xlim=(-.1, 14.9), ylim=(-.35, 5.0))
    ax.axis("off")
    ax.text(.2, 4.72, "1  |  Preparing PBT while the live chain continues", fontsize=16, weight="bold")
    _box(ax, .25, 3.62, 11.55, .70, "Live MPT execution and canonical MPT commitment continue",
         face="#E5F2FA", edge=CLIENT_COLORS["geth"], size=12)
    ax.text(.25, 3.37, "Live chain", weight="bold", color=CLIENT_COLORS["geth"], fontsize=10)
    _box(ax, .25, 1.28, 1.8, 1.0, "Anchor state\n+ preimages", size=11)
    _box(ax, 2.55, 2.0, 2.25, .76, "Convert local state", face="#EDF5EC", edge="#547B50", size=11)
    _box(ax, 2.55, .8, 2.25, .76, "Import PBT snapshot", face="#EDF5EC", edge="#547B50", size=11)
    _arrow(ax, (2.08, 1.95), (2.50, 2.35))
    _arrow(ax, (2.08, 1.55), (2.50, 1.18))
    _box(ax, 5.3, 1.28, 1.8, 1., "Verify against\nanchor MPT root", size=11)
    _arrow(ax, (4.84, 2.35), (5.26, 1.97))
    _arrow(ax, (4.84, 1.18), (5.26, 1.55))
    _box(ax, 7.55, 1.28, 1.8, 1., "BAL catch-up\nto moving head", size=11)
    _arrow(ax, (7.15, 1.78), (7.50, 1.78))
    _box(ax, 9.8, 1.28, 1.95, 1., "Both trees active\nCompare PBT\nshadow roots", size=10.5)
    _arrow(ax, (9.40, 1.78), (9.75, 1.78))
    _box(ax, 12.25, 1.28, 2.2, 1., "Activation\nPBT commitment\nbecomes canonical", face="#FCEBD9", edge="#B76B13", size=10.5)
    _arrow(ax, (11.80, 1.78), (12.20, 1.78))
    _arrow(ax, (11.85, 3.97), (13.35, 2.34), connectionstyle="angle,angleA=0,angleB=90,rad=8")
    ax.text(13.35, .91, "Retain MPT for reorgs\nacross activation", ha="center", va="top", fontsize=10, color="#715226")
    _save(fig, output, "01-migration-process")


def workload_diagram(data: dict, output: Path) -> None:
    """Summarize the chain eras and their measured state-access intensity."""
    rows = {(r["chain"], r["period"]): r for r in data["workloads"]}
    synthetic = rows[("devnet", "synthetic N+1→genesis")]
    live = rows[("devnet", "live, before load")]
    xen = rows[("devnet", "live, XEN load")]

    fig, ax = plt.subplots(figsize=(14.2, 6.6))
    ax.set(xlim=(0, 14.2), ylim=(1.05, 7.6))
    ax.axis("off")
    ax.text(.35, 7.25, "2  |  Live chain workload", fontsize=18, weight="bold")
    ax.text(.35, 6.83,
            f"Gas stayed near 100 Mgas while storage writes varied {synthetic['slot_writes']/live['slot_writes']:.1f}×",
            fontsize=14, color="#30343B")

    # The schematic timeline follows the visual structure of the rehearsal deck.
    segments = [
        (.35, 2.55, "mainnet history\nto 24.35M", "#65717E", "white"),
        (2.98, 1.00, "bloat", "#C8CDD2", "#20242B"),
        (4.06, 1.25, "anchor N\n24,453,558", "#ECF0F4", "#20242B"),
        (5.39, 3.05, "synthetic replay\n50,400 prepared blocks", "#547B50", "white"),
        (8.52, 2.80, "average mainnet load\nfrom 22 Oct", CLIENT_COLORS["geth"], "white"),
        (11.40, 2.35, "XEN load\nfrom 26 Oct", "#B76B13", "white"),
    ]
    for x, w, label, face, text_color in segments:
        patch = FancyBboxPatch((x, 5.58), w, .82,
                               boxstyle="round,pad=0.02,rounding_size=0.08",
                               facecolor=face, edgecolor="none")
        ax.add_patch(patch)
        ax.text(x + w/2, 5.99, label, ha="center", va="center", fontsize=10.5,
                color=text_color, weight="normal", linespacing=1.25)
    ax.text(13.75, 5.42, "schematic, not to scale", ha="right", va="top",
            fontsize=8.5, color="#737A84")

    def summary_panel(x, title, row, face, edge, block_label):
        panel = FancyBboxPatch((x, 1.45), 4.18, 3.45,
                               boxstyle="round,pad=0.06,rounding_size=0.12",
                               facecolor=face, edgecolor=edge, linewidth=1.25)
        ax.add_patch(panel)
        ax.text(x + .25, 4.54, title, fontsize=13, weight="normal", color="#20242B", va="top")
        ax.text(x + .25, 4.13, block_label, fontsize=9.5, color="#5B6570", va="top")
        ax.text(x + .25, 3.40, f"{row['mgas']:.1f}", fontsize=25, weight="normal", color=edge, va="center")
        ax.text(x + 1.70, 3.40, "Mgas / block", fontsize=10.5, color="#30343B", va="center")
        ax.plot([x + .25, x + 3.93], [3.02, 3.02], color="#D9DDE3", linewidth=.9)
        ax.text(x + .25, 2.60, f"{row['slot_writes']:,.0f}", fontsize=18, weight="normal", color="#20242B", va="center")
        ax.text(x + 1.70, 2.60, "storage writes / block", fontsize=10.5, color="#30343B", va="center")
        ax.text(x + .25, 2.02, f"{row['slot_reads']:,.0f}", fontsize=18, weight="normal", color="#20242B", va="center")
        ax.text(x + 1.70, 2.02, "storage reads / block", fontsize=10.5, color="#30343B", va="center")
        ax.text(x + .25, 1.63, f"State-access sample: {row['bal_samples']:,.0f} blocks",
                fontsize=8.8, color="#737A84", va="bottom")

    summary_panel(.35, "Synthetic replay", synthetic, "#EDF5EC", "#547B50", "N+1 to live-chain genesis")
    summary_panel(5.01, "Average mainnet load", live, "#E5F2FA", CLIENT_COLORS["geth"], "12-second slots from 22 Oct")
    summary_panel(9.67, "XEN load", xen, "#FCEBD9", "#B76B13", "Load started 26 Oct, 11:09 UTC")

    _save(fig, output, "02-workload-summary")


def _run_label(r):
    method = "self" if r.get("method") == "self" else "import"
    return f"{r['host']} · {r.get('cap_gib', '?')} GiB · {method}"


def conversion_times(data: dict, output: Path) -> None:
    rows = [dict(r) for r in data["runs"] if r.get("method") in ("import", "self") and _finite(r.get("core_h"))]
    primary = [r for r in rows if r.get("primary", r.get("status") == "valid")]
    client_order = {c: i for i, c in enumerate(CLIENT_COLORS)}
    primary.sort(key=lambda r: (client_order.get(r.get("client"), 9), r["host"], r.get("start") or ""))
    for r in primary:
        r["display"] = _run_label(r)
        r["total_h_plot"] = float(r["core_h"]) + (float(r["replay_h"]) if _finite(r.get("replay_h")) else 0)

    fig, ax = plt.subplots(figsize=(10, 7.0))
    frame = pd.DataFrame(primary)
    order = frame["display"].tolist()
    # Two Seaborn bars form a stack: total in a light tint, build time overlaid.
    palette_light = {c: _light(v) for c, v in CLIENT_COLORS.items()}
    sns.barplot(data=frame, x="total_h_plot", y="display", hue="client", order=order,
                dodge=False, palette=palette_light, errorbar=None, legend=False, ax=ax, width=.67)
    sns.barplot(data=frame, x="core_h", y="display", hue="client", order=order,
                dodge=False, palette=CLIENT_COLORS, errorbar=None, legend=False, ax=ax, width=.67)
    largest = max(r["total_h_plot"] for r in primary)
    ax.set(xlim=(0, largest * 1.20), ylabel="", xlabel="Hours since conversion start")
    ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(nbins=5))
    ax.grid(axis="y", visible=False)
    for i, r in enumerate(primary):
        text = f"{r['total_h_plot']:.2f} h" if _finite(r.get("replay_h")) else "no catch-up"
        ax.text(r["total_h_plot"] + largest*.025, i, text, va="center", fontsize=9.5)
    for label, r in zip(ax.get_yticklabels(), primary):
        label.set_color(_color(r["host"]))
    ax.legend(handles=[Patch(facecolor="#5B6570", label="Build, including run-specific verification"),
                       Patch(facecolor="#C8CDD2", label="BAL replay")],
              loc="lower left", bbox_to_anchor=(0, 1.01), frameon=False, fontsize=9.5)
    fig.suptitle("3  |  A newer anchor can save more replay time than a faster import", fontsize=16, weight="bold", x=.03, ha="left", y=.99)
    fig.subplots_adjust(top=.82, bottom=.11, left=.29, right=.96)
    _save(fig, output, "03-conversion-times")


PHASE_ORDER = ["MPT only", "Build", "BAL replay", "Dual tree", "Failed attempt", "Erigon attempt", "Shadow stopped", "Activation (first hour)", "Post-fork / recovery"]
PHASE_SHORT = {"MPT only": "MPT", "Build": "Build", "BAL replay": "Replay", "Dual tree": "Dual", "Failed attempt": "Failed", "Erigon attempt": "Attempt", "Shadow stopped": "Stopped", "Activation (first hour)": "Fork 1h", "Post-fork / recovery": "Post-fork"}


def validation_times(data: dict, output: Path) -> None:
    frame = pd.DataFrame(data.get("latency_plot", data["latency"]))
    frame = frame[(frame["subset"] == "large") & (frame["n"] > 0)].copy()

    preparation = pd.DataFrame(data["run_latency"])
    preparation = preparation[(preparation["phase"] == "core") &
                              (preparation["subset"] == "large") &
                              (preparation["n"] > 0)]
    rows = []
    for host in HOSTS:
        host_frame = frame[frame["host"] == host]
        for r in preparation[preparation["host"] == host].itertuples():
            rows.append({"host": host, "kind": "prepare",
                         "label": "Self-conv." if r.method == "self" else "Import",
                         "median_ms": r.median_ms, "p95_ms": r.p95_ms})
        for workload, label, kind in (("Before XEN", "mainnet load", "mainnet"),
                                      ("XEN load", "XEN stress", "xen")):
            match = host_frame[(host_frame["phase"] == "Dual tree") &
                               (host_frame["workload"] == workload)]
            if not match.empty:
                r = match.iloc[0]
                rows.append({"host": host, "kind": kind, "label": label,
                             "median_ms": r["median_ms"], "p95_ms": r["p95_ms"]})

    cap_by_host = {r["host"]: r.get("cap_gib") for r in data["runs"] if r.get("cap_gib")}
    positions = {}
    y = 0.0
    for host in HOSTS:
        host_rows = [r for r in rows if r["host"] == host]
        for row in host_rows:
            row["y"] = y
            y += 1.0
        if host_rows:
            positions[host] = (host_rows[0]["y"], host_rows[-1]["y"])
            y += .72

    ceiling = max(600, int(math.ceil(max(r["p95_ms"] for r in rows) / 100) * 100))
    fig, ax = plt.subplots(figsize=(14.5, 11.2))
    bar_h = .55
    for r in rows:
        color = _color(r["host"])
        if r["kind"] == "prepare":
            face, hatch = "white", None
        elif r["kind"] == "mainnet":
            face, hatch = _light(color, .68), "///"
        else:
            face, hatch = color, None
        ax.barh(r["y"], r["median_ms"], height=bar_h, color=face, edgecolor=color,
                linewidth=1.5, hatch=hatch, zorder=3)
        ax.hlines(r["y"], r["median_ms"], r["p95_ms"], color=color, linewidth=1.8, zorder=4)
        ax.vlines(r["p95_ms"], r["y"] - .19, r["y"] + .19, color=color, linewidth=1.8, zorder=4)
        ax.text(-.025, r["y"], r["label"], transform=ax.get_yaxis_transform(),
                ha="right", va="center", fontsize=10.5, color="#30343B")
        ax.text(1.035, r["y"], f"{r['median_ms']:.0f}  /  {r['p95_ms']:.0f} ms",
                transform=ax.get_yaxis_transform(), ha="left", va="center",
                fontsize=10.5, color=color, weight="bold")

    for host, (first_y, last_y) in positions.items():
        color = _color(host)
        ax.text(-.43, first_y, host, transform=ax.get_yaxis_transform(),
                ha="left", va="center", fontsize=12.5, color=color, weight="bold")
        ax.text(-.43, first_y + .62, f"{int(cap_by_host[host])} GiB",
                transform=ax.get_yaxis_transform(), ha="left", va="center",
                fontsize=9.5, color="#65717E")

    ax.set_xlim(0, ceiling)
    ax.set_ylim(-.8, y - .25)
    ax.invert_yaxis()
    ax.set_yticks([])
    ax.set_xlabel("")
    ax.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(100))
    ax.grid(axis="x", linestyle=(0, (2, 4)), alpha=.38)
    ax.grid(axis="y", visible=False)
    ax.spines["left"].set_visible(False)
    ax.spines["bottom"].set_color("#AEB5BD")
    ax.tick_params(axis="x", colors="#5B6570", labelsize=10.5)
    ax.text(1.035, 1.012, "median  /  95th pct.", transform=ax.transAxes,
            ha="left", va="bottom", fontsize=10.5, color="#5B6570")

    handles = [Patch(facecolor="white", edgecolor="#5B6570", linewidth=1.4, label="Conversion build"),
               Patch(facecolor="#DCE3E9", edgecolor="#5B6570", hatch="///", label="Dual tree · mainnet load"),
               Patch(facecolor="#5B6570", edgecolor="#5B6570", label="Dual tree · XEN stress"),
               Line2D([], [], color="#5B6570", marker="|", markersize=10, label="Median to p95")]
    fig.legend(handles=handles, loc="lower left", bbox_to_anchor=(.305, .025),
               ncol=2, frameon=False, fontsize=10)
    fig.suptitle("4  |  Live block processing through conversion and dual-tree operation",
                 fontsize=18, weight="bold", x=.03, ha="left", y=.985)
    fig.text(.31, .915, "Processing time for successful blocks ≥50 Mgas · milliseconds",
             fontsize=11, color="#5B6570")
    fig.subplots_adjust(left=.31, right=.80, top=.90, bottom=.08)
    _save(fig, output, "04-validation-times")


def _series_line(ax, frame: pd.DataFrame, key: str, *, color, linestyle="-", linewidth=1.0, drawstyle="default"):
    """Keep missing bins as visible breaks; Seaborn would otherwise join them."""
    if key not in frame:
        return
    view = frame[["t", key]].copy()
    view["_segment"] = view[key].isna().cumsum()
    view = view.dropna(subset=[key])
    if view.empty:
        return
    sns.lineplot(data=view, x="t", y=key, units="_segment", estimator=None,
                 color=color, linestyle=linestyle, linewidth=linewidth, drawstyle=drawstyle, legend=False, ax=ax)


def _shade_phases(ax, data, host):
    for r in data.get("runs", []):
        if r.get("host") != host or r.get("method") not in ("import", "self"):
            continue
        start, complete, synced = (pd.to_datetime(r.get(k), utc=True) for k in ("start", "complete", "synced"))
        if pd.notna(start) and pd.notna(complete):
            ax.axvspan(start, complete, color=_color(host), alpha=.12, linewidth=0)
        if pd.notna(complete) and pd.notna(synced):
            ax.axvspan(complete, synced, color=_color(host), alpha=.045, linewidth=0)
    ax.axvline(ACTIVATION, color="#B92828", linewidth=1.05, linestyle="--", alpha=.85)
    ax.axvline(LOAD, color="#7B838C", linewidth=.8, linestyle=":", alpha=.8)


def resource_series(data: dict, output: Path) -> None:
    frame = pd.DataFrame(data.get("series", data.get("resources", [])))
    frame["t"] = pd.to_datetime(frame["t"], utc=True)
    observed_memory_max = max([float(v) for k in ("mem_limit_gib", "mem_usage_gib")
                               if k in frame for v in frame[k] if _finite(v)] + [32])
    memory_ceiling = max(34, math.ceil(observed_memory_max / 16) * 16 + 2)
    fig = plt.figure(figsize=(11, 25.5))
    outer = fig.add_gridspec(9, 2, left=.09, right=.985, top=.915, bottom=.045, hspace=.64, wspace=.27)
    for i, host in enumerate(HOSTS):
        cpu = fig.add_subplot(outer[i, 0])
        mem = fig.add_subplot(outer[i, 1], sharex=cpu)
        sub = frame[frame["host"] == host].sort_values("t")
        _series_line(cpu, sub, "cpu_cores", color=_color(host), linewidth=1.15)
        cpu.axhline(8, color="#30343B", linestyle=":", linewidth=.8)
        _series_line(mem, sub, "mem_usage_gib", color=_color(host), linewidth=1.15)
        _series_line(mem, sub, "mem_limit_gib", color="#30343B", linestyle=":", linewidth=.8, drawstyle="steps-post")
        cpu.set(title=f"{host} · CPU", ylabel="Cores", ylim=(0, 8.5), xlabel="")
        cpu.title.set_color(_color(host))
        cpu.title.set_horizontalalignment("left")
        cpu.title.set_x(0)
        cpu.title.set_fontsize(14)
        cpu.set_yticks([0, 2, 4, 6, 8])
        mem.set(title="Memory", ylabel="GiB", ylim=(0, memory_ceiling), xlabel="")
        mem.title.set_color(_color(host))
        mem.title.set_fontsize(14)
        mem.title.set_horizontalalignment("left")
        mem.title.set_x(0)
        mem.set_yticks(np.arange(0, memory_ceiling, 16))
        for ax in (cpu, mem):
            _shade_phases(ax, data, host)
            ax.set_xlim(pd.Timestamp("2026-10-22 08:00", tz="UTC"), pd.Timestamp("2026-10-30 15:00", tz="UTC"))
            ax.grid(axis="x", visible=False)
            ax.tick_params(axis="both", labelsize=12)
            ax.yaxis.label.set_fontsize(13)
            ax.xaxis.set_major_locator(mdates.DayLocator(interval=2, tz="UTC"))
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%d Oct", tz="UTC"))
        failures = [r for r in data.get("failures", []) if r.get("host") == host and r.get("kind") in ("oom_kill", "jvm_heap_oom", "segv", "crash_restart", "shadow_stopped")]
        if failures:
            when = pd.to_datetime([r["ts"] for r in failures], utc=True, format="ISO8601")
            mem.plot(when, np.full(len(when), memory_ceiling - 1), "|", color="#B92828", markersize=6, markeredgewidth=.9)
    handles = [Line2D([], [], color="#5B6570", label="EL CPU / memory use"),
               Line2D([], [], color="#30343B", linestyle=":", label="EL CPU quota / memory limit"),
               Patch(facecolor="#C9DEEB", label="Build (darker) / replay (lighter)"),
               Line2D([], [], color="#B92828", linestyle="--", label="Activation"),
               Line2D([], [], color="#B92828", marker="|", linestyle="", label="Recorded incident")]
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(.075, .974), ncol=2, frameon=False, fontsize=12)
    fig.suptitle("5  |  Resources and incidents during the rehearsal", fontsize=18, weight="bold", x=.075, ha="left", y=.995)
    _save(fig, output, "05-resources")


def disk_space(data: dict, output: Path) -> None:
    rows = [dict(r) for r in data["disk"] if r.get("status") == "valid" and _finite(r.get("peak_gib"))]
    rows.sort(key=lambda r: (list(CLIENT_COLORS).index(_client(r["host"])), r["host"], r.get("start") or r.get("run_id", "")))
    for r in rows:
        r["display"] = _run_label(r)
        r["client"] = _client(r["host"])
    df = pd.DataFrame(rows)
    order = df["display"].tolist()
    fig, (ax, inputs) = plt.subplots(1, 2, figsize=(13.5, 7.2), sharey=True,
                                  gridspec_kw={"width_ratios": [2.3, 1], "wspace": .10})
    sns.barplot(data=df, y="display", x="peak_gib", hue="client", dodge=False, order=order,
                palette={c: _light(v) for c, v in CLIENT_COLORS.items()}, legend=False, errorbar=None, ax=ax, width=.65)
    known = df[df["baseline_gib"].notna()]
    sns.barplot(data=known, y="display", x="baseline_gib", hue="client", dodge=False, order=order,
                palette=CLIENT_COLORS, legend=False, errorbar=None, ax=ax, width=.65)
    for i, r in enumerate(rows):
        peak = float(r["peak_gib"])
        if _finite(r.get("baseline_gib")):
            extra = r.get("extra_gib")
            label = f"{peak:,.0f}  (+{extra:,.0f})" if _finite(extra) else f"{peak:,.0f}"
        else:
            label = f"{peak:,.0f}  (baseline unavailable)"
            for patch in ax.patches:
                if abs(patch.get_y() + patch.get_height()/2 - i) < .05:
                    patch.set_hatch("///")
        ax.text(peak + 12, i, label, va="center", fontsize=9.5)
    sns.barplot(data=df, y="display", x="input_peak_gib", hue="client", dodge=False, order=order,
                palette={c: _light(v, .7) for c, v in CLIENT_COLORS.items()}, legend=False, errorbar=None, ax=inputs, width=.65)
    for i, r in enumerate(rows):
        if _finite(r.get("input_peak_gib")):
            inputs.text(float(r["input_peak_gib"]) + 3, i, f"{r['input_peak_gib']:,.0f}", va="center", fontsize=9.5)
        else:
            inputs.text(2, i, "unavailable", va="center", fontsize=9.5, color="#737A84")
    ax.set(xlabel="Datadir size (GiB)", ylabel="", title="Datadir baseline + measured peak increase")
    inputs.set(xlabel="Input mount size (GiB)", ylabel="", title="Conversion inputs (separate)")
    ax.set_xlim(0, max(float(r["peak_gib"]) for r in rows) * 1.30)
    inputs.set_xlim(0, max([float(r["input_peak_gib"]) for r in rows if _finite(r.get("input_peak_gib"))] + [1]) * 1.25)
    inputs.tick_params(axis="y", left=False, labelleft=False)
    for panel in (ax, inputs):
        panel.grid(axis="y", visible=False)
        panel.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(5))
    for label, r in zip(ax.get_yticklabels(), rows):
        label.set_color(_color(r["host"]))
    ax.legend(handles=[Patch(facecolor="#5B6570", label="Last datadir measurement before run start"),
                       Patch(facecolor="#C8CDD2", label="Additional size at measured run peak")],
              loc="lower left", bbox_to_anchor=(0, 1.03), frameon=False, fontsize=9.5)
    fig.suptitle("6  |  Disk requirements extend beyond the converted tree", fontsize=16, weight="bold", x=.025, ha="left", y=.99)
    fig.subplots_adjust(left=.225, right=.98, bottom=.10, top=.81)
    _save(fig, output, "06-disk-space")


def generate_figures(data: dict, output: Path) -> list[str]:
    """Generate every numbered figure in the post from the common analysis."""
    style()
    for plot in (process_diagram, workload_diagram, conversion_times, validation_times, resource_series, disk_space):
        plot(data, output)
    return [p.name for p in sorted(output.glob("*.png"))]


make_figures = generate_figures
