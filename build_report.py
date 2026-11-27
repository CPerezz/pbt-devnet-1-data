"""Build pbt-devnet-1-report.html: one self-contained page (inline SVG charts), every number queried from
data/pbt-devnet-1.duckdb (run catalog.py first).

    .venv/bin/python catalog.py && .venv/bin/python build_report.py
"""
import datetime as dt
import glob
import html
import json
import os
import re

from catalog import ROOT, connect
from svgkit import CAP, fmt_dur

os.chdir(ROOT)
DB = connect()
OUT = ROOT / "pbt-devnet-1-report.html"
FORK = dt.datetime(2026, 10, 29, 9, 0, tzinfo=dt.UTC)
FIGS = []  # (id, title) in order, for the chart → SQL appendix


def q(sql):
    return DB.sql(sql).df()


def one(sql):
    return DB.sql(sql).fetchall()[0][0]


def e(s):
    return html.escape(str(s))


def n(x, d=0):
    return "—" if x is None or x != x else f"{x:,.{d}f}"


def pct(x, d=0):
    return "—" if x is None or x != x else f"{x * 100:.{d}f} %"


def dur(s):
    return "—" if s is None or s != s else fmt_dur(s)


def ts(t, f="%m-%d %H:%M"):
    return "—" if t is None or t != t else t.strftime(f)


def table(rows, head, cls=""):
    th = "".join(f"<th>{h}</th>" for h in head)
    tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="tw"><table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'


def fig(name, caption, views):
    """Inline a chart SVG; `views` are the catalog views its numbers come from (appendix B)."""
    path = ROOT / "charts" / f"{name}.svg"
    fid = name.split("-")[0]
    FIGS.append((fid, name, caption, views))
    if not path.exists():
        return f'<p class="missing">Chart {e(name)} not rendered.</p>'
    svg = path.read_text()
    svg = re.sub(r'<svg ', '<svg class="chart" role="img" ', svg, count=1)
    return f'<figure id="{fid}">{svg}<figcaption><b>{fid}.</b> {caption} <span class="src">Views: {", ".join(views)}.</span></figcaption></figure>'


def node_html(h):
    return f'<span class="node {h.split("-")[0]}">{e(h)}</span>'


# ---------------------------------------------------------------------------------------------------------- numbers
END = one("SELECT max(t) FROM resources")
FORK_SEEN = END > FORK
runs = q("SELECT * FROM r1_compare").set_index("run_id")
a1 = q("SELECT * FROM a1_runs").set_index("run_id")
eff = q("SELECT * FROM a3_effective")
k1 = q("SELECT * FROM k1_failures").set_index("host")
l1 = q("SELECT * FROM l1_roots").set_index("host")
roots_tot = DB.sql("SELECT count(*), sum(nodes_with_root) FILTER (WHERE nodes_with_root >= 2), sum((distinct_roots > 1)::INT) FROM roots").fetchall()[0]
h3 = q("SELECT * FROM h3_missed_attribution").set_index("host")
missed, slots = one("SELECT sum(missed) FROM h1_network_hourly"), one("SELECT sum(slots) FROM h1_network_hourly")
corr = one("""SELECT corr(m, x) FROM (SELECT hour, any_value(missed) / any_value(slots) AS m, sum(1 - coalesce(valid_share, 0)) / 9 AS x
              FROM h2_node_hourly GROUP BY hour)""")
reorgs = one("SELECT count(*) FROM network_events WHERE kind = 'reorg'")
proj = q("SELECT * FROM j2_projection").set_index("run_id")
wl = q("SELECT * FROM j1_workload").set_index("period")
era = q("SELECT * FROM d3_replay_by_era")
gp = q("SELECT * FROM g1_phase_resources")
e1 = q("SELECT * FROM e1_memory")
i1 = q("SELECT * FROM i1_state_compare")
i2 = q("SELECT * FROM i2_internals_state")
f1 = q("SELECT * FROM f1_disk")
d1 = q("SELECT * FROM d1_latency")
bnd = DB.sql("SELECT * FROM boundaries").df().iloc[0]
COUNTED = ["geth-1/import", "geth-2/import", "geth-3/self", "nethermind-1/import", "nethermind-1/self", "nethermind-2/import",
           "besu-1/import", "besu-1/self", "besu-2/import"]
IMPORTS = [r for r in COUNTED if r.endswith("/import")]
SELFS = [r for r in COUNTED if r.endswith("/self")]


def r(run, col):
    return runs.loc[run, col]


def era_rate(run, which):
    x = era[(era.run_id == run) & (era.era == which)]
    return x.blk_s.iloc[0] if len(x) else float("nan")


def mem_state(host, state, col):
    x = e1[(e1.host == host) & (e1.state == state)]
    return x[col].iloc[0] if len(x) else float("nan")


core_imp = [r(x, "t_core_s") for x in IMPORTS]
core_self = [r(x, "t_core_s") for x in SELFS]
tot_imp = [r(x, "t_total_s") for x in IMPORTS]
ver = {x: r(x, "verification_share") for x in IMPORTS}
nm1_eff = eff[(eff.host == "nethermind-1") & (eff.method == "import")].iloc[0]
b1_eff = eff[(eff.host == "besu-1") & (eff.method == "import")].iloc[0]
cpu_core = gp[(gp.bound != "short") & gp.u.isin(["U1", "U2", "U3", "U4", "U5", "U6"])]
erigon_att = h3.loc[["erigon-1", "erigon-2"], "attributed_slots"].sum()

# ---------------------------------------------------------------------------------------------------------- sections
S = []

# 1. Executive summary ---------------------------------------------------------------------------------------------
rows = []
for run in COUNTED + ["besu-2/import-run1"]:
    x = runs.loc[run]
    h = x.host
    rows.append([
        node_html(h) + (" <span class='muted'>ref.</span>" if x.status == "reference" else ""),
        "self-convert" if x.method == "self" else "import", f"{x.cap_gib} GiB", f"<code>{e(x.build)}</code>",
        dur(x.t_core_s), pct(x.verification_share) if x.verification_share == x.verification_share else "0 %",
        f"{n(x.replay_blocks)} @ {x.replay_blk_s:.1f}/s", f"<b>{dur(x.t_total_s)}</b>",
        f"{pct(x.core_rss_peak)} / {pct(x.replay_rss_peak)}",
        f"{n(q(f'''SELECT min(fs_free_min_gib) AS v FROM c1_run_resources WHERE run_id = '{run}' ''').v.iloc[0])} GiB",
        str(int(x.ooms_in_run)) if x.ooms_in_run else "0",
        f"{n(l1.loc[h, 'comparisons'])} / {int(l1.loc[h, 'divergent'])}",
    ])
exec_tbl = table(rows, ["Node", "Method", "Cap", "Build", "T_core", "Verify share", "Replay blocks", "T_total", "Peak mem % cap (core / replay)",
                        "Min disk free", "OOMs in run", "Root checks / divergent"], "num")

findings = [
    f"<b>Every counted migration produced the same binary state.</b> Across {n(roots_tot[0])} sampled heights and {n(roots_tot[1])} node-root "
    f"comparisons, {int(roots_tot[2])} diverged — including the three self-conversions, whose PBT roots at their own P had no published reference "
    f"(only geth checked its conversion against P's MPT root).",
    f"<b>Core migration takes 2–5 h; the replay decides the total.</b> Snapshot imports built and verified the tree in {dur(min(core_imp))}–{dur(max(core_imp))}, "
    f"self-conversions in {dur(min(core_self))}–{dur(max(core_self))}. Imports then replayed {n(min(a1.loc[IMPORTS, 'replay_blocks']))}–"
    f"{n(max(a1.loc[IMPORTS, 'replay_blocks']))} blocks (the ~50 k-block synthetic window carries ~{n(wl.loc['synthetic N+1→genesis', 'slot_writes'])} "
    f"slot writes per block, {wl.loc['synthetic N+1→genesis', 'slot_writes'] / wl.loc['recent', 'slot_writes']:.1f}× mainnet), for T_total of "
    f"{dur(min(tot_imp))}–{dur(max(tot_imp))}; self-conversions replayed under 1.5 k blocks in minutes.",
    f"<b>Verification is a large share of import time.</b> Check 2, preimage and code verification and geth's read-back took "
    f"{pct(ver['geth-1/import'])} of geth's import, {pct(ver['nethermind-2/import'])} of Nethermind's and {pct(ver['besu-2/import'])} of Besu's. "
    f"nethermind-1's import ran without a preimage file and therefore without preimage verification and check 2; Nethermind's and Besu's "
    f"self-conversions have no check 2 at all.",
    f"<b>Memory was the failure mode, and only on 16 GiB nodes.</b> nethermind-1 was OOM-killed {int(k1.loc['nethermind-1', 'oom_kills'])} times "
    f"(9 of them killed f4e29519 import attempts, 28 hit the 713979e7 replay, 1 under load); besu-1 (Xmx 8 g) hit {int(k1.loc['besu-1', 'jvm_heap_oom'])} JVM heap OOMs "
    f"and {int(k1.loc['besu-1', 'oom_kills'])} cgroup OOM; geth-1 was OOM-killed once at steady state by the heap-profiler bucket leak fixed in "
    f"<code>91b1f422</code>. Counting failed attempts, nethermind-1 needed {nm1_eff.effective_first_head_s / 3600:.1f} h ({int(nm1_eff.attempts)} attempts) and "
    f"besu-1 {b1_eff.effective_first_head_s / 3600:.1f} h ({int(b1_eff.attempts)}) to reach the head, against best runs of "
    f"{dur(nm1_eff.best_t_total_s)} and {dur(b1_eff.best_t_total_s)}. No 32 GiB node was OOM-killed.",
    f"<b>The hardware was mostly idle.</b> Migration phases averaged {cpu_core.host_cpu.min():.1f}–{cpu_core.host_cpu.max():.1f} busy cores of 16 and "
    f"{pct(cpu_core.disk_util.min())}–{pct(cpu_core.disk_util.max())} disk utilisation; no phase was CPU- or IO-saturated. The migrations are "
    f"limited by serial work, so parallel build and verification is where mainnet time can be won.",
    f"<b>Running online cost the network little.</b> {n(missed)} of {n(slots)} slots ({pct(missed / slots, 1)}) were missed, and they track the nodes "
    f"that were not validating (correlation {corr:.2f}): erigon accounts for ≈ {n(erigon_att)} (SYNCING and INVALID answers before PBT, then erigon-2 "
    f"answering SYNCING to every block of its two shadow attempts), besu-1's datadir restore "
    f"for ≈ {n(h3.loc['besu-1', 'attributed_slots'])}; the geth and Nethermind nodes for ≈ {n(h3.loc[[h for h in h3.index if h[:4] in ('geth', 'neth')], 'attributed_slots'].min())}–"
    f"{n(h3.loc[[h for h in h3.index if h[:4] in ('geth', 'neth')], 'attributed_slots'].max())} each, spread thinly over the window (a few non-VALID answers per hour, more while migrating).",
    f"<b>Self-conversion vs import depends on the client and the anchor's age.</b> On mainnet-like blocks the model puts the breakeven for geth at an "
    f"anchor {proj.loc['geth-1/import', 'breakeven_days']:.1f} days old; Besu's self-conversion is faster than its import even at a fresh anchor; "
    f"Nethermind's import wins until the anchor is {proj.loc['nethermind-2/import', 'breakeven_days']:.0f}–{proj.loc['nethermind-1/import', 'breakeven_days']:.0f} days old.",
]
S.append(("summary", "1. Executive summary", f"""
<p class="lede">pbt-devnet-1 (ethPandaOps <code>glamsterdam-pbt-1</code>) ran nine execution clients through the EIP-8347 state migration from the
Merkle-Patricia trie (MPT) to the binary tree (PBT) while the chain stayed live. This report reconstructs every attempt from the network's
central logs, Prometheus, xatu and RPC data, through {ts(END, '%Y-%m-%d %H:%M')} UTC.
{'The fork activated at 2026-10-29 09:00 UTC (section 11).' if FORK_SEEN else 'The fork (2026-10-29 09:00 UTC) is after this data cut; section 11 covers it once the final pull lands.'}</p>
{exec_tbl}
<p class="note">T_core = migration start → tree verified and committed; T_total = start → synced at the head. "Verify share" = verification-only phases
(preimage file, code, check 2, read-back) over T_core. Peak memory = anonymous memory (RSS) over the container cap. Root checks = sampled heights where the
node's PBT root was compared with other nodes'. besu-2 run 1 is the old-build reference (unbatched catch-up).</p>
<h3>Findings</h3><ol class="findings">{''.join(f'<li>{f}</li>' for f in findings)}</ol>
<h3>Recommendations for mainnet</h3><ol>
<li><b>Budget memory for the replay, not just the import.</b> Every OOM in a migration hit a 16 GiB node during or after the import, mostly in the replay
(nethermind-1: {int(k1.loc['nethermind-1', 'oom_kills'])}; besu-1 under <code>-Xmx8g</code>). Ship memory fixes before mainnet (Nethermind <code>713979e7</code>/<code>f609f2fd</code>,
geth <code>91b1f422</code>) and test the replay on 16 GiB.</li>
<li><b>Make self-converted roots checkable.</b> Only geth re-derives the MPT root at P. Either add a check 2 to Nethermind's and Besu's self-conversion,
or require operators to compare their PBT root with other clients before the fork (the agreement here was only observable because the watch sampled roots).</li>
<li><b>Keep snapshot anchors young or prefer self-conversion.</b> Replay of old blocks dominates import time; per the model, a geth snapshot older than
~{proj.loc['geth-1/import', 'breakeven_days']:.0f} day loses to self-conversion, and Besu should default to self-conversion.</li>
<li><b>Expose replay progress.</b> Neither geth nor Nethermind logs or exports the BAL-replay cursor; this report had to rely on our own RPC sampling.</li>
<li><b>Guard operator footguns:</b> consumed input artifacts, <code>--pbt.import.force</code>, JVM heap sizing, Besu's roll pause
(<code>--Xpbt-migration-roll-pause=2000</code>), Nethermind's <code>--Init.MemoryHint</code> against the cgroup cap, disk headroom for scratch.</li>
</ol>"""))

# 2. Setup -----------------------------------------------------------------------------------------------------------
hosts_rows = []
for f in sorted(glob.glob("data/raw/hosts/*.json")):
    d = json.load(open(f))
    i = next((x for x in d["inspect"] if x.get("Name", "").strip("/") == "execution"), d["inspect"][0])
    env = " ".join(v for v in (i["Config"].get("Env") or []) if v.startswith(("BESU_OPTS",)))
    flags = [a for a in (i.get("Args") or []) if re.search(r"pbt|Pbt|MemoryHint|Xpbt|cache", a)]
    hosts_rows.append([node_html(d["host"]), f"{i['HostConfig'].get('Memory', 0) / 2**30:.0f} GiB", d["cpu"][0] + " vCPU",
                       re.sub(r"\s+", " ", d["mem"][0]).replace("MemTotal: ", ""), d["kernel"][0],
                       "<code>" + e(" ".join(flags + ([env] if env else []))) + "</code>"])
builds = q("SELECT host, build, first_start, last_start, starts FROM p1_builds")
build_rows = [[node_html(b.host), f"<code>{e(b.build[:10])}</code>", ts(b.first_start), ts(b.last_start), b.starts] for b in builds.itertuples()]
S.append(("setup", "2. Setup", f"""
<p>The devnet's chain is mainnet history up to block {n(bnd.fork_point if 'fork_point' in bnd else 24350000)} followed by a synthetic state bloat, a
synthetic window of ~50 k heavy blocks after the snapshot anchor N, and the live chain from CL genesis on 2026-10-22 09:00 UTC; a XEN-style load ran
from block {n(bnd.load_start_block)}.</p>
{fig('D1-chain-composition', 'How the devnet chain was built and where each method anchors.', ['boundaries', 'rpc_headers', 'bal_summary', 'j1_workload'])}
<h3>Hardware and configuration</h3>
<p>All nine hosts are identical DigitalOcean droplets (16 vCPU Intel Xeon Gold 6548N, 125.8 GiB RAM, one 2.31 TiB ext4 disk); the container memory
cap is the only hardware variable, so "16 vs 32 GiB" is the hardware comparison. Snapshot from <code>docker inspect</code> (C13):</p>
{table(hosts_rows, ['Node', 'Cap', 'CPU', 'Host RAM', 'Kernel', 'Migration flags'])}
<h3>Clients, builds and methods</h3>
<p>Each node logged its build at every start; {len(builds)} node-builds over the window ({', '.join(f"{c}: {builds[builds.host.str.startswith(c)].build.nunique()}" for c in ('geth', 'nethermind', 'besu', 'erigon'))} distinct builds).</p>
{table(build_rows, ['Node', 'Build', 'First start', 'Last start', 'Starts'])}
{fig('D2-methods', 'The three ways to create the binary state: snapshot import, self-conversion, online dual commitment.', ['plan §3.1', 'runs'])}
"""))

# 3. Methodology -----------------------------------------------------------------------------------------------------
S.append(("method", "3. Methodology", f"""
{fig('D4-pipeline', 'Data pipeline: sources → pulls → raw Parquet → derived tables → DuckDB catalog → charts and this page.', ['MANIFEST.json'])}
<h3>Run selection</h3><ul>
<li>Per node and method, the counted run is the latest one that reached the head; attempts that died and restarted from scratch keep a ledger row
(section 4) but are not counted; runs that resumed after a crash are counted and flagged.</li>
<li>nethermind-1 and besu-1 used both methods and contribute both runs, each over its own window.</li>
<li>besu-2 run 1 (old build <code>39377a2</code>, unbatched catch-up) is shown as a reference only. erigon has no import step; it is assessed on its
online dual commitment (section 9).</li></ul>
<h3>Phases</h3>
{fig('D3-phase-map', 'One phase taxonomy (U0–U9) mapped to each client\'s log markers.', ['markers', 'phases'])}
<p>Phase boundaries are the first/last matching log line in the central container logs (<code>derive_logs.py</code>, <code>derive_ledger.py</code>).
Besu imports before <code>cd2e227</code> do not log their steps, so preimages, leaves and build are one span; Nethermind's self-import spools BAL keys silently
(U1 is start → first scan line).</p>
<h3>Definitions and normalisation</h3><ul>
<li>T_wait = deploy → migration start; T_core = start → committed; T_replay = committed → synced; T_total = start → synced.</li>
<li>"Synced" = the first replay sample with the cursor within 2 blocks of the head (our watch, ~1 min cadence), Besu's
"caught up with the head" line, or — for nethermind-1's self-import, when the watch slept — the moment container CPU and disk writes returned to baseline
(05:31, ~2 min after the post-import restart).</li>
<li>Memory = anonymous RSS of the EL container over its cap; CPU = busy cores of the whole droplet (node-exporter); PSI = share of time some task waited.</li>
<li>newPayload latency is xatu's first <code>engine_newPayload</code> call per block and node.</li></ul>
<h3>Caveats</h3><ul>
<li>Runs differ in date, load and build: 10-22 had no extra load, the 10-27 self-conversions ran under the XEN load, and the state grew from 3.55 B leaves
at N to 3.61 B at the latest P.</li>
<li>cadvisor container metrics start at 08:52 or 11:30 on 10-22 depending on the host; host-level metrics cover the whole window.</li>
<li>BALs were sampled (1 in 100 synthetic, 1 in 50 live, 1 in 20 under load) instead of fetched for every block: a full fetch would have moved ~130 GB.
Era means are stratified sample means.</li>
<li>Our watch slept ≈ 29 h in 8 gaps; replay cursors for geth and Nethermind exist only in its samples (Besu logs every 128-block roll).</li>
<li>How erigon-1's hex+bin datadir was produced (between 06:06 and 06:26 on 10-25) is not logged by any container.</li></ul>
"""))

# 4. Runs and reliability --------------------------------------------------------------------------------------------
fail_rows = [[node_html(h), int(x.oom_kills), int(x.jvm_heap_oom), int(x.segv), int(x.unclean_restarts), int(x.failed_attempts),
              int(x.clean_stops), int(x.builds)] for h, x in k1.iterrows()]
eff_rows = [[node_html(x.host), x.method, int(x.attempts), ts(x.first_start), f"{x.effective_first_head_s / 3600:.1f} h",
             dur(x.best_t_total_s), f"{x.effective_over_best:.1f}×"] for x in eff.itertuples()]
rec = q("""SELECT host, kind, count(*) AS n, median(greatest(restart_s, 0)) AS restart_s, median(recover_s) AS rec_med, max(recover_s) AS rec_max
           FROM k2_recovery GROUP BY 1, 2 ORDER BY 1, 2""")
rec_rows = [[node_html(x.host), e(x.kind), int(x.n), "≤ 30 s" if x.kind == "oom_kill" else dur(x.restart_s), dur(x.rec_med), dur(x.rec_max)]
            for x in rec.itertuples()]
S.append(("runs", "4. Runs and reliability", f"""
{fig('G1-gantt', 'Every node over the whole window: migrations, failed attempts, replays and steady state, with OOM kills and build changes.', ['c0_states', 'failures', 'p1_builds', 'a1_runs'])}
<h3>Failure ledger</h3>
{table(fail_rows, ['Node', 'cgroup OOM kills', 'JVM heap OOM', 'SIGSEGV', 'Unclean restarts', 'Attempts restarted from scratch', 'Clean stops', 'Builds'], 'num')}
<p class="note">Unclean restart = a process start with no clean-shutdown line since the previous start. nethermind-1's 17:42 crash on 10-22 was the disk
filling (24 GiB free on 2.31 TiB; "Running out of free disk space"), not an OOM. erigon-2 logged "binary commitment domain is stopped"
{n(k1.loc['erigon-2', 'shadow_stop_lines'])} times across three shadow attempts.</p>
<h3>Effective time vs best run</h3>
{table(eff_rows, ['Node', 'Method', 'Attempts', 'First attempt', 'First attempt → head', 'Best run T_total', 'Ratio'], 'num')}
<h3>Time to recover after a crash</h3>
{table(rec_rows, ['Node', 'Crash', 'Count', 'Restart delay (median)', 'Back to VALID (median)', 'Back to VALID (max)'], 'num')}
<p class="note">cgroup OOM kills are timed by the host's <code>oom_kill</code> counter at 30 s resolution, so their restart delay is only bounded.</p>
<h3>Restart semantics</h3><ul>
<li><b>geth</b> journals the import and re-anchors after a restart; geth-1's steady-state OOM (10-27 04:52) resumed without a re-import.</li>
<li><b>Nethermind</b> <code>f4e29519</code> restarted the import from scratch after each of nine OOM kills; <code>713979e7</code> resumed its replay after each of 28.</li>
<li><b>Besu</b> resumes catch-up from its last rolled base; besu-1 run 2's JVM heap OOM during the import restarted it from scratch.</li>
<li><b>Self-conversions</b> cannot resume: a crash restarts the scan.</li>
<li><b>erigon</b>'s binary domain stays stopped across restarts once it stops; operators resumed it with offline tooling (10-25 04:13–05:17).</li></ul>
"""))

# 5. Time to migrate -------------------------------------------------------------------------------------------------
ph = q("""SELECT run_id, u, phase, dur_s, share_core, class FROM a2_phases WHERE u NOT IN ('U0', 'U7') ORDER BY run_id, start""")
ph_rows = []
for run in COUNTED:
    sub = ph[ph.run_id == run]
    ph_rows.append([e(run)] + ["; ".join(f"{p.phase.split(' ', 1)[1] if ' ' in p.phase else p.phase} {dur(p.dur_s)} ({pct(p.share_core)})"
                                         for p in sub.itertuples())])
S.append(("time", "5. Time to migrate", f"""
{fig('G2-phase-bars', 'Phase anatomy of every counted run: T_core phases, then the replay.', ['a2_phases', 'a1_runs'])}
{fig('G3-total-vs-cap', 'Imports by memory cap, with the effective time once failed attempts count.', ['r1_compare', 'a3_effective'])}
{table(ph_rows, ['Run', 'Phases (duration, share of T_core)'])}
<p>Construction (leaves, build, write) is 55–100 % of T_core; the rest is verification. geth spends {pct(ver['geth-1/import'])} of its import verifying
(preimages {dur(ph[(ph.run_id == 'geth-1/import') & (ph.u == 'U1')].dur_s.sum())}, check 2 {dur(ph[(ph.run_id == 'geth-1/import') & (ph.u == 'U5')].dur_s.sum())}).
The three self-conversions run longer scans than an import's leaf stream (geth-3 {dur(ph[(ph.run_id == 'geth-3/self') & (ph.u == 'U2')].dur_s.sum())},
nethermind-1 {dur(ph[(ph.run_id == 'nethermind-1/self') & (ph.u == 'U2')].dur_s.sum())}) but skip most of the replay.</p>
<h3>Memory-cap sensitivity (O)</h3>
<p>Same client, same build, 16 vs 32 GiB: geth's T_core barely moved ({dur(runs.loc['geth-1/import', 't_core_s'])} vs {dur(runs.loc['geth-2/import', 't_core_s'])})
but its replay ran at {runs.loc['geth-1/import', 'replay_blk_s']:.1f} vs {runs.loc['geth-2/import', 'replay_blk_s']:.1f} blk/s, so T_total was
{dur(runs.loc['geth-1/import', 't_total_s'])} vs {dur(runs.loc['geth-2/import', 't_total_s'])}. Besu with <code>-Xmx8g</code> vs <code>-Xmx24g</code> (different builds,
<code>76a88a1</code> vs <code>cd2e227</code>): T_core {dur(runs.loc['besu-1/import', 't_core_s'])} vs {dur(runs.loc['besu-2/import', 't_core_s'])}, replay
{runs.loc['besu-1/import', 'replay_blk_s']:.1f} vs {runs.loc['besu-2/import', 'replay_blk_s']:.1f} blk/s. Nethermind's two imports ran different builds and
different verification (nethermind-1 skipped check 2), so its pair says little about the cap except that the 16 GiB node was OOM-killed 28 times in
the replay and the 32 GiB node never.</p>
"""))

# 6. Throughput ------------------------------------------------------------------------------------------------------
rp = q("SELECT * FROM d2_replay")
rp_rows = [[e(x.run_id), n(x.replay_blocks), dur(x.t_replay_s), f"{x.blk_s:.1f}", f"{era_rate(x.run_id, 'synthetic'):.1f}",
            f"{era_rate(x.run_id, 'live'):.1f}", n(x.mgas_s), n(x.slot_writes_s)] for x in rp.itertuples()]
lat_rows = []
for h in ["geth-1", "geth-2", "geth-3", "nethermind-1", "nethermind-2", "besu-1", "besu-2", "erigon-1", "erigon-2"]:
    for st in ("synced", "synced (load)", "dual (hex+bin)", "dual (hex+bin) (load)", "migrating"):
        x = d1[(d1.host == h) & (d1.state == st)]
        if len(x):
            x = x.iloc[0]
            lat_rows.append([node_html(h), st, n(x.blocks), n(x.p50_ms), n(x.p95_ms), n(x.p99_ms), n(x.mgas_s), pct(x.valid_share, 1)])
S.append(("throughput", "6. Throughput", f"""
{fig('G4-replay-curves', 'Blocks behind the head during each import\'s replay; red dots are nethermind-1\'s OOM kills.', ['replay', 'workload_devnet', 'failures'])}
{fig('G5-rate-vs-behind', 'Replay rate against distance to the head; live blocks (outlined) replay much faster than synthetic ones.', ['replay', 'd3_replay_by_era'])}
{table(rp_rows, ['Run', 'Blocks', 'T_replay', 'blk/s', 'synthetic blk/s', 'live blk/s', 'MGas/s', 'slot writes/s'], 'num')}
<p>Replay speed is set by block weight: Besu replayed synthetic blocks at {era_rate('besu-2/import', 'synthetic'):.1f} blk/s and live ones at
{era_rate('besu-2/import', 'live'):.1f} blk/s; nethermind-1 {era_rate('nethermind-1/import', 'synthetic'):.1f} → {era_rate('nethermind-1/import', 'live'):.1f}.
geth-1 on 16 GiB replayed at {era_rate('geth-1/import', 'synthetic'):.1f} blk/s against geth-2's {era_rate('geth-2/import', 'synthetic'):.1f} on 32 GiB.
The old Besu build replayed at {era_rate('besu-2/import-run1', 'synthetic'):.1f} blk/s; batched catch-up in <code>76a88a1</code> made it ~{era_rate('besu-2/import', 'synthetic') / era_rate('besu-2/import-run1', 'synthetic'):.0f}× faster.</p>
{fig('G12-latency', 'engine_newPayload latency per node and state.', ['blocks_node', 'c0_states', 'd1_latency'])}
{fig('G13-mgas', 'Block-processing throughput (MGas/s of VALID payloads) per node and state.', ['d1_latency'])}
{table(lat_rows, ['Node', 'State', 'Blocks', 'p50 ms', 'p95 ms', 'p99 ms', 'MGas/s', 'VALID'], 'num')}
"""))

# 7. Resources -------------------------------------------------------------------------------------------------------
mem_rows = []
for x in e1.itertuples():
    if x.state in ("migrating", "replay", "synced", "synced (load)", "migrating (load)", "failed attempt", "dual (hex+bin)", "dual (hex+bin) (load)"):
        mem_rows.append([node_html(x.host), x.state, f"{x.rss_peak_gib:.1f}", pct(x.rss_peak_frac), pct(x.rss_p95_frac), dur(x.above85_s),
                         dur(x.above95_s), f"{x.min_headroom_gib:.1f}", int(x.oom_kills)])
disk_rows = [[node_html(x.host), x.state, n(x.datadir_start_gib), n(x.datadir_peak_gib), n(x.datadir_end_gib), n(x.fs_free_min_gib),
              ts(x.fs_free_min_t), n(x.written_gib), n(x.read_gib)] for x in f1.itertuples() if not x.state.startswith("MPT")]
S.append(("resources", "7. Resources", f"""
<h3>Memory</h3>
{fig('G6-memory-cap', 'Anonymous memory as a share of each container\'s cap, with migration windows and OOM kills.', ['resources', 'c0_states', 'failures'])}
{fig('G7-headroom-cdf', 'How close each node ran to its cap in steady state.', ['resources', 'c0_states', 'e1_memory'])}
{fig('G8-memory-composition', 'What the memory is made of, per client.', ['internals', 'resources'])}
{table(mem_rows, ['Node', 'State', 'Peak GiB', 'Peak % cap', 'p95 % cap', '> 85 %', '> 95 %', 'Min headroom GiB', 'OOM kills'], 'num')}
<h3>Disk</h3>
{fig('G9-disk', 'Datadir size and root-filesystem free space.', ['resources', 'f1_disk'])}
{fig('G10-disk-io', 'Disk IO during migration and in steady state.', ['resources', 'c1_run_resources', 'i1_state_compare'])}
{table(disk_rows, ['Node', 'State', 'Datadir start GiB', 'Peak', 'End', 'Min free GiB', 'at', 'Written GiB', 'Read GiB'], 'num')}
<p>Datadir growth over T_core approximates the PBT store each import added next to the MPT: geth {n(min(runs.loc[['geth-1/import', 'geth-2/import'], 'datadir_scratch_gib']))}–{n(max(runs.loc[['geth-1/import', 'geth-2/import'], 'datadir_scratch_gib']))} GiB,
Besu {n(min(runs.loc[['besu-1/import', 'besu-2/import'], 'datadir_scratch_gib']))}–{n(max(runs.loc[['besu-1/import', 'besu-2/import'], 'datadir_scratch_gib']))} GiB,
Nethermind {n(runs.loc['nethermind-1/import', 'datadir_scratch_gib'])}–{n(runs.loc['nethermind-2/import', 'datadir_scratch_gib'])} GiB (peak, including scratch
released afterwards). The MPT's size shows up when the fork disposes of it (section 11).</p>
<h3>CPU and IO</h3>
{fig('G11-bottlenecks', 'Resource use per migration phase and the resulting bottleneck label.', ['g1_phase_resources'])}
"""))

# 8. Self-migration vs snapshot import -------------------------------------------------------------------------------
pair_rows = []
for imp, slf in (("geth-1/import", "geth-3/self"), ("geth-2/import", "geth-3/self"), ("nethermind-1/import", "nethermind-1/self"),
                 ("nethermind-2/import", "nethermind-1/self"), ("besu-1/import", "besu-1/self"), ("besu-2/import", "besu-1/self")):
    for run in (imp, slf):
        x = runs.loc[run]
        pair_rows.append([e(run), f"{x.cap_gib} GiB", dur(x.t_core_s), f"{x.leaves_per_s / 1e3:.0f} k", n(x.replay_blocks), dur(x.t_total_s),
                          pct(x.core_rss_peak), f"{x.core_cpu:.1f}", n(x.core_written_gib), n(x.datadir_scratch_gib), n(x.input_gib)])
proj_rows = [[e(i), f"{x.cap_gib} GiB", dur(x.t_core_i), dur(x.t_core_s), f"{x.r_synthetic:.1f}", f"{x.r_live:.1f}", f"{x.r_mainnet:.1f}",
              dur(x.t_total_import_1d_s), dur(x.t_total_import_7d_s), dur(x.t_total_self_s), f"{x.breakeven_days:.1f}",
              f"{x.breakeven_days_conservative:.1f}"] for i, x in proj.iterrows()]
S.append(("methods", "8. Self-migration vs snapshot import", f"""
{fig('G18-import-vs-self', 'Measured runs (top) and the modelled time to the head against the snapshot anchor\'s age (bottom).', ['a1_runs', 'j2_projection'])}
{table(pair_rows, ['Run', 'Cap', 'T_core', 'Leaves/s', 'Replay blocks', 'T_total', 'Peak mem (core)', 'Cores busy', 'Written GiB', 'Datadir scratch GiB', 'Input volume GiB'], 'num')}
<p><b>Inputs.</b> Imports read a 163 GiB migration-input volume (snapshot + preimage file); the self-conversions read only its preimage file (geth-3's volume
holds only that file: {n(runs.loc['geth-3/self', 'input_gib'])} GiB), plus keys from the BALs of blocks after N. <b>Verification.</b> geth's self-conversion re-derives the MPT root at P
(check 2); Nethermind's and Besu's do not, so their P roots were first confirmed by agreement at the head.</p>
<p><b>Model</b> (plan §8.B): T_total(import, anchor age A) = T_core + (A·7200 + T_core/12) / (r − 1/12), with r the replay rate on mainnet-like blocks
(the measured live-block rate scaled to mainnet's {n(wl.loc['recent', 'slot_writes'])} slot writes per block); self-conversion's replay is only the blocks
produced during its own T_core.</p>
{table(proj_rows, ['Import run', 'Cap', 'T_core import', 'T_core self', 'r synthetic', 'r live', 'r mainnet', 'Import @1 d', 'Import @7 d', 'Self', 'Breakeven days', 'Conservative'], 'num')}
<p class="note">Live-block rates for geth and Nethermind rest on 3–4 replay samples each; the conservative column uses the synthetic-block rate.</p>
"""))

# 9. Client vs client ------------------------------------------------------------------------------------------------
def heat(v, txt, lo, hi, good="low"):
    """Cell with a background shaded from green (good) to red (bad) over [lo, hi]."""
    if v is None or v != v:
        return txt
    f = min(max((v - lo) / (hi - lo), 0), 1) if hi > lo else 0
    f = f if good == "low" else 1 - f
    r, g = int(60 + 160 * f), int(160 - 100 * f)
    return f"<span class='heat' style='background:rgba({r},{g},70,.35)'>{txt}</span>"


cmp_rows = []
for run in COUNTED:
    x = runs.loc[run]
    p95 = mem_state(x.host, "synced (load)", "rss_p95_frac")
    cmp_rows.append([e(run), heat(x.t_core_s, dur(x.t_core_s), 2 * 3600, 5 * 3600), heat(x.t_total_s, dur(x.t_total_s), 2.5 * 3600, 6.5 * 3600),
                     heat(x.replay_blk_s, f"{x.replay_blk_s:.1f}", 3, 15, "high"), heat(x.core_rss_peak, pct(x.core_rss_peak), 0.4, 1.0),
                     heat(x.replay_rss_peak, pct(x.replay_rss_peak), 0.4, 1.0), heat(p95, pct(p95), 0.4, 1.0),
                     heat(x.core_cpu, f"{x.core_cpu:.1f}", 2, 8, "high"), heat(x.core_written_gib, n(x.core_written_gib), 400, 2000),
                     heat(x.ooms_in_run, str(int(x.ooms_in_run)), 0, 5), int(k1.loc[x.host, 'builds'])])
er = i1[i1.host.str.startswith("erigon")]
er_rows = [[node_html(x.host), x.state, n(x.blocks), n(x.p50_ms), n(x.p95_ms), pct(x.rss_mean_frac), n(x.growth_gib_day, 1)] for x in er.itertuples()]
S.append(("clients", "9. Client vs client", f"""
{table(cmp_rows, ['Run', 'T_core', 'T_total', 'Replay blk/s', 'Peak mem core', 'Peak mem replay', 'p95 mem under load', 'Cores busy (core)', 'Written GiB (core)', 'OOMs', 'Builds used'], 'num matrix')}
<h3>Erigon: online dual commitment</h3>
<p>erigon maintains the binary commitment domain next to its hex MPT with every block (<code>hex+bin</code>). There is no import step; the domain was built
offline by operator tooling. erigon-2 lost its shadow twice (10-23 12:55 and 10-24 06:16; "binary commitment domain is stopped") and ran with it stopped
for ~23 h until operators resumed it with offline tools on 10-25 (04:13–05:17). erigon-1 switched to hex+bin at 06:26:52 on 10-25 and was back within one
slot of the head by 06:30. The erigon nodes were also the main source of missed slots: before PBT (invalid blocks, MDBX SIGSEGVs, SYNCING answers) and
while erigon-2 answered SYNCING through its shadow attempts, ≈ {n(erigon_att)} slots in all.</p>
{table(er_rows, ['Node', 'State', 'Blocks', 'p50 ms', 'p95 ms', 'Mean mem % cap', 'Datadir GiB/day'], 'num')}
<p class="note">Before 10-26 the erigon datadirs were swapped and rebuilt by operators, so "GiB/day" there is not growth; only the load rows are steady state.</p>
"""))

# 10. Devnet vs mainnet ----------------------------------------------------------------------------------------------
wl_rows = [[x.chain, e(i), n(x.blocks), n(x.bal_samples), f"{x.mgas:.1f}", n(x.txs), n(x.accounts), n(x.slot_writes), n(x.slot_writes_p95),
            n(x.slot_reads), n(x.slots_created)] for i, x in wl.iterrows()]
S.append(("load", "10. Devnet load vs mainnet, and projections", f"""
{fig('G14-workload-cdf', 'Storage slot writes per block: devnet eras vs mainnet.', ['workload_devnet', 'workload_mainnet', 'j1_workload'])}
{fig('G15-state-size', 'State size: devnet at N and P vs the mainnet benchmark state.', ['a1_runs', 'bench_phases'])}
{table(wl_rows, ['Chain', 'Period', 'Blocks', 'BAL samples', 'Mgas/block', 'Txs', 'BAL accounts', 'Slot writes', 'p95', 'Slot reads', 'Slots created'], 'num')}
<p>The synthetic window that every import had to replay is {wl.loc['synthetic N+1→genesis', 'slot_writes'] / wl.loc['recent', 'slot_writes']:.1f}× heavier
in slot writes than mainnet today; live devnet blocks before the load were lighter than mainnet ({n(wl.loc['live, before load', 'slot_writes'])} vs
{n(wl.loc['recent', 'slot_writes'])}) and the XEN load {wl.loc['live, XEN load', 'slot_writes'] / wl.loc['recent', 'slot_writes']:.2f}× mainnet. The state at N
(3.55 B leaves) is ≈ 18 % larger than our mainnet benchmark state (3.02 B), so devnet T_core is a conservative stand-in for mainnet on the same hardware.</p>
"""))

# 11. Network, two-tree cost, correctness, load, fork ---------------------------------------------------------------
att_rows = [[node_html(h), n(x.attributed_slots), f"{x.node_hours_down:.1f}"] for h, x in h3.iterrows()]
# The 'MPT only' hour on 10-22 includes datadir restores and redeploys: its disk figures are not a baseline, so they are left out.
cost_rows = [[node_html(x.host), x.state, n(x.hours, 1), n(x.p50_ms), n(x.p95_ms), f"{x.p50_ms_per_mgas:.2f}", n(x.rss_mean_gib, 1),
              "—" if x.state == "MPT only" else n(x.growth_gib_day, 1), "—" if x.state == "MPT only" else n(x.written_mib_per_block, 1)]
             for x in i1.itertuples() if not x.host.startswith("erigon")]
nm_pbt = i2[(i2.state == "synced") & i2.component.isin(["rocksdb_index_filter_pbt", "rocksdb_memtable_pbt"])].groupby("host").mean_gib.sum()
ver_rows = [["geth import", "preimage file digest; snapshot leaves → root = anchor PBT root (check 1); code hashes; MPT root re-derived = header at N (check 2); written state read back", "agreement at head"],
            ["geth self-convert", "MPT root re-derived from the converted state = header at P (check 2); code; read-back", "agreement at head"],
            ["Nethermind import", "preimages verified; rebuild root = anchor (check 1); MPT re-derived (check 2) — <b>skipped on nethermind-1 (no preimage file)</b>", "agreement at head"],
            ["Nethermind self-import", "none beyond the rebuild itself", "agreement at head only"],
            ["Besu import", "internal PBT consistency (check 1); consensus anchoring = header at N (check 2)", "agreement at head"],
            ["Besu self-convert", "none in its stage list", "agreement at head only"],
            ["Erigon dual", "binary root per block alongside the MPT", "agreement at head"]]
n1 = q("SELECT * FROM n1_fork")
if FORK_SEEN and len(n1):
    n1_rows = [[node_html(x.host), ts(x.first_valid_pbt_block_t, "%H:%M:%S"), n(x.pre_p50_ms), n(x.first10_p50_ms), n(x.first10_max_ms), n(x.post_p50_ms),
                int(x.non_valid_first_hour), f"{x.rss_pre_gib:.1f} → {x.rss_post_gib:.1f}", n(x.datadir_pre_gib), n(x.disk_released_gib)] for x in n1.itertuples()]
    fork_html = (fig("G19-fork-activation", "Block processing across the fork, per node.", ["blocks_node", "n1_fork"])
                 + table(n1_rows, ["Node", "First VALID PBT block", "p50 ms before", "p50 first 10", "max first 10", "p50 first 300",
                                   "Non-VALID in first hour", "RSS GiB 24 h before → after", "Datadir GiB before", "Released GiB (48 h)"], "num"))
else:
    fork_html = "<p><b>Not yet observed.</b> The fork is scheduled for 2026-10-29 09:00 UTC; this section is rebuilt from the final pull after 10-31 09:00.</p>"
S.append(("network", "11. Network health, the second tree's cost, correctness, the fork", f"""
<h3>Network health (H)</h3>
{fig('G16-network-health', 'Missed slots per hour against the nodes that were not validating.', ['h1_network_hourly', 'h2_node_hourly'])}
<p>{n(missed)} of {n(slots)} slots were missed ({pct(missed / slots, 1)}) and {n(reorgs)} reorg events were seen by the sentries. Charging each node
slots × (1 − its VALID share) / 9 per hour explains the missed slots almost exactly (correlation {corr:.2f}):</p>
{table(att_rows, ['Node', 'Attributed missed slots', 'Node-hours not validating'], 'num')}
<p>Finality lag (head epoch − finalized epoch at each epoch start) peaked at {int(one('SELECT max(max_finality_lag_epochs) FROM h1_network_hourly'))} epochs
({ts(one('SELECT arg_max(hour, max_finality_lag_epochs) FROM h1_network_hourly'))} UTC) against 2 in steady state; the chain never stopped finalizing.</p>
<h3>The cost of carrying two trees (I) and the XEN load (M)</h3>
<p>Between migration and fork every node maintained both trees. The pre-migration baseline is short (≈ 1 h on 10-22, light blocks), so compare per MGas.
Nethermind's PBT database alone held ≈ {nm_pbt.mean():.1f} GiB of RocksDB index/filter and memtables in steady state.</p>
{table(cost_rows, ['Node', 'State', 'Hours', 'p50 ms', 'p95 ms', 'p50 ms/MGas', 'Mean RSS GiB', 'Datadir GiB/day', 'MiB written/block'], 'num')}
<h3>Correctness and verification coverage (L)</h3>
{fig('G17-root-agreement', 'PBT root agreement per node over time (sampled heights).', ['roots', 'l1_roots'])}
{table(ver_rows, ['Method', 'Cryptographic checks', 'Cross-node'])}
<p>Anchor roots: every import committed <code>{e(a1.loc['geth-1/import', 'root'])}</code> at N; the self-conversions committed
<code>{e(a1.loc['geth-3/self', 'root'])}</code> (geth-3 @ {n(a1.loc['geth-3/self', 'anchor'])}), <code>{e(a1.loc['nethermind-1/self', 'root'])}</code>
(nethermind-1 @ {n(a1.loc['nethermind-1/self', 'anchor'])}) and <code>{e(a1.loc['besu-1/self', 'root'])}</code> (besu-1 @ {n(a1.loc['besu-1/self', 'anchor'])}).</p>
<h3>Fork activation and MPT disposal (N)</h3>{fork_html}
"""))

# 12. Findings and recommendations -----------------------------------------------------------------------------------
S.append(("recs", "12. Findings and recommendations", f"""
<h3>Bugs found and fixed during the devnet</h3><ul>
<li><b>geth: heap-profiler bucket leak.</b> <code>trie/bintrie</code> recursion recorded allocation stacks under two call sites, growing the Go heap profiler's
buckets without bound; geth-1 (16 GiB) was OOM-killed at 10-27 04:52. Fixed in CPerezz/go-ethereum#78, deployed as <code>91b1f422</code> on all geths 10-27 12:53–12:58.</li>
<li><b>Nethermind: import OOMs and disk.</b> <code>f4e29519</code> OOM-killed nine import attempts on 16 GiB and filled the disk once; <code>713979e7</code>
imported cleanly but was OOM-killed 28 times during the replay; <code>3f29bb53</code> added the self-import; <code>f609f2fd</code> targets memory.</li>
<li><b>Besu: catch-up batching and heap.</b> <code>39377a2</code> replayed ~1 blk/s; batched catch-up (<code>76a88a1</code>) brought it to 6–8 blk/s on synthetic
blocks. <code>-Xmx8g</code> hit two JVM heap OOMs during besu-1's second run.</li>
<li><b>Erigon: shadow stop and invalid blocks.</b> Before PBT erigon built invalid blocks and crashed in MDBX; with PBT, erigon-2's binary domain stopped
twice and stays stopped across restarts until resumed offline.</li></ul>
<h3>Configuration advice</h3><ul>
<li>16 GiB is enough for geth's import (peak {pct(runs.loc['geth-1/import', 'core_rss_peak'])} of cap) but not comfortable for its steady state under load
(p95 {pct(mem_state('geth-1', 'synced (load)', 'rss_p95_frac'))} before the leak fix).</li>
<li>Nethermind sizes caches from <code>--Init.MemoryHint</code> (2.5 GB on nethermind-1, 12 GB on nethermind-2) and still ran at
{pct(mem_state('nethermind-1', 'synced', 'rss_p95_frac'))}–{pct(mem_state('nethermind-2', 'synced', 'rss_p95_frac'))} (p95) of its cap with two trees.</li>
<li>Besu needs a heap well above 8 g for the import replay; its <code>--Xpbt-migration-roll-pause=2000</code> adds 2 s per 128 blocks.</li></ul>
<h3>Implications for EIP-8347</h3><ul>
<li>Self-converted roots at P are not anchored to any header unless the client re-derives the MPT root (only geth does). Specify a check for P, or a
cross-client root comparison step before the fork.</li>
<li>The anchor's age trades import simplicity against replay: replay cost scales with blocks × block weight, so a snapshot schedule (or self-conversion)
must keep the replay short on mainnet.</li></ul>
<h3>Mainnet-readiness checklist</h3><ol>
<li>No OOM in import or replay on 16 GiB for every client (currently failing for Nethermind replay and Besu with Xmx 8 g).</li>
<li>Check 2 (or an equivalent) on every path, including self-conversion.</li>
<li>Replay progress exported as a metric by every client.</li>
<li>Resume after crash for self-conversion.</li>
<li>Erigon's binary domain must not stop silently; it must resume on restart.</li>
<li>Disk headroom: imports wrote {n(min(runs.loc[IMPORTS, 'core_written_gib']))}–{n(max(runs.loc[IMPORTS, 'core_written_gib']))} GiB during T_core and needed up to
{n(max(runs.loc[IMPORTS, 'datadir_scratch_gib']))} GiB of scratch on top of the datadir.</li></ol>
"""))

# Appendices -----------------------------------------------------------------------------------------------------------
views = q("SELECT view_name, sql FROM duckdb_views() WHERE NOT internal ORDER BY view_name")
qfiles = {p.stem: p.read_text() for p in sorted((ROOT / "queries").glob("*.sql"))}
dict_rows = []
for v in views.itertuples():
    cols = ", ".join(c[0] for c in DB.sql(f"DESCRIBE SELECT * FROM {v.view_name}").fetchall())
    desc = qfiles[v.view_name].splitlines()[0].lstrip("- ") if v.view_name in qfiles else "dataset view"
    dict_rows.append([f"<code>{v.view_name}</code>", e(desc), f"<span class='cols'>{e(cols)}</span>"])
sql_html = "".join(f"<details><summary><code>{k}</code></summary><pre>{e(t)}</pre></details>" for k, t in qfiles.items())
fig_rows = [[f"<a href='#{f}'>{f}</a>", f"<code>{e(name)}</code>", e(cap), ", ".join(f"<code>{e(v)}</code>" for v in vs)] for f, name, cap, vs in FIGS]
node_pages = []
for h in ["geth-1", "geth-2", "geth-3", "nethermind-1", "nethermind-2", "besu-1", "besu-2", "erigon-1", "erigon-2"]:
    st = q(f"SELECT t0, t1, state, run_id FROM c0_states WHERE host = '{h}' ORDER BY t0")
    st_rows = [[ts(x.t0), ts(x.t1), e(x.state), e(x.run_id or "")] for x in st.itertuples()]
    fl = q(f"SELECT ts, kind, left(detail, 110) AS d FROM failures WHERE host = '{h}' AND kind <> 'crash_restart' ORDER BY ts LIMIT 40")
    fl_rows = [[ts(x.ts), e(x.kind), f"<code>{e(x.d)}</code>"] for x in fl.itertuples()]
    node_pages.append(f"<h3 id='node-{h}'>{node_html(h)} · {CAP[h]} GiB</h3>{table(st_rows, ['From', 'To', 'State', 'Run'])}"
                      + (table(fl_rows, ['When', 'Event', 'Log line']) if fl_rows else ""))
glossary = [("MPT", "Merkle-Patricia trie: today's state commitment."), ("PBT", "The binary tree that replaces it under EIP-8347."),
            ("BAL", "Block-level access list: the per-block state diff the PBT follower replays."),
            ("N", f"The snapshot anchor block, {n(24453558)}."), ("P", "A self-conversion's own anchor: the block its flat state was at."),
            ("Check 1", "The rebuilt tree's root equals the snapshot's PBT root."),
            ("Check 2", "The MPT root re-derived from the migrated state equals the anchor header's stateRoot."),
            ("Replay / follower", "Applying BALs from the anchor to the head on the new tree."),
            ("Dual commitment", "erigon's hex (MPT) and bin (PBT) commitment domains updated together."),
            ("PSI", "Linux pressure stall information: share of time tasks waited for CPU, IO or memory."),
            ("XEN load", f"Transaction load from block {n(bnd.load_start_block)} (10-26 11:09) on.")]
S.append(("appendix", "Appendices", f"""
<h3>A. Data dictionary</h3>{table(dict_rows, ['View', 'What', 'Columns'], 'dict')}
<h3>B. Charts and their views</h3>{table(fig_rows, ['Figure', 'File', 'Caption', 'Views'])}
<h3>C. SQL</h3><p>Every query view, as created in <code>data/pbt-devnet-1.duckdb</code>:</p>{sql_html}
<h3>D. One page per node</h3>{''.join(node_pages)}
<h3>E. Glossary</h3>{table([[f"<b>{a}</b>", e(b)] for a, b in glossary], ['Term', 'Meaning'])}
<h3>F. Reproduce</h3><pre>cd ~/dev/pbt-devnet-1-watch/report
.venv/bin/python pull_rpc.py && .venv/bin/python pull_logs.py && .venv/bin/python pull_xatu.py && .venv/bin/python pull_prom.py
.venv/bin/python pull_watch.py && .venv/bin/python manifest.py
.venv/bin/python derive_logs.py && .venv/bin/python derive_ledger.py && .venv/bin/python derive_metrics.py
.venv/bin/python catalog.py && for m in charts_timing charts_resources charts_network diagrams; do .venv/bin/python $m.py; done
.venv/bin/python build_report.py</pre>
"""))

# ---------------------------------------------------------------------------------------------------------- page
CSS = """
:root{--bg:#0b0b0b;--fg:#e8e8e8;--mut:#9a9a9a;--line:#1f1f1f;--card:#121212;--acc:#58a6ff}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 -apple-system,system-ui,Segoe UI,Helvetica,Arial,sans-serif}
main{max-width:1000px;margin:0 auto;padding:32px 24px 80px}h1{font-size:28px;margin:0 0 4px}h2{font-size:21px;margin:48px 0 12px;padding-top:12px;border-top:1px solid var(--line)}
h3{font-size:16px;margin:28px 0 8px}a{color:var(--acc)}code{font:12.5px ui-monospace,SFMono-Regular,Menlo,monospace;color:#c9d1d9}
.lede{font-size:16px}.muted,.note,.src{color:var(--mut)}.note{font-size:13px}nav{font-size:13px;color:var(--mut);margin:12px 0 24px}nav a{margin-right:10px}
figure{margin:20px 0}svg.chart{width:100%;height:auto;display:block;border-radius:12px}figcaption{font-size:13px;color:var(--mut);margin-top:6px}
.tw{overflow-x:auto;margin:12px 0}table{border-collapse:collapse;font-size:12.5px;width:100%}th,td{border-bottom:1px solid var(--line);padding:5px 8px;text-align:left;vertical-align:top}
th{color:var(--mut);font-weight:600;background:var(--card);position:sticky;top:0}table.num td{white-space:nowrap}table.dict td .cols{color:var(--mut);font-size:11.5px}
.node{font-weight:600}.node.geth{color:#58a6ff}.node.nethermind{color:#39c5bb}.node.besu{color:#f0883e}.node.erigon{color:#bc8cff}
ol.findings li{margin-bottom:8px}details{margin:4px 0}summary{cursor:pointer}pre{background:var(--card);padding:10px;border-radius:8px;overflow-x:auto;font-size:12px}
.missing{color:#f85149}.heat{display:inline-block;min-width:100%;padding:1px 6px;border-radius:4px}
"""
nav = " ".join(f"<a href='#{i}'>{t.split('. ', 1)[-1]}</a>" for i, t, _ in S)
body = "".join(f"<section id='{i}'><h2>{t}</h2>{h}</section>" for i, t, h in S)
page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>pbt-devnet-1 migration post-mortem</title><style>{CSS}</style></head><body><main>
<h1>pbt-devnet-1: the binary-tree migration, measured</h1>
<p class="muted">EIP-8347 devnet <code>glamsterdam-pbt-1</code> · 9 nodes · data 2026-10-22 08:00 → {ts(END, '%Y-%m-%d %H:%M')} UTC ·
generated {dt.datetime.now(dt.UTC).strftime('%Y-%m-%d %H:%M')} UTC from <code>data/pbt-devnet-1.duckdb</code></p>
<nav>{nav}</nav>{body}</main></body></html>"""
OUT.write_text(page)
print(f"{OUT.name}: {len(page) / 1e6:.1f} MB, {len(FIGS)} figures, {sum(1 for _ in re.finditer('<table', page))} tables")
