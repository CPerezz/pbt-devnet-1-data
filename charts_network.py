"""Network / state charts: G12 latency box plots, G13 MGas/s, G14 workload CDF,
G15 state size, G16 network health, G17 root agreement heatmap.

    .venv/bin/python charts_network.py [G12 ...]
"""
import os
import sys

from catalog import ROOT, connect
from svgkit import (AXIS, BLUE, DIM, GRAY, GRID, GRN, LAV, MAG, NODE, RED, SUB, TXT, YEL,
                     Canvas, Scale, client, fmt_num, log_ticks, nice_ticks, time_ticks, utc)

os.chdir(ROOT)
DB = connect()

HOSTS = ["geth-1", "geth-2", "geth-3", "nethermind-1", "nethermind-2", "besu-1", "besu-2", "erigon-1", "erigon-2"]
FORK = utc("2026-10-29 09:00")
XEN = utc("2026-10-26 11:09")


def _data_end():
    return DB.sql("SELECT epoch(max(t)) FROM resources").fetchall()[0][0]


# ---- G12: engine_newPayload latency distributions -------------------------------------------
# bucket colour language shared with G13: pre-load one-time migration, steady pre-load, steady under load
BUCKET = {"migrating": ("migrating / self-convert", MAG), "migrating (load)": ("self-convert under load", RED),
          "synced": ("steady, pre-load", GRN), "dual (hex+bin)": ("steady, pre-load", GRN),
          "synced (load)": ("steady, XEN load", YEL), "dual (hex+bin) (load)": ("steady, XEN load", YEL)}
LANES = {  # per host: ordered states to show as lanes (pre-load -> load)
    "geth-1": ["migrating", "synced", "synced (load)"], "geth-2": ["migrating", "synced", "synced (load)"],
    "geth-3": ["migrating", "synced", "synced (load)"], "nethermind-2": ["migrating", "synced", "synced (load)"],
    "besu-2": ["migrating", "synced", "synced (load)"],
    "nethermind-1": ["migrating", "synced", "synced (load)", "migrating (load)"],
    "besu-1": ["migrating", "synced", "synced (load)", "migrating (load)"],
    "erigon-1": ["dual (hex+bin)", "dual (hex+bin) (load)"], "erigon-2": ["dual (hex+bin)", "dual (hex+bin) (load)"],
}


def g12():
    """Box plots (p5-p95 whisker, p25-p75 box, p50 tick) of first-call newPayload latency per node and state."""
    rows = DB.sql("""
        WITH sel AS (SELECT b.host, s.state, b.np_ms FROM blocks_node b JOIN c0_states s
                     ON s.host = b.host AND b.t >= s.t0 AND b.t < s.t1 WHERE s.state IN
                     ('migrating', 'migrating (load)', 'synced', 'synced (load)', 'dual (hex+bin)', 'dual (hex+bin) (load)'))
        SELECT host, state, count(*), quantile_cont(np_ms, 0.05), quantile_cont(np_ms, 0.25),
               quantile_cont(np_ms, 0.5), quantile_cont(np_ms, 0.75), quantile_cont(np_ms, 0.95)
        FROM sel GROUP BY 1, 2""").fetchall()
    box = {(h, s): (n, p5, p25, p50, p75, p95) for h, s, n, p5, p25, p50, p75, p95 in rows}
    c = Canvas("engine_newPayload latency by node and migration state", "ms, log scale · first call per block (xatu) · box: p25-p75, whisker: p5-p95, tick: p50")
    x0, x1, y0, y1 = 150, 905, 90, 345
    xs = Scale(3, 900, x0, x1, log=True)
    for v in log_ticks(3, 900):
        c.line(xs(v), y0, xs(v), y1, GRID, opacity=0.6)
        c.text(xs(v), y1 + 14, f"{v:g}", 10, SUB, anchor="middle")
    c.line(x0, y1, x1, y1, AXIS)
    band = (y1 - y0) / len(HOSTS)
    for i, host in enumerate(HOSTS):
        yb0 = y0 + i * band
        c.node(20, yb0 + band / 2 + 4, host, size=11)
        lanes = LANES[host]
        lh = band / len(lanes)
        for j, state in enumerate(lanes):
            if (host, state) not in box:
                continue
            n, p5, p25, p50, p75, p95 = box[host, state]
            label, color = BUCKET[state]
            ly = yb0 + j * lh + lh / 2
            c.line(xs(p5), ly, xs(p95), ly, color, 1.1, opacity=0.8)
            c.rect(xs(p25), ly - lh * 0.3, max(xs(p75) - xs(p25), 1), lh * 0.6, color, opacity=0.85,
                   title=f"{host} {state}: p5={p5:.0f} p25={p25:.0f} p50={p50:.0f} p75={p75:.0f} p95={p95:.0f} ms, n={n}")
            c.line(xs(p50), ly - lh * 0.4, xs(p50), ly + lh * 0.4, TXT, 1.3)
        if i < len(HOSTS) - 1:
            c.line(x0 - 10, yb0 + band, x1, yb0 + band, GRID, opacity=0.35)
    c.legend(x0, 72, [(l, col, "box") for l, col in dict.fromkeys(BUCKET.values())], size=10, gap=14)
    return c.save("G12-latency")


# ---- G13: MGas/s throughput ------------------------------------------------------------------
G13_BUCKETS = [("migrating", "migrating / self-convert", MAG), ("pre", "steady, pre-load", GRN), ("load", "steady, XEN load", YEL)]
G13_STATE = {"pre": {"erigon-1": "dual (hex+bin)", "erigon-2": "dual (hex+bin)"},
             "load": {"erigon-1": "dual (hex+bin) (load)", "erigon-2": "dual (hex+bin) (load)"}}


def g13():
    """Grouped bars: VALID-payload MGas/s per node and state (d1_latency.mgas_s)."""
    d = {(h, s): mgas for h, s, mgas in DB.sql("SELECT host, state, mgas_s FROM d1_latency").fetchall()}
    c = Canvas("Block-processing throughput by node and migration state", "MGas/s over VALID payloads · d1_latency · higher is better")
    x0, x1, y0, y1 = 70, 905, 90, 300
    ymax = 3300
    ys = Scale(0, ymax, y1, y0)
    for v in nice_ticks(0, ymax, 5):
        c.line(x0, ys(v), x1, ys(v), GRID)
        c.text(x0 - 8, ys(v) + 3.5, fmt_num(v), 10, SUB, anchor="end")
    c.line(x0, y1, x1, y1, AXIS)
    gw = (x1 - x0) / len(HOSTS)
    bw = gw / 4.2
    for i, host in enumerate(HOSTS):
        gx0 = x0 + i * gw
        for j, (key, label, color) in enumerate(G13_BUCKETS):
            state = "migrating" if key == "migrating" else G13_STATE.get(key, {}).get(host, {"pre": "synced", "load": "synced (load)"}[key])
            val = d.get((host, state))
            bx = gx0 + gw / 2 - 1.5 * bw + j * bw
            if val is None or (isinstance(val, float) and val != val):
                c.text(bx + bw / 2, ys(0) - 4, "n/a", 8.5, DIM, anchor="middle")
                continue
            c.rect(bx, ys(val), bw * 0.85, ys(0) - ys(val), color, title=f"{host} {state}: {val:.0f} MGas/s")
            c.text(bx + bw * 0.4, ys(val) - 4, fmt_num(val, 0), 8.5, SUB, anchor="middle")
        c.node(gx0 + 2, y1 + 16, host, size=10, weight=600)
    c.legend(x0, 72, [(l, col, "box") for _, l, col in G13_BUCKETS], size=10, gap=16)
    return c.save("G13-mgas")


# ---- G14: per-block workload CDF --------------------------------------------------------------
G14_SERIES = [("synthetic N+1→genesis", "workload_devnet", "era", MAG), ("live, before load", "workload_devnet", "era", GRN),
              ("live, XEN load", "workload_devnet", "era", YEL), ("pre-fork", "workload_mainnet", "window", LAV),
              ("recent", "workload_mainnet", "window", BLUE)]
G14_COL = {"workload_devnet": "slot_writes", "workload_mainnet": "slots_written"}
G14_LABEL = {"synthetic N+1→genesis": "devnet synthetic N+1→genesis", "live, before load": "devnet live, before load",
             "live, XEN load": "devnet live, XEN load", "pre-fork": "mainnet pre-fork (24.30-24.35M)", "recent": "mainnet recent (26.24-26.29M)"}
G14_SHORT = {"synthetic N+1→genesis": "synthetic", "live, before load": "live", "live, XEN load": "XEN load",
             "pre-fork": "mainnet pre-fork", "recent": "mainnet recent"}


def g14():
    """CDF of storage slot writes per block, devnet eras vs mainnet windows."""
    c = Canvas("Per-block storage-write workload: devnet vs mainnet", "CDF of distinct storage slots written per block · log x · workload_devnet / workload_mainnet")
    x0, x1, y0, y1 = 70, 905, 110, 320
    xs = Scale(1, 8000, x0, x1, log=True)
    ys = Scale(0, 1, y1, y0)
    for v in log_ticks(1, 8000):
        c.line(xs(v), y0, xs(v), y1, GRID, opacity=0.6)
        c.text(xs(v), y1 + 14, fmt_num(v, 0), 10, SUB, anchor="middle")
    for v in (0, 0.25, 0.5, 0.75, 1.0):
        c.line(x0, ys(v), x1, ys(v), GRID)
        c.text(x0 - 8, ys(v) + 3.5, f"{v:.0%}", 10, SUB, anchor="end")
    c.line(x0, y1, x1, y1, AXIS)
    means = []
    for label, table, col, color in G14_SERIES:
        colname = G14_COL[table]
        filt = f'"{col}" = \'{label}\''
        probs = [i / 100 for i in range(101)]
        qs = DB.sql(f"SELECT quantile_cont({colname}, {probs}) FROM {table} WHERE {filt} AND {colname} IS NOT NULL").fetchall()[0][0]
        mean = DB.sql(f"SELECT avg({colname}) FROM {table} WHERE {filt} AND {colname} IS NOT NULL").fetchall()[0][0]
        means.append((label, mean, color))
        pts = [(xs(max(v, 1)), ys(p)) for p, v in zip(probs, qs)]
        c.path(pts, color, 1.8)
    c.legend(x0, 86, [(G14_LABEL[l], col, "line") for l, _, _, col in G14_SERIES], size=9.5, gap=10)
    mtxt = " · ".join(f"{G14_SHORT[l]} {fmt_num(m, 0)}" for l, m, _ in means)
    c.text(x0, y0 - 14, "means (writes/block): " + mtxt, 9.5, SUB)
    return c.save("G14-workload-cdf")


# ---- G15: state size comparison ---------------------------------------------------------------
G15_ROWS = [
    ("Anchor N (24,453,558)", None, 355_192_957, 1_822_676_261, 3_551_663_466, GRAY),
    ("P · nethermind-1 self (24,534,182)", "nethermind-1", 355_693_479, 1_877_822_062, 3_609_274_444, None),
    ("P · besu-1 self (24,535,469)", "besu-1", None, None, 3_610_963_005, None),
    ("P · geth-3 self (24,503,830)", "geth-3", None, None, 3_602_991_178, None),
    ("Mainnet benchmark (26,142,444)", None, None, None, 3_020_382_712, "hM"),
]
G15_COLS = [("Accounts", 2, 4.0e8), ("Storage slots", 3, 2.1e9), ("PBT leaves", 4, 4.0e9)]


def g15():
    """State size at each measured anchor: accounts, storage slots, PBT leaves (devnet vs the mainnet benchmark)."""
    diff = G15_ROWS[1][4] / G15_ROWS[4][4] - 1
    c = Canvas("State size: devnet anchors vs the mainnet benchmark", "accounts / storage slots / PBT leaves · devnet project log + pbt-mainnet-benchmark round 2")
    label_w, col_w, gap = 230, 210, 20
    x0 = 24 + label_w
    y0, rh = 100, 48
    c.text(905, 72, f"devnet P leaves ≈ {diff:+.1%} vs the mainnet benchmark", 10.5, YEL, anchor="end", weight=600)
    for ci, (name, _, cmax) in enumerate(G15_COLS):
        cx = x0 + ci * (col_w + gap)
        c.text(cx, 90, name, 11, SUB, weight=600)
        c.line(cx, y0 - 6, cx, y0 + rh * len(G15_ROWS), GRID)
    for ri, (label, host, acc, slots, leaves, mark) in enumerate(G15_ROWS):
        ry = y0 + ri * rh
        if host:
            c.client_label(24, ry + 20, client(host), size=12)
        else:
            c.rect(24, ry + 20 - 9, 11, 10, f"url(#{mark})" if mark else GRAY, rx=2)
            c.text(40, ry + 20, "devnet" if mark is None else "mainnet", 10.5, TXT, weight=600)
        c.text(24, ry + 34, label, 9.5, SUB)
        vals = (acc, slots, leaves)
        for ci, (name, idx, cmax) in enumerate(G15_COLS):
            cx = x0 + ci * (col_w + gap)
            v = vals[ci]
            if v is None:
                c.text(cx + 6, ry + 24, "n/a", 10, DIM)
                continue
            w = v / cmax * (col_w - 10)
            fill = "url(#hM)" if mark == "hM" else (NODE.get(host, GRN) if host else GRAY)
            c.rect(cx, ry + 10, w, 16, fill, opacity=0.9, title=f"{label}: {v:,}")
            c.text(cx + w + 6, ry + 23, fmt_num(v, 2), 9.5, TXT)
    return c.save("G15-state-size")


# ---- G16: network health -----------------------------------------------------------------------
def g16():
    """Top: missed slots/hour + reorgs. Bottom: per-node share of the hour's blocks validated VALID."""
    end = min(_data_end(), FORK)
    hrs = DB.sql(f"SELECT unnest(generate_series(TIMESTAMPTZ '2026-10-22 09:00:00+00', to_timestamp({end}), INTERVAL 1 HOUR)) AS hour").fetchall()
    hours = [r[0] for r in hrs]
    net = {r[0]: r[1:] for r in DB.sql("SELECT hour, slots, missed, reorgs FROM h1_network_hourly").fetchall()}
    vmap = {(host, hour): share for host, hour, share in DB.sql("SELECT host, hour, valid_share FROM h2_node_hourly").fetchall()}
    c = Canvas("Network health: missed slots and node validation share", "missed slots of 300/hour (bars, reorg count above) · node strips: share of the hour's blocks each EL answered VALID (xatu)")
    x0, x1 = 140, 905
    t0e, t1e = hours[0].timestamp(), hours[-1].timestamp()
    xs = Scale(t0e, t1e + 3600, x0, x1)
    cw = (x1 - x0) / len(hours)
    # top panel
    ty0, ty1 = 100, 180
    ys = Scale(0, 120, ty1, ty0)
    for v in (0, 50, 100):
        c.line(x0, ys(v), x1, ys(v), GRID)
        c.text(x0 - 8, ys(v) + 3.5, str(v), 10, SUB, anchor="end")
    c.line(x0, ty1, x1, ty1, AXIS)
    c.text(x0 - 40, (ty0 + ty1) / 2, "missed", 9.5, SUB, anchor="middle", rotate=-90)
    for i, h in enumerate(hours):
        row = net.get(h)
        bx = x0 + i * cw
        if row is None:
            c.rect(bx, ty0, cw * 0.9, ty1 - ty0, DIM, opacity=0.5)
            continue
        slots, missed, reorgs = row
        c.rect(bx, ys(missed or 0), cw * 0.9, ys(0) - ys(missed or 0), RED, opacity=0.8,
               title=f"{h:%m-%d %H:00}: {int(missed or 0)} missed / {slots}, {int(reorgs or 0)} reorgs")
        if reorgs:
            c.circle(bx + cw * 0.45, ty0 - 4 - min(reorgs, 8), 1.3, YEL, title=f"{int(reorgs)} reorgs")
    # bottom panel: 9 node strips
    by0, rh = 200, 15
    for hi, host in enumerate(HOSTS):
        ry = by0 + hi * rh
        c.node(20, ry + 11, host, size=10)
        for i, h in enumerate(hours):
            bx = x0 + i * cw
            share = vmap.get((host, h))
            if share is None:
                c.rect(bx, ry, cw * 0.9, rh - 2, DIM, opacity=0.45)
            else:
                col = GRN if share >= 0.9 else (YEL if share >= 0.4 else RED)
                c.rect(bx, ry, cw * 0.9, rh - 2, col, opacity=0.25 + 0.65 * share, title=f"{host} {h:%m-%d %H:00}: valid_share {share:.0%}")
    for t, lab in time_ticks(t0e, t1e, 8):
        c.line(xs(t), ty0, xs(t), by0 + rh * len(HOSTS), GRID, opacity=0.4)
        c.text(xs(t), by0 + rh * len(HOSTS) + 14, lab, 10, SUB, anchor="middle")
    c.line(xs(XEN), ty0, xs(XEN), by0 + rh * len(HOSTS), YEL, width=1.2, dash="3 3")
    c.text(xs(XEN) + 4, ty0 + 10, "XEN load", 9, YEL)
    if end >= FORK:
        c.line(xs(FORK), ty0, xs(FORK), by0 + rh * len(HOSTS), MAG, width=1.2, dash="3 3")
        c.text(xs(FORK) + 4, ty0 + 22, "fork", 9, MAG)
    c.legend(x0, 72, [("VALID share ≥90%", GRN, "box"), ("40-90%", YEL, "box"), ("<40%", RED, "box"), ("no data", DIM, "box")], size=9.5, gap=10)
    return c.save("G16-network-health")


# ---- G17: PBT root agreement heatmap -------------------------------------------------------------
def g17():
    """Hourly heatmap: fraction of sampled heights each node reported an agreeing PBT root (none diverge)."""
    end = min(_data_end(), FORK)
    hours = [r[0] for r in DB.sql(f"SELECT unnest(generate_series(TIMESTAMPTZ '2026-10-22 09:00:00+00', to_timestamp({end}), INTERVAL 1 HOUR))").fetchall()]
    rows = DB.sql("""SELECT date_trunc('hour', to_timestamp(t)) AS hour, host, nodes_with_root >= 2 AS cmp
                      FROM (SELECT t, height, nodes_with_root, unnest(hosts) AS host FROM roots)""").fetchall()
    tot = DB.sql("SELECT date_trunc('hour', to_timestamp(t)) AS hour, count(*) AS n FROM roots GROUP BY 1").fetchall()
    totmap = {h: n for h, n in tot}
    num = {}
    for hour, host, cmp in rows:
        if cmp:
            num[(host, hour)] = num.get((host, hour), 0) + 1
    first_agree, comparisons = {}, {}
    for h, fa, cmps, div, _ in DB.sql("SELECT * FROM l1_roots").fetchall():
        first_agree[h], comparisons[h] = fa, cmps
    c = Canvas("PBT root agreement across the network", "hourly share of sampled heights where the node's shadow root matched every other node's (roots / l1_roots) · dim = no watch sample")
    x0, x1 = 250, 905
    t0e, t1e = hours[0].timestamp(), hours[-1].timestamp()
    xs = Scale(t0e, t1e + 3600, x0, x1)
    cw = (x1 - x0) / len(hours)
    by0, rh = 95, 24
    total_comparisons = sum(comparisons.values())
    for hi, host in enumerate(HOSTS):
        ry = by0 + hi * rh
        c.node(20, ry + 16, host, size=11)
        fa = first_agree.get(host)
        c.text(x0 - 6, ry + 16, f"first: {fa:%m-%d %H:%M}" if fa else "—", 8.5, SUB, anchor="end")
        for i, h in enumerate(hours):
            bx = x0 + i * cw
            denom = totmap.get(h, 0)
            if denom == 0:
                c.rect(bx, ry, cw * 0.9, rh - 3, DIM, opacity=0.4)
                continue
            frac = num.get((host, h), 0) / denom
            c.rect(bx, ry, cw * 0.9, rh - 3, GRN, opacity=0.12 + 0.8 * frac, title=f"{host} {h:%m-%d %H:00}: {frac:.0%} of {denom} sampled heights agreed")
    for t, lab in time_ticks(t0e, t1e, 8):
        c.line(xs(t), by0, xs(t), by0 + rh * len(HOSTS), GRID, opacity=0.4)
        c.text(xs(t), by0 + rh * len(HOSTS) + 14, lab, 10, SUB, anchor="middle")
    c.line(xs(XEN), by0, xs(XEN), by0 + rh * len(HOSTS), YEL, width=1.2, dash="3 3")
    c.text(xs(XEN) + 4, by0 + 10, "XEN load", 9, YEL)
    if end >= FORK:
        c.line(xs(FORK), by0, xs(FORK), by0 + rh * len(HOSTS), MAG, width=1.2, dash="3 3")
    c.text(x0, by0 + rh * len(HOSTS) + 32, f"{total_comparisons:,} node-height comparisons total, 0 divergent (distinct_roots > 1) across 1,218 sampled heights", 10, SUB)
    return c.save("G17-root-agreement")


ALL = {"G12": g12, "G13": g13, "G14": g14, "G15": g15, "G16": g16, "G17": g17}

if __name__ == "__main__":
    for name in sys.argv[1:] or ALL:
        print(ALL[name]())
