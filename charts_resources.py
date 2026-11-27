"""Resource charts: G6 memory-cap timeline, G7 headroom CDF, G8 memory composition,
G9 disk capacity, G10 disk IO, G11 phase bottleneck heatmap. Numbers come from the
catalog views and `resources`/`internals`/`c0_states`/`failures` base tables.

    .venv/bin/python charts_resources.py [G6 ...]
"""
import os
import sys

from catalog import ROOT, connect
from svgkit import (AXIS, CAP, GRAY, GRID, GRN, LAV, MAG, NODE, RED, SUB, TXT, YEL,
                     Canvas, Scale, client, fmt_gib, nice_ticks, time_ticks, utc)

os.chdir(ROOT)
DB = connect()

CLIENTS = ["geth", "nethermind", "besu", "erigon"]
CLIENT_HOSTS = {cl: [h for h in NODE if client(h) == cl] for cl in CLIENTS}
XEN_START = utc("10-26 11:09")
FORK = utc("10-29 09:00")
T0, T1 = DB.sql("SELECT epoch(min(t)), epoch(max(t)) FROM resources").fetchall()[0]
STEADY = ("synced", "synced (load)", "dual (hex+bin)", "dual (hex+bin) (load)")
GAP_S = 1200  # break a line when two consecutive 10-min buckets are more than this apart


def lerp_hex(a, b, t):
    a = tuple(int(a[i:i + 2], 16) for i in (1, 3, 5))
    b = tuple(int(b[i:i + 2], 16) for i in (1, 3, 5))
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def heat(frac):
    frac = max(0.0, min(frac, 1.0))
    return lerp_hex(GRID, YEL, frac / 0.5) if frac < 0.5 else lerp_hex(YEL, RED, (frac - 0.5) / 0.5)


def time_axis_marks(c, x0, x1, top, bottom, xs):
    """XEN-load start always; fork line only once the data reaches past it."""
    xx = xs(XEN_START)
    c.line(xx, top, xx, bottom, LAV, 1, dash="2 2", opacity=0.7)
    if T1 >= FORK:
        xf = xs(FORK)
        c.line(xf, top, xf, bottom, RED, 1, dash="2 2", opacity=0.8)


def panel_x(i, left=50, right=920, gap=12, n=4):
    pw = (right - left - gap * (n - 1)) / n
    x0 = left + i * (pw + gap)
    return x0, x0 + pw


def g6():
    """Anonymous memory as % of cap, 10-min max buckets, 4 client panels."""
    buckets = DB.sql("SELECT host, epoch(time_bucket(INTERVAL '10 min', t)) AS tb, max(mem_rss) AS peak "
                      "FROM resources WHERE mem_rss IS NOT NULL GROUP BY 1, 2 ORDER BY 1, 2").df()
    states = DB.sql("SELECT host, epoch(t0) AS t0, epoch(t1) AS t1, state FROM c0_states "
                     "WHERE state LIKE 'migrating%' OR state LIKE 'replay%' OR state LIKE 'failed attempt%'").df()
    ooms = DB.sql("SELECT host, epoch(ts) AS ts FROM failures WHERE kind IN ('oom_kill', 'jvm_heap_oom')").df()

    c = Canvas("Anonymous memory as % of the container cap",
               "resources.mem_rss / cap · 10-min max · shaded = migrating/replay/failed · red = OOM · "
               "cadvisor starts 08:52 or 11:30 per host")
    top, bottom = 122, 318
    ys = Scale(0, 100, bottom, top)
    ticks = time_ticks(T0, T1)
    shade = {"migrating": YEL, "replay": GRAY, "failed attempt": MAG}
    c.legend(50, 80, [("migrating", YEL, "box"), ("replay", GRAY, "box"), ("failed attempt", MAG, "box"),
                       ("OOM kill", RED, "dot"), ("XEN load", LAV, "dash"), ("85% / 95% cap", SUB, "dash")], size=9.5, gap=8)
    for i, cl in enumerate(CLIENTS):
        x0, x1 = panel_x(i)
        xs = Scale(T0, T1, x0, x1)
        for v in (0, 20, 40, 60, 80, 100):
            y = ys(v)
            c.line(x0, y, x1, y, GRID, opacity=0.6)
            if i == 0:
                c.text(x0 - 6, y + 3.5, f"{v}", 9.5, SUB, anchor="end")
        for tsec, lab in ticks:
            x = xs(tsec)
            c.line(x, top, x, bottom, GRID, opacity=0.3)
            c.text(x, bottom + 13, lab, 9.5, SUB, anchor="middle")
        c.line(x0, bottom, x1, bottom, AXIS)
        c.line(x0, ys(85), x1, ys(85), SUB, 1, dash="2 2", opacity=0.55)
        c.line(x0, ys(95), x1, ys(95), SUB, 1, dash="2 2", opacity=0.55)
        time_axis_marks(c, x0, x1, top, bottom, xs)
        c.client_label(x0, 110, cl, size=12.5)
        hosts = CLIENT_HOSTS[cl]
        hx = x0
        for h in hosts:
            c.circle(hx + 4, 116, 3, NODE[h])
            c.text(hx + 10, 118.5, h, 9.5, NODE[h])
            hx += 10 + len(h) * 9.5 * 0.56 + 8
        for sub, row in states[states.host.isin(hosts)].iterrows():
            a, b = xs(max(row.t0, T0)), xs(min(row.t1, T1))
            base = row.state.split(" (")[0]
            c.rect(a, top, max(b - a, 0.6), bottom - top, shade[base], opacity=0.12)
        for h in hosts:
            d = buckets[buckets.host == h].sort_values("tb")
            pts, prev = [], None
            for tb, peak in zip(d.tb, d.peak):
                if prev is not None and tb - prev > GAP_S:
                    pts.append(None)
                pts.append((xs(tb), ys(min(peak / (CAP[h] * 2 ** 30) * 100, 100))))
                prev = tb
            c.path(pts, NODE[h], 1.3)
        for _, row in ooms[ooms.host.isin(hosts)].iterrows():
            x = xs(row.ts)
            c.line(x, top - 4, x, top + 3, RED, 2)
    return c.save("G6-memory-cap")


def g7():
    """CDF of rss/cap over steady states only (synced / dual hex+bin, with and without load)."""
    states = "', '".join(STEADY)
    df = DB.sql(f"SELECT r.host, r.mem_rss FROM resources r JOIN c0_states s ON s.host = r.host AND "
                f"r.t >= s.t0 AND r.t < s.t1 WHERE s.state IN ('{states}') AND r.mem_rss IS NOT NULL").df()
    above95 = {h: v / 3600 for h, v in DB.sql(
        f"SELECT host, sum(above95_s) FROM e1_memory WHERE state IN ('{states}') GROUP BY 1").fetchall()}

    c = Canvas("How close to the memory cap, in steady state",
               "CDF of resources.mem_rss / cap · samples from synced / dual(hex+bin) states only (import/replay excluded) · dashed = 85% / 95%")
    x0, x1, top, bottom = 230, 835, 96, 310
    xs = Scale(40, 100, x0, x1)
    ys = Scale(0, 100, bottom, top)
    top95 = sorted(((h, v) for h, v in above95.items() if v > 0), key=lambda kv: -kv[1])[:4]
    if top95:
        note = "time > 95% cap (steady): " + " · ".join(
            f"{h} {v * 60:.0f}m" if v < 1 else f"{h} {v:.1f}h" for h, v in top95)
        c.text(x0, 78, note, 9.5, SUB)
    for v in (0, 25, 50, 75, 100):
        y = ys(v)
        c.line(x0, y, x1, y, GRID)
        c.text(x0 - 8, y + 3.5, f"{v}%", 10.5, SUB, anchor="end")
    for v in nice_ticks(40, 100, 6):
        x = xs(v)
        c.line(x, top, x, bottom, GRID, opacity=0.5)
        c.text(x, bottom + 14, f"{v:g}%", 10, SUB, anchor="middle")
    c.line(x0, bottom, x1, bottom, AXIS)
    for v in (85, 95):
        c.line(xs(v), top, xs(v), bottom, SUB, 1, dash="3 3", opacity=0.7)
    ly = 100
    for h in NODE:
        frac = (df[df.host == h].mem_rss / (CAP[h] * 2 ** 30) * 100).sort_values().to_numpy()
        if len(frac) == 0:
            continue
        grid = [40 + i * 0.5 for i in range(121)]
        pts = []
        n = len(frac)
        for v in grid:
            k = (frac <= v).sum()
            pts.append((xs(v), ys(k / n * 100)))
        c.path(pts, NODE[h], 1.5)
        c.node(850, ly, h, size=9.5)
        ly += 22
    return c.save("G7-headroom-cdf")


def g8():
    """What memory is made of for one representative node per client, vs resources.mem_rss."""
    reps = {"geth": "geth-1", "nethermind": "nethermind-1", "besu": "besu-1", "erigon": "erigon-1"}
    stacks = {
        "geth": [("go_used", "go heap used", "#58a6ff")],
        "erigon": [("go_heap_inuse", "go heap inuse", "#58a6ff")],
        "besu": [("jvm_heap_used", "jvm heap used", "#58a6ff"), ("jvm_nonheap_used", "jvm nonheap", GRN)],
        "nethermind": [("dotnet_managed", "dotnet managed", "#58a6ff"),
                        ("rocksdb_index_filter", "rocksdb index+filter", GRN),
                        ("rocksdb_memtable", "rocksdb memtable", YEL),
                        ("rocksdb_block_cache", "rocksdb block cache", MAG),
                        ("snap_buf", "snapshots+buffers", LAV)],
    }
    rss = DB.sql("SELECT host, epoch(time_bucket(INTERVAL '1 hour', t)) AS tb, avg(mem_rss) AS rss "
                 "FROM resources WHERE mem_rss IS NOT NULL GROUP BY 1, 2").df()
    comp = DB.sql("SELECT host, component, epoch(time_bucket(INTERVAL '1 hour', to_timestamp(ts))) AS tb, "
                  "avg(value) AS v FROM internals GROUP BY 1, 2, 3").df()
    comp["group"] = comp.component
    comp.loc[comp.component.isin(["rocksdb_index_filter_pbt", "rocksdb_index_filter_flat"]), "group"] = "rocksdb_index_filter"
    comp.loc[comp.component.isin(["rocksdb_memtable_pbt", "rocksdb_memtable_flat"]), "group"] = "rocksdb_memtable"
    comp.loc[comp.component.isin(["snapshots", "node_record_buffer"]), "group"] = "snap_buf"
    comp = comp.groupby(["host", "group", "tb"], as_index=False).v.sum()

    c = Canvas("What the memory is made of",
               "stacked runtime components (GiB) vs resources.mem_rss · hourly mean · gap above the stack = native/off-heap memory")
    top, bottom = 150, 318
    ticks = time_ticks(T0, T1)
    for i, cl in enumerate(CLIENTS):
        x0, x1 = panel_x(i)
        host = reps[cl]
        xs = Scale(T0, T1, x0, x1)
        ymax = CAP[host]
        ys = Scale(0, ymax, bottom, top)
        for v in nice_ticks(0, ymax, 4):
            y = ys(v)
            c.line(x0, y, x1, y, GRID, opacity=0.6)
            if i == 0:
                c.text(x0 - 6, y + 3.5, f"{v:g}", 9.5, SUB, anchor="end")
        for tsec, lab in ticks:
            x = xs(tsec)
            c.line(x, top, x, bottom, GRID, opacity=0.3)
            c.text(x, bottom + 13, lab, 9.5, SUB, anchor="middle")
        c.line(x0, bottom, x1, bottom, AXIS)
        time_axis_marks(c, x0, x1, top, bottom, xs)
        c.client_label(x0, 110, cl, size=12.5)
        ly = 122
        for key, label, color in stacks[cl]:
            c.rect(x0, ly - 7, 9, 7, color)
            c.text(x0 + 13, ly, label, 9.5, SUB)
            ly += 10
        hd = comp[comp.host == host].pivot_table(index="tb", columns="group", values="v", aggfunc="sum").sort_index()
        rd = rss[rss.host == host].set_index("tb").sort_index()
        tb_common = [t for t in hd.index if t in rd.index]
        base = [0.0] * len(tb_common)
        for key, _label, color in stacks[cl]:
            vals = [hd.loc[t, key] / 2 ** 30 if key in hd.columns and t in hd.index and hd.loc[t, key] == hd.loc[t, key] else 0.0 for t in tb_common]
            top_pts = [(xs(t), ys(min(b + v, ymax))) for t, b, v in zip(tb_common, base, vals)]
            base_pts = [(xs(t), ys(min(b, ymax))) for t, b in zip(tb_common, base)]
            c.band(top_pts, base_pts, color, opacity=0.65)
            base = [b + v for b, v in zip(base, vals)]
        rss_pts = [(xs(t), ys(min(rd.loc[t, "rss"] / 2 ** 30, ymax))) for t in tb_common]
        c.path(rss_pts, TXT, 1.4)
    c.text(50, 70, "rss", 10.5, TXT, weight=600)
    c.line(78, 67, 94, 67, TXT, 1.4)
    return c.save("G8-memory-composition")


def g9():
    """Datadir size and root-filesystem free space per node."""
    df = DB.sql("SELECT host, epoch(time_bucket(INTERVAL '30 min', t)) AS tb, avg(datadir) / 2^30 AS datadir_gib, "
                "avg(fs_free) / 2^30 AS fs_free_gib FROM resources GROUP BY 1, 2 ORDER BY 1, 2").df()
    mins = dict(DB.sql("SELECT host, min(fs_free) / 2^30, epoch(arg_min(t, fs_free)) FROM resources GROUP BY 1")
                .fetchall() and [(h, (v, t)) for h, v, t in DB.sql(
                    "SELECT host, min(fs_free) / 2^30, epoch(arg_min(t, fs_free)) FROM resources GROUP BY 1").fetchall()])
    fs_total_gib = DB.sql("SELECT max(fs_size) / 2^30 FROM resources").fetchall()[0][0]

    c = Canvas("Disk: datadir growth and root free space",
               f"resources.datadir / fs_free, GiB, 30-min mean · disk size {fs_total_gib:.0f} GiB ({fs_total_gib / 1024:.2f} TiB) on every host")
    top, bottom = 118, 318
    ticks = time_ticks(T0, T1)
    c.legend(60, 80, [(h, NODE[h], "line") for h in NODE], size=9.5, gap=6)
    panels = [("datadir size", "datadir_gib", 60, 460), ("root filesystem free", "fs_free_gib", 520, 920)]
    for title, col, x0, x1 in panels:
        xs = Scale(T0, T1, x0, x1)
        vmax = df[col].max()
        ys = Scale(0, vmax * 1.05, bottom, top)
        for v in nice_ticks(0, vmax, 5):
            y = ys(v)
            c.line(x0, y, x1, y, GRID)
            c.text(x0 - 6, y + 3.5, f"{v:.0f}", 9.5, SUB, anchor="end")
        for tsec, lab in ticks:
            x = xs(tsec)
            c.line(x, top, x, bottom, GRID, opacity=0.35)
            c.text(x, bottom + 13, lab, 9.5, SUB, anchor="middle")
        c.line(x0, bottom, x1, bottom, AXIS)
        time_axis_marks(c, x0, x1, top, bottom, xs)
        c.text(x0, top - 20, title, 11.5, TXT, weight=600)
        for h in NODE:
            d = df[df.host == h].sort_values("tb")
            pts, prev = [], None
            for tb, v in zip(d.tb, d[col]):
                if v == v:
                    if prev is not None and tb - prev > 3600:
                        pts.append(None)
                    pts.append((xs(tb), ys(v)))
                    prev = tb
            c.path(pts, NODE[h], 1.2)
        if col == "fs_free_gib":
            v1, t1 = mins["nethermind-1"]
            v2, t2 = mins["erigon-2"]
            c.text(x0, top - 8, f"min: nethermind-1 {v1:.0f} GiB · erigon-2 {v2:.0f} GiB", 9.5, RED)
            for h in ("nethermind-1", "erigon-2"):
                v, t = mins[h]
                c.circle(xs(t), ys(v), 3.5, RED)
    return c.save("G9-disk")


def g10():
    """Disk IO: GiB read/written per counted run (core/replay) and steady-state write/block."""
    RUN_ORDER = ["geth-1/import", "geth-2/import", "geth-3/self", "nethermind-2/import", "nethermind-1/import",
                 "nethermind-1/self", "besu-2/import", "besu-1/import", "besu-1/self", "besu-2/import-run1"]
    runs = DB.sql("SELECT run_id, host FROM a1_runs").df().set_index("run_id").host.to_dict()
    io = DB.sql("SELECT run_id, span, written_gib FROM c1_run_resources").df()
    steady = DB.sql("SELECT host, state, written_mib_per_block FROM i1_state_compare "
                     "WHERE written_mib_per_block IS NOT NULL").df()

    c = Canvas("Disk IO: migration scratch writes vs steady-state write rate",
               "left: GiB written per run's core/replay window (c1_run_resources) · right: steady-state "
               "MiB written per block (i1_state_compare), log y")
    # left: horizontal stacked bars per run
    lx0, lx1, top, rh = 210, 460, 108, 21
    xmax = max(io[io.run_id.isin(RUN_ORDER)].groupby("run_id").written_gib.sum())
    xs = Scale(0, xmax * 1.05, lx0, lx1)
    for v in nice_ticks(0, xmax, 4):
        x = xs(v)
        c.line(x, top - 6, x, top + rh * len(RUN_ORDER) + 2, GRID)
        c.text(x, top + rh * len(RUN_ORDER) + 16, f"{v:.0f}", 9.5, SUB, anchor="middle")
    c.legend(lx0, 90, [("core", "#58a6ff", "box"), ("replay", GRAY, "box")], size=9.5, gap=10)
    for i, rid in enumerate(RUN_ORDER):
        y = top + i * rh
        host = runs[rid]
        c.node(20, y + 14, host, size=10.5)
        c.text(lx0 - 8, y + 14, rid.split("/", 1)[1], 9.5, SUB, anchor="end")
        base = lx0
        for span, color in (("core", "#58a6ff"), ("replay", GRAY)):
            row = io[(io.run_id == rid) & (io.span == span)]
            if row.empty or row.written_gib.isna().all():
                continue
            w = xs(row.written_gib.iloc[0]) - lx0
            c.rect(base, y + 3, w, rh - 7, color, opacity=0.85)
            base += w
        c.text(min(base + 4, 900), y + 14, f"{(io[(io.run_id == rid)].written_gib.sum()):.0f} GiB", 9.5, TXT)

    # right: grouped bars of MiB written per block, log y
    rx0, rx1, rtop, rbottom = 560, 900, 108, 318
    ys = Scale(1, 2000, rbottom, rtop, log=True)
    for v in (10, 100, 1000):
        y = ys(v)
        c.line(rx0, y, rx1, y, GRID)
        c.text(rx0 - 6, y + 3.5, f"{v}", 9.5, SUB, anchor="end")
    c.line(rx0, rbottom, rx1, rbottom, AXIS)
    c.text(rx0 - 40, (rtop + rbottom) / 2, "MiB / block", 10, SUB, anchor="middle", rotate=-90)
    # The pre-migration hour on 10-22 is restore/start-up IO (nethermind wrote ~430 GiB in it), not a steady state: left out.
    regime = {"synced": ("synced", GRN), "dual (hex+bin)": ("synced", GRN),
              "synced (load)": ("synced+load", YEL), "dual (hex+bin) (load)": ("synced+load", YEL)}
    hosts = list(NODE)
    gw = (rx1 - rx0) / len(hosts)
    c.legend(rx0, 90, [("synced, two trees", GRN, "box"), ("synced + XEN load", YEL, "box")], size=9.5, gap=8)
    for hi, h in enumerate(hosts):
        gx0 = rx0 + hi * gw
        rows = steady[steady.host == h]
        bw = gw / 2.6
        order = ["synced", "dual (hex+bin)", "synced (load)", "dual (hex+bin) (load)"]
        bars = [r for r in order if (rows.state == r).any()]
        for j, state in enumerate(bars):
            v = rows[rows.state == state].written_mib_per_block.iloc[0]
            label, color = regime[state]
            bx = gx0 + 4 + j * bw
            c.rect(bx, ys(v), bw - 2, rbottom - ys(v), color, opacity=0.85, title=f"{h} {state}: {v:.0f} MiB/block")
        c.logo(client(h), gx0 + gw / 2 - 6, rbottom + 6, 12, NODE[h])
    return c.save("G10-disk-io")


def g11():
    """Heatmap of per-phase resource pressure (host_cpu/PSI/disk/IO), excluding bound='short' (too few samples)."""
    df = DB.sql("SELECT run_id, host, client, u, phase, bound, host_cpu, psi_cpu, psi_io, disk_util, "
                "read_bps / 1e6 AS read_mb, write_bps / 1e6 AS write_mb, iops, psi_mem_full "
                "FROM g1_phase_resources WHERE bound <> 'short' ORDER BY client, host, run_id, u").df()
    cols = [("host_cpu", "cpu cores", lambda v: v / 16, "{:.1f}"),
            ("psi_cpu", "psi cpu", lambda v: v, "{:.2f}"),
            ("psi_io", "psi io", lambda v: v, "{:.2f}"),
            ("disk_util", "disk util", lambda v: v, "{:.2f}"),
            ("read_mb", "read MB/s", lambda v: v / df.read_mb.max(), "{:.0f}"),
            ("write_mb", "write MB/s", lambda v: v / df.write_mb.max(), "{:.0f}"),
            ("iops", "iops", lambda v: v / df.iops.max(), "{:.0f}"),
            ("psi_mem_full", "psi mem full", lambda v: v, "{:.3f}")]
    rh = 17
    top = 110
    h = top + rh * len(df) + 40
    c = Canvas("Where runs spend their resource budget, phase by phase",
               "g1_phase_resources, bound='short' dropped · colour 0→max (cpu:16 cores, PSI/util:1.0, else column max) · "
               "last col = bottleneck", h=h)
    lx0, cx0, cx1 = 24, 320, 900
    cw = (cx1 - cx0) / (len(cols) + 1)
    for j, (_key, label, _f, _fmt) in enumerate(cols):
        c.text(cx0 + j * cw + cw / 2, top - 8, label, 9.5, SUB, anchor="middle")
    c.text(cx0 + len(cols) * cw + cw / 2, top - 8, "bound", 9.5, SUB, anchor="middle")
    for i, row in df.iterrows():
        y = top + i * rh
        c.node(lx0, y + 12, row.host, size=10, suffix=f" {row.run_id.split('/', 1)[1]}")
        c.text(lx0 + 150, y + 12, row.phase[:34], 9.5, SUB)
        for j, (key, _label, f, fmt) in enumerate(cols):
            v = row[key]
            x0 = cx0 + j * cw
            frac = f(v) if v == v else 0
            c.rect(x0 + 1, y + 1, cw - 2, rh - 3, heat(frac))
            c.text(x0 + cw / 2, y + 12, fmt.format(v) if v == v else "—", 9.5, "#0b0b0b" if frac > 0.35 else TXT, anchor="middle")
        bx0 = cx0 + len(cols) * cw
        bc = {"cpu": "#58a6ff", "io": MAG, "memory": RED, "serial": GRAY, "mixed": SUB}.get(row.bound, SUB)
        c.text(bx0 + cw / 2, y + 12, row.bound, 9.5, bc, anchor="middle", weight=600)
    return c.save("G11-bottlenecks")


ALL = {"G6": g6, "G7": g7, "G8": g8, "G9": g9, "G10": g10, "G11": g11}

if __name__ == "__main__":
    for name in sys.argv[1:] or ALL:
        print(ALL[name]())
