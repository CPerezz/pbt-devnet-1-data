"""Figures for the pbt-devnet-1 migration article, in the site's CRT theme.

Every number comes from the post-mortem catalog (~/dev/pbt-devnet-1-watch/report/data/pbt-devnet-1.duckdb, final
window 2026-10-22 08:00 → 10-30 22:00). Numbers the text quotes are collected in figures/numbers.json.

    ~/dev/pbt-devnet-1-watch/report/.venv/bin/python make_figures.py [f1 d1 f2 ...]
"""
import json
import os
import sys
from datetime import datetime, timezone

ART = os.path.dirname(os.path.abspath(__file__))
REPORT = os.path.expanduser("~/dev/pbt-devnet-1-watch/report")
os.environ.setdefault("SVGKIT_THEME", "crt")
os.environ.setdefault("SVGKIT_OUT", os.path.join(ART, "figures"))
sys.path.insert(0, REPORT)

from catalog import ROOT, connect  # noqa: E402
from svgkit import (AXIS, BLUE, CAP, DIM, GRAY, GRID, GRN, LAV, NODE, PHASE, RED, SUB, TXT, YEL, Canvas, Scale, client,  # noqa: E402
                    fmt_dur, fmt_num, nice_ticks, utc)

os.chdir(ROOT)
DB = connect()
HOSTS = ["geth-1", "geth-2", "geth-3", "nethermind-1", "nethermind-2", "besu-1", "besu-2", "erigon-1", "erigon-2"]
RUNS16 = ["geth-1/import", "geth-3/self", "nethermind-1/import", "nethermind-1/self", "besu-1/import", "besu-1/self"]
IMPORTS16 = ["geth-1/import", "nethermind-1/import", "besu-1/import"]
SELF16 = ["geth-3/self", "nethermind-1/self", "besu-1/self"]
RUNS_ALL = ["geth-1/import", "geth-2/import", "geth-3/self", "nethermind-1/import", "nethermind-2/import", "nethermind-1/self",
            "besu-1/import", "besu-2/import", "besu-1/self"]
XEN = utc("10-26 11:09")
FORK = 1793264400  # 2026-10-29 09:00:00 UTC, binaryTrieTime
FORK_BLOCK = 24551102
ORANGE, PANEL = "#e8a83a", "#0a120a"
MAINNET = {"mgas": 30.4, "txs": 248, "writes": 833, "contracts": 12, "mgas_s": 30.4 / 12, "tx_s": 248 / 12}
# What each counted run verified (from the clients' logs; check 2 = the MPT root re-derived from the new tree).
VERIFY = {"geth-1/import": "preimages · check 1 · check 2", "geth-2/import": "preimages · check 1 · check 2", "geth-3/self": "check 2 at P",
          "nethermind-1/import": "check 1", "nethermind-2/import": "check 1 · check 2", "nethermind-1/self": "none until the fork's header",
          "besu-1/import": "check 1 · check 2", "besu-2/import": "check 1 · check 2", "besu-1/self": "none until the fork's header"}
NUM = {}


def q(sql):
    return DB.sql(sql).fetchall()


def note(fig, key, val):
    NUM.setdefault(fig, {})[key] = val
    return val


T0 = utc("10-22 09:00")
CHAIN_END = q("SELECT epoch(max(t)) FROM blocks_node")[0][0]
RES_END = q("SELECT epoch(max(t)) FROM resources")[0][0]


def pct(x):
    return "—" if x is None or x != x else f"{x * 100:.0f}%"


def canvas(title, sub="", h=372):
    """Canvas whose subtitle shrinks to fit the width (the CRT font is ~0.6 em per character)."""
    c = Canvas(title, "", h=h)
    if sub:
        size = 12.5 if len(sub) <= 118 else (11 if len(sub) <= 134 else 10)
        c.text(24, 60, sub, size, SUB)
    return c


def wrap(c, x, y, text, size=9.5, color=SUB, width=892, lh=13):
    """Footer text wrapped to the canvas width (the CRT font is ~0.6 em per character)."""
    per = int(width / (size * 0.6))
    words, line, lines = text.split(" "), "", []
    for w in words:
        if len(line) + len(w) + 1 > per:
            lines.append(line)
            line = w
        else:
            line = (line + " " + w).strip()
    lines.append(line)
    for k, l in enumerate(lines):
        c.text(x, y + k * lh, l, size, color)
    return y + lh * len(lines)


def rename(src, dst):
    for ext in (".svg", ".png"):
        os.replace(os.path.join(os.environ["SVGKIT_OUT"], src + ext), os.path.join(os.environ["SVGKIT_OUT"], dst + ext))
    return dst


def day_ticks(c, xs, t0, t1, y_top, y_bot, label=True):
    t = (int(t0) // 86400 + 1) * 86400
    while t <= t1:
        c.line(xs(t), y_top, xs(t), y_bot, GRID, opacity=0.5)
        if label:
            c.text(xs(t), y_bot + 13, datetime.fromtimestamp(t, timezone.utc).strftime("%m-%d"), 9, SUB, anchor="middle")
        t += 86400


def fork_line(c, xs, y_top, y_bot, label="fork", dy=-2):
    c.line(xs(FORK), y_top, xs(FORK), y_bot, RED, 1.2, "4 3")
    if label:
        c.text(xs(FORK) + 4, y_top + dy, label, 9.5, RED)


def xen_line(c, xs, y_top, y_bot, label="XEN load", dy=-2):
    c.line(xs(XEN), y_top, xs(XEN), y_bot, YEL, 1.2, "4 3")
    if label:
        c.text(xs(XEN) + 4, y_top + dy, label, 9.5, YEL)


def n1():
    return {r[0]: r for r in q("""SELECT host, pre_p50_ms, first10_p50_ms, first10_max_ms, post_p50_ms, non_valid_first_hour, first_valid_pbt_block_t,
                                        rss_pre_gib, rss_post_gib, datadir_pre_gib, datadir_post_min_gib, disk_released_gib FROM n1_fork""")}


def n2():
    return {r[0]: r for r in q("""SELECT host, pre_blocks, pre_p50_ms, pre_p95_ms, post_blocks, post_p50_ms, post_p95_ms, post_prefix_blocks,
                                        post_prefix_p50_ms, post_over_pre FROM n2_postfork_cost""")}


# ------------------------------------------------------------------------------------------------------------- F1
def f1():
    """Hero scoreboard: the six 16 GiB runs and the two erigon nodes, ending at the fork."""
    runs = {r[0]: r for r in q("""SELECT run_id, host, method, cap_gib, t_core_s, t_total_s, core_rss_peak, replay_rss_peak, replay_blocks
                                 FROM r1_compare WHERE status = 'valid'""")}
    er = {h: m for h, m in q("SELECT host, max(rss_p95_frac) FROM e1_memory WHERE state LIKE 'dual (hex+bin)%' GROUP BY 1")}
    cmp_ = {h: n for h, n in q("SELECT host, comparisons FROM l1_roots")}
    fork = n1()
    c = canvas("Six migrations on 16 GiB, two dual commitments, one root, one fork",
               "pbt-devnet-1, 10-22 → 10-30 · times from the migration's start · memory = anonymous memory, % of the 16 GiB cap", h=400)
    cols = [("node", 24), ("method", 142), ("tree", 262), ("head", 336), ("replayed", 410), ("memory", 490), ("root checks", 622), ("fork 10-29", 738)]
    y = 92
    for name, x in cols:
        c.text(x, y, name, 10.5, SUB)
    c.line(24, y + 6, 916, y + 6, AXIS)
    rows = [(rid, runs[rid]) for rid in RUNS16] + [(h, None) for h in ("erigon-1", "erigon-2")]
    for i, (rid, r) in enumerate(rows):
        yy = y + 28 + i * 27
        if i in (2, 4, 6):
            c.line(24, yy - 18, 916, yy - 18, GRID)
        if r:
            _, host, method, cap, core, total, pk_core, pk_rep, nblk = r
            c.node(24, yy, host, size=12)
            c.text(142, yy, "import" if method == "import" else "self-convert", 11, TXT)
            c.text(262, yy, fmt_dur(core), 11, TXT, weight=600)
            c.text(336, yy, fmt_dur(total), 11, TXT, weight=600)
            c.text(410, yy, f"{fmt_num(nblk)} blk", 10, SUB)
            hot = max(pk_core, pk_rep) >= 0.9
            c.text(490, yy, f"{pct(pk_core)} → {pct(pk_rep)}", 11, RED if hot else TXT)
            note("f1", f"{rid} t_core", fmt_dur(core)); note("f1", f"{rid} t_total", fmt_dur(total)); note("f1", f"{rid} replay_blocks", int(nblk))
        else:
            host = rid
            c.node(24, yy, host, size=12)
            c.text(142, yy, f"dual · {CAP[host]} GiB", 11, SUB)
            c.text(262, yy, "both trees since 10-25", 10, SUB)
            c.text(490, yy, f"{pct(er[host])} steady", 11, RED if er[host] >= 0.9 else TXT)
        c.text(622, yy, f"✓ {fmt_num(cmp_[host])}", 11, GRN)
        rel = fork[host][11]
        c.text(738, yy, f"✓ crossed · −{rel:.0f} GiB" if rel >= 20 else "✓ crossed · kept bytes", 10.5, GRN if rel >= 20 else SUB)
        note("f1", f"{host} root_checks", int(cmp_[host])); note("f1", f"{host} disk_released_gib", round(rel))
    tot_cmp = q("SELECT count(*), sum(nodes_with_root * (nodes_with_root - 1) / 2), sum((distinct_roots > 1)::INT) FROM roots WHERE nodes_with_root >= 2")[0]
    note("f1", "sampled_heights", int(tot_cmp[0])); note("f1", "pairwise_comparisons", int(tot_cmp[1])); note("f1", "divergences", int(tot_cmp[2]))
    wrap(c, 24, 352, f"tree = time to a verified binary tree · head = time to the chain's head · memory = build → replay · root checks = sampled heights where this node's binary root was compared with the others': "
                     f"{fmt_num(tot_cmp[0])} heights, {fmt_num(tot_cmp[1])} pairwise comparisons, {int(tot_cmp[2])} divergences · fork = crossed on the common root, and the disk the MPT's disposal released. Red = within 10 % of the cap.")
    return c.save("f1-scoreboard")


# ------------------------------------------------------------------------------------------------------------- D1
def _box(c, x, y, w, h, title, lines, stroke, fill=PANEL, size=10):
    c.rect(x, y, w, h, fill, rx=6, stroke=stroke, sw=1.2)
    c.text(x + w / 2, y + 17, title, size + 0.5, TXT, anchor="middle", weight=600)
    for i, l in enumerate(lines):
        c.text(x + w / 2, y + 31 + i * 13, l, size - 0.5, SUB, anchor="middle")


def _arrow(c, x1, x2, y):
    c.line(x1, y, x2 - 4, y, SUB, 1.2)
    c.add(f'<path d="M{x2 - 5:.1f},{y - 3.5:.1f} L{x2:.1f},{y:.1f} L{x2 - 5:.1f},{y + 3.5:.1f} Z" fill="{SUB}"/>')


def d1():
    """Lifecycle of a migrating node, with the measured ranges under each step."""
    core = q("SELECT method, min(t_core_s), max(t_core_s), min(t_replay_s), max(t_replay_s) FROM a1_runs WHERE status = 'valid' AND cap_gib = 16 GROUP BY 1")
    core = {m: v for m, *v in core}
    chk2 = q("SELECT min(dur_s), max(dur_s) FROM a2_phases WHERE u = 'U5' AND status = 'valid'")[0]
    fork = n1()
    rel = [fork[h][11] for h in HOSTS if client(h) in ("geth", "besu")]
    c = canvas("The life of a migrating node", "what every geth, Nethermind and Besu node on the devnet went through, with the measured ranges on 16 GiB", h=400)
    steps = [
        ("1 · build the tree", ["self-conversion " + fmt_dur(core['self'][0]) + "–" + fmt_dur(core['self'][1]), "import " + fmt_dur(core['import'][0]) + "–" + fmt_dur(core['import'][1]), "3.55 B leaves, validating meanwhile"], BLUE),
        ("2 · verify it", ["check 1: tree root = header's", f"check 2: MPT root re-derived, {fmt_dur(chk2[0])}–{fmt_dur(chk2[1])}", "self on Nethermind/Besu: none yet"], GRN),
        ("3 · replay the gap", ["self: " + fmt_dur(core['self'][2]) + "–" + fmt_dur(core['self'][3]) + " (0.9–1.5 k blocks)", "import: " + fmt_dur(core['import'][2]) + "–" + fmt_dur(core['import'][3]) + " (52–58 k blocks)", "from the blocks' access lists"], GRAY),
        ("4 · two trees", ["1–7 days at the head", "+ tens of ms per block", "+ 1–3 GiB of memory"], LAV),
        ("5 · the fork", ["10-29 09:00, block 24,551,102", "nine nodes on one root", "100 % participation, 0 missed slots"], RED),
        ("6 · the window", ["two trees until the fork finalizes:", "19 min on the devnet", "(a reorg across the fork still works)"], YEL),
        ("7 · dispose the MPT", [f"−{min(rel):.0f} to −{max(rel):.0f} GiB freed (geth, Besu)", "one tree from here on", "the migration is over"], "#4a7a4a"),
    ]
    bw, bh, gap, x0 = 214, 78, 10, 24
    for i, (t, lines, col) in enumerate(steps):
        row, k = (0, i) if i < 4 else (1, i - 4)
        x = x0 + k * (bw + gap) + (0 if row == 0 else (bw + gap) // 2)
        y = 104 + row * 118
        _box(c, x, y, bw, bh, t, lines, col, size=9.5)
        if k:
            _arrow(c, x - gap + 1, x - 1, y + bh / 2)
        if i == 4:
            c.add(f'<path d="M{x0 + 3 * (bw + gap) + bw / 2:.1f},{104 + bh + 2:.1f} L{x0 + 3 * (bw + gap) + bw / 2:.1f},{104 + bh + 14:.1f} L{x + bw / 2:.1f},{104 + bh + 14:.1f} L{x + bw / 2:.1f},{y - 5:.1f}" fill="none" stroke="{SUB}" stroke-width="1.2"/>')
            c.add(f'<path d="M{x + bw / 2 - 3.5:.1f},{y - 6:.1f} L{x + bw / 2:.1f},{y - 1:.1f} L{x + bw / 2 + 3.5:.1f},{y - 6:.1f} Z" fill="{SUB}"/>')
    yy = wrap(c, 24, 322, "Steps 1–3 are the migration itself (the node keeps validating throughout); step 4 is the price of carrying two trees until the fork; steps 5–7 are the fork. "
                          "A snapshot import needs a producer, its 163 GB package, the anchor's finality and a week of replay; a self-conversion needs only the preimage file and the node's own state.", color=TXT)
    wrap(c, 24, yy + 4, "erigon's two nodes carry a binary commitment next to their hexary one by design and went through steps 4–7 only.")
    for k, v in (("self_core", (fmt_dur(core['self'][0]), fmt_dur(core['self'][1]))), ("import_core", (fmt_dur(core['import'][0]), fmt_dur(core['import'][1]))),
                 ("check2", (fmt_dur(chk2[0]), fmt_dur(chk2[1]))), ("self_replay", (fmt_dur(core['self'][2]), fmt_dur(core['self'][3]))),
                 ("import_replay", (fmt_dur(core['import'][2]), fmt_dur(core['import'][3])))):
        note("d1", k, v)
    return c.save("d1-lifecycle")


# ------------------------------------------------------------------------------------------------------------- F2
def f2():
    """Timeline of the counted runs through the fork and the end of the devnet, with the hours a node was not validating."""
    t0, t1 = T0, CHAIN_END
    runs = q("""SELECT host, method, epoch(start), epoch(complete), epoch(synced), t_total_s FROM a1_runs
                WHERE status = 'valid' ORDER BY host, start""")
    dual = q("""SELECT host, epoch(min(t0)) FROM c0_states WHERE state LIKE 'dual (hex+bin)%' GROUP BY 1""")
    down = q("SELECT host, epoch(hour) FROM h2_node_hourly WHERE valid_share < 0.5 AND hour >= TIMESTAMPTZ '2026-10-22 09:00:00+00'")
    c = canvas("What each node did, from the first block to the last",
               "UTC · solid = building and verifying · hatched = replaying · thin = two trees · green = one tree · red = not validating")
    x0, x1, top, rh = 160, 916, 92, 27
    xs = Scale(t0, t1, x0, x1)
    y_bot = top + rh * len(HOSTS)
    day_ticks(c, xs, t0, t1, top - 4, y_bot)
    xen_line(c, xs, top - 8, y_bot)
    fork_line(c, xs, top - 8, y_bot)
    for i, h in enumerate(HOSTS):
        y = top + i * rh
        c.node(24, y + 17, h, size=11.5)
        c.text(130, y + 17, f"{CAP[h]}G", 10, SUB)
        mine = [r for r in runs if r[0] == h]
        for host, method, a, b, s, total in mine:
            c.rect(xs(a), y + 4, max(xs(b) - xs(a), 1), rh - 8, NODE[h], title=f"{method} core {fmt_dur(b - a)}")
            c.rect(xs(b), y + 7, max(xs(s) - xs(b), 1), rh - 14, "url(#hG)", title=f"replay {fmt_dur(s - b)}")
            nxt = min([r[2] for r in mine if r[2] > s] + [FORK])
            c.rect(xs(s), y + rh / 2 - 1.5, xs(nxt) - xs(s), 3, NODE[h], opacity=0.55)
            c.text(xs(s) + 4, y + 11, f"{'self' if method == 'self' else 'import'} {fmt_dur(total)}", 9.5, TXT)
        for host, a in dual:
            if host == h:
                c.rect(xs(a), y + rh / 2 - 1.5, xs(FORK) - xs(a), 3, NODE[h], opacity=0.55)
                c.text(xs(a) + 4, y + 11, "two trees (hex+bin)", 9.5, SUB)
        c.rect(xs(FORK), y + rh / 2 - 1.5, xs(t1) - xs(FORK), 3, GRN, opacity=0.7)
        for host, hr in down:
            if host == h:
                c.rect(xs(hr), y + 4, max(xs(hr + 3600) - xs(hr), 1), rh - 8, RED, opacity=0.45)
    wrap(c, 24, y_bot + 30, "nethermind-1 and besu-1 migrated twice: a snapshot import on 10-23, then a self-conversion on 10-27 under the XEN load. "
                            "Red: the two 16 GiB geths after the fork (OOM, 3 h 40 m), geth-2 (26 h), the erigons stalled on 10-29 (1 h), besu-1's restore on 10-27, and the day-one attempts.")
    return c.save("f2-timeline")


# ------------------------------------------------------------------------------------------------------------- F3
def f3():
    """Per-block workload, devnet eras vs mainnet."""
    pre = q("SELECT avg(gas_used)/1e6, avg(txs), avg(slot_writes), avg(code_changes) FROM workload_devnet WHERE era = 'live, before load' AND slot_writes IS NOT NULL")[0]
    xen = q("SELECT avg(gas_used)/1e6, avg(txs), avg(slot_writes), avg(code_changes) FROM workload_devnet WHERE era = 'live, XEN load' AND slot_writes IS NOT NULL AND gas_used >= 150e6")[0]
    syn = q("SELECT avg(gas_used)/1e6, avg(txs), avg(slot_writes), avg(code_changes) FROM workload_devnet WHERE era = 'synthetic N+1→genesis' AND slot_writes IS NOT NULL")[0]
    mn = q("SELECT avg(gas_used)/1e6, avg(txs), avg(slots_written), avg(contracts) FROM workload_mainnet WHERE \"window\" = 'recent'")[0]
    empty = q("SELECT avg((gas_used < 5e6)::INT) FROM workload_devnet WHERE era = 'live, XEN load'")[0][0]
    series = [("mainnet today", mn, GRAY), ("devnet before the load", pre, BLUE), ("XEN load, full blocks", xen, ORANGE), ("replay window (synthetic)", syn, LAV)]
    panels = [("gas used per block", 0, " Mgas", 0), ("transactions per block", 1, "", 0), ("storage slots written", 2, "", 0), ("contracts created", 3, "", 0)]
    c = canvas("Three loads, each heavier than mainnet", "per-block means · mainnet: blocks 26.24–26.29 M · devnet: headers + sampled access lists (1 in 20–100 blocks)")
    pw, px0, top, bottom = 212, 24, 136, 322
    for k, (title, idx, unit, dec) in enumerate(panels):
        x0 = px0 + k * (pw + 16)
        c.text(x0, top - 14, title, 10.5, TXT, weight=600)
        vmax = max(s[1][idx] for s in series) * 1.18
        ys = Scale(0, vmax, bottom, top)
        bw = (pw - 24) / 4
        for i, (name, vals, col) in enumerate(series):
            v = vals[idx]
            x = x0 + 8 + i * bw
            c.rect(x, ys(v), bw - 6, bottom - ys(v), col, opacity=0.9)
            label = f"{v:,.{dec}f}{unit}" if v >= 1 else "0"
            c.text(x + (bw - 6) / 2, ys(v) - 5, label, 9.5, TXT, anchor="middle")
            if i and v >= 1:
                c.text(x + (bw - 6) / 2, ys(v) - 16, f"{v / mn[idx]:.1f}×", 9, SUB, anchor="middle")
            note("f3", f"{name} {title}", round(v, 1))
        c.line(x0, bottom, x0 + pw, bottom, AXIS)
    c.legend(24, 96, [(n, col, "box") for n, _, col in series], size=10, gap=14)
    note("f3", "xen_empty_share", round(empty, 2))
    wrap(c, 24, 344, f"Full XEN blocks sat at {xen[0]:.0f} Mgas against a 200 M limit, every other block ({empty * 100:.0f} %) near-empty: a shape EIP-1559 does not allow on mainnet, where the base fee "
                     f"would price such blocks out within minutes. The replay window is the 50.4 k synthetic blocks every import re-executed: {syn[2]:,.0f} storage writes each.")
    return c.save("f3-load-vs-mainnet")


# ------------------------------------------------------------------------------------------------------------- F4
def f4():
    """Sustained chain throughput per hour vs mainnet, through the fork."""
    rows = q("""SELECT epoch(date_trunc('hour', t)), sum(gas_used)/3600/1e6, sum(txs)/3600.0
                FROM workload_devnet WHERE era LIKE 'live%' AND t IS NOT NULL GROUP BY 1 HAVING count(*) >= 60 ORDER BY 1""")
    t0, t1 = T0, CHAIN_END
    c = canvas("Three times mainnet's throughput, for nine days", "per hour · gas executed per second (top) and transactions per second (bottom) · dashed = mainnet today", h=380)
    x0, x1 = 70, 905
    xs = Scale(t0, t1, x0, x1)
    panels = [("Mgas/s", 1, MAINNET["mgas_s"], 86, 196), ("tx/s", 2, MAINNET["tx_s"], 222, 332)]
    for lab, idx, ref, y0, y1 in panels:
        vmax = max(max(r[idx] for r in rows), ref) * 1.12
        ys = Scale(0, vmax, y1, y0)
        for v in nice_ticks(0, vmax, 3):
            c.line(x0, ys(v), x1, ys(v), GRID)
            c.text(x0 - 6, ys(v) + 3.5, f"{v:g}", 10, SUB, anchor="end")
        c.text(x0 - 46, (y0 + y1) / 2, lab, 10.5, SUB, anchor="middle", rotate=-90)
        pts, last = [], None
        for r in rows:
            if last is not None and r[0] - last > 3600:
                pts.append(None)
            pts.append((xs(r[0] + 1800), ys(r[idx])))
            last = r[0]
        c.path(pts, GRN, 1.8)
        c.line(x0, ys(ref), x1, ys(ref), GRAY, 1.2, "5 3")
        c.text(x1 - 4, ys(ref) - 5, f"mainnet {ref:.1f}", 9.5, SUB, anchor="end")
        c.line(x0, y1, x1, y1, AXIS)
        xen_line(c, xs, y0, y1, label=None)
        fork_line(c, xs, y0, y1, label=None)
    day_ticks(c, xs, t0, t1, 334, 334)
    c.text(xs(XEN) + 4, 82, "XEN load", 9.5, YEL)
    c.text(xs(FORK) + 4, 82, "fork", 9.5, RED)
    pre = [r for r in rows if utc("10-24 00:00") <= r[0] < XEN]
    post = [r for r in rows if XEN + 3600 < r[0] < FORK]
    after = [r for r in rows if r[0] > FORK + 3600]
    g0, g1, g2 = (sum(r[1] for r in s) / len(s) for s in (pre, post, after))
    n0, n1_ = (sum(r[2] for r in s) / len(s) for s in (pre, post))
    note("f4", "mgas_s_before_load", round(g0, 1)); note("f4", "mgas_s_under_load", round(g1, 1)); note("f4", "mgas_s_after_fork", round(g2, 1))
    note("f4", "x_mainnet_before", round(g0 / MAINNET["mgas_s"], 1)); note("f4", "x_mainnet_under", round(g1 / MAINNET["mgas_s"], 1))
    c.text(x0 + 6, 100, f"before the load: {g0:.1f} Mgas/s ({g0 / MAINNET['mgas_s']:.1f}× mainnet) · under it: {g1:.1f} ({g1 / MAINNET['mgas_s']:.1f}×) · after the fork, one tree: {g2:.1f} ({g2 / MAINNET['mgas_s']:.1f}×)", 10, TXT)
    c.text(x0 + 6, 236, f"before the load: {n0:.0f} tx/s ({n0 / MAINNET['tx_s']:.1f}× mainnet) · under it: {n1_:.0f} tx/s ({n1_ / MAINNET['tx_s']:.1f}×): fewer, heavier transactions", 10, TXT)
    wrap(c, 24, 358, "Mainnet: 30.4 Mgas and 248 transactions per 12 s block over blocks 26.24–26.29 M. Gaps: hours with fewer than 60 sampled blocks. The chain's last block: 10-30 14:11 UTC.")
    return c.save("f4-throughput")


# ------------------------------------------------------------------------------------------------------------- F5
def peak_datadir_tib(rid):
    """Peak datadir of a run, from its start until it reached the head, in TiB (chain history included)."""
    host = rid.split("/")[0]
    return q(f"""SELECT max(r.datadir) / 2^40 FROM resources r JOIN a1_runs a ON a.host = r.host AND a.run_id = '{rid}'
                 WHERE r.host = '{host}' AND r.t BETWEEN a.start AND a.synced""")[0][0]


def f5():
    """EIP-7870 recommendations vs what the devnet nodes had, and what the migration needed."""
    peak = {}
    for rid in RUNS_ALL:
        peak[rid] = peak_datadir_tib(rid)
        note("f5", f"{rid} peak_datadir_tib", round(peak[rid], 2))
    self_pk = [peak[r] for r in SELF16]
    imp_pk = [peak[r] for r in RUNS_ALL if r.endswith("import")]
    c = canvas("Below the recommended hardware, with room to spare", "EIP-7870 (March 2026) vs the devnet's execution containers · every host: 16 vCPU, 125.8 GiB RAM, one 2.31 TiB disk", h=330)
    cols = [("", 24), ("EIP-7870 full node", 222), ("EIP-7870 attester", 400), ("devnet, 16 GiB nodes (5)", 578), ("devnet, 32 GiB nodes (4)", 756)]
    rows = [("memory", ["32 GB", "64 GB", "16 GiB cap", "32 GiB cap"], [None, None, "½ full node, ¼ attester", "= full node, ½ attester"], [None, None, RED, YEL]),
            ("disk fitted", ["4 TB NVMe", "4 TB NVMe", "2.3 TB", "2.3 TB"], [None, None, "0.58× either", "0.58× either"], [None, None, RED, RED]),
            ("disk the migration used", ["", "", f"{min(self_pk):.2f}–{max(self_pk):.2f} TiB", f"{min(imp_pk) + 0.15:.2f}–{max(imp_pk) + 0.15:.2f} TiB"],
             [None, None, "self-conversion, peak datadir", "import, incl. the 163 GB package"], [None, None, GRN, GRN]),
            ("CPU", ["4 c / 8 t", "8 c / 16 t", "16 vCPU", "16 vCPU"], [None, None, "above both; 3–5 cores busy", "above both; 3–5 cores busy"], [None, None, GRN, GRN])]
    y = 100
    for name, x in cols:
        c.text(x, y, name, 10.5, SUB)
    c.line(24, y + 8, 916, y + 8, AXIS)
    for i, (lab, vals, notes, cols_) in enumerate(rows):
        yy = y + 36 + i * 40
        c.text(24, yy, lab, 11.5, TXT, weight=600)
        for j, v in enumerate(vals):
            x = cols[j + 1][1]
            col = cols_[j]
            if col:
                c.rect(x - 8, yy - 17, 168, 34, col, opacity=0.14, rx=4)
            c.text(x, yy, v, 11, TXT)
            if notes[j]:
                c.text(x, yy + 13, notes[j], 8.5, col or SUB)
    note("f5", "self_peak_datadir_tib", (round(min(self_pk), 2), round(max(self_pk), 2))); note("f5", "import_peak_datadir_tib", (round(min(imp_pk) + 0.15, 2), round(max(imp_pk) + 0.15, 2)))
    wrap(c, 24, 300, "Memory and disk sat below the full-node line on every node. The migration's peak footprint, chain history included, stayed under 2 TiB on every self-conversion: half of EIP-7870's disk.")
    return c.save("f5-hardware")


# ------------------------------------------------------------------------------------------------------------- D2
def d2():
    """The two migration methods as data flows, with what each one needs."""
    c = canvas("Two ways to build the binary tree", "blue = construction · green = verification against a header · grey = inputs someone has to produce", h=416)
    rows = [
        ("Snapshot import", "geth-1, geth-2, nethermind-1, nethermind-2, besu-1, besu-2", 118, [
            ("snapshot + preimages", ["163 GB, produced and", "shipped by a third party"], GRAY),
            ("verify preimages", ["every key hashes", "to its MPT path"], GRN),
            ("stream leaves, build", ["root = the snapshot's", "(check 1)"], BLUE),
            ("write nodes, code", ["2.8 B nodes,", "2.5 M codes"], BLUE),
            ("check 2", ["MPT root re-derived", "= header N"], GRN),
            ("replay N+1 → head", ["52–58 k blocks", "of access lists"], "url(#hG)"),
        ]),
        ("Self-conversion", "geth-3, nethermind-1, besu-1", 248, [
            ("own flat state at P", ["+ preimage file (62 GB)", "+ keys from BALs"], GRAY),
            ("scan own state", ["accounts and slots,", "in key order"], BLUE),
            ("build + write", ["3.6 B leaves", "→ 2.9 B nodes"], BLUE),
            ("code", ["2.5 M codes", "re-assembled"], BLUE),
            ("check 2, geth only", ["MPT root re-derived", "= header P"], GRN),
            ("replay P+1 → head", ["0.9–1.5 k blocks:", "a few minutes"], "url(#hG)"),
        ]),
    ]
    bw, gap, x0 = 140, 9, 24
    for title, who, y, boxes in rows:
        c.text(24, y - 12, title, 12.5, TXT, weight=600)
        c.text(24 + len(title) * 12.5 * 0.62 + 10, y - 12, who, 9.5, SUB)
        for i, (t, lines, col) in enumerate(boxes):
            x = x0 + i * (bw + gap)
            if col.startswith("url"):
                c.rect(x, y, bw, 62, col, rx=6)
                c.text(x + bw / 2, y + 17, t, 10, TXT, anchor="middle", weight=600)
                for j, l in enumerate(lines):
                    c.text(x + bw / 2, y + 31 + j * 13, l, 9.5, TXT, anchor="middle")
            else:
                _box(c, x, y, bw, 62, t, lines, col, fill=PANEL if col != GRAY else "#101010")
            if i:
                _arrow(c, x - gap + 1, x - 1, y + 31)
    c.text(24, 350, "Moving pieces, import: a snapshot producer, its distribution, the preimage file, the anchor's finality, a week of blocks to replay.", 10, TXT)
    c.text(24, 366, "Self-conversion: the preimage file and the node's own state; the replay is only the blocks produced while it converted.", 10, TXT)
    wrap(c, 24, 386, "Nethermind's and Besu's self-conversions run no check 2: nothing verifies their tree until the fork's header carries the binary root. Our root sampling across nodes saw 0 divergences.")
    return c.save("d2-two-methods")


# ------------------------------------------------------------------------------------------------------------- F6, F7
def _phase_color(phase):
    if phase.startswith(("U2+U3", "U1-U3")):
        return PHASE["U3"]
    return PHASE.get(phase[:2], GRAY)


def _phases(run_ids, title, sub, name, foot, h=310):
    runs = {r[0]: r for r in q("SELECT run_id, host, method, t_core_s, t_total_s, cap_gib FROM a1_runs WHERE status = 'valid'")}
    ph = q("""SELECT p.run_id, p.phase, epoch(p.start) - epoch(r.start), p.dur_s FROM a2_phases p JOIN a1_runs r USING (run_id)
              WHERE p.u <> 'U0' ORDER BY p.run_id, p.start""")
    c = canvas(title, sub, h=h)
    x0, x1, top, rh = 300, 860, 110, 34
    xs = Scale(0, 6.5 * 3600, x0, x1)
    for hh in range(0, 7):
        c.line(xs(hh * 3600), top - 4, xs(hh * 3600), top + rh * len(run_ids) + 2, GRID)
        c.text(xs(hh * 3600), top + rh * len(run_ids) + 15, f"{hh}h", 10, SUB, anchor="middle")
    for i, rid in enumerate(run_ids):
        _, host, method, core, total, cap = runs[rid]
        y = top + i * rh
        c.node(24, y + 20, host, size=11.5)
        c.text(150, y + 20, f"{'import' if method == 'import' else 'self-convert'} · {cap}G", 10, SUB)
        for rid2, phase, off, dur in ph:
            if rid2 != rid:
                continue
            a, b = xs(off), xs(off + dur)
            if phase.startswith("U7"):
                c.rect(a, y + 9, max(b - a, 0.8), rh - 17, "url(#hG)", title=f"{phase}: {fmt_dur(dur)}")
            else:
                c.rect(a, y + 5, max(b - a, 0.8), rh - 9, _phase_color(phase), title=f"{phase}: {fmt_dur(dur)}")
            if dur > 1500 and not phase.startswith("U7") and b - a > 34:
                c.text((a + b) / 2, y + 20, fmt_dur(dur), 8.5, "#0b0b0b", anchor="middle")
        if xs(total) - xs(core) > 80:
            c.text(xs(core) + 5, y + 20, f"tree {fmt_dur(core)}", 9.5, TXT)
            c.text(xs(total) + 5, y + 20, fmt_dur(total), 10.5, TXT, weight=600)
        else:
            c.text(xs(total) + 5, y + 20, f"{fmt_dur(total)}  (tree {fmt_dur(core)})", 10, TXT, weight=600)
        note(name, f"{rid} t_core", fmt_dur(core)); note(name, f"{rid} t_total", fmt_dur(total))
    c.legend(24, 92, [("preimages", PHASE["U1"], "box"), ("leaves / scan", PHASE["U2"], "box"), ("build + write", PHASE["U3"], "box"),
                      ("code", PHASE["U4"], "box"), ("check 2", PHASE["U5"], "box"), ("read-back", PHASE["U6"], "box"), ("replay", "hG", "pattern")], size=9.5, gap=8)
    wrap(c, 24, h - 34, " ".join(foot))
    return c.save(name)


def f6():
    return _phases(IMPORTS16, "Snapshot import on 16 GiB: where the time goes", "hours from the migration's start · solid = building and verifying the tree · hatched = replaying the blocks since the anchor",
                   "f6-import-phases", ["Besu logs no step boundaries before check 1, so preimages, leaves and build show as one span. nethermind-1 imported without a preimage file and without check 2;",
                                        "its replay was OOM-killed 28 times and resumed every time. geth-1's replay ran at 3.8 blocks/s against geth-2's 7.1 on 32 GiB."])


def f7():
    return _phases(SELF16, "Self-conversion on 16 GiB: where the time goes", "hours from the migration's start, same scale as the import figure · hatched = replaying the blocks produced while converting",
                   "f7-self-phases", ["geth re-derives the MPT root at P from the new tree (check 2); Nethermind and Besu do not: nothing checks their tree until the fork's header. Our root sampling across nodes saw no divergence.",
                                      "nethermind-1 and besu-1 self-converted on 10-27 under the XEN load, while validating 193-Mgas blocks."])


# ------------------------------------------------------------------------------------------------------------- F8
def f8():
    """Best run per client × method, 16 GiB only."""
    runs = {r[0]: r for r in q("""SELECT run_id, host, method, build, t_core_s, t_total_s, replay_blocks, core_rss_peak, replay_rss_peak, ooms_in_run, cap_gib
                                 FROM r1_compare WHERE status = 'valid'""")}
    c = canvas("The best run of each client, per method, on 16 GiB", "tree verified = time to a verified binary tree · at the head = time to the chain's head · memory = peak anon, % of cap", h=420)
    cols = [("snapshot import", 24 + 150), ("self-conversion", 24 + 150 + 372)]
    for name, x in cols:
        c.text(x, 92, name, 12, TXT, weight=600)
    c.line(24, 100, 916, 100, AXIS)
    for i, cl in enumerate(("geth", "nethermind", "besu")):
        y = 118 + i * 100
        c.client_label(24, y + 16, cl, size=13)
        for j, method in enumerate(("import", "self")):
            x = cols[j][1]
            rid = next(r for r in RUNS16 if r.endswith(method) and client(r.split("/")[0]) == cl)
            _, host, _m, build, core, total, nblk, pk_c, pk_r, ooms, cap = runs[rid]
            c.rect(x - 8, y - 6, 356, 86, PANEL, rx=6, stroke=NODE[host], sw=1)
            c.node(x, y + 10, host, size=11)
            c.text(x + 110, y + 10, f"build {str(build)[:9]}", 9, SUB)
            c.text(x, y + 28, f"tree verified in {fmt_dur(core)} · at the head in {fmt_dur(total)}", 10.5, TXT, weight=600)
            c.text(x, y + 44, f"replayed {fmt_num(nblk)} blocks · memory {pct(pk_c)} → {pct(pk_r)}", 10, TXT)
            c.text(x, y + 58, f"verified by: {VERIFY[rid]}", 9.5, GRN)
            c.text(x, y + 72, f"OOM kills during the run: {int(ooms)}" + (" (every one resumed)" if ooms else ""), 9.5, RED if ooms else SUB)
            note("f8", f"{rid} t_total", fmt_dur(total)); note("f8", f"{rid} ooms", int(ooms)); note("f8", f"{rid} verify", VERIFY[rid])
    wrap(c, 24, 406, "The 32 GiB runs (geth-2, nethermind-2, besu-2 imports) reached the head in 4h22m, 4h40m and 4h59m: more memory shortened the import's replay, not its build.")
    return c.save("f8-best-run-matrix")


# ------------------------------------------------------------------------------------------------------------- F9
STATES = ["one tree", "migrating", "replay", "two trees", "two trees + load", "binary only"]
PERIOD_SQL = """CASE WHEN state LIKE 'migrating%' THEN 'migrating' WHEN state LIKE 'replay%' THEN 'replay'
                     WHEN state IN ('MPT only (hex)', 'MPT only') THEN 'one tree'
                     WHEN state IN ('synced', 'dual (hex+bin)') THEN 'two trees'
                     WHEN state IN ('synced (load)', 'dual (hex+bin) (load)') THEN 'two trees + load' END"""


# When each geth ran a fixed build on the binary tree alone (the others: one hour after the fork).
BIN_START = {"geth-1": utc("10-30 09:55"), "geth-3": utc("10-30 09:57"), "geth-2": utc("10-30 11:48")}


def _state_costs():
    rows = q(f"""WITH per AS (SELECT host, t0, CASE WHEN t1 > to_timestamp({FORK}) THEN to_timestamp({FORK}) ELSE t1 END AS t1, {PERIOD_SQL} AS period FROM c0_states)
                 SELECT b.host, p.period, median(b.np_ms / (b.gas_used / 1e6)), median(b.np_ms), count(*)
                 FROM blocks_node b JOIN per p ON p.host = b.host AND b.t >= p.t0 AND b.t < p.t1
                 WHERE p.period IS NOT NULL AND b.status = 'VALID' AND b.gas_used >= 50e6 GROUP BY 1, 2""")
    d = {(h, p): (a, b, n) for h, p, a, b, n in rows}
    for h in HOSTS:
        start = BIN_START.get(h, FORK + 3600)
        a, b, n = q(f"""SELECT median(np_ms / (gas_used / 1e6)), median(np_ms), count(*) FROM blocks_node
                        WHERE host = '{h}' AND status = 'VALID' AND gas_used >= 50e6 AND t >= to_timestamp({start})""")[0]
        d[(h, "binary only")] = (a, b, n)
    return d


def f9():
    """Grid: block processing per MGas per node and state, including the binary-only state after the fork."""
    d = _state_costs()
    c = canvas("Block processing per unit of work, state by state", "median newPayload ms per MGas, full blocks (≥ 50 Mgas) · right: ms per block, two trees under the load → binary only", h=430)
    x0, top, rh, cw = 150, 118, 26, 92
    for j, s in enumerate(STATES):
        c.text(x0 + j * cw + cw / 2, top - 10, s, 9.5, TXT, anchor="middle", weight=600)
    c.text(x0 + 6 * cw + 95, top - 10, "ms / block", 9.5, TXT, anchor="middle", weight=600)
    c.text(x0 + 6 * cw + 95, top - 24, "two trees + load → binary", 8.5, SUB, anchor="middle")
    vmax = 2.2
    for i, h in enumerate(HOSTS):
        y = top + i * rh
        c.node(24, y + 17, h, size=11.5)
        for j, s in enumerate(STATES):
            v = d.get((h, s))
            x = x0 + j * cw
            if v is None or v[2] < 20:
                c.text(x + cw / 2, y + 17, "·", 10, DIM, anchor="middle")
                continue
            f = min(v[0] / vmax, 1)
            c.rect(x + 1, y + 3, cw - 2, rh - 6, f"rgb({int(40 + 215 * f)},{int(170 - 120 * f)},60)", opacity=0.22 + 0.5 * f, rx=3)
            c.text(x + cw / 2, y + 17, f"{v[0]:.2f}", 10, TXT, anchor="middle")
            note("f9", f"{h} {s} ms_per_mgas", round(v[0], 2)); note("f9", f"{h} {s} ms_per_block", round(v[1]))
        a, b = d.get((h, "two trees + load")), d.get((h, "binary only"))
        if a and b:
            ratio = b[1] / a[1]
            c.text(x0 + 6 * cw + 95, y + 17, f"{a[1]:.0f} → {b[1]:.0f} ms  ({ratio:.1f}×)", 10, RED if ratio > 1.5 else (GRN if ratio < 0.95 else TXT), anchor="middle")
            note("f9", f"{h} ratio_binary_over_two_trees_load", round(ratio, 2))
    wrap(c, 24, 378, "'one tree' = the hexary trie alone (erigon's week before 10-25; the first hour of the others). 'binary only' = after the fork on the fixed builds: from 10-30 09:55 for geth-1/3 and 11:48 for geth-2, "
                     "from one hour after the fork for the others. Full blocks were ~97 Mgas before the load and ~193 under it, so per MGas falls as per block rises.")
    return c.save("f9-processing-by-state")


# ------------------------------------------------------------------------------------------------------------- F10
def f10():
    """BAL-replay throughput per run: live-block rate, and the minutes a day of mainnet would take at that rate."""
    rows = {r[0]: r for r in q("""SELECT run_id, host, method, cap_gib, replay_blocks, blk_s, live_blk_s, synthetic_blk_s, slot_writes_s, mainnet_blocks_per_s,
                                        minutes_per_mainnet_day FROM d4_replay_mainnet_minutes""")}
    c = canvas("How fast the BAL replay catches up", "left: blocks replayed per second, live blocks (bright) and synthetic window (dim) · right: a day of mainnet at that rate", h=460)
    lx0, lx1, rx0, rx1, top, rh = 240, 560, 660, 880, 104, 30
    xs = Scale(0, 36, lx0, lx1)
    xr = Scale(0, 25, rx0, rx1)
    for v in (0, 10, 20, 30):
        c.line(xs(v), top - 4, xs(v), top + rh * len(RUNS_ALL) + 2, GRID)
        c.text(xs(v), top + rh * len(RUNS_ALL) + 15, f"{v} blk/s", 9.5, SUB, anchor="middle")
    for v in (0, 10, 20):
        c.line(xr(v), top - 4, xr(v), top + rh * len(RUNS_ALL) + 2, GRID)
        c.text(xr(v), top + rh * len(RUNS_ALL) + 15, f"{v} min", 9.5, SUB, anchor="middle")
    for i, rid in enumerate(RUNS_ALL):
        y = top + i * rh
        _, host, method, cap, nblk, blk, live, syn, sw, mbps, mins = rows[rid]
        c.node(24, y + 18, host, size=11.5)
        c.text(150, y + 18, f"{'import' if method == 'import' else 'self'} · {cap}G", 10, SUB)
        if syn and syn > 0:
            c.rect(lx0, y + 11, xs(min(syn, 36)) - lx0, rh - 16, NODE[host], opacity=0.35, title=f"synthetic {syn:.1f} blk/s")
        lv = live if live and live > 0 else blk
        c.rect(lx0, y + 6, xs(min(lv, 36)) - lx0, rh - 12, NODE[host], opacity=0.9, title=f"live {lv:.1f} blk/s")
        c.text(xs(min(lv, 36)) + 5, y + 18, f"{lv:.0f}", 10, TXT, weight=600)
        mins_live = 7200 / lv / 60
        c.rect(rx0, y + 6, xr(min(mins_live, 25)) - rx0, rh - 12, GRN, opacity=0.8)
        c.text(xr(min(mins_live, 25)) + 5, y + 18, f"{mins_live:.0f} min", 10, TXT, weight=600)
        note("f10", f"{rid} live_blk_s", round(lv, 1)); note("f10", f"{rid} synthetic_blk_s", round(syn or 0, 1)); note("f10", f"{rid} min_per_mainnet_day_live_rate", round(mins_live, 1))
        note("f10", f"{rid} min_per_mainnet_day_write_scaled", round(mins, 1))
    wrap(c, 24, 408, "Live devnet blocks carried 665–1,057 distinct storage writes, mainnet's carry ~833, so the live-block rate transfers. The synthetic window's blocks carried ~5 k writes each: "
                     "scaled by writes, the imports' replay would cover a day of mainnet in 1–5 minutes. Live rates from 3–7 cursor samples for geth and Nethermind; nethermind-1's self-conversion shows its overall rate.")
    return c.save("f10-replay-rate")


# ------------------------------------------------------------------------------------------------------------- F11
def f11():
    import charts_timing as ct
    ct.g18()
    for r in q("SELECT run_id, round(breakeven_days, 1), round(t_total_self_s / 3600, 2), round(t_total_import_0d_s / 3600, 2) FROM j2_projection WHERE cap_gib = 16"):
        note("f11", f"{r[0]} breakeven_days", r[1]); note("f11", f"{r[0]} self_h", r[2]); note("f11", f"{r[0]} import_0d_h", r[3])
    return rename("G18-import-vs-self", "f11-import-vs-self")


# ------------------------------------------------------------------------------------------------------------- F12
def f12():
    """Hourly median newPayload time on full blocks, one panel per client, through the fork."""
    t0, t1 = T0, CHAIN_END
    rows = q("""SELECT host, epoch(date_trunc('hour', t)), median(np_ms) FROM blocks_node
                WHERE status = 'VALID' AND gas_used >= 50e6 GROUP BY 1, 2 HAVING count(*) >= 20 ORDER BY 1, 2""")
    win = q("SELECT host, epoch(start), epoch(synced) FROM a1_runs WHERE status = 'valid' AND synced IS NOT NULL")
    c = canvas("Block processing through the nine days", "hourly median newPayload time, full blocks (≥ 50 Mgas) · shaded = that node migrating · yellow = XEN load · red = fork", h=440)
    panels = [("geth", 24, 96), ("nethermind", 484, 96), ("besu", 24, 262), ("erigon", 484, 262)]
    pw, ph = 432, 126
    for cl, px, py in panels:
        hosts = [h for h in HOSTS if client(h) == cl]
        x0, x1, y0, y1 = px + 44, px + pw, py + 8, py + ph
        xs = Scale(t0, t1, x0, x1)
        vmax = max([r[2] for r in rows if client(r[0]) == cl] + [50]) * 1.12
        ys = Scale(0, vmax, y1, y0)
        c.client_label(px, py - 4, cl, size=12)
        for v in nice_ticks(0, vmax, 3):
            c.line(x0, ys(v), x1, ys(v), GRID)
            c.text(x0 - 5, ys(v) + 3.5, f"{v:g}", 9, SUB, anchor="end")
        c.text(x0 - 36, (y0 + y1) / 2, "ms", 9, SUB, anchor="middle", rotate=-90)
        for k, h in enumerate(hosts):
            for host, a, b in win:
                if host == h:
                    c.rect(xs(a), y0, max(xs(b) - xs(a), 1.5), y1 - y0, NODE[h], opacity=0.18)
            pts, last = [], None
            for r in rows:
                if r[0] != h:
                    continue
                if last is not None and r[1] - last > 3600:
                    pts.append(None)
                pts.append((xs(r[1] + 1800), ys(min(r[2], vmax))))
                last = r[1]
            c.path(pts, NODE[h], 1.6)
            c.node(x0 + 6 + k * 96, y0 + 11, h, size=9.5)
        xen_line(c, xs, y0, y1, label=None)
        fork_line(c, xs, y0, y1, label=None)
        c.line(x0, y1, x1, y1, AXIS)
        day_ticks(c, xs, t0, t1, y1, y1)
    wrap(c, 24, 410, "Lines break where a node answered fewer than 20 full blocks in the hour (down, or answering SYNCING). After the fork every node runs on the binary tree alone; the geths' step is the one cost that grew.")
    return c.save("f12-processing-timeline")


# ------------------------------------------------------------------------------------------------------------- F13
def f13():
    """The fork crossing: 2-minute medians −2 h → +6 h per node, and the first ten post-fork blocks."""
    rows = q(f"""SELECT host, floor((epoch(t) - {FORK}) / 120) * 120 + 60 AS dt, median(np_ms) AS ms,
                        CASE WHEN bool_and(status = 'VALID') THEN 'VALID' ELSE 'other' END AS status
                 FROM blocks_node WHERE epoch(t) BETWEEN {FORK} - 7200 AND {FORK} + 21600 GROUP BY 1, 2 ORDER BY 1, 2""")
    first = n1()
    c = canvas("Crossing binaryTrieTime", "engine_newPayload ms, 2-minute medians per node · hours from 2026-10-29 09:00 UTC · gaps = node down · below: first ten blocks", h=500)
    x0, x1, y0, y1 = 72, 770, 84, 300
    ymax = 2000
    xs, ys = Scale(-7200, 21600, x0, x1), Scale(0, ymax, y1, y0)
    for v in nice_ticks(0, ymax, 5):
        c.line(x0, ys(v), x1, ys(v), GRID)
        c.text(x0 - 6, ys(v) + 3.5, f"{v:g}", 9.5, SUB, anchor="end")
    for hh in range(-2, 7):
        c.text(xs(hh * 3600), y1 + 14, f"{hh:+d}h" if hh else "fork", 9.5, SUB, anchor="middle")
        c.line(xs(hh * 3600), y0, xs(hh * 3600), y1, GRID, opacity=0.5)
    c.line(x0, y1, x1, y1, AXIS)
    c.line(xs(0), y0, xs(0), y1, RED, 1.4, "4 3")
    c.text(x0 - 46, (y0 + y1) / 2, "ms", 10, SUB, anchor="middle", rotate=-90)
    for h in HOSTS:
        seg, last = [], None
        for r in rows:
            if r[0] != h:
                continue
            if last is not None and r[1] - last > 600:
                c.path(seg, NODE[h], 1.5)
                seg = []
            seg.append((xs(r[1]), ys(min(r[2], ymax))))
            last = r[1]
        c.path(seg, NODE[h], 1.5)
    for i, h in enumerate(HOSTS):
        c.node(790, 98 + i * 22, h, size=10.5)
    ty = 340
    c.text(24, ty, "first 10 post-fork blocks, VALID answers", 10.5, TXT, weight=600)
    c.text(300, ty, "median", 9.5, SUB); c.text(380, ty, "max", 9.5, SUB); c.text(460, ty, "last 300 MPT blocks, median", 9.5, SUB); c.text(680, ty, "non-VALID answers in the first hour", 9.5, SUB)
    c.line(24, ty + 6, 916, ty + 6, AXIS)
    for i, h in enumerate(HOSTS):
        yy = ty + 24 + (i // 3) * 36 + (i % 3) * 0  # three rows of three? keep simple: one line each
    for i, h in enumerate(HOSTS):
        yy = ty + 22 + i * 15
        r = first[h]
        c.node(24, yy, h, size=9.5)
        c.text(300, yy, f"{r[2]:.0f} ms", 9.5, TXT); c.text(380, yy, f"{r[3]:.0f} ms", 9.5, TXT); c.text(460, yy, f"{r[1]:.0f} ms", 9.5, SUB); c.text(680, yy, f"{int(r[5])}", 9.5, GRN if r[5] == 0 else RED)
        note("f13", f"{h} first10_p50_ms", round(r[2])); note("f13", f"{h} first10_max_ms", round(r[3])); note("f13", f"{h} pre_p50_ms", round(r[1])); note("f13", f"{h} non_valid_first_hour", int(r[5]))
    return c.save("f13-fork-crossing")


# ------------------------------------------------------------------------------------------------------------- F14
def f14():
    """After the fork: disk released, memory before/after, block cost on one binary tree vs two trees."""
    fork, cost = n1(), n2()
    c = canvas("After the fork: one tree instead of two", "per node · left: disk freed by the disposal · middle: memory 24 h before vs after · right: ms per full block, two trees → binary", h=410)
    top, rh = 104, 26
    panels = [(24, 290), (320, 580), (620, 820)]
    xs_d = Scale(0, 400, panels[0][0] + 110, panels[0][1])
    xs_m = Scale(0, 32, panels[1][0] + 10, panels[1][1])
    xs_c = Scale(0, 700, panels[2][0] + 10, panels[2][1])
    c.text(panels[0][0], top - 12, "disk released (GiB)", 10, TXT, weight=600)
    c.text(panels[1][0], top - 12, "anonymous memory (GiB), before → after", 10, TXT, weight=600)
    c.text(panels[2][0], top - 12, "ms per block (> 150 Mgas), two trees → binary", 10, TXT, weight=600)
    for i, h in enumerate(HOSTS):
        y = top + i * rh
        c.node(panels[0][0], y + 17, h, size=10.5)
        rel = fork[h][11]
        c.rect(xs_d(0), y + 6, xs_d(min(rel, 400)) - xs_d(0), rh - 12, NODE[h], opacity=0.85)
        c.text(xs_d(min(rel, 400)) + 4, y + 17, f"{rel:.0f}", 9.5, TXT)
        a, b = fork[h][7], fork[h][8]
        c.line(xs_m(a), y + 13, xs_m(b), y + 13, SUB, 1)
        c.circle(xs_m(a), y + 13, 3.5, GRAY); c.circle(xs_m(b), y + 13, 3.5, NODE[h])
        c.text(xs_m(max(a, b)) + 8, y + 17, f"{a:.1f} → {b:.1f}", 9.5, TXT)
        r = cost[h]
        pre, post = r[2], r[5]
        c.rect(xs_c(0), y + 4, xs_c(min(pre, 700)) - xs_c(0), 8, GRAY, opacity=0.8)
        c.rect(xs_c(0), y + 13, xs_c(min(post, 700)) - xs_c(0), 8, NODE[h], opacity=0.9)
        c.text(xs_c(min(max(pre, post), 700)) + 4, y + 17, f"{pre:.0f} → {post:.0f}  ({r[9]:.1f}×)", 9.5, RED if r[9] > 1.5 else (GRN if r[9] < 0.95 else TXT))
        note("f14", f"{h} disk_released_gib", round(rel)); note("f14", f"{h} rss_pre_gib", round(a, 1)); note("f14", f"{h} rss_post_gib", round(b, 1))
        note("f14", f"{h} ms_pre", round(pre)); note("f14", f"{h} ms_post", round(post)); note("f14", f"{h} ratio", round(r[9], 2))
    wrap(c, 24, 350, "Disk: the datadir before the fork vs its minimum in the 48 h after; Nethermind and erigon keep the old tree's bytes (erigon by design; Nethermind had not reclaimed them when the devnet ended). "
                     "Memory: the geths restarted on 64 GiB caps after the fork. Block cost: 10-28 10:11–14:11 vs the chain's last four hours; geth-1/3 on the fixed build (#80–#82), geth-2 on #83 (398 blocks).")
    return c.save("f14-after-the-fork")


# ------------------------------------------------------------------------------------------------------------- F15
FIXES = [  # (host, time, label) — the client fix or build that answered the failure, from the project log
    ("besu-1", "10-22 22:34", "Besu 76a88a11: batched BAL catch-up"),
    ("erigon-2", "10-22 16:52", "erigon build"), ("erigon-1", "10-22 16:56", "erigon build"),
    ("nethermind-1", "10-27 10:17", "Nethermind f609f2fd: memory budget"),
    ("geth-1", "10-27 12:53", "#78 profiler leak"),
    ("geth-1", "10-29 12:21", "#79 recover"), ("geth-3", "10-29 12:22", "#79 recover"),
    ("erigon-1", "10-30 04:10", "erigon build"), ("erigon-2", "10-30 04:10", "erigon build"),
    ("geth-1", "10-30 09:53", "#80–#82"), ("geth-3", "10-30 09:55", "#80–#82"),
    ("geth-2", "10-30 10:31", "#83 replay route"),
]


def f15():
    """Every failure on the week's timeline, with its recovery time and the fix that answered it."""
    t0, t1 = T0, CHAIN_END
    fails = q("SELECT host, epoch(ts), kind FROM failures WHERE ts >= TIMESTAMPTZ '2026-10-22 09:00:00+00'")
    rec = q("SELECT host, epoch(restarted), epoch(valid_again), kind FROM k2_recovery WHERE valid_again IS NOT NULL")
    c = canvas("What broke, when, and what fixed it", "dots: OOM kill (red), JVM OOM (orange), SIGSEGV (purple), replay stall (yellow) · ticks: crash loop · bars: until VALID · green: fix", h=480)
    x0, x1, top, rh = 160, 916, 100, 36
    xs = Scale(t0, t1, x0, x1)
    y_bot = top + rh * len(HOSTS)
    day_ticks(c, xs, t0, t1, top - 4, y_bot)
    xen_line(c, xs, top - 8, y_bot)
    fork_line(c, xs, top - 8, y_bot)
    col = {"oom_kill": RED, "jvm_heap_oom": ORANGE, "segv": LAV, "replay_stall": YEL}
    counts = {}
    for i, h in enumerate(HOSTS):
        y = top + i * rh
        c.node(24, y + 22, h, size=11.5)
        c.line(x0, y + rh - 1, x1, y + rh - 1, GRID, opacity=0.4)
        for host, a, b, kind in rec:
            if host == h and b > a:
                c.rect(xs(a), y + 14, max(xs(b) - xs(a), 1.5), 12, RED, opacity=0.35, title=f"{kind}: VALID again after {fmt_dur(b - a)}")
                if b - a > 5400:
                    c.text(xs(b) + 3, y + 24, fmt_dur(b - a), 8.5, RED)
        for host, t, kind in fails:
            if host != h:
                continue
            counts[(h, kind)] = counts.get((h, kind), 0) + 1
            if kind == "crash_restart":
                c.line(xs(t), y + 27, xs(t), y + 33, RED, 0.8, opacity=0.8)
            elif kind in col:
                c.circle(xs(t), y + 20, 3.2, col[kind], title=kind)
        for host, when, label in FIXES:
            if host == h:
                x = xs(utc(when))
                c.add(f'<path d="M{x - 4:.1f},{y + 10:.1f} L{x + 4:.1f},{y + 10:.1f} L{x:.1f},{y + 4:.1f} Z" fill="{GRN}"/>')
                if x > 800:
                    c.text(x - 6, y + 10, label, 8.5, GRN, anchor="end")
                else:
                    c.text(x + 6, y + 10, label, 8.5, GRN)
    for (h, k), n in counts.items():
        note("f15", f"{h} {k}", n)
    for host, when, label in FIXES:
        note("f15", f"fix {host} {when}", label)
    wrap(c, 24, y_bot + 28, "Day one (10-22) is the clients' first contact with the devnet: early builds, restarted attempts. From 10-24 to the fork, nothing failed but geth-1's 10-27 OOM, the profiler leak (#78). "
                            "The fork day exposed geth's post-fork memory bug and start-up path (fixed in #79–#85 within 30 hours; geth-2 recovered through BAL replay) and an erigon commitment stall (new build).")
    return c.save("f15-failures")


# ------------------------------------------------------------------------------------------------------------- F16
def f16():
    """Heatmap: CPU, disk, IO pressure and memory per node and state, OOM intervals excluded from the memory quantile."""
    rows = q(f"""WITH per AS (SELECT host, t0, CASE WHEN t1 > to_timestamp({FORK}) THEN to_timestamp({FORK}) ELSE t1 END AS t1, {PERIOD_SQL} AS period FROM c0_states
                              UNION ALL SELECT host, to_timestamp({FORK}) + INTERVAL 1 HOUR, to_timestamp({CHAIN_END}), 'binary only' FROM (SELECT DISTINCT host FROM resources)),
                      oom AS (SELECT host, ts FROM failures WHERE kind IN ('oom_kill', 'jvm_heap_oom'))
                 SELECT p.host, p.period, avg(r.host_cpu_busy), avg(r.disk_util), avg(r.psi_io_wait),
                        quantile_cont(r.mem_rss / r.mem_limit, 0.95) FILTER (WHERE NOT EXISTS (SELECT 1 FROM oom o WHERE o.host = r.host AND abs(epoch(r.t) - epoch(o.ts)) < 600)),
                        count(*)
                 FROM per p JOIN resources r ON r.host = p.host AND r.t >= p.t0 AND r.t < p.t1
                 WHERE p.period IS NOT NULL AND r.mem_limit > 0 GROUP BY 1, 2""")
    d = {(h, p): v for h, p, *v in rows}
    periods = ["migrating", "replay", "two trees", "two trees + load", "binary only"]
    c = canvas("What the machines did, state by state", "CPU = busy cores of 16 · disk = share of time busy · IO wait = share of time waiting on IO · mem = p95 anonymous memory, % of cap", h=430)
    metrics = [("CPU", 0, lambda v: f"{v:.1f}", 8, False), ("disk", 1, lambda v: f"{v * 100:.0f}%", 1.0, False),
               ("IO wait", 2, lambda v: f"{v * 100:.0f}%", 0.5, False), ("mem", 3, lambda v: f"{v * 100:.0f}%", 1.0, True)]
    x0, top, rh, cw = 130, 118, 26, 38
    gw = cw * 4 + 8
    for j, period in enumerate(periods):
        gx = x0 + j * gw
        c.text(gx + cw * 2, top - 26, period, 10, TXT, anchor="middle", weight=600)
        for k, (name, *_rest) in enumerate(metrics):
            c.text(gx + k * cw + cw / 2, top - 10, name, 8.5, SUB, anchor="middle")
    for i, h in enumerate(HOSTS):
        y = top + i * rh
        c.node(24, y + 17, h, size=11)
        for j, period in enumerate(periods):
            key = (h, "one tree" if (h.startswith("erigon") and period == "migrating") else period)
            v = d.get(key)
            gx = x0 + j * gw
            if v is None or v[4] < 20:
                for k in range(4):
                    c.text(gx + k * cw + cw / 2, y + 17, "·", 10, DIM, anchor="middle")
                continue
            for k, (name, idx, fmt, vmax, is_mem) in enumerate(metrics):
                val = v[idx]
                if val is None:
                    continue
                f = min(max(val / vmax, 0), 1)
                fill = f"rgb({int(40 + 215 * f)},{int(170 - 120 * f)},60)" if is_mem else f"rgb({int(20 + 30 * f)},{int(60 + 190 * f)},{int(20 + 30 * f)})"
                c.rect(gx + k * cw + 1, y + 3, cw - 2, rh - 6, fill, opacity=round(0.22 + 0.5 * f, 3), rx=3)
                c.text(gx + k * cw + cw / 2, y + 17, fmt(val), 9, TXT, anchor="middle")
                note("f16", f"{h} {period} {name}", round(val, 3))
    wrap(c, 24, 378, "Memory excludes the ten minutes around each OOM kill. Dots: no such state for that node. erigon's first column is its single-tree week before the binary domain. 'binary only' runs from one hour after "
                     "the fork to the chain's end; the geths were then on 64 GiB caps. nethermind-1's and besu-1's 'migrating' merge their import (10-23) and their self-conversion under the load (10-27).")
    return c.save("f16-machines-by-state")


# ------------------------------------------------------------------------------------------------------------- F17
def f17():
    """Anonymous memory as % of the cap, 10-min peaks, four client panels, through the fork."""
    import charts_resources as cr
    t0, t1 = T0, CHAIN_END
    buckets = q("SELECT host, epoch(time_bucket(INTERVAL '10 min', t)), max(mem_rss / mem_limit) FROM resources WHERE mem_rss IS NOT NULL AND mem_limit > 0 GROUP BY 1, 2 ORDER BY 1, 2")
    runs = q("SELECT host, epoch(start), epoch(complete), epoch(synced) FROM a1_runs WHERE status = 'valid' AND synced IS NOT NULL")
    first = {}
    for h, a, _, _ in runs:
        first[h] = min(first.get(h, a), a)
    ooms = [(h, t) for h, t in q("SELECT host, epoch(ts) FROM failures WHERE kind IN ('oom_kill', 'jvm_heap_oom')") if t >= first.get(h, 0)]
    c = canvas("Memory against the cap, all nine days", "anonymous memory, % of the container cap, 10-minute peaks · shaded = building, replaying · red tick = OOM kill")
    top, bottom = 122, 318
    ys = Scale(0, 100, bottom, top)
    c.legend(50, 80, [("building the tree", YEL, "box"), ("replay", GRAY, "box"), ("OOM kill", RED, "dot"), ("XEN load", YEL, "dash"), ("fork", RED, "dash"), ("85 % / 95 %", SUB, "dash")], size=9.5, gap=10)
    for i, cl in enumerate(["geth", "nethermind", "besu", "erigon"]):
        x0, x1 = cr.panel_x(i)
        xs = Scale(t0, t1, x0, x1)
        for v in (0, 20, 40, 60, 80, 100):
            c.line(x0, ys(v), x1, ys(v), GRID, opacity=0.6)
            if i == 0:
                c.text(x0 - 6, ys(v) + 3.5, f"{v}", 9.5, SUB, anchor="end")
        for d in range(23, 31):
            x = xs(utc(f"10-{d} 00:00"))
            c.line(x, top, x, bottom, GRID, opacity=0.3)
            if d % 2 == 1:
                c.text(x, bottom + 13, f"10-{d}", 9, SUB, anchor="middle")
        c.line(x0, bottom, x1, bottom, AXIS)
        for v in (85, 95):
            c.line(x0, ys(v), x1, ys(v), SUB, 1, dash="2 2", opacity=0.55)
        xen_line(c, xs, top, bottom, label=None)
        fork_line(c, xs, top, bottom, label=None)
        c.client_label(x0, 110, cl, size=12.5)
        hosts = [h for h in HOSTS if client(h) == cl]
        hx = x0
        for h in hosts:
            c.circle(hx + 4, 116, 3, NODE[h])
            c.text(hx + 10, 118.5, h, 9.5, NODE[h])
            hx += 10 + len(h) * 9.5 * 0.6 + 8
        for h, a, b, s in runs:
            if h in hosts:
                c.rect(xs(a), top, max(xs(b) - xs(a), 0.6), bottom - top, YEL, opacity=0.14)
                c.rect(xs(b), top, max(xs(s) - xs(b), 0.6), bottom - top, GRAY, opacity=0.10)
        for h in hosts:
            cut = first.get(h, t0)
            for dim in (True, False):
                pts, prev = [], None
                for host, tb, peak in buckets:
                    if host != h or (tb < cut) != dim or tb > t1:
                        continue
                    if prev is not None and tb - prev > 1200:
                        pts.append(None)
                    pts.append((xs(tb), ys(min(peak * 100, 100))))
                    prev = tb
                c.path(pts, NODE[h], 1.3, opacity=0.28 if dim else None)
        for h, t in ooms:
            if h in hosts and t <= t1:
                c.line(xs(t), top - 4, xs(t), top + 3, RED, 2)
    wrap(c, 24, 344, "Dimmed: before that node's counted migration (earlier attempts). Gaps are nodes down: the two 16 GiB geths for 3 h 40 m after the fork, geth-2 for 26 h. The geths' share drops after the fork because they restarted on 64 GiB caps.")
    return c.save("f17-memory-timeline")


# ------------------------------------------------------------------------------------------------------------- F18
def f18():
    """What the memory is made of on one 16 GiB node per client, against its anonymous memory, through the fork."""
    import charts_resources as cr
    t0, t1 = T0, CHAIN_END
    reps = {"geth": "geth-1", "nethermind": "nethermind-1", "besu": "besu-1", "erigon": "erigon-2"}
    stacks = {"geth": [("go_used", "Go heap in use", BLUE)], "erigon": [("go_heap_inuse", "Go heap in use", BLUE)],
              "besu": [("jvm_heap_used", "JVM heap used", BLUE), ("jvm_nonheap_used", "JVM non-heap", GRN)],
              "nethermind": [("dotnet_managed", ".NET managed", BLUE), ("rocksdb_index_filter", "RocksDB index + filter", GRN),
                             ("rocksdb_memtable", "RocksDB memtables", YEL), ("rocksdb_block_cache", "RocksDB block cache", "#f08cc4"),
                             ("snap_buf", "snapshots + buffers", LAV)]}
    grp = {"rocksdb_index_filter_pbt": "rocksdb_index_filter", "rocksdb_index_filter_flat": "rocksdb_index_filter",
           "rocksdb_memtable_pbt": "rocksdb_memtable", "rocksdb_memtable_flat": "rocksdb_memtable", "snapshots": "snap_buf", "node_record_buffer": "snap_buf"}
    rss = {(h, tb): v for h, tb, v in q("SELECT host, epoch(time_bucket(INTERVAL '1 hour', t)), avg(mem_rss) FROM resources WHERE mem_rss IS NOT NULL GROUP BY 1, 2")}
    comp = {}
    for h, comp_, tb, v in q("SELECT host, component, epoch(time_bucket(INTERVAL '1 hour', to_timestamp(ts))), avg(value) FROM internals GROUP BY 1, 2, 3"):
        comp[(h, grp.get(comp_, comp_), tb)] = comp.get((h, grp.get(comp_, comp_), tb), 0.0) + v
    c = canvas("What the memory is made of", "one 16 GiB node per client · what the runtime reports (stacked) under the container's anonymous memory (line) · GiB")
    top, bottom = 150, 318
    ys = Scale(0, 16, bottom, top)
    for i, cl in enumerate(["geth", "nethermind", "besu", "erigon"]):
        x0, x1 = cr.panel_x(i)
        host = reps[cl]
        xs = Scale(t0, t1, x0, x1)
        for v in (0, 4, 8, 12, 16):
            c.line(x0, ys(v), x1, ys(v), GRID, opacity=0.6)
            if i == 0:
                c.text(x0 - 6, ys(v) + 3.5, f"{v}", 9.5, SUB, anchor="end")
        for d in range(23, 31):
            x = xs(utc(f"10-{d} 00:00"))
            c.line(x, top, x, bottom, GRID, opacity=0.3)
            if d % 2 == 1:
                c.text(x, bottom + 13, f"10-{d}", 9, SUB, anchor="middle")
        c.line(x0, bottom, x1, bottom, AXIS)
        xen_line(c, xs, top, bottom, label=None)
        fork_line(c, xs, top, bottom, label=None)
        c.client_label(x0, 96, cl, size=12.5)
        c.text(x0 + 100, 96, host, 9.5, SUB)
        ly = 110
        for key, label, color in stacks[cl]:
            c.rect(x0, ly - 7, 9, 7, color)
            c.text(x0 + 13, ly, label, 9, SUB)
            ly += 10
        tbs = sorted({tb for (h, tb) in rss if h == host and t0 <= tb <= t1})
        base = {tb: 0.0 for tb in tbs}
        for key, _label, color in stacks[cl]:
            vals = {tb: comp.get((host, key, tb), 0.0) / 2 ** 30 for tb in tbs}
            top_pts = [(xs(tb), ys(min(base[tb] + vals[tb], 16))) for tb in tbs]
            base_pts = [(xs(tb), ys(min(base[tb], 16))) for tb in tbs]
            c.band(top_pts, base_pts, color, opacity=0.65)
            for tb in tbs:
                base[tb] += vals[tb]
        pts, prev = [], None
        for tb in tbs:
            if prev is not None and tb - prev > 7200:
                pts.append(None)
            pts.append((xs(tb), ys(min(rss[(host, tb)] / 2 ** 30, 16))))
            prev = tb
        c.path(pts, TXT, 1.4)
    c.text(24, 80, "the gap between the stack and the line is memory outside the runtime: page caches and native allocations · yellow = XEN load · red = fork", 9.5, SUB)
    wrap(c, 24, 344, "Nethermind's RocksDB index and filter blocks for the second tree are ~3 GiB on top of the flat state's; geth's heap grows with the load; after the fork one tree's worth of memory is gone.")
    return c.save("f18-memory-composition")


# ------------------------------------------------------------------------------------------------------------- F19
def f19():
    """Disk per run: peak datadir vs the host disk and EIP-7870, GiB written, and what the disposal released."""
    io = {(r[0], r[1]): r[2:] for r in q("SELECT run_id, span, written_gib, datadir_scratch_gib FROM c1_run_resources")}
    fork = n1()
    peak = {}
    for rid in RUNS16:
        host = rid.split("/")[0]
        peak[rid] = q(f"""SELECT max(r.datadir) / 2^40 FROM resources r JOIN a1_runs a ON a.host = r.host AND a.run_id = '{rid}'
                         WHERE r.host = '{host}' AND r.t BETWEEN a.start AND a.synced""")[0][0]
    c = canvas("Disk: what a migration needs, writes, and gives back", "16 GiB runs · left: peak datadir during the run, history included · middle: GiB written, build + replay (hatched) · right: freed at the fork", h=400)
    top, rh = 104, 30
    lx0, lx1, mx0, mx1, rx0, rx1 = 180, 430, 490, 700, 770, 900
    xs = Scale(0, 4.2, lx0, lx1)
    xm = Scale(0, 2600, mx0, mx1)
    xr = Scale(0, 400, rx0, rx1)
    for v in (0, 1, 2, 3, 4):
        c.line(xs(v), top - 4, xs(v), top + rh * len(RUNS16) + 2, GRID)
        c.text(xs(v), top + rh * len(RUNS16) + 15, f"{v} TiB", 9.5, SUB, anchor="middle")
    c.line(xs(2.31), top - 8, xs(2.31), top + rh * len(RUNS16) + 2, RED, 1.2, "4 3"); c.text(xs(2.31) - 3, top - 10, "disk fitted 2.3 TB", 8.5, RED, anchor="end")
    c.line(xs(4), top - 8, xs(4), top + rh * len(RUNS16) + 2, GRAY, 1.2, "4 3"); c.text(xs(4) + 3, top - 10, "EIP-7870 4 TB", 8.5, GRAY)
    for v in (0, 1000, 2000):
        c.line(xm(v), top - 4, xm(v), top + rh * len(RUNS16) + 2, GRID)
        c.text(xm(v), top + rh * len(RUNS16) + 15, f"{v:,} GiB", 9.5, SUB, anchor="middle")
    for v in (0, 200, 400):
        c.line(xr(v), top - 4, xr(v), top + rh * len(RUNS16) + 2, GRID)
        c.text(xr(v), top + rh * len(RUNS16) + 15, f"{v} GiB", 9.5, SUB, anchor="middle")
    for i, rid in enumerate(RUNS16):
        y = top + i * rh
        host, method = rid.split("/")
        c.node(24, y + 18, host, size=11)
        c.text(126, y + 18, "import" if method == "import" else "self", 9.5, SUB)
        pk = peak[rid]
        c.rect(lx0, y + 6, xs(pk) - lx0, rh - 12, NODE[host], opacity=0.85)
        c.text(xs(pk) + 4, y + 18, f"{pk:.2f}", 9.5, TXT)
        core, scratch = io.get((rid, "core"), (0, 0))
        rep = io.get((rid, "replay"), (0, 0))[0] or 0
        core = core or 0
        c.rect(mx0, y + 6, xm(core) - mx0, rh - 12, NODE[host])
        if rep:
            c.rect(xm(core), y + 9, xm(core + rep) - xm(core), rh - 18, "url(#hG)")
        c.text(xm(core + rep) + 4, y + 18, f"{core + rep:,.0f}", 9.5, TXT)
        rel = fork[host][11]
        c.rect(rx0, y + 6, xr(min(rel, 400)) - rx0, rh - 12, GRN, opacity=0.8)
        c.text(xr(min(rel, 400)) + 4, y + 18, f"{rel:.0f}", 9.5, TXT)
        note("f19", f"{rid} peak_datadir_tib", round(pk, 2)); note("f19", f"{rid} written_gib", round(core + rep)); note("f19", f"{rid} scratch_gib", round(scratch or 0)); note("f19", f"{host} released_gib", round(rel))
    wrap(c, 24, 350, "Imports read a 163 GiB input volume (snapshot + preimages); geth-3's self-conversion read only the 62 GiB preimage file. The datadir grew by 200–400 GiB over a build and gave part of it back after. "
                     "Released at the fork: the MPT's bytes the disposal deleted (geth, Besu); Nethermind had not reclaimed them when the devnet ended.")
    return c.save("f19-disk")


# ------------------------------------------------------------------------------------------------------------- F20
def f20():
    """The network: participation and validating nodes, finality distance, and each node's VALID share per hour."""
    t0, t1 = T0, CHAIN_END
    hrs = q("SELECT epoch(hour), max_finality_lag_epochs, longest_gap_min, participation_p50, nodes_validating FROM h4_finality_network ORDER BY hour")
    missed = {r[0]: r[1:] for r in q("SELECT epoch(hour), slots, missed FROM h1_network_hourly")}
    vmap = {(h, hr): s for h, hr, s in q("SELECT host, epoch(hour), valid_share FROM h2_node_hourly")}
    c = canvas("The network, hour by hour", "top: participation and nodes validating · middle: finality distance (red if > 2 epochs), missed slots (grey) · bottom: VALID share per node", h=570)
    x0, x1 = 150, 916
    xs = Scale(t0, t1, x0, x1)
    # top panel
    ya0, ya1 = 92, 182
    ys_p = Scale(0, 1, ya1, ya0)
    for v in (0, 0.5, 1):
        c.line(x0, ys_p(v), x1, ys_p(v), GRID)
        c.text(x0 - 6, ys_p(v) + 3.5, f"{v * 100:.0f}%", 9.5, SUB, anchor="end")
    pts = [(xs(h + 1800), ys_p(min(p or 0, 1))) for h, _, _, p, _ in hrs if p is not None]
    c.path(pts, GRN, 1.6)
    stp = []
    for h, _, _, _, nv in hrs:
        if nv is not None:
            stp.append((xs(h), ys_p(nv / 9))); stp.append((xs(h + 3600), ys_p(nv / 9)))
    c.path(stp, SUB, 1, opacity=0.8)
    c.line(x0, ys_p(2 / 3), x1, ys_p(2 / 3), RED, 1, "2 2", opacity=0.6)
    c.text(x1 - 4, ys_p(2 / 3) - 4, "2/3 for finality", 8.5, RED, anchor="end")
    c.text(24, ya0 + 10, "participation", 10, GRN); c.text(24, ya0 + 24, "nodes validating", 10, SUB)
    # middle panel
    yb0, yb1 = 206, 296
    ys_f = Scale(0, 13, yb1, yb0)
    ys_m = Scale(0, 300, yb1, yb0)
    for v in (0, 4, 8, 12):
        c.line(x0, ys_f(v), x1, ys_f(v), GRID)
        c.text(x0 - 6, ys_f(v) + 3.5, f"{v}", 9.5, SUB, anchor="end")
    cw = xs(t0 + 3600) - xs(t0)
    worst = (0, None)
    for h, lag, gap, _, _ in hrs:
        m = missed.get(h)
        if m and m[1]:
            c.rect(xs(h), ys_m(m[1]), max(cw - 0.6, 0.6), yb1 - ys_m(m[1]), GRAY, opacity=0.35)
        if lag is not None and lag > 2:
            c.rect(xs(h), ys_f(lag), max(cw - 0.6, 0.6), yb1 - ys_f(lag), RED, opacity=0.8, title=f"finality distance {lag} epochs")
            if lag > worst[0]:
                worst = (lag, h, gap)
    c.text(24, yb0 + 10, "finality distance", 10, RED); c.text(24, yb0 + 24, "(epochs; 2 = normal)", 9, SUB); c.text(24, yb0 + 40, "missed slots / h", 10, GRAY)
    if worst[1]:
        c.text(xs(worst[1]) - 6, yb0 + 8, f"{worst[0]} epochs: finality paused {worst[2]:.0f} min with 4 of 9 validating", 9, RED, anchor="end")
        note("f20", "worst_finality_lag_epochs", int(worst[0])); note("f20", "longest_finality_gap_min", round(worst[2]))
    # bottom strips
    yc0, rh = 318, 20
    for i, h in enumerate(HOSTS):
        y = yc0 + i * rh
        c.node(24, y + 14, h, size=10.5)
        t = t0
        while t < t1:
            s = vmap.get((h, t))
            if s is not None:
                g = max(0, min(1, s))
                c.rect(xs(t), y + 3, max(cw - 0.4, 0.4), rh - 6, f"rgb({int(200 - 170 * g)},{int(60 + 150 * g)},60)", opacity=0.75)
            t += 3600
    y_bot = yc0 + rh * len(HOSTS)
    day_ticks(c, xs, t0, t1, ya0, y_bot)
    xen_line(c, xs, ya0 - 8, y_bot)
    fork_line(c, xs, ya0 - 8, y_bot)
    tot = q("SELECT sum(slots), sum(missed) FROM h1_network_hourly")[0]
    reorg = q("SELECT max(max_network_reorg_depth), sum(network_reorgs), sum(sentry_reorg_events) FROM h4_finality_network")[0]
    att = q("""WITH j AS (SELECT h.hour, h.missed, 9 - coalesce(f.nodes_validating, 9) AS down FROM h1_network_hourly h LEFT JOIN h4_finality_network f USING (hour))
               SELECT corr(missed, down), sum(missed) FILTER (WHERE down > 0) / sum(missed), sum(missed) FILTER (WHERE down = 0) FROM j""")[0]
    note("f20", "slots", int(tot[0])); note("f20", "missed", int(tot[1])); note("f20", "network_reorgs", int(reorg[1] or 0)); note("f20", "sentry_reorg_events", int(reorg[2]))
    note("f20", "missed_vs_down_nodes_corr", round(att[0], 2)); note("f20", "missed_share_in_hours_with_a_node_down", round(att[1], 3)); note("f20", "missed_with_all_nine_validating", int(att[2]))
    wrap(c, 24, y_bot + 28, f"{fmt_num(tot[1])} of {fmt_num(tot[0])} slots missed over the nine days, {att[1] * 100:.0f} % of them in hours when at least one node was not validating (correlation with the number of nodes down: {att[0]:.2f}); "
                            f"{int(att[2])} missed with all nine validating. No reorg was seen by more than two of the nine sentries ({int(reorg[2])} single-node head switches). Finality paused once, on fork day, when five nodes "
                            "were down at once (three geths recovering, two erigons stalled) and resumed as two came back.")
    return c.save("f20-network")


# ------------------------------------------------------------------------------------------------------------- F21
def f21():
    """Operator box: what a node needs for the migration, from the measurements."""
    core = {m: v for m, *v in q("SELECT method, min(t_total_s), max(t_total_s) FROM a1_runs WHERE status = 'valid' AND cap_gib = 16 GROUP BY 1")}
    written = q("SELECT min(w), max(w) FROM (SELECT run_id, sum(written_gib) w FROM c1_run_resources WHERE span IN ('core', 'replay') GROUP BY 1)")[0]
    self_pk = [peak_datadir_tib(r) for r in SELF16]
    c = canvas("If you run a node: what the devnet says to budget", "measured on pbt-devnet-1 · 3.55 B leaves, about a fifth more than mainnet's state · 16 GiB nodes unless stated", h=420)
    rows = [
        ("memory", "16 GiB worked on every client; 32 GB (EIP-7870's full node) is comfortable. An import peaks in its replay: Nethermind's sat at 97 % of 16 GiB."),
        ("disk", f"peak datadir {round(min(self_pk), 2)}–{round(max(self_pk), 2)} TiB for a self-conversion, chain history included; "
                 "an import adds the 163 GB package. The fork gives 220–380 GiB back (geth, Besu)."),
        ("writes", f"{written[0]:,.0f}–{written[1]:,.0f} GiB written per migration: plan the SSD's endurance, not its size."),
        ("time", f"self-conversion {fmt_dur(core['self'][0])}–{fmt_dur(core['self'][1])} to the head; snapshot import {fmt_dur(core['import'][0])}–{fmt_dur(core['import'][1])}, of which 1–4 h is replaying the week since the anchor."),
        ("CPU", "3–5 of 16 cores busy while building, about one afterwards; the disk under half busy. Not the constraint."),
        ("steps", "1 get the preimage file for the anchor · 2 start the client with its conversion flag · 3 it scans its own state, builds and verifies the tree (check 2 where the client has it) · 4 it replays the blocks produced meanwhile · 5 two trees until the fork · 6 the MPT is disposed after the fork finalizes."),
        ("watch for", "memory during the replay; a restart during the window needs a persisted post-fork state (fixed in geth after the devnet); do not keep import flags across the fork."),
    ]
    y = 100
    for lab, text in rows:
        c.text(24, y, lab, 11.5, TXT, weight=600)
        words, line, lines = text.split(" "), "", []
        for w in words:
            if len(line) + len(w) + 1 > 118:
                lines.append(line); line = w
            else:
                line = (line + " " + w).strip()
        lines.append(line)
        for k, l in enumerate(lines):
            c.text(130, y + k * 14, l, 10.5, SUB if lab != "steps" else TXT)
        y += 14 * len(lines) + 18
    note("f21", "written_gib", (round(written[0]), round(written[1]))); note("f21", "self_total", (fmt_dur(core['self'][0]), fmt_dur(core['self'][1]))); note("f21", "import_total", (fmt_dur(core['import'][0]), fmt_dur(core['import'][1])))
    return c.save("f21-operator-box")


ALL = {"f1": f1, "d1": d1, "f2": f2, "f3": f3, "f4": f4, "f5": f5, "d2": d2, "f6": f6, "f7": f7, "f8": f8, "f9": f9, "f10": f10,
       "f11": f11, "f12": f12, "f13": f13, "f14": f14, "f15": f15, "f16": f16, "f17": f17, "f18": f18, "f19": f19, "f20": f20, "f21": f21}

if __name__ == "__main__":
    os.makedirs(os.environ["SVGKIT_OUT"], exist_ok=True)
    names = sys.argv[1:] or list(ALL)
    for name in names:
        print(ALL[name]())
    path = os.path.join(os.environ["SVGKIT_OUT"], "numbers.json")
    old = json.load(open(path)) if os.path.exists(path) else {}
    old.update(NUM)
    json.dump(old, open(path, "w"), indent=1, sort_keys=True, default=str)
    print(path)
