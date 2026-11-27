"""D1–D4: chain composition, migration methods, phase map and local data pipeline.

Sources: report plan §§1/3.1/4/6/7; RPC boundaries/headers; j1_workload;
migration completion markers; data/MANIFEST.json and validation.json.
The module docstrings and visible caveats preserve differences from the draft plan.

    .venv/bin/python diagrams.py [D1 ...]
"""
import json
import os
import sys

from catalog import ROOT, connect
from svgkit import (AXIS, BLUE, CLIENT_COLOR, DIM, GRAY, GRID, GRN, LAV, MAG,
                    PHASE, SUB, TXT, YEL, Canvas)

os.chdir(ROOT)


def lines(c, x, y, text, size=10, fill=SUB, step=14, anchor="start", weight=None):
    for i, line in enumerate(text):
        c.text(x, y + i * step, line, size, fill, anchor=anchor, weight=weight)


def box(c, x, y, w, h, text, color=LAV, size=10.5):
    c.rect(x, y, w, h, color, rx=5, opacity=0.08)
    c.rect(x, y, w, h, "none", rx=5, stroke=color, sw=1)
    lines(c, x + w / 2, y + h / 2 - (len(text) - 1) * 7 + 4,
          text, size, TXT, anchor="middle")


def arrow(c, x0, y0, x1, y1, color=GRAY):
    c.line(x0, y0, x1, y1, color, 1.2)
    if y0 == y1:
        direction = 1 if x1 > x0 else -1
        c.path([(x1 - direction * 4, y1 - 3), (x1, y1),
                (x1 - direction * 4, y1 + 3)], color, 1.2)
    else:
        direction = 1 if y1 > y0 else -1
        c.path([(x1 - 3, y1 - direction * 4), (x1, y1),
                (x1 + 3, y1 - direction * 4)], color, 1.2)


def d1():
    """Not-to-scale chain eras; all displayed block numbers are absolute."""
    db = connect()
    boundary = json.loads((ROOT / "data/raw/rpc/boundaries.json").read_text())
    workload = {r[0]: r[1:] for r in db.sql(
        "SELECT period, mgas, slot_writes FROM j1_workload").fetchall()}
    lo, hi = db.sql("SELECT min(gas_used)/1e6, max(gas_used)/1e6 FROM rpc_headers "
                    "WHERE number > 24453558 AND number < 24503959").fetchall()[0]
    db.close()
    n, first_live, load = (boundary[k] for k in ("anchor", "first_live_block", "load_start_block"))
    live_gas, live_slots = workload["live, before load"]
    load_gas, load_slots = workload["live, XEN load"]
    c = Canvas("How this devnet chain was built", "block ranges and UTC dates · schematic, not to scale · RPC headers / boundaries, BAL samples and migration logs", h=520)
    segments = [
        (103, GRAY, ["Mainnet", "history"], ["2026-01-30"],
         [f"≤ {boundary['fork_point'] - 1:,}"],
         ["Last shared block", "before devnet", "history diverges"]),
        (116, YEL, ["Synthetic", "state bloat"], ["from Jan 30"],
         [f"{boundary['fork_point']:,}", "→ ~24,452,000"],
         ["First own block", "gas limit ≤ 10¹²", "gas used ≤ 900 M", "miner 0x0…"]),
        (109, MAG, ["900-tx era", "→ 8-tx tail"], ["Feb 06", "07:48 → 09:38"],
         ["24,453,000", "→ 24,453,549"],
         ["900 tx · 29.7 Mgas", "at 24,453,000", "8 tx · 100.27 Mgas", "by 24,453,549"]),
        (104, GRN, ["Anchor N", "snapshot"], ["Feb 06", "09:40:18"],
         [f"N = {n:,}"],
         ["8 tx · 100.27 Mgas", "355.19 M accounts", "1.82 B slots", "3.55 B leaves"]),
        (139, LAV, ["Synthetic", "replay window"], ["Feb 06 → Feb 13", "12 s apart"],
         [f"N+1 = {n + 1:,}", f"→ {first_live - 1:,}"],
         [f"{first_live - 1 - n:,} blocks · 942 tx", f"{lo:.2f}–{hi:.2f} Mgas", "200 M gas limit", "~5.5 k slot writes/blk", "miner 0x7e5f…", "P: geth-3"]),
        (103, BLUE, ["Live chain", "CL genesis"], ["Oct 22", "09:00 genesis"],
         [f"from {first_live:,}"],
         [f"~{live_gas:.0f} Mgas / block", f"~{live_slots:,.0f} slot writes", "/ block", "1st block: 09:00:12"]),
        (110, MAG, ["XEN", "load"], ["Oct 26", "11:09"],
         [f"from {load:,}"],
         [f"~{load_gas:.0f} Mgas / block", f"~{load_slots:,.0f} slot writes", "/ block", "P: Nethermind-1", "P: Besu-1"]),
        (108, GRN, ["PBT fork", "scheduled"], ["Oct 29", "09:00 UTC"],
         ["binaryTrieTime", "1793264400"],
         ["Header commits", "the binary root", "Not yet observed", "in this data pull"]),
    ]
    x = 24
    for width, color, title, dates, blocks, details in segments:
        c.rect(x, 80, width - 4, 254, GRID, rx=4)
        lines(c, x + 7, 99, title, 11, TXT, step=15, weight=600)
        c.rect(x, 130, width - 1, 14, color)
        lines(c, x + 7, 166, dates, 9.5, SUB, step=13)
        lines(c, x + 7, 207, blocks, 9.5, TXT, step=14, weight=600)
        lines(c, x + 7, 246, details, 9.5, SUB, step=14)
        x += width
    assert x == 916
    c.text(24, 351, "RPC correction: 24,453,549 is already an 8-tx block; synthetic gas is 99.98–100.53 Mgas, not a constant 100.5 Mgas.", 10, YEL)
    c.text(24, 367, "Small transition gaps are omitted; pre-genesis header dates are synthetic, not the October devnet wall clock.", 10, SUB)
    c.rect(24, 380, 365, 112, GRID, rx=5)
    c.text(36, 401, "Snapshot imports start at N", 12, TXT, weight=600)
    for x, client in ((36, "geth"), (130, "nethermind"), (269, "besu")):
        c.client_label(x, 425, client, size=11)
    c.text(36, 451, f"{n:,} → head", 11, GRN, weight=600)
    c.text(36, 475, "≈52–58 k blocks of BAL replay", 11, SUB)
    c.rect(403, 380, 513, 112, GRID, rx=5)
    c.text(415, 401, "Self-converts start at their own persisted block P", 12, TXT, weight=600)
    for y, host, anchor in ((423, "geth-3", 24503830), (445, "nethermind-1", 24534182), (467, "besu-1", 24535469)):
        c.node(415, y, host, size=11)
        c.text(562, y, f"P = {anchor:,}", 11, TXT)
    c.text(897, 483, "≈0.9–1.5 k replay blocks", 10.5, SUB, anchor="end")
    c.text(24, 510, f"Mainnet recent comparison: ~{workload['recent'][1]:,.0f} storage slots written / block (xatu canonical diffs).", 10.5, SUB)
    return c.save("D1-chain-composition")


def d2():
    """Verification is green; import's missing-preimage exception is explicit."""
    c = Canvas("Three ways to create the binary state", "migration data flows · GiB = migration-input volume · source: client migration logs and method configuration", h=520)
    c.legend(24, 84, [("construction / data", LAV, "box"), ("verification", GRN, "box"), ("no check / exception", YEL, "box")], size=10.5)
    c.text(24, 112, "1  Snapshot import", 12, TXT, weight=600)
    for x, client in ((237, "geth"), (328, "nethermind"), (464, "besu")):
        c.client_label(x, 112, client, size=11)
    steps = [
        (24, 159, ["PBT snapshot at N", "+ preimage file", "163 GiB input volume"], LAV),
        (193, 91, ["verify", "preimages"], GRN),
        (294, 122, ["stream leaves", "/ build tree", "", "", ""], LAV),
        (426, 72, ["write", "nodes"], LAV),
        (508, 77, ["verify", "code"], GRN),
        (595, 139, ["check 2", "re-derive MPT root", "compare block N's", "header stateRoot"], GRN),
        (744, 68, ["commit", "at N"], LAV),
        (822, 94, ["BAL replay", "N+1 → head", "PBT follower"], LAV),
    ]
    for i, (x, width, text, color) in enumerate(steps):
        box(c, x, 128, width, 94, text, color, size=10)
        if i < len(steps) - 1:
            arrow(c, x + width + 1, 175, steps[i + 1][0] - 2, 175)
    lines(c, 355, 178, ["check 1", "root = snapshot's", "PBT root"], 9.5, GRN, step=13, anchor="middle", weight=600)
    c.text(24, 242, "Exception: Nethermind-1's 713979e7 import had no preimage file; preimage verification and check 2 were skipped.", 10.5, YEL)
    c.line(24, 259, 916, 259, GRID)
    c.text(24, 284, "2  Self-conversion", 12, TXT, weight=600)
    for x, host in ((237, "geth-3"), (352, "nethermind-1"), (520, "besu-1")):
        c.node(x, 284, host, size=11)
    steps = [
        (24, 235, ["Own flat state at P", "+ preimages from N", "+ keys from BALs N+1…P"], LAV),
        (269, 100, ["scan", "flat state"], LAV),
        (379, 115, ["build + write", "the binary tree"], LAV),
        (504, 172, ["", "", "", ""], GRN),
        (686, 100, ["commit", "at P"], LAV),
        (796, 120, ["short BAL replay", "P+1 → head", "≈0.9–1.5 k blocks"], LAV),
    ]
    for i, (x, width, text, color) in enumerate(steps):
        box(c, x, 300, width, 86, text, color, size=10.5)
        if i < len(steps) - 1:
            arrow(c, x + width + 1, 343, steps[i + 1][0] - 2, 343)
    lines(c, 590, 321, ["Geth only: check 2", "MPT root = header at P"], 10, GRN, step=14, anchor="middle", weight=600)
    lines(c, 590, 360, ["Nethermind + Besu:", "no check 2"], 10, YEL, step=14, anchor="middle")
    c.text(24, 405, "No external reference PBT root exists at P; agreement with other nodes confirms the shadow root after replay.", 10.5, SUB)
    c.line(24, 420, 916, 420, GRID)
    c.text(24, 443, "3  Online dual commitment", 12, TXT, weight=600)
    c.client_label(294, 443, "erigon", size=11)
    box(c, 24, 458, 245, 46, ["Offline operator tooling", "convert-pbt / attach-pbt"], LAV)
    arrow(c, 271, 481, 286, 481)
    box(c, 288, 458, 348, 46, ["Every block updates hex MPT + binary domain", "online dual commitment (hex+bin)"], CLIENT_COLOR["erigon"])
    arrow(c, 638, 481, 653, 481)
    box(c, 655, 458, 261, 46, ["Serve the binary shadow root", "debug_shadowStateRoot"], LAV)
    return c.save("D2-methods")


def d3():
    """Short log markers, not timings; dashed cells mean a phase is absent."""
    c = Canvas("One phase taxonomy, different client log markers", "short log forms · U0–U9 = universal phases; E1–E3 = Erigon shadow states · source: plan §3.1 and EL logs", h=520)
    headers = [("U0", ["wait"]), ("U1", ["keys /", "preimages"]), ("U2", ["leaves /", "scan"]),
               ("U3", ["build +", "write"]), ("U4", ["code"]), ("U5", ["check 2"]),
               ("U6", ["read-back /", "commit"]), ("U7", ["replay"]), ("U8", ["synced"]), ("U9", ["fork"])]
    rows = [
        ("geth", "import", [
            ["waiting for", "its anchor"], ["Verifying /", "Verified", "preimage file"],
            ["Verifying", "snapshot →", "consistency OK"], ["Writing / Wrote", "tree nodes"],
            ["Verifying /", "Verified code"], ["Re-deriving", "merkle state →", "consensus OK"],
            ["written state", "verified →", "Import complete"], ["RPC cursor", "(no log)"], ["RPC synced"], ["Disposing of", "merkle state"]]),
        ("geth", "self-convert", [
            ["waiting for", "complete state"], ["inside scan"], ["Converting", "state"],
            ["Building / Built", "binary tree;", "Writing nodes"], ["Verifying /", "Verified code"],
            ["Re-deriving", "MPT at P →", "consensus OK"], ["written state", "verified →", "Conversion done"],
            ["RPC cursor", "(no log)"], ["RPC synced"], ["Disposing of", "merkle state"]]),
        ("nethermind", "import", [
            None, ["PBT verify", "preimages*"], ["PBT import", "Account / Code", "/ Storage"],
            ["PBT rebuild", "complete"], ["(Code) bar", "inside U2"], ["PBT verify MPT", "→ PBT verified*"],
            ["Imported PBT", "migration anchor"], ["RPC cursor", "(no log)"], ["RPC synced"], ["fork boundary"]]),
        ("nethermind", "self-import", [
            None, ["BAL-key spool", "(silent)"], ["PBT self", "import scan"], ["PBT import →", "PBT rebuild", "complete"],
            None, None, ["Imported PBT", "state at P"], ["RPC cursor", "(no log)"], ["RPC synced"], ["fork boundary"]]),
        ("besu", "import", [
            ["waiting for", "snapshot anchor"], ["step 1/3", "reading", "preimages"],
            ["step 2/3 →", "internal PBT", "consistency OK"], ["PBT column", "loaded"], ["inside step 2"],
            ["step 3/3 →", "consensus", "anchoring OK"], ["bootstrapped", "from snapshot"],
            ["rolled to block", "→ caught up"], ["RPC synced"], ["fork boundary"]]),
        ("besu", "self-convert", [
            ["waiting to", "follow head"], ["preimages from", "BALs of …", "blocks"],
            ["reading flat DB", "keys created", "after …"], ["building PBT"], ["codes of N", "contracts"], None,
            ["self-conversion", "done →", "bootstrapped"], ["rolled to block", "→ caught up"], ["RPC synced"], ["fork boundary"]]),
    ]
    x0, width, top, rh = 157, 75.9, 137, 48
    for j, (phase, label) in enumerate(headers):
        x = x0 + j * width
        color = PHASE.get(phase, GRN if phase == "U8" else BLUE)
        c.rect(x, 80, width - 2, 52, GRID, rx=3)
        c.rect(x, 80, width - 2, 4, color)
        c.text(x + (width - 2) / 2, 100, phase, 11, color, anchor="middle", weight=600)
        lines(c, x + (width - 2) / 2, 115, label, 9.5, SUB, step=12, anchor="middle")
    for i, (client, method, cells) in enumerate(rows):
        assert len(cells) == len(headers)
        y = top + i * rh
        c.client_label(24, y + 20, client, size=11)
        c.text(42, y + 36, method, 10, SUB)
        for j, text in enumerate(cells):
            x = x0 + j * width
            c.rect(x, y, width - 2, rh - 2, GRID if text else DIM, rx=2, opacity=0.65)
            if text:
                lines(c, x + (width - 2) / 2, y + rh / 2 - (len(text) - 1) * 6 + 3,
                      text, 9.5, TXT if j != 9 else SUB, step=12, anchor="middle")
            else:
                c.text(x + (width - 2) / 2, y + 28, "—", 12, GRAY, anchor="middle")
    y = top + len(rows) * rh
    c.client_label(24, y + 20, "erigon", size=11)
    c.text(42, y + 36, "dual commitment", 10, SUB)
    c.rect(x0, y, width * 7 - 2, rh - 2, DIM, rx=2, opacity=0.65)
    c.text(x0 + 12, y + 18, "No U1–U6 bulk import: offline-built binary domain → online hex+bin", 10, SUB)
    c.text(x0 + 12, y + 35, "E3: shadow stopped = failure, not a universal numbered phase", 10, MAG)
    for j, text in ((7, ["E1: shadow", "catching up"]), (8, ["E2: at head", "shadow root RPC"]), (9, ["fork boundary"])):
        x = x0 + j * width
        c.rect(x, y, width - 2, rh - 2, GRID, rx=2)
        lines(c, x + (width - 2) / 2, y + 23 - (len(text) - 1) * 6,
              text, 9.5, TXT if j != 9 else SUB, step=12, anchor="middle")
    c.text(24, 492, "* Nethermind-1 import on 713979e7: no preimage file, so U1 and U5 were skipped.  — = phase absent; silent / merged phases are labelled.", 10, YEL)
    c.text(24, 509, "U9 is scheduled for Oct 29 09:00 UTC, not observed in this pull. Geth's disposal marker is a future phase marker, not a measured event.", 10, SUB)
    return c.save("D3-phase-map")


def d4():
    """Volumes refresh from the local manifest; no source systems are contacted."""
    manifest = json.loads((ROOT / "data/MANIFEST.json").read_text())
    validation = json.loads((ROOT / "data/validation.json").read_text())
    files = len(manifest)
    rows = sum(v.get("rows", 0) for v in manifest.values())
    gib = sum(v.get("bytes", 0) for v in manifest.values()) / 2**30
    prom = sum(v.get("rows", 0) for k, v in manifest.items() if k.startswith("raw/prom/"))
    chunks = sorted(set(validation["logs_el_chunks"].values()))
    chunk_label = str(chunks[0]) if len(chunks) == 1 else f"{chunks[0]}–{chunks[-1]}"
    db = connect()
    views = db.sql("SELECT count(*) FROM duckdb_views() WHERE NOT internal").fetchall()[0][0]
    db.close()
    c = Canvas("From source systems to the report", "local, reproducible data flow · rows / points and compressed GiB · source: pull scripts, MANIFEST.json and validation.json", h=520)
    c.text(24, 85, "SOURCES", 10.5, SUB, weight=600)
    c.text(387, 85, "PULL SCRIPTS (.py)", 10.5, SUB, weight=600)
    sources = [
        (94, 48, ["ClickHouse via panda · xatu glamsterdam-pbt-1", "execution_engine_new_payload", "beacon_api_* events + beacon_api_slot"], "pull_xatu"),
        (148, 44, ["ClickHouse via panda · external.otel_logs", "EL / CL / ad-hoc container logs"], "pull_logs"),
        (198, 49, ["Prometheus devnets · 30 s scrape", "cadvisor / node-exporter / client / eth-docker", f"{prom / 1e6:.1f} M metric points"], "pull_prom"),
        (253, 36, ["RPC via panda ethnode", "block headers + stratified BALs"], "pull_rpc"),
        (295, 36, ["Our watch · ~1-minute samples", "debug_migrationProgress cursors + roots"], "pull_watch"),
        (337, 36, ["Mainnet xatu", "canonical execution diffs"], "pull_mainnet"),
        (379, 29, ["Bench-box migration results"], "pull_bench"),
        (414, 29, ["Host configuration snapshots (JSON)"], "pull_hosts"),
    ]
    c.line(548, 138, 548, 429, AXIS, 1.2)
    for y, height, text, script in sources:
        c.rect(24, y, 340, height, GRID, rx=4)
        lines(c, 34, y + height / 2 - (len(text) - 1) * 6.5 + 3,
              text, 10, TXT, step=13)
        arrow(c, 366, y + height / 2, 382, y + height / 2)
        box(c, 385, y, 146, height, [script], BLUE, size=11)
        arrow(c, 533, y + height / 2, 548, y + height / 2)
    arrow(c, 548, 138, 565, 138)
    box(c, 568, 94, 348, 92, ["data/raw/**/*.parquet", f"{files:,} files · {rows / 1e6:.2f} M rows · {gib:.2f} GiB", "MANIFEST.json + validation.json", f"EL logs: {chunk_label} chunks per host"], LAV, size=11)
    arrow(c, 742, 188, 742, 208)
    box(c, 568, 211, 348, 92, ["derive_logs → markers + per-block logs", "derive_ledger → runs / phases / failures", "derive_metrics → resources / network / workload"], LAV, size=10.5)
    arrow(c, 742, 305, 742, 325)
    box(c, 568, 328, 348, 44, ["data/derived/*.parquet", "runs · phases · resources · roots · workload …"], LAV, size=11)
    arrow(c, 742, 374, 742, 383)
    c.line(742, 383, 625, 383, GRAY, 1.2)
    arrow(c, 625, 383, 625, 390)
    box(c, 568, 392, 114, 48, ["catalog.py", "register views"], BLUE, size=11)
    arrow(c, 684, 416, 700, 416)
    box(c, 703, 392, 213, 48, ["pbt-devnet-1.duckdb", f"{views} views + queries/*.sql"], BLUE, size=11)
    c.line(809, 442, 809, 450, GRAY, 1.2)
    c.line(809, 450, 648, 450, GRAY, 1.2)
    arrow(c, 648, 450, 648, 460)
    box(c, 568, 463, 160, 34, ["chart modules"], LAV, size=11)
    arrow(c, 730, 480, 748, 480)
    box(c, 751, 463, 165, 34, ["report HTML"], GRN, size=11)
    c.text(24, 468, "Nine nodes · four execution clients", 11, SUB)
    for x, client in ((24, "geth"), (110, "nethermind"), (245, "besu"), (330, "erigon")):
        c.client_label(x, 489, client, size=10.5)
    c.text(24, 512, "Volumes describe this local pull, not unfiltered upstream data; totals refresh from the manifest on rerender.", 10, SUB)
    return c.save("D4-pipeline")


ALL = {"D1": d1, "D2": d2, "D3": d3, "D4": d4}

if __name__ == "__main__":
    for name in sys.argv[1:] or ALL:
        print(ALL[name]())
