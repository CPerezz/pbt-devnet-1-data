"""Timing charts: G1 Gantt, G2 phase bars, G3 T_total vs cap, G4 replay curves, G5 rate vs blocks behind,
G18 import vs self. Every number comes from the catalog views (queries/*.sql).

    .venv/bin/python charts_timing.py [G2 ...]
"""
import os
import sys

from catalog import ROOT, connect
from svgkit import (AXIS, CAP, DIM, GRAY, GRID, GRN, MAG, NODE, PHASE, PHASE_NAME, RED, SUB, TXT, YEL, Canvas, Scale, axes, client,
                    fmt_dur, fmt_num, nice_ticks, utc)

FORK = utc("10-29 09:00")

os.chdir(ROOT)
DB = connect()

# Rows of G2/G18: counted runs, grouped by client; the old-build reference last.
RUN_ORDER = ["geth-1/import", "geth-2/import", "geth-3/self", "nethermind-2/import", "nethermind-1/import", "nethermind-1/self",
             "besu-2/import", "besu-1/import", "besu-1/self", "besu-2/import-run1"]
METHOD_LABEL = {"import": "import", "self": "self-convert"}


def phase_color(phase):
    u = phase[:2]
    if phase.startswith(("U2+U3", "U1-U3")):
        return PHASE["U3"]
    return PHASE.get(u, GRAY)


def g2():
    """Stacked phase bars per counted run: T_core phases, then the replay to the head."""
    runs = {r[0]: r for r in DB.sql("SELECT run_id, host, method, status, t_core_s, t_total_s, cap_gib FROM a1_runs").fetchall()}
    ph = DB.sql("SELECT p.run_id, p.phase, epoch(p.start) - epoch(r.start) AS off, p.dur_s FROM a2_phases p JOIN a1_runs r USING (run_id) "
                "WHERE p.u <> 'U0' ORDER BY p.run_id, p.start").fetchall()
    c = Canvas("Where migration time goes", "hours from migration start · phases U1–U6 make T_core, the hatched tail is the replay to the head (U7)")
    x0, x1, top, rh = 262, 852, 96, 23
    xmax = 7.0  # hours; besu-2 run 1 (19.3 h) is clipped and labelled
    xs = Scale(0, xmax * 3600, x0, x1)
    for h in range(0, int(xmax) + 1):
        c.line(xs(h * 3600), top - 4, xs(h * 3600), top + rh * len(RUN_ORDER) + 2, GRID)
        c.text(xs(h * 3600), top + rh * len(RUN_ORDER) + 15, f"{h}h", 10, SUB, anchor="middle")
    for i, rid in enumerate(RUN_ORDER):
        run_id, host, method, status, core, total, cap = runs[rid]
        y = top + i * rh
        ref = status == "reference"
        c.node(24, y + 15, host, size=11.5, fill=SUB if ref else TXT)
        c.text(146, y + 15, f"{METHOD_LABEL[method]} · {cap}G" + (" · old build" if ref else ""), 10.5, SUB)
        for rid2, phase, off, dur in ph:
            if rid2 != rid:
                continue
            a, b = xs(off), xs(min(off + dur, xmax * 3600))
            if phase.startswith("U7"):
                c.rect(a, y + 6, max(b - a, 0.8), rh - 11, "url(#hG)", title=f"{phase}: {fmt_dur(dur)}")
            else:
                c.rect(a, y + 3, max(b - a, 0.8), rh - 5, phase_color(phase), opacity=0.5 if ref else None, title=f"{phase}: {fmt_dur(dur)}")
        end = xs(min(total or core, xmax * 3600))
        if total and total > xmax * 3600:
            c.text(xs(core) + 5, y + 15, f"core {fmt_dur(core)}", 10, TXT)
            c.text(x1 + 5, y + 15, f"→ {fmt_dur(total)}", 10.5, TXT, weight=600)
        elif total and xs(total) - xs(core) > 70:
            c.text(xs(core) + 5, y + 15, f"core {fmt_dur(core)}", 10, SUB)
            c.text(end + 5, y + 15, fmt_dur(total), 10.5, TXT, weight=600)
        else:
            c.text(end + 5, y + 15, f"{fmt_dur(total or core)}", 10.5, TXT, weight=600)
            c.text(end + 52, y + 15, f"(core {fmt_dur(core)})", 10, SUB)
    c.legend(x0, 86, [(PHASE_NAME[u], PHASE[u], "box") for u in ("U1", "U2", "U3", "U4", "U5", "U6")] + [("replay", "hG", "pattern")], size=10, gap=10)
    c.text(24, 362, "Besu imports show preimages, leaves and build as one span (only cd2e227 logs its steps). nethermind-1's import "
                    "(713979e7) ran without a preimage file and without check 2.", 9.5, SUB)
    return c.save("G2-phase-bars")


def _end():
    return DB.sql("SELECT epoch(max(t)) FROM resources").fetchall()[0][0]


def _load_t():
    return DB.sql("SELECT epoch(min(t)) FROM workload_devnet WHERE number >= (SELECT load_start_block FROM boundaries) AND t IS NOT NULL").fetchall()[0][0]


def _day_ticks(c, xs, t0, t1, y_top, y_bot):
    from datetime import datetime, timezone
    t = (int(t0) // 43200 + 1) * 43200
    while t <= t1:
        midnight = t % 86400 == 0
        c.line(xs(t), y_top, xs(t), y_bot, GRID if midnight else "#151515")
        d = datetime.fromtimestamp(t, timezone.utc)
        c.text(xs(t), y_bot + 14, d.strftime("%m-%d") if midnight else "12:00", 10 if midnight else 9.5, SUB if midnight else "#5a5a5a", anchor="middle")
        t += 43200


def _events(c, xs, y_top, y_bot, t1):
    lt = _load_t()
    c.line(xs(lt), y_top - 8, xs(lt), y_bot, YEL, 1.2, "4 3")
    c.text(xs(lt) + 4, y_top - 2, "XEN load", 9.5, YEL)
    if t1 > FORK:
        c.line(xs(FORK), y_top - 8, xs(FORK), y_bot, RED, 1.4, "4 3")
        c.text(xs(FORK) + 4, y_top - 2, "PBT fork", 9.5, RED)


G1_STYLE = {  # state → (fill, height fraction, opacity); fill None = the node colour
    "MPT only": (DIM, 0.3, 1), "MPT only (hex)": (DIM, 0.3, 1), "migrating": (None, 1.0, 1), "failed attempt": ("#4a1d1d", 1.0, 1),
    "replay": ("url(#hG)", 0.75, 1), "synced": (None, 0.28, 0.5), "dual attempt": (None, 0.75, 0.45),
    "shadow stopped": ("#4a1d1d", 0.75, 1), "dual (hex+bin)": (None, 0.28, 0.5)}


def g1():
    """Gantt of what every node was doing, with OOM kills and build changes."""
    t0, t1 = utc("10-22 09:00"), _end()
    st = DB.sql("SELECT host, epoch(t0), epoch(t1), state FROM c0_states").fetchall()
    marks = DB.sql("SELECT host, epoch(ts), kind FROM failures WHERE kind IN ('oom_kill', 'jvm_heap_oom', 'segv')").fetchall()
    builds = DB.sql("SELECT host, epoch(first_start), row_number() OVER (PARTITION BY host ORDER BY first_start) FROM p1_builds").fetchall()
    runs = DB.sql("SELECT host, epoch(synced), t_total_s, method FROM a1_runs WHERE status = 'valid' AND synced IS NOT NULL").fetchall()
    hosts = ["geth-1", "geth-2", "geth-3", "nethermind-1", "nethermind-2", "besu-1", "besu-2", "erigon-1", "erigon-2"]
    c = Canvas("Every node, every attempt", "UTC · what each EL was doing from CL genesis on: migrating, failed attempts, replay to the head, then following with both trees")
    x0, x1, top, rh = 150, 916, 100, 26
    xs = Scale(t0, t1, x0, x1)
    y_bot = top + rh * len(hosts)
    _day_ticks(c, xs, t0, t1, top - 4, y_bot)
    _events(c, xs, top, y_bot, t1)
    for i, h in enumerate(hosts):
        y = top + i * rh
        c.node(24, y + 17, h, size=11.5)
        c.text(118, y + 17, f"{CAP[h]}G", 10, SUB)
        for host, a, b, state in st:
            if host != h:
                continue
            fill, fh, op = G1_STYLE[state.replace(" (load)", "")]
            hh = (rh - 8) * fh
            c.rect(xs(a), y + 4 + (rh - 8 - hh) / 2, max(xs(b) - xs(a), 0.6), hh, fill or NODE[h], opacity=op if op < 1 else None,
                   title=f"{state}: {fmt_dur(b - a)}")
        for host, t, n in builds:
            if host == h and n > 1:
                x = xs(t)
                c.add(f'<path d="M{x - 3.5:.1f},{y + 1:.1f} L{x + 3.5:.1f},{y + 1:.1f} L{x:.1f},{y + 6:.1f} Z" fill="{TXT}"/>')
        for host, t, kind in marks:
            if host == h:
                c.line(xs(t), y + 3, xs(t), y + rh - 3, RED if kind != "segv" else MAG, 1.3)
        for host, ts_, total, method in runs:
            if host == h:
                c.text(xs(ts_) + 3, y + 10, f"{'self' if method == 'self' else 'import'} {fmt_dur(total)}", 9.5, TXT)
    c.text(xs(utc("10-22 10:20")), top + 3 * rh + 17, "12 attempts · 9 OOM kills · disk full", 9.5, TXT, weight=600)
    c.legend(150, 84, [("migrating", GRAY, "box"), ("failed attempt / shadow stopped", "#4a1d1d", "box"), ("replay", "hG", "pattern"),
                       ("synced, two trees", "#2c3e2f", "box"), ("OOM kill", RED, "line"), ("SIGSEGV", MAG, "line")], size=10, gap=12)
    c.add(f'<path d="M{806:.1f},{76:.1f} L{813:.1f},{76:.1f} L{809.5:.1f},{81:.1f} Z" fill="{TXT}"/>')
    c.text(818, 84, "new build", 10, SUB)
    return c.save("G1-gantt")


def g3():
    """T_total by memory cap, per client (imports), with the effective time once failed attempts count."""
    rows = DB.sql("""SELECT r.client, r.host, r.cap_gib, r.build, r.t_wait_s, r.t_core_s, r.t_replay_s, r.t_total_s, r.ooms_in_run,
                            e.attempts, e.effective_first_head_s
                     FROM r1_compare r JOIN a3_effective e ON e.host = r.host AND e.method = 'import'
                     WHERE r.method = 'import' AND r.status = 'valid' ORDER BY r.client, r.cap_gib""").fetchall()
    c = Canvas("Does a bigger memory cap migrate faster?", "snapshot imports · hours from migration start to synced at the head · bar = T_core + replay · right: effective time from the first attempt")
    x0, x1, top = 214, 690, 96
    xs = Scale(0, 7 * 3600, x0, x1)
    for h in range(0, 8):
        c.line(xs(h * 3600), top - 4, xs(h * 3600), 334, GRID)
        c.text(xs(h * 3600), 348, f"{h}h", 10, SUB, anchor="middle")
    c.text(720, top - 8, "effective (first attempt → head)", 10, SUB)
    y = top
    order = {"geth": 0, "nethermind": 1, "besu": 2}
    rows.sort(key=lambda r: (order[r[0]], r[2]))
    for cl, host, cap, build, wait, core, rep, total, ooms, attempts, eff in rows:
        c.node(24, y + 22, host, size=11.5)
        note = {"nethermind-1": "713979e7 *", "nethermind-2": "f4e29519", "besu-1": "Xmx 8g", "besu-2": "Xmx 24g"}.get(host, build[:8])
        c.text(122, y + 16, f"{cap} GiB", 10.5, TXT)
        c.text(122, y + 29, note, 9.5, SUB)
        c.rect(xs(0), y + 9, xs(core) - xs(0), 20, NODE[host], title=f"T_core {fmt_dur(core)}")
        c.rect(xs(core), y + 12, xs(core + rep) - xs(core), 14, "url(#hG)", title=f"replay {fmt_dur(rep)}")
        c.text(xs(core) - 4, y + 23, fmt_dur(core), 9.5, "#0b0b0b", anchor="end", weight=600)
        c.text(xs(total) + 5, y + 23, fmt_dur(total), 10.5, TXT, weight=600)
        if ooms:
            c.text(xs(total) + 50, y + 23, f"{ooms} OOM kills", 9.5, RED)
        c.text(720, y + 23, f"{eff / 3600:.1f} h", 11, TXT if attempts > 1 else SUB, weight=600 if attempts > 1 else None)
        c.text(764, y + 23, f"{attempts} attempt{'s' if attempts > 1 else ''}", 10, SUB)
        y += 40 if cap == 32 else 34
    c.legend(x0, 84, [("T_core", GRAY, "box"), ("replay to head", "hG", "pattern")], size=10)
    c.text(24, 362, "* nethermind-1 imported without a preimage file: no preimage verification, no check 2. besu-2's first time at the head "
                    "was run 1 on the old build 39377a2.", 9.5, SUB)
    return c.save("G3-total-vs-cap")


def _replay_points():
    """Replay samples with the chain head at that moment (ASOF on live block timestamps)."""
    return DB.sql("""
        WITH heads AS (SELECT number, t FROM workload_devnet WHERE t IS NOT NULL AND era LIKE 'live%'),
             r AS (SELECT p.run_id, p.t, p.cursor, p.src, a.host, a.complete, a.status, a.method
                   FROM replay p JOIN a1_runs a USING (run_id))
        SELECT r.run_id, r.host, r.status, r.method, epoch(r.t) - epoch(r.complete) AS dt, r.cursor, h.number - r.cursor AS behind, r.src
        FROM r ASOF JOIN heads h ON r.t >= h.t ORDER BY r.run_id, r.t""").fetchall()


def g4():
    """Replay curves: blocks behind the head vs time since the tree was committed."""
    pts = _replay_points()
    ooms = DB.sql("""SELECT epoch(f.ts) - epoch(a.complete) FROM failures f JOIN a1_runs a ON a.host = f.host
                     WHERE a.run_id = 'nethermind-1/import' AND f.kind = 'oom_kill' AND f.ts BETWEEN a.complete AND a.synced""").fetchall()
    c = Canvas("Catching up: blocks behind the head during the replay", "snapshot imports from N = 24,453,558 · hours since the tree was committed · cursor from debug_migrationProgress (geth, Nethermind) or Besu's roll lines")
    x0, x1, y0, y1 = 92, 760, 84, 330
    xs, ys = Scale(0, 4.2 * 3600, x0, x1), Scale(0, 64000, y1, y0)
    axes(c, x0, y0, x1, y1, xs, ys, [(h * 3600, f"{h}h") for h in range(0, 5)], nice_ticks(0, 64000, 4), yfmt=lambda v: fmt_num(v))
    runs = sorted({(p[0], p[1]) for p in pts if p[3] == "import" and p[2] == "valid"}, key=lambda r: r[0])
    for run_id, host in runs:
        seq = [(xs(p[4]), ys(max(p[6], 0))) for p in pts if p[0] == run_id and p[4] <= 4.2 * 3600 and p[6] is not None]
        c.path(seq, NODE[host], 1.8)
    nm = [p for p in pts if p[0] == "nethermind-1/import" and p[6] is not None]
    for (dt,) in ooms:
        near = min(nm, key=lambda p: abs(p[4] - dt)) if nm else None
        if near:
            c.circle(xs(dt), ys(max(near[6], 0)), 2.6, RED)
    ly = 96
    for run_id, host in runs:
        c.node(782, ly, host, size=11)
        ly += 22
    c.circle(787, ly + 2, 3, RED)
    c.text(796, ly + 6, "OOM kill (nethermind-1)", 9.5, SUB)
    c.text(782, ly + 26, "self-converts replayed", 9.5, SUB)
    c.text(782, ly + 39, "0.9–1.5 k blocks in 2–4 min", 9.5, SUB)
    return c.save("G4-replay-curves")


def g5():
    """Replay rate against blocks behind: does the follower slow down as it nears the head?"""
    pts = _replay_points()
    c = Canvas("Replay rate vs distance to the head", "blocks/s between consecutive cursor samples (≤ 10 min apart) · synthetic blocks carry ~5.4 k slot writes, live ones ~665")
    x0, x1, y0, y1 = 80, 760, 84, 330
    xs, ys = Scale(60000, 0, x0, x1), Scale(0, 50, y1, y0)
    axes(c, x0, y0, x1, y1, xs, ys, [(v, fmt_num(v)) for v in (60000, 50000, 40000, 30000, 20000, 10000, 0)], [0, 10, 20, 30, 40, 50],
         yfmt=lambda v: f"{v:g}")
    c.text((x0 + x1) / 2, y1 + 30, "blocks behind the head  →  caught up", 10.5, SUB, anchor="middle")
    live = DB.sql("SELECT first_live_block FROM boundaries").fetchall()[0][0]
    runs = sorted({(p[0], p[1]) for p in pts if p[3] == "import" and p[2] == "valid"})
    for run_id, host in runs:
        seq = [p for p in pts if p[0] == run_id and p[6] is not None]
        prev = None
        for p in seq:  # rates over windows of ≥ 60 s, so repeated roll lines and batched cursors don't read as stalls
            if prev and p[4] - prev[4] > 600:
                prev = p
            elif prev is None:
                prev = p
            elif p[4] - prev[4] >= 60:
                rate = (p[5] - prev[5]) / (p[4] - prev[4])
                if 0 <= rate <= 50:
                    c.circle(xs(max(min(p[6], 60000), 0)), ys(rate), 1.8 if p[7] == "besu roll" else 2.4, NODE[host],
                             opacity=0.55 if p[5] < live else 0.95, stroke=None if p[5] < live else TXT, sw=None if p[5] < live else 0.6)
                prev = p
    ly = 96
    for run_id, host in runs:
        c.node(782, ly, host, size=11)
        ly += 22
    c.circle(787, ly + 6, 2.4, GRAY, opacity=0.55)
    c.text(796, ly + 10, "synthetic block", 9.5, SUB)
    c.circle(787, ly + 24, 2.4, GRAY, stroke=TXT, sw=0.6)
    c.text(796, ly + 28, "live block", 9.5, SUB)
    return c.save("G5-rate-vs-behind")


def g18():
    """Import vs self-conversion per client: measured runs, and the modelled time to the head vs anchor age."""
    runs = {r[0]: r for r in DB.sql("SELECT run_id, host, t_wait_s, t_core_s, t_replay_s, t_total_s FROM a1_runs").fetchall()}
    proj = {r[0]: r for r in DB.sql("SELECT client, t_core_i, t_core_s, r_mainnet, breakeven_days FROM j2_projection WHERE cap_gib = 16").fetchall()}
    c = Canvas("Snapshot import or self-conversion?", "16 GiB nodes · top: measured T_core + replay · bottom: modelled hours to the head on mainnet vs the snapshot anchor's age (replay at the live-block rate)")
    pairs = [("geth", "geth-1/import", "geth-3/self"), ("nethermind", "nethermind-1/import", "nethermind-1/self"), ("besu", "besu-1/import", "besu-1/self")]
    pw, gap, px = 280, 22, 24
    for k, (cl, imp, slf) in enumerate(pairs):
        X = px + k * (pw + gap)
        c.client_label(X, 92, cl)
        bs = Scale(0, 6.5 * 3600, X + 52, X + pw - 54)
        for j, (rid, lab) in enumerate(((imp, "import"), (slf, "self"))):
            _, host, wait, core, rep, total = runs[rid]
            y = 104 + j * 26
            c.text(X, y + 13, lab, 10.5, SUB)
            c.rect(bs(0), y + 3, bs(core) - bs(0), 15, NODE[host])
            c.rect(bs(core), y + 6, max(bs(core + rep) - bs(core), 0.8), 9, "url(#hG)")
            c.text(bs(total) + 4, y + 14, fmt_dur(total), 10, TXT, weight=600)
        p = proj.get(cl)
        if not p:
            continue
        _, tci, tcs, r, be = p
        mx0, mx1, my0, my1 = X + 34, X + pw - 8, 176, 318
        xs, ys = Scale(0, 10, mx0, mx1), Scale(0, 8, my1, my0)
        axes(c, mx0, my0, mx1, my1, xs, ys, [(d, f"{d}d") for d in (0, 2, 4, 6, 8, 10)], [0, 2, 4, 6, 8], yfmt=lambda v: f"{v:g}h")
        imp_curve = [(xs(a / 4), ys(min((tci + (a / 4 * 7200 + tci / 12) / (r - 1 / 12)) / 3600, 8))) for a in range(0, 41)]
        self_h = (tcs + (tcs / 12) / (r - 1 / 12)) / 3600
        c.path(imp_curve, NODE[runs[imp][1]], 2)
        c.line(mx0, ys(self_h), mx1, ys(self_h), NODE[runs[slf][1]], 2, "5 3")
        if 0 < be <= 10:
            c.circle(xs(be), ys(self_h), 3.5, TXT)
            c.text(xs(be) + 6, ys(self_h) - 8, f"breakeven {be:.1f} d", 10, TXT)
        elif be > 10:
            c.text(mx1, ys(self_h) - 8, f"import faster until {be:.0f} d", 10, TXT, anchor="end")
        else:
            c.text(mx1, ys(self_h) + 15, "self-conversion always faster", 10, TXT, anchor="end")
        c.text(mx0, my1 + 30, f"replay {r:.0f} blk/s (live, scaled to mainnet)", 9.5, SUB)
    c.legend(px, 360, [("import (solid)", GRAY, "line"), ("self-conversion (dashed)", GRAY, "dash"), ("replay", "hG", "pattern")], size=10)
    c.text(916, 360, "nethermind-1's import skipped preimage verification and check 2", 9.5, SUB, anchor="end")
    return c.save("G18-import-vs-self")


def g19(fork=FORK, name="G19-fork-activation"):
    """newPayload latency around the fork: 2-minute medians per node, −2 h → +6 h. Skipped before the fork is in the data."""
    rows = DB.sql(f"""SELECT host, floor((epoch(t) - {fork}) / 120) * 120 + 60 AS dt, median(np_ms) AS ms,
                             CASE WHEN bool_and(status = 'VALID') THEN 'VALID' ELSE 'other' END AS status
                      FROM blocks_node WHERE epoch(t) BETWEEN {fork} - 7200 AND {fork} + 21600 GROUP BY 1, 2 ORDER BY 1, 2""").fetchall()
    if not any(r[1] >= 0 for r in rows):
        print(f"{name}: no blocks after the fork yet; skipped")
        return None
    hosts = ["geth-1", "geth-2", "geth-3", "nethermind-1", "nethermind-2", "besu-1", "besu-2", "erigon-1", "erigon-2"]
    c = Canvas("Fork activation: block processing around binaryTrieTime", "engine_newPayload ms, 2-minute medians · hours from 2026-10-29 09:00 UTC · red marks = non-VALID answers")
    x0, x1, y0, y1 = 72, 770, 84, 330
    ymax = max(400, min(2000, max(r[2] for r in rows) * 1.1))
    xs, ys = Scale(-7200, 21600, x0, x1), Scale(0, ymax, y1, y0)
    axes(c, x0, y0, x1, y1, xs, ys, [(h * 3600, f"{h:+d}h" if h else "fork") for h in range(-2, 7)], nice_ticks(0, ymax, 5), yfmt=lambda v: f"{v:g}")
    c.line(xs(0), y0, xs(0), y1, RED, 1.4, "4 3")
    for h in hosts:
        # A node that is down has no bins: break the line rather than bridge the gap.
        seg, last = [], None
        for r in rows:
            if r[0] != h:
                continue
            if last is not None and r[1] - last > 600:
                c.path(seg, NODE[h], 1.6)
                seg = []
            seg.append((xs(r[1]), ys(min(r[2], ymax))))
            last = r[1]
        c.path(seg, NODE[h], 1.6)
        for r in rows:
            if r[0] == h and r[3] != "VALID" and r[1] >= 0:
                c.line(xs(r[1]), y1, xs(r[1]), y1 - 6, RED, 1)
    for i, h in enumerate(hosts):
        c.node(790, 98 + i * 24, h, size=11)
    return c.save(name)


ALL = {"G1": g1, "G2": g2, "G3": g3, "G4": g4, "G5": g5, "G18": g18, "G19": g19}

if __name__ == "__main__":
    for name in sys.argv[1:] or ALL:
        print(ALL[name]())
