# Data contract — `uploads/devnets/pbt-devnet-1/*.json`

All times are **unix seconds (UTC)**, integers. Durations in seconds unless the key says `_h` (hours) or `_min`. Shares are fractions (0–1). Bytes in GiB/TiB as named. Round floats to ≤ 3 decimals (ms to 0, GiB to 1, fractions to 3). Keys sorted, `indent=1`, trailing newline → deterministic diffs. Hosts always in this order: geth-1, geth-2, geth-3, nethermind-1, nethermind-2, besu-1, besu-2, erigon-1, erigon-2. Client ids: `geth | nethermind | besu | erigon`.

Every file carries `"_views": ["view_a", "view_b"]` — the catalog views it was built from (shown on hover as provenance).

## devnet.json
```
{ "_views": [...],
  "id": "pbt-devnet-1", "status": "terminated",
  "window": { "t0": <10-22 08:00>, "t1": <chain end>, "chain_end_block": 24558379 },
  "fork": { "t": 1793264400, "block": 24551102, "window_close_t": <first post-fork finalization>, "window_close_min": 19 },
  "xen_t": <10-26 11:09>,
  "state": { "leaves": 3.55e9, "accounts": <n>, "slots": <n>, "codes": <n>, "vs_mainnet_leaves": "+~20 %" },
  "hosts": { "vcpu": 16, "ram_gib": 125.8, "disk_tib": 2.31 },
  "eip7870": { "full_ram_gb": 32, "attester_ram_gb": 64, "disk_tb": 4, "full_cpu": "4c / 8t", "attester_cpu": "8c / 16t" },
  "nodes": [ { "host": "geth-1", "client": "geth", "cap_gib": 16, "methods": ["import"],
               "builds": [ { "t": <deploy>, "sha": "abc1234", "label": "pbt + #78" } ] }, ... 9 ],
  "roots": { "heights": 1478, "comparisons": 34391, "divergences": 0, "per_host": { "geth-1": <n>, ... } },
  "load": { "eras": [ { "id": "mainnet", "label": "mainnet today", "mgas": 30.4, "txs": 248, "writes": 833, "creates": 12 },
                      { "id": "pre",      "label": "devnet before the load", ... },
                      { "id": "xen",      "label": "XEN load, full blocks", ... },
                      { "id": "synthetic","label": "replay window (synthetic)", ... } ],
            "xen_empty_share": 0.45, "synthetic_blocks": 50400,
            "mgas_s": { "before": 7.7, "under": 8.7, "after_fork": 7.2, "mainnet": 2.53 },
            "hourly": [ [t, mgas_s, tx_s], ... ] } }           # hours with ≥ 60 sampled blocks
```

## timeline.json
```
{ "_views": [...], "t0", "t1", "xen_t", "fork_t",
  "lanes": [ { "host": "geth-1", "client": "geth", "cap_gib": 16,
               "runs": [ { "run_id": "geth-1/import", "method": "import|self", "status": "valid|failed|superseded",
                           "start": t, "complete": t|null, "synced": t|null, "t_total_s": n|null } ],
               "dual_from": t|null,                      # erigon: both trees from here
               "down_hours": [ t, ... ],                  # hour starts with VALID share < 0.5
               "events": [ { "kind": "oom_kill|jvm_heap_oom|segv|replay_stall|crash_loop", "t": t, "recovered_t": t|null, "note": "..." } ],
               "builds": [ { "t": t, "sha": "...", "label": "..." } ] } ] }
```

## methods.json
```
{ "_views": [...],
  "runs": [ { "run_id", "host", "client", "cap_gib", "method", "status": "valid", "build": "sha",
              "t_core_s", "t_total_s", "replay_blocks", "mem_core": 0.43, "mem_replay": 0.71,
              "verify": "preimages · check 1 · check 2", "oom_kills": 0,
              "phases": [ { "name": "verify preimages", "kind": "build|verify|replay", "start_s": 0, "end_s": 1234 } ] } ],   # 9 valid runs
  "projection": { "ages_d": [0, 1, ..., 40],
                  "clients": { "geth": { "import_h": [...41], "self_h": 2.69, "breakeven_d": 1.2, "basis": "geth-1 import, geth-3 self" }, "nethermind": {...}, "besu": {...} } } }
```

## validating.json
```
{ "_views": [...],
  "states": ["one tree", "migrating", "replaying", "two trees", "two trees + load", "binary only"],
  "grid": { "geth-1": { "migrating": { "ms_per_mgas": 1.37, "ms_per_block": 133, "n": 812 }, ... } },   # absent state → no such state
  "ratio": { "geth-1": { "pre_ms": 202, "post_ms": 612, "ratio": 3.03 } },                               # two trees + load → binary only (fixed builds)
  "binary_only_from": { "geth-1": t, ... },
  "hourly": { "geth-1": [ [t, p50_ms, n], ... ] },      # full blocks ≥ 50 Mgas, VALID; hours with n < 20 omitted
  "migrating_spans": { "geth-1": [ [a, b] ] },
  "replay": [ { "run_id", "live_blk_s", "synthetic_blk_s", "min_per_mainnet_day_live", "min_per_mainnet_day_write_scaled" } ] }
```

## cost.json
```
{ "_views": [...], "states": [same as validating],
  "machines": { "geth-1": { "migrating": { "cpu_cores": 4.1, "disk_busy": 0.31, "io_wait": 0.04, "mem_p95": 0.35, "hours": 2.3 } } },
  "memory": { "geth-1": { "cap_gib": 16, "counted_from": t, "series": [ [t, frac], ... ], "cap_changes": [ [t, 64] ], "oom": [ t, ... ] } },   # 10-min peaks
  "disk": { "fitted_tib": 2.31, "eip7870_tib": 3.64,
            "runs": [ { "run_id", "peak_datadir_tib", "written_core_gib", "written_replay_gib", "input_gib", "scratch_gib", "released_gib" } ] } }   # 16 GiB runs
```

## fork.json
```
{ "_views": [...], "fork_t", "fork_block", "window_close_t",
  "series": { "geth-1": [ [rel_s, p50_ms|null], ... ] },     # 2-min bins, rel_s from −7200 to +21600
  "first10": { "geth-1": { "p50_ms": 716, "max_ms": 2027, "non_valid_first_hour": 0 } },
  "after": { "geth-1": { "disk_released_gib": 376, "rss_pre_gib": 13.9, "rss_post_gib": 9.3, "cap_post_gib": 64,
                         "pre_ms": 197, "post_ms": 612, "ratio": 3.11, "post_blocks": 1800, "build": "fixed (#80–#82)" } },
  "boundary": { "participation": 1.0, "missed_slots": 0 } }
```

## network.json
```
{ "_views": [...],
  "hourly": [ { "t": t, "participation": 0.98, "validating": 9, "finality_lag": 2, "missed": 3 } ],
  "valid_share": { "geth-1": [ [t, share], ... ] },
  "totals": { "slots": 59200, "missed": 4497, "missed_share_node_down": 0.987, "corr": 0.98, "missed_all_up": 59, "sentry_reorgs": 616, "network_reorgs": 0 },
  "pause": { "from": t, "to": t, "epochs": 12, "participation_min": 0.22, "validating": 4, "down": ["geth-1","geth-2","geth-3","erigon-1","erigon-2"] },
  "ledger": [ { "host", "kind", "t", "recovered_t": t|null, "recovery_s": n|null, "note": "..." } ],
  "fixes": [ { "host": "besu-1", "t": t, "label": "batched BAL catch-up 76a88a11", "url": null|"https://github.com/CPerezz/go-ethereum/pull/80" } ] }
```
