"""Local, read-only report analysis. All SQL runs in an in-memory UTC catalog.

The source archive is never rewritten. The connected-chain and mainnet-window
selection reproduce the reviewed website, but successful latency uses the first
VALID response per node/hash even when an earlier response was SYNCING. Status
counts use the first response of any status per node/hash. Percentiles are of
individual responses, never ten-minute means; throughput is sum(gas)/sum(time).

Resource summaries use the original 30-second samples. Physical vda byte rates
are integrated only over positive consecutive grid intervals <=60 seconds, with
no extrapolation across outages. Time series retain an explicit ten-minute grid
and NULLs. Datadir baseline is the latest non-null measurement strictly before
conversion start, at most two hours old; peaks cover start through caught-up time,
so they include replay, unlike the archive's build-window scratch-space metric.
"""
from __future__ import annotations

import datetime as dt
import json
import math
from pathlib import Path

import duckdb

REPORT = Path(__file__).resolve().parent
ROOT = REPORT.parent
FORK = "2026-10-29 09:00:00+00"
CHAIN_START = "2026-10-22 09:00:00+00"
SOURCE_REVISION = "a30fae98aa266c5bf20d5057956427aaced4b3e9"
GIB = 2**30


def _json_value(value):
    if isinstance(value, dt.datetime):
        return value.astimezone(dt.timezone.utc).isoformat().replace("+00:00", "Z")
    if isinstance(value, (dt.date, dt.time)):
        return value.isoformat()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, (list, tuple)):
        return [_json_value(x) for x in value]
    if isinstance(value, dict):
        return {str(k): _json_value(v) for k, v in value.items()}
    return value


def _records(con, sql):
    cursor = con.execute(sql)
    names = [x[0] for x in cursor.description]
    return [{k: _json_value(v) for k, v in zip(names, row)} for row in cursor.fetchall()]


def _path_sql(path):
    return str(path).replace("'", "''")


def connect(root: Path = ROOT):
    """Open archive inputs by absolute path; no cwd or generated catalog needed."""
    con = duckdb.connect(":memory:")
    con.execute("SET TimeZone='UTC'")
    # Single-threaded reductions keep the numerical digest byte-stable.
    con.execute("SET threads=1")
    for path in sorted((root / "data/derived").glob("*.parquet")):
        con.execute(f"CREATE VIEW {path.stem} AS SELECT * FROM read_parquet('{_path_sql(path)}')")
    for name, rel in {
        "watch_samples": "data/raw/watch/watch_samples.parquet",
        "rpc_headers": "data/raw/rpc/headers.parquet",
        "bal_summary": "data/raw/rpc/bal_summary.parquet",
        "raw_np": "data/raw/xatu/execution_engine_new_payload/*.parquet",
    }.items():
        con.execute(f"CREATE VIEW {name} AS SELECT * FROM read_parquet('{_path_sql(root / rel)}')")
    con.execute(f"CREATE VIEW boundaries AS SELECT * FROM read_json('{_path_sql(root / 'data/raw/rpc/boundaries.json')}')")
    # Reuse only the curated interval ledger and documented phase classification.
    for name in ("a1_runs", "a2_phases", "c0_states"):
        sql = (root / f"queries/{name}.sql").read_text().strip().rstrip(";")
        con.execute(f"CREATE VIEW {name} AS {sql}")
    return con


def _prepare_chain(con):
    # The parent walk is performed in Python to avoid 54k recursive SQL joins.
    # These are exactly the website tip ordering and parent-height constraints.
    graph = con.execute("""SELECT block_hash AS hash, min(parent_hash) AS parent,
        CAST(block_number AS BIGINT) AS number,count(DISTINCT meta_client_name) AS nodes
        FROM raw_np WHERE status='VALID' GROUP BY block_hash,block_number
        ORDER BY number DESC,nodes DESC,hash""").fetchall()
    by_hash = {r[0]: r for r in graph}
    current, chain = graph[0], []
    while current is not None:
        chain.append(current)
        parent = by_hash.get(current[1])
        current = parent if parent is not None and parent[2] == current[2] - 1 else None
    assert len(chain) == chain[0][2] - chain[-1][2] + 1
    con.execute("CREATE TABLE selected_chain(hash VARCHAR,parent VARCHAR,number BIGINT,nodes BIGINT)")
    con.executemany("INSERT INTO selected_chain VALUES (?,?,?,?)", chain)
    assert con.execute("""SELECT count(*) FROM (SELECT block_hash FROM raw_np
        JOIN selected_chain ON block_hash=hash WHERE status='VALID'
        GROUP BY block_hash HAVING count(DISTINCT parent_hash)>1
        OR count(DISTINCT gas_used)>1 OR count(DISTINCT tx_count)>1)""").fetchone()[0] == 0
    con.execute("""CREATE TABLE selected_payloads AS SELECT c.number,c.hash,
        CAST(n.gas_used AS BIGINT) AS gas_used,CAST(n.gas_limit AS BIGINT) AS gas_limit,
        CAST(n.tx_count AS INT) AS txs,n.requested_date_time AS t
        FROM selected_chain c JOIN raw_np n ON n.block_hash=c.hash WHERE status='VALID'
        QUALIFY row_number() OVER(PARTITION BY c.hash ORDER BY n.requested_date_time,
            n.event_date_time,n.meta_client_name,n.gas_used,n.tx_count)=1""")
    for name, where in (("first_responses", ""), ("valid_responses", "WHERE status='VALID'")):
        con.execute(f"""CREATE TABLE {name} AS SELECT
            split_part(meta_client_name,'lighthouse-',2) AS host,
            CAST(block_number AS BIGINT) AS block,block_hash AS hash,
            requested_date_time AS t,CAST(duration_ms AS DOUBLE) AS np_ms,status,
            CAST(gas_used AS BIGINT) AS gas_used,CAST(tx_count AS INT) AS txs,
            meta_execution_version AS build
            FROM raw_np JOIN selected_chain ON block_hash=hash {where}
            QUALIFY row_number() OVER(PARTITION BY meta_client_name,block_hash
                ORDER BY requested_date_time,event_date_time,status,duration_ms)=1""")
    con.execute("""CREATE TABLE report_workload AS
        SELECT w.* REPLACE(p.gas_used AS gas_used,p.gas_limit AS gas_limit,p.txs AS txs,p.t AS t)
        FROM workload_devnet w JOIN selected_payloads p USING(number)
        UNION ALL SELECT * FROM workload_devnet WHERE number < (SELECT min(number) FROM selected_chain)""")
    con.execute("""CREATE TABLE report_mainnet AS SELECT DISTINCT * FROM workload_mainnet
        WHERE "window" <> 'recent' OR block_number >
            (SELECT max(block_number)-50400 FROM workload_mainnet WHERE "window"='recent')""")
    assert con.execute("SELECT count(*),count(DISTINCT block_number) FROM report_mainnet WHERE \"window\"='recent'").fetchone() == (50400, 50400)


def _prepare_intervals(con):
    # Split at activation, first-hour recovery boundary, and every logged build
    # change. Later response latency is also grouped by the response's own build.
    con.execute(f"""CREATE TABLE report_intervals AS WITH base AS (
        SELECT *,replace(state,' (load)','') AS clean_state,
            CASE WHEN state LIKE '%(load)' THEN 'XEN load' ELSE 'Before XEN' END AS workload
        FROM c0_states), cuts AS (
        SELECT host,t0 AS cut FROM base UNION SELECT host,t1 FROM base
        UNION SELECT DISTINCT host,TIMESTAMPTZ '{FORK}' FROM base
        UNION SELECT DISTINCT host,TIMESTAMPTZ '{FORK}'+INTERVAL 1 HOUR FROM base
        UNION SELECT host,ts FROM lifecycle WHERE kind='start' AND build IS NOT NULL), spans AS (
        SELECT host,cut AS t0,lead(cut) OVER(PARTITION BY host ORDER BY cut) AS t1 FROM cuts)
        SELECT b.host,s.t0,s.t1,b.run_id,b.workload,b.state,
            CASE WHEN s.t0>=TIMESTAMPTZ '{FORK}'+INTERVAL 1 HOUR THEN 'Post-fork / recovery'
                 WHEN s.t0>=TIMESTAMPTZ '{FORK}' THEN 'Activation (first hour)'
                 WHEN clean_state LIKE 'MPT only%' THEN 'MPT only'
                 WHEN clean_state='migrating' THEN 'Build'
                 WHEN clean_state='failed attempt' THEN 'Failed attempt'
                 WHEN clean_state='replay' THEN 'BAL replay'
                 WHEN clean_state IN ('synced','dual (hex+bin)') THEN 'Dual tree'
                 WHEN clean_state='dual attempt' THEN 'Erigon attempt'
                 ELSE 'Shadow stopped' END AS phase,
            (SELECT build FROM lifecycle l WHERE l.host=b.host AND l.kind='start'
                AND l.build IS NOT NULL AND l.ts<=s.t0 ORDER BY l.ts DESC LIMIT 1) AS build
        FROM spans s JOIN base b ON s.host=b.host AND s.t0>=b.t0 AND s.t0<b.t1
        WHERE s.t1>s.t0 ORDER BY b.host,s.t0""")
    con.execute("""CREATE TABLE observations AS SELECT 'status' AS observation,* FROM first_responses
        UNION ALL SELECT 'valid',* FROM valid_responses""")
    con.execute("""CREATE TABLE tagged_observations AS SELECT b.*,s.phase,s.workload,s.run_id
        FROM observations b JOIN report_intervals s ON b.host=s.host AND b.t>=s.t0 AND b.t<s.t1""")
    con.execute("""CREATE TABLE resource_grid AS SELECT *,
        ts-lag(ts) OVER w AS sample_dt,
        (ts-lag(ts) OVER w BETWEEN 1 AND 60 AND lag(disk_read_bps) OVER w IS NOT NULL
            AND lag(disk_write_bps) OVER w IS NOT NULL) AS io_valid_interval
        FROM resources WINDOW w AS(PARTITION BY host ORDER BY ts)""")


def _latency(con):
    return _records(con, """WITH expanded AS (
        SELECT *,'all' AS subset FROM tagged_observations
        UNION ALL SELECT *,'large' AS subset FROM tagged_observations WHERE gas_used>=50000000)
        SELECT host,phase,workload,build,subset,
            count(*) FILTER(WHERE observation='valid' AND np_ms>=0) AS n,
            count(*) FILTER(WHERE observation='status') AS n_total,
            count(*) FILTER(WHERE observation='status' AND status='VALID') AS n_first_valid,
            count(*) FILTER(WHERE observation='status' AND status='SYNCING') AS n_syncing,
            count(*) FILTER(WHERE observation='status' AND status='ACCEPTED') AS n_accepted,
            count(*) FILTER(WHERE observation='status' AND status='INVALID') AS n_invalid,
            count(*) FILTER(WHERE observation='status' AND status='ERROR') AS n_error,
            count(*) FILTER(WHERE observation='status' AND status NOT IN ('VALID','SYNCING','ACCEPTED','INVALID','ERROR')) AS n_other,
            quantile_cont(np_ms,.5) FILTER(WHERE observation='valid' AND np_ms>=0) AS median_ms,
            quantile_cont(np_ms,.95) FILTER(WHERE observation='valid' AND np_ms>=0) AS p95_ms,
            quantile_cont(np_ms,.99) FILTER(WHERE observation='valid' AND np_ms>=0) AS p99_ms,
            sum(gas_used) FILTER(WHERE observation='valid' AND np_ms>=0)/1e6 /
                nullif(sum(np_ms) FILTER(WHERE observation='valid' AND np_ms>=0)/1000,0) AS mgas_per_s,
            avg(gas_used) FILTER(WHERE observation='valid' AND np_ms>=0)/1e6 AS mgas_mean,
            min(t) AS first_t,max(t) AS last_t
        FROM expanded GROUP BY host,phase,workload,build,subset ORDER BY host,first_t,build,subset""")


def _migration_latency(con):
    """Pool individual VALID responses over all observed pre-fork migration stages.

    Combine preparation, replay and caught-up dual-tree operation per node,
    across builds and workloads. Exclude the MPT-only baseline, failed-attempt
    and shadow-stopped intervals, activation and post-fork recovery. Erigon
    contributes its documented dual-tree intervals, not unknown preparation.
    These are node-level medians, not averages of phase medians.
    """
    return _records(con, f"""WITH selected AS (
        SELECT * FROM tagged_observations WHERE observation='valid' AND np_ms>=0
            AND phase IN ('Build','BAL replay','Dual tree')
            AND t<TIMESTAMPTZ '{FORK}'), expanded AS (
        SELECT *,'all' AS subset FROM selected
        UNION ALL SELECT *,'large' AS subset FROM selected WHERE gas_used>=50000000)
        SELECT host,subset,count(*) AS n,median(np_ms) AS median_ms,
            quantile_cont(np_ms,.95) AS p95_ms,quantile_cont(np_ms,.99) AS p99_ms,
            min(t) AS first_t,max(t) AS last_t
        FROM expanded GROUP BY host,subset ORDER BY host,subset""")


def _resource_stats(con):
    # Exact run-phase windows plus workload/build/fork-separated state windows.
    con.execute("""CREATE TABLE resource_windows AS
        SELECT run_id,host,client,phase AS phase, class,start AS t0,"end" AS t1,'ledger' AS scope,
            NULL::VARCHAR AS workload,NULL::VARCHAR AS build
        FROM a2_phases WHERE u<>'U0' AND status='valid'
        UNION ALL SELECT run_id,host,split_part(host,'-',1),phase,phase,t0,t1,'state',workload,build
        FROM report_intervals""")
    rows = _records(con, f"""SELECT w.host,w.client,w.run_id,w.phase,w.class,w.scope,w.workload,w.build,
        min(w.t0) AS start,max(w.t1) AS "end",
        count(r.ts) AS samples,count(r.cpu_cores) AS cpu_samples,count(r.mem_rss) AS memory_samples,
        count(r.datadir) AS disk_samples,
        avg(r.cpu_cores) AS cpu_mean,quantile_cont(r.cpu_cores,.95) AS cpu_p95,
        avg(r.host_cpu_busy) AS host_cpu_mean,quantile_cont(r.host_cpu_busy,.95) AS host_cpu_p95,
        quantile_cont(r.mem_rss,.95)/{GIB} AS rss_p95_gib,max(r.mem_rss)/{GIB} AS rss_peak_gib,
        quantile_cont(r.mem_ws,.95)/{GIB} AS ws_p95_gib,max(r.mem_ws)/{GIB} AS ws_peak_gib,
        max(r.mem_cache)/{GIB} AS cache_peak_gib,
        quantile_cont(r.mem_usage,.95)/{GIB} AS usage_p95_gib,max(r.mem_usage)/{GIB} AS usage_peak_gib,
        max(r.mem_usage/nullif(r.mem_limit,0)) AS usage_cap_peak,
        min(r.host_mem_avail)/{GIB} AS host_available_min_gib,
        avg(r.psi_cpu) AS cpu_pressure_mean,avg(r.psi_io_wait) AS io_pressure_mean,
        avg(r.psi_mem_stall) AS memory_pressure_mean,
        max(r.datadir)/{GIB} AS datadir_peak_gib,min(r.fs_free)/{GIB} AS free_min_gib,
        avg(r.disk_read_bps)/1048576 AS read_mib_s_mean,
        avg(r.disk_write_bps)/1048576 AS write_mib_s_mean,
        avg(r.disk_read_iops+r.disk_write_iops) AS iops_mean,
        quantile_cont(r.disk_read_iops+r.disk_write_iops,.95) AS iops_p95,
        sum(r.disk_read_bps*least(r.sample_dt,r.ts-epoch(w.t0)))
            FILTER(WHERE r.io_valid_interval)/{GIB} AS physical_read_gib,
        sum(r.disk_write_bps*least(r.sample_dt,r.ts-epoch(w.t0)))
            FILTER(WHERE r.io_valid_interval)/{GIB} AS physical_written_gib,
        sum(least(r.sample_dt,r.ts-epoch(w.t0))) FILTER(WHERE r.io_valid_interval
            AND r.disk_read_bps IS NOT NULL AND r.disk_write_bps IS NOT NULL)
            AS io_covered_seconds
        FROM resource_windows w LEFT JOIN resource_grid r ON w.host=r.host AND r.t>=w.t0 AND r.t<w.t1
        GROUP BY w.host,w.client,w.run_id,w.phase,w.class,w.scope,w.workload,w.build
        ORDER BY w.host,start,w.scope""")
    durations = _records(con, """SELECT host,client,run_id,phase,class,scope,workload,build,
        sum(epoch(t1)-epoch(t0)) AS duration_s FROM resource_windows GROUP BY ALL""")
    keys = ("host", "client", "run_id", "phase", "class", "scope", "workload", "build")
    duration_by_key = {tuple(x[k] for k in keys): x["duration_s"] for x in durations}
    for row in rows:
        seconds = duration_by_key[tuple(row[k] for k in keys)]
        row["duration_s"] = seconds
        row["cpu_coverage_fraction"] = min(1.0, row["cpu_samples"] * 30 / seconds) if seconds else None
        row["memory_coverage_fraction"] = min(1.0, row["memory_samples"] * 30 / seconds) if seconds else None
        row["io_coverage_fraction"] = (row["io_covered_seconds"] or 0) / seconds if seconds else None
    return rows


def _disk(con):
    return _records(con, f"""WITH r AS (SELECT * FROM runs WHERE method IN ('import','self')
        AND status IN ('valid','reference') AND synced IS NOT NULL), base AS (
        SELECT r.run_id,arg_max(s.datadir,s.ts)/{GIB} AS baseline_gib,
            max(s.t) AS baseline_t FROM r LEFT JOIN resources s ON r.host=s.host
                AND s.t<r.start AND s.t>=r.start-INTERVAL 2 HOUR AND s.datadir IS NOT NULL GROUP BY r.run_id),
        peak AS (SELECT r.run_id,count(s.datadir) AS datadir_samples,max(s.datadir)/{GIB} AS peak_gib,
            arg_max(s.t,s.datadir) FILTER(WHERE s.datadir IS NOT NULL) AS peak_t,
            max(s.mig_input)/{GIB} AS input_peak_gib,min(s.fs_free)/{GIB} AS free_min_gib,
            avg(s.cpu_cores) AS cpu_mean,quantile_cont(s.cpu_cores,.95) AS cpu_p95,
            avg(s.host_cpu_busy) AS host_cpu_mean,quantile_cont(s.host_cpu_busy,.95) AS host_cpu_p95,
            count(s.cpu_cores) AS cpu_samples,count(s.mem_rss) AS memory_samples,count(s.ts) AS samples,
            max(s.mem_rss)/{GIB} AS rss_peak_gib,quantile_cont(s.mem_rss,.95)/{GIB} AS rss_p95_gib,
            max(s.mem_ws)/{GIB} AS ws_peak_gib,max(s.mem_cache)/{GIB} AS cache_peak_gib,
            max(s.mem_usage)/{GIB} AS usage_peak_gib,max(s.mem_usage/nullif(s.mem_limit,0)) AS usage_cap_peak,
            min(s.host_mem_avail)/{GIB} AS host_available_min_gib,
            sum(s.disk_read_bps*least(s.sample_dt,s.ts-epoch(r.start)))
                FILTER(WHERE s.io_valid_interval)/{GIB} AS physical_read_gib,
            sum(s.disk_write_bps*least(s.sample_dt,s.ts-epoch(r.start)))
                FILTER(WHERE s.io_valid_interval)/{GIB} AS physical_written_gib,
            sum(least(s.sample_dt,s.ts-epoch(r.start))) FILTER(WHERE s.io_valid_interval
                AND s.disk_read_bps IS NOT NULL AND s.disk_write_bps IS NOT NULL) AS io_covered_seconds
        FROM r LEFT JOIN resource_grid s ON s.host=r.host AND s.t>=r.start AND s.t<=r.synced GROUP BY r.run_id)
        SELECT r.run_id,r.host,r.client,r.method,r.status,r.start,r.synced,
            CASE WHEN r.host IN ('geth-2','nethermind-2','besu-2','erigon-1') THEN 32 ELSE 16 END AS cap_gib,
            epoch(r.synced)-epoch(r.start) AS duration_s,b.baseline_gib,b.baseline_t,
            p.* EXCLUDE(run_id),p.peak_gib-b.baseline_gib AS extra_gib,
            (SELECT sum(f.count) FROM failures f WHERE f.host=r.host AND f.ts>=r.start
                AND f.ts<=r.synced AND f.kind='oom_kill') AS oom_kills
        FROM r JOIN base b USING(run_id) JOIN peak p USING(run_id) ORDER BY r.client,r.host,r.start""")


def analyze(repo_root: Path | None = None):
    """Return all plot data and publication numbers as JSON-serializable records."""
    root = Path(repo_root).resolve() if repo_root else ROOT
    con = connect(root)
    _prepare_chain(con)
    _prepare_intervals(con)
    result = {}
    result["runs"] = _records(con, """SELECT *, t_wait_s/3600 AS wait_h,t_core_s/3600 AS core_h,
        t_replay_s/3600 AS replay_h,t_total_s/3600 AS total_h,
        t_deploy_to_synced_s/3600 AS deployment_h,status='valid' AND method<>'dual' AS primary,
        CASE WHEN host IN ('geth-2','nethermind-2','besu-2','erigon-1') THEN 32 ELSE 16 END AS cap_gib
        FROM runs ORDER BY client,host,deploy""")
    for row in result["runs"]:
        source = row["synced_source"] or ""
        row["endpoint_kind"] = ("inferred" if source.startswith("inferred") else
            "sampled upper bound" if source.startswith("watch") else
            "observed log" if source.startswith("log") else None)
    result["phases"] = _records(con, "SELECT *,dur_s/3600 AS dur_h FROM a2_phases ORDER BY host,start")
    result["intervals"] = _records(con, "SELECT * FROM report_intervals ORDER BY host,t0")
    result["workloads"] = _records(con, """SELECT 'devnet' AS chain,era AS period,count(*) AS rows,
        count(gas_used) AS blocks,count(slot_writes) AS bal_samples,min(number) AS first_block,max(number) AS last_block,
        avg(gas_used)/1e6 AS mgas,avg(txs) AS txs,avg(accounts_written) AS accounts_written,
        avg(slot_writes) AS slot_writes,quantile_cont(slot_writes,.95) AS slot_writes_p95,
        avg(slot_reads) AS slot_reads,min(gas_limit) AS gas_limit_min,max(gas_limit) AS gas_limit_max,
        NULL::DOUBLE AS slots_created FROM report_workload GROUP BY era
        UNION ALL SELECT 'mainnet',"window",count(*),count(gas_used),count(slots_written),
        min(block_number),max(block_number),avg(gas_used)/1e6,avg(txs),avg(accounts_written),
        avg(slots_written),quantile_cont(slots_written,.95),NULL,min(gas_limit),max(gas_limit),avg(slots_created)
        FROM report_mainnet GROUP BY "window" ORDER BY chain,first_block""")
    result["anchor_state"] = _records(con, """SELECT
        max(try_cast(replace(regexp_extract(text,'([0-9,]+) accounts',1),',','') AS BIGINT)) AS accounts,
        max(try_cast(replace(regexp_extract(text,'([0-9,]+) slots',1),',','') AS BIGINT)) AS storage_slots,
        max(try_cast(regexp_extract(text,'leaves=([0-9]+)',1) AS BIGINT)) AS pbt_leaves
        FROM markers WHERE marker='import_complete' AND regexp_matches(text,'24453558|24,453,558')""")
    result["latency"] = _latency(con)
    result["migration_latency"] = _migration_latency(con)
    result["run_latency"] = _records(con, """WITH windows AS (
        SELECT run_id,host,method,start AS t0,complete AS t1,'core' AS phase FROM runs
            WHERE status='valid' AND method IN ('import','self')
        UNION ALL SELECT run_id,host,method,complete,synced,'replay' FROM runs
            WHERE status='valid' AND method IN ('import','self')), selected AS (
        SELECT w.*,b.* EXCLUDE(host) FROM windows w LEFT JOIN valid_responses b
            ON b.host=w.host AND b.t>=w.t0 AND b.t<w.t1), expanded AS (
        SELECT *,'all' AS subset FROM selected
        UNION ALL SELECT *,'large' AS subset FROM selected WHERE gas_used>=50000000)
        SELECT run_id,host,method,phase,subset,count(np_ms) AS n,
            quantile_cont(np_ms,.5) AS median_ms,quantile_cont(np_ms,.95) AS p95_ms,
            quantile_cont(np_ms,.99) AS p99_ms,
            sum(gas_used)/1e6/nullif(sum(np_ms)/1000,0) AS mgas_per_s,
            avg(gas_used)/1e6 AS mgas_mean
        FROM expanded GROUP BY run_id,host,method,phase,subset
        ORDER BY run_id,phase,subset""")
    result["raw_status_totals"] = _records(con, """SELECT s.host,s.phase,s.workload,n.meta_execution_version AS build,
        n.status,count(*) AS calls FROM raw_np n JOIN selected_chain c ON n.block_hash=c.hash
        JOIN report_intervals s ON split_part(n.meta_client_name,'lighthouse-',2)=s.host
            AND n.requested_date_time>=s.t0 AND n.requested_date_time<s.t1
        GROUP BY s.host,s.phase,s.workload,n.meta_execution_version,n.status
        ORDER BY s.host,s.phase,s.workload,build,n.status""")
    # Choose one build per host/phase/workload by first-response sample count;
    # use the same build for both gas subsets. All builds remain in latency.
    dominant = {}
    for row in result["latency"]:
        if row["subset"] == "all":
            key = (row["host"], row["phase"], row["workload"])
            if key not in dominant or (row["n_total"], str(row["build"])) > (dominant[key]["n_total"], str(dominant[key]["build"])):
                dominant[key] = row
    result["latency_plot"] = [row for row in result["latency"] if
        row["build"] == dominant[(row["host"],row["phase"],row["workload"])]["build"]]
    result["series"] = _records(con, f"""WITH buckets AS (
        SELECT host,time_bucket(INTERVAL '10 MINUTE',t) AS t,
            avg(cpu_cores) AS cpu_cores,avg(host_cpu_busy) AS host_cpu_busy,
            max(mem_rss)/{GIB} AS mem_rss_gib,max(mem_usage)/{GIB} AS mem_usage_gib,
            max(mem_ws)/{GIB} AS mem_ws_gib,max(mem_cache)/{GIB} AS mem_cache_gib,
            max(mem_limit)/{GIB} AS mem_limit_gib
        FROM resources GROUP BY host,time_bucket(INTERVAL '10 MINUTE',t)), grid AS (
        SELECT h.host,t.t FROM (SELECT DISTINCT host FROM resources) h CROSS JOIN
        generate_series((SELECT min(t) FROM buckets),(SELECT max(t) FROM buckets),INTERVAL '10 MINUTE') AS t(t))
        SELECT g.host,g.t,b.* EXCLUDE(host,t) FROM grid g LEFT JOIN buckets b USING(host,t) ORDER BY g.host,g.t""")
    result["phase_resources"] = _resource_stats(con)
    result["disk"] = _disk(con)
    result["failures"] = _records(con, "SELECT * FROM failures ORDER BY host,ts")
    result["validation_gaps"] = _records(con, """WITH d AS(SELECT host,t,block,
        lag(t) OVER w AS previous_t,lag(block) OVER w AS previous_block
        FROM valid_responses WINDOW w AS(PARTITION BY host ORDER BY t,block))
        SELECT host,previous_t,t,previous_block,block,epoch(t)-epoch(previous_t) AS gap_seconds
        FROM d WHERE epoch(t)-epoch(previous_t)>300 ORDER BY gap_seconds DESC""")
    result["recovery"] = _records(con, """SELECT f.host,f.ts,f.kind,f.count,
        (SELECT min(v.t) FROM valid_responses v WHERE v.host=f.host AND v.t>f.ts+INTERVAL 30 SECOND) AS next_valid,
        (SELECT min(l.ts) FROM lifecycle l WHERE l.host=f.host AND l.kind='start'
            AND l.ts>=f.ts-INTERVAL 1 MINUTE) AS next_start
        FROM failures f WHERE kind IN ('oom_kill','jvm_heap_oom','segv') ORDER BY f.host,f.ts""")
    result["builds"] = _records(con, """SELECT host,build,min(ts) AS first_start,max(ts) AS last_start,count(*) AS starts
        FROM lifecycle WHERE kind='start' AND build IS NOT NULL GROUP BY host,build ORDER BY host,first_start""")
    result["roots"] = _records(con, """SELECT count(*) AS comparison_samples,count(DISTINCT height) AS distinct_heights,
        max(nodes_with_root) AS max_nodes,sum((distinct_roots>1)::INT) AS divergent_samples,
        min(to_timestamp(t)) AS first_sample,max(to_timestamp(t)) AS last_sample
        FROM roots WHERE nodes_with_root>=2 AND distinct_hashes=1""")
    result["roots_by_host"] = _records(con, """WITH h AS (SELECT *,unnest(hosts) AS host FROM roots
        WHERE nodes_with_root>=2 AND distinct_hashes=1) SELECT host,count(*) AS comparisons,
        count(DISTINCT height) AS heights,sum((distinct_roots>1)::INT) AS divergent,
        min(to_timestamp(t)) AS first_sample,max(to_timestamp(t)) AS last_sample FROM h GROUP BY host ORDER BY host""")
    result["roots_by_scope"] = _records(con, """SELECT CASE WHEN height<(SELECT min(number) FROM selected_chain)
        THEN 'Historical replay heights' ELSE 'Live-chain heights' END AS scope,count(*) AS comparison_samples,
        count(DISTINCT height) AS distinct_heights FROM roots WHERE nodes_with_root>=2 AND distinct_hashes=1
        GROUP BY scope ORDER BY scope""")
    result["activation"] = _records(con, f"""SELECT h.host,
        min(b.t) FILTER(WHERE p.t>=TIMESTAMPTZ '{FORK}') AS first_valid_postfork,
        count(*) FILTER(WHERE p.t>=TIMESTAMPTZ '{FORK}') AS postfork_valid,
        quantile_cont(b.np_ms,.5) FILTER(WHERE p.t>=TIMESTAMPTZ '{FORK}') AS postfork_median_ms,
        (SELECT count(*) FROM first_responses f WHERE f.host=h.host AND f.t>=TIMESTAMPTZ '{FORK}'
            AND f.t<TIMESTAMPTZ '{FORK}'+INTERVAL 1 HOUR AND f.status<>'VALID') AS nonvalid_first_hour,
        (SELECT count(*) FROM raw_np n JOIN selected_chain c ON n.block_hash=c.hash
            WHERE split_part(n.meta_client_name,'lighthouse-',2)=h.host
            AND n.requested_date_time>=TIMESTAMPTZ '{FORK}'
            AND n.requested_date_time<TIMESTAMPTZ '{FORK}'+INTERVAL 1 HOUR
            AND n.status<>'VALID') AS raw_nonvalid_first_hour,
        (SELECT min(r.datadir)/{GIB} FROM resources r WHERE r.host=h.host AND r.t>=TIMESTAMPTZ '{FORK}') AS postfork_datadir_min_gib,
        (SELECT arg_max(r.datadir,r.ts)/{GIB} FROM resources r WHERE r.host=h.host
            AND r.t<TIMESTAMPTZ '{FORK}' AND r.datadir IS NOT NULL) AS prefork_datadir_gib,
        (SELECT sum(f.count) FROM failures f WHERE f.host=h.host AND f.kind='oom_kill'
            AND f.ts>=TIMESTAMPTZ '{FORK}') AS postfork_oom_kills
        FROM (SELECT DISTINCT host FROM resources) h LEFT JOIN valid_responses b ON b.host=h.host
        LEFT JOIN selected_payloads p ON p.hash=b.hash GROUP BY h.host ORDER BY h.host""")
    result["replay_rates"] = _records(con, """WITH chosen AS (SELECT * FROM replay r WHERE src=CASE WHEN EXISTS
        (SELECT 1 FROM replay p WHERE p.run_id=r.run_id AND p.src='besu roll') THEN 'besu roll' ELSE 'watch' END),
        d AS (SELECT *,cursor-lag(cursor) OVER w AS dn,epoch(t)-epoch(lag(t) OVER w) AS dt,
            lag(cursor) OVER w AS previous_cursor FROM chosen WINDOW w AS(PARTITION BY run_id ORDER BY t)),
        b AS (SELECT first_live_block AS live FROM boundaries)
        SELECT run_id,CASE WHEN cursor<b.live THEN 'synthetic' ELSE 'live' END AS era,count(*) AS intervals,
            sum(dn)/sum(dt) AS blocks_s,sum(dt) AS seconds
        FROM d CROSS JOIN b WHERE dt BETWEEN 1 AND 600 AND dn>=0
            AND (cursor<b.live OR previous_cursor>=b.live) GROUP BY run_id,era ORDER BY run_id,era""")
    result["network"] = _records(con, f"""SELECT count(*) AS slots,sum(missed::INT) AS missed_slots,
        sum((NOT missed AND sentries_payload=0)::INT) AS no_payload_slots,
        min(slot_start) AS first_slot,max(slot_start) AS last_slot
        FROM network WHERE slot_start>=TIMESTAMPTZ '{CHAIN_START}'""")
    result["finalization"] = _records(con, f"""SELECT min(t) AS first_postfork_finalized_event,
        min(epoch) AS first_postfork_finalized_epoch,max(epoch) AS last_finalized_epoch,
        max(t) AS last_finalized_event FROM network_events WHERE kind='finalized' AND epoch>=1575""")
    result["finality_gaps"] = _records(con, """WITH f AS(SELECT epoch,min(t) AS t FROM network_events
        WHERE kind='finalized' GROUP BY epoch),d AS(SELECT *,lag(epoch) OVER(ORDER BY t) AS previous_epoch,
        lag(t) OVER(ORDER BY t) AS previous_t FROM f) SELECT previous_epoch,epoch,previous_t,t,
        epoch(t)-epoch(previous_t) AS gap_seconds FROM d WHERE previous_t IS NOT NULL
        ORDER BY gap_seconds DESC LIMIT 10""")
    result["metadata"] = {"source_revision":SOURCE_REVISION,"timezone":"UTC","fork":FORK,
        "configured_el_cpu_cores":8,
        "large_block_gas_threshold":50000000,"timeseries_bucket_seconds":600,
        "io_max_gap_seconds":60,"disk_baseline_max_age_seconds":7200,
        "chain":_records(con,"SELECT min(number) AS first_block,max(number) AS last_block,count(*) AS blocks,min(t) AS first_t,max(t) AS last_t FROM selected_payloads")[0],
        "chain_candidates":len(con.execute("SELECT DISTINCT block_hash FROM raw_np WHERE status='VALID'").fetchall()),
        "later_valid_responses":con.execute("SELECT count(*) FROM first_responses f JOIN valid_responses v USING(host,hash) WHERE f.status<>'VALID'").fetchone()[0],
        "roots_excluded_hash_disagreement":con.execute("SELECT count(*) FROM roots WHERE nodes_with_root>=2 AND distinct_hashes<>1").fetchone()[0],
        "root_live_hash_mismatches":con.execute("""SELECT count(*) FROM watch_samples w LEFT JOIN selected_chain c
            ON w.sample_hash=c.hash AND w.sample_height=c.number WHERE w.shadow IS NOT NULL
            AND w.sample_height>=(SELECT min(number) FROM selected_chain) AND c.hash IS NULL""").fetchone()[0],
        "raw_call_statuses":_records(con,"SELECT status,count(*) AS calls FROM raw_np GROUP BY status ORDER BY status"),
        "cpu_rate_above_snapshot_quota_samples":con.execute("SELECT count(*) FROM resources WHERE cpu_cores>8.1").fetchone()[0],
        "cpu_rate_samples":con.execute("SELECT count(cpu_cores) FROM resources").fetchone()[0],
        "header_prefix_blocks":con.execute("SELECT count(*) FROM report_workload WHERE number >= (SELECT first_live_block FROM boundaries) AND number < (SELECT min(number) FROM selected_chain)").fetchone()[0],
        "mainnet_raw_rows":con.execute("SELECT count(*) FROM workload_mainnet").fetchone()[0],
        "mainnet_selected_rows":con.execute("SELECT count(*) FROM report_mainnet").fetchone()[0],
        "watch_gaps":_records(con,"WITH d AS(SELECT t-lag(t) OVER(ORDER BY t) AS gap FROM(SELECT DISTINCT t FROM watch_samples)) SELECT count(*) AS gaps,sum(gap)/3600 AS hours FROM d WHERE gap>300")[0],
        "migration_live_blocks":_records(con,"SELECT count(*) AS blocks,avg(gas_used)/1e6 AS mgas FROM selected_payloads p WHERE EXISTS(SELECT 1 FROM runs r WHERE r.status='valid' AND r.method IN ('import','self') AND p.t>=r.start AND p.t<r.synced)")[0]}
    con.close()
    return result


if __name__ == "__main__":
    print(json.dumps(analyze(),indent=2,allow_nan=False))
