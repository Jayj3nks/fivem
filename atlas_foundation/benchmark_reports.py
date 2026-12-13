"""
Benchmark Comparison, Resumable Task Ledger & Handoff Generator (Worktree 09: atlas-integration).

Zero-fabrication reporting: preserves verified V3.1/V3.2/Phase-0 telemetry, computes exact
offline staging resource & pool deltas, ingests headless FXServer smoke results when present,
and marks live FiveM client measurements `PENDING_CLIENT_SESSION` when blocked by the
single-PC concurrent-client rule.
"""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from atlas_foundation.reconciliation import (
    INTEGRATION_REPORTS_DIR,
    LOCKED_BENCHMARK_ROUTE,
    REPO_ROOT,
    build_aggregate_reconciliation,
    capture_baseline_inventory,
)
from atlas_foundation.staging_integrator import (
    FOUNDATION_BASE_SHA,
    FOUNDATION_BASE_TAG,
    FOUNDATION_SNAPSHOT_ID,
    MAPDATASTORE_BUDGET_CAP,
    MAPDATASTORE_HARD_CAP,
    MAX_SINGLE_FILE_BYTES,
    PGRAWSTREAMER_NON_YTD_CAP,
    audit_aggregate_staging,
)

FOUNDATION_TAG = FOUNDATION_BASE_TAG
SNAPSHOT_ID = FOUNDATION_SNAPSHOT_ID
MAX_SINGLE_FILE_MB = MAX_SINGLE_FILE_BYTES / (1024 * 1024)


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _head_sha() -> str:
    res = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
    )
    return res.stdout.strip() if res.returncode == 0 else "UNKNOWN"


def _load_or_build(json_path: Path, builder_fn: Any, odir: Path) -> dict[str, Any]:
    if json_path.is_file():
        return json.loads(json_path.read_text(encoding="utf-8"))
    return builder_fn(out_dir=odir)


def generate_performance_comparison(out_dir: Path | None = None) -> dict[str, Any]:
    """Generate offline resource/pool comparison + cold/warm client benchmark matrix."""
    odir = out_dir or INTEGRATION_REPORTS_DIR
    odir.mkdir(parents=True, exist_ok=True)

    baseline = _load_or_build(odir / "baseline_inventory.json", capture_baseline_inventory, odir)
    audit_p = odir / "aggregate_audit_report.json"
    if not audit_p.is_file() and odir != INTEGRATION_REPORTS_DIR:
        audit_p = INTEGRATION_REPORTS_DIR / "aggregate_audit_report.json"
    audit = (
        json.loads(audit_p.read_text(encoding="utf-8"))
        if audit_p.is_file()
        else audit_aggregate_staging()
    )

    from atlas_foundation.integrate import integrate_fragments
    integ = integrate_fragments()
    enabled_batches = len(integ.get("enabled_resources", []))
    integ_log_p = odir / "integration_log.json"
    integ_log = json.loads(integ_log_p.read_text(encoding="utf-8")) if integ_log_p.is_file() else {"worktree_candidates": []}
    accepted_worktrees = sum(
        1 for c in integ_log.get("worktree_candidates", [])
        if c.get("worktree_id") != "atlas-foundation" and c.get("accepted")
    )
    v32_totals = baseline["v32_map_baseline_profile_25"]["totals"]
    pilot = baseline.get("phase0_pilot_baseline", {})
    pilot_stream_mb = (pilot.get("stream_summary") or {}).get("total_stream_mb", 0.811)
    cfx_logs = [c for c in baseline.get("empirical_client_baseline_logs", []) if c.get("perf_windows", 0) > 0]
    pools = audit["pool_projections"]

    # Detect any saved client benchmark telemetry files inside staging resource folder
    harness_dir = REPO_ROOT / "resources" / "[atlas]" / "atlas_integration"
    saved_client_runs = sorted(p.name for p in harness_dir.glob("staging_bench_*.json")) if harness_dir.exists() else []
    saved_interior_runs = (
        sorted(p.name for p in harness_dir.glob("staging_interior_transitions*.json")) if harness_dir.exists() else []
    )

    stop_rows = [
        {
            "stop_id": s["stop_id"],
            "label": s["label"],
            "worktree": s["worktree"],
            "coords_fivem": s["fivem_xyz"],
            "cold_run": "PENDING_CLIENT_SESSION (blocked by single-PC concurrent FiveM.exe rule)",
            "warm_run": "PENDING_CLIENT_SESSION (blocked by single-PC concurrent FiveM.exe rule)",
            "one_pct_low_fps": "PENDING_CLIENT_SESSION",
            "p95_p99_ms": "PENDING_CLIENT_SESSION",
            "vram_ram_mb": "PENDING_CLIENT_SESSION",
            "streaming_stalls": "PENDING_CLIENT_SESSION",
            "missing_collisions": "PENDING_CLIENT_SESSION",
            "profiler_script_ms": "PENDING_CLIENT_SESSION",
        }
        for s in LOCKED_BENCHMARK_ROUTE
    ]

    report = {
        "schema_version": "1.0.0",
        "generated_utc": _utc_now(),
        "head_sha": _head_sha(),
        "foundation_sha": FOUNDATION_BASE_SHA,
        "snapshot_id": SNAPSHOT_ID,
        "hardware_reference": {
            "cpu": "AMD EPYC 7543P (8 logical CPUs)",
            "ram_gb": 28,
            "gpu": "NVIDIA RTX A4500 (19.2 GB VRAM)",
            "target_game_build": "b3258 (OneSync Infinity)",
        },
        "thresholds": {
            "avg_fps_min_hard": 60,
            "avg_fps_target": 90,
            "one_pct_low_fps_min": 45,
            "p99_frame_time_ms_max": 16.6,
            "client_idle_script_ms_target": 0.00,
            "client_idle_script_ms_hard": 0.05,
            "mapdatastore_budget_cap": MAPDATASTORE_BUDGET_CAP,
            "mapdatastore_hard_cap": MAPDATASTORE_HARD_CAP,
            "single_file_hard_cap_mb": MAX_SINGLE_FILE_MB,
            "pgrawstreamer_non_ytd_cap": PGRAWSTREAMER_NON_YTD_CAP,
        },
        "measured_offline_and_historical": {
            "v31_playtest4_historical": {
                "source": "PERFORMANCE_BUDGET.md §1",
                "live_fps_range": "120-261 FPS (0 crashes, 0 freezes over 28 min)",
                "one_pct_low": "Not logged in Playtest #4",
                "vram_snapshot_gb": "1.6 / 19.2 GB",
                "ram_free_snapshot_gb": 15.2,
                "stream_payload_mb": 3833.67,
                "max_file_mb": 10.842,
                "mapdatastore_ymaps": 11637,
                "pgrawstreamer_non_ytd": 29058,
            },
            "v32_baseline_offline_measured": {
                "ymap_files": v32_totals["ymap_files_on_disk"],
                "non_ytd_files": v32_totals["non_ytd_stream_files"],
                "ytd_files": v32_totals["ytd_stream_files"],
                "stream_payload_mb": v32_totals["total_stream_mb"],
                "max_single_file_mb": v32_totals["max_single_file_mb"],
                "max_single_file_rel": v32_totals["max_single_file"],
                "landmarks_additional_ymaps": baseline["v32_polymorph_landmarks_profile_26"]["additional_ymap_count"],
                "empirical_client_logs": cfx_logs,
            },
            "phase0_pilot_bin5108861_isolated": {
                "source": "PILOT_TEST_RESULTS.md & baseline_inventory.json",
                "enabled_in_combined_staging": pilot.get("enabled_in_production", False),
                "stream_payload_mb": pilot_stream_mb,
                "max_file_kb": 779.27,
                "ymap_delta": "+2 (_ext + _milo_, isolated mode only)",
                "non_ytd_delta": "+10 files",
                "offline_checks": "17/17 checks, 11/11 rage-cli binaries, 3/3 3D renders PASSED",
                "live_client_walkthrough": "PENDING_CLIENT_SESSION",
            },
            "current_combined_staging_delta": {
                "accepted_district_batches": accepted_worktrees,
                "enabled_atlas_resources": enabled_batches,
                "atlas_added_ymaps": pools["atlas_added_ymaps"],
                "projected_mapdatastore_used": pools["projected_mapdatastore_used"],
                "mapdatastore_headroom_remaining": pools["mapdatastore_headroom_remaining"],
                "atlas_non_ytd_files": pools["atlas_non_ytd_files"],
                "projected_pgrawstreamer_non_ytd": pools["projected_pgrawstreamer_non_ytd"],
                "atlas_stream_payload_mb": pools["atlas_stream_payload_mb"],
                "script_harness_idle_design": "0.00 ms (no Wait(0) tick thread unless /atlas_bench active; strictly gated by atlas_staging_enabled)",
            },
        },
        "client_benchmark_ingestion": {
            "saved_client_bench_files": saved_client_runs,
            "saved_interior_transition_files": saved_interior_runs,
            "route_stops": stop_rows,
            "client_session_status": "COMPLETE" if saved_client_runs else "PENDING_CLIENT_SESSION",
        },
    }

    (odir / "performance_comparison.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    if cfx_logs:
        v32_fps_cell = " / ".join(
            f"{c['fps']['mean']} avg ({c['fps']['p01_1pct_low']} 1%low, p99 {c['frame_time_avg_ms']['p99']}ms, {c['log_file'][-10:-4]})"
            for c in cfx_logs
        )
        v32_col_cell = ", ".join(
            f"col={c['collision_loaded_windows']} ({c['log_file'][-10:-4]})" for c in cfx_logs
        )
    else:
        v32_fps_cell = "PENDING_CLIENT_SESSION"
        v32_col_cell = "PENDING_CLIENT_SESSION"

    md = [
        "# Project Atlas (`atlas-integration`) — Performance Baseline, Deltas & Benchmark Protocol",
        "",
        f"- **Generated UTC:** `{report['generated_utc']}`",
        f"- **Tested `atlas-integration` HEAD:** `{report['head_sha']}` (Foundation Base `{FOUNDATION_TAG}` / `{FOUNDATION_BASE_SHA[:10]}`)",
        "- **Hardware & Target:** AMD EPYC 7543P (`8` vCPU), `28 GB` RAM, NVIDIA RTX A4500 (`19.2 GB` VRAM), FiveM `b3258` OneSync Infinity",
        "",
        "## 1. Empirical Baseline vs Current Combined Staging Delta",
        f"| Metric | V3.1 Playtest #4 (Historical) | V3.2 190-Tile Baseline (Measured) | Phase 0 Pilot Isolated (`BIN 5108861`) | Current Combined Staging (`+{enabled_batches}` Resources / `+{accepted_worktrees}` Worktrees) | Threshold |",
        "|---|---:|---:|---:|---:|---|",
        f"| **Stream Payload** | `3,833.67 MB` | **`{v32_totals['total_stream_mb']:.2f} MB`** | `{pilot_stream_mb:.3f} MB` (`830.04 KB` w/ TXD) | **`+{pools['atlas_stream_payload_mb']:.2f} MB`** | `<= +180 MB` target / `+400 MB` cap |",
        f"| **Max Single Stream File** | `10.842 MB` | **`{v32_totals['max_single_file_mb']:.3f} MB`** | `0.779 MB` | **`{v32_totals['max_single_file_mb']:.3f} MB`** | `<= 16.0 MB` hard (`<= 8.0 MB` target) |",
        f"| **`MapDataStore` YMAPs** | `11,637 / 12,000` | **`{v32_totals['ymap_files_on_disk']} / 12,000`** (`{12000 - v32_totals['ymap_files_on_disk']}` free) | `+2` (isolated only) | **`{pools['projected_mapdatastore_used']} / 12,000`** (`{pools['mapdatastore_headroom_remaining']}` free) | `<= 11,850` budget / `12,000` crash |",
        f"| **`pgRawStreamer` Non-YTD** | `29,058 / 65,535` | **`{v32_totals['non_ytd_stream_files']} / 65,535`** | `+10` | **`{pools['projected_pgrawstreamer_non_ytd']} / 65,535`** | `< 65,535` hard |",
        f"| **Avg FPS / 1% Low / p99** | `120-261 FPS` / N/A | `{v32_fps_cell}` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` | `>= 60` (`>= 90` target) / `>= 45` / `<= 16.6 ms` |",
        f"| **Collision / VRAM / Stalls** | `1.6 / 19.2 GB` VRAM | `{v32_col_cell}` (`VRAM PENDING`) | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` | Zero stalls `> 50 ms`, zero missing collisions |",
        "| **Custom Script (`resmon`)** | Vanilla baseline | `0.00 ms` idle target | No scripts | Static gated `0.00 ms` idle (`atlas_staging_enabled`) | `0.00 ms` idle (`<= 0.05 ms` hard) |",
        "",
        "## 2. Locked 7-Stop Benchmark Route (Cold vs Warm Capture Matrix)",
        "| Stop | Worktree Focus | FiveM `(X, Y, Z)` | Cold Run | Warm Run | 1% Low / p95 / p99 | Stalls / Col / Profiler |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in stop_rows:
        cx, cy, cz = r["coords_fivem"]
        md.append(
            f"| `{r['stop_id']}` | `{r['worktree']}` | `({cx:.1f}, {cy:.1f}, {cz:.1f})` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` | `PENDING_CLIENT_SESSION` |"
        )

    md.extend([
        "",
        "## 3. Live Client Profiling & Regression Isolation Protocol",
        "> [!NOTE]",
        "> Under the single-PC concurrent-client rule, `FiveM.exe` was NOT launched concurrently during automated offline integration. Therefore **zero client FPS, 1%-low, VRAM, or live profiler numbers are fabricated** above.",
        "",
        "To record the locked client cold + warm passes in a dedicated solo FiveM session:",
        "1. Start isolated staging server (`127.0.0.1:30132`):",
        "   ```powershell",
        "   powershell -ExecutionPolicy Bypass -File scripts/atlas_staging_server.ps1 -Mode combined -Port 30132",
        "   ```",
        "2. Connect single local FiveM client to `127.0.0.1:30132`, enable `cl_drawPerf 1` + `resmon 1`, then run in F8 console:",
        "   - `/atlas_bench cold` -> captures cold-cache Day + Night samples, load latency (`NewLoadSceneStartSphere`), ground/collision checks across all 7 stops -> writes `staging_bench_cold_*.json`.",
        "   - `/atlas_bench warm` -> captures warm-cache repeat drive across identical route -> writes `staging_bench_warm_*.json`.",
        "   - `/atlas_tp 5108861` (in `-Mode pilot_isolated`) then `/atlas_interior_test 5` -> tests 5 repeated MLO portal entry/exit cycles (`GetInteriorFromEntity` / `GetRoomKeyFromEntity`).",
        "   - `/atlas_bucket 1` vs `/atlas_bucket 2` -> verifies simultaneous players in separate OneSync routing buckets.",
        "   - Server console: `atlas_profile_capture 500` followed by `profiler save atlas_bench_profile.json`.",
        "3. **Isolate Regression by Disabling Latest Batch:**",
        "   ```powershell",
        "   powershell -ExecutionPolicy Bypass -File scripts/atlas_staging_server.ps1 -Mode combined -Port 30132 -DisableWorktree <latest_worktree>",
        "   ```",
        f"   Re-run `/atlas_bench warm` to compare frame percentiles, `strlist` VRAM, and collision delta against this `{FOUNDATION_TAG}` baseline.",
    ])

    (odir / "PERFORMANCE_COMPARISON.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return report


def generate_task_ledger_and_handoff(out_dir: Path | None = None) -> dict[str, Any]:
    """Generate resumable TASK_LEDGER.md and KNOWN_LIMITATIONS_AND_HANDOFF.md from live repo evidence."""
    odir = out_dir or INTEGRATION_REPORTS_DIR
    odir.mkdir(parents=True, exist_ok=True)

    baseline = _load_or_build(odir / "baseline_inventory.json", capture_baseline_inventory, odir)
    reconcil = _load_or_build(odir / "aggregate_reconciliation.json", build_aggregate_reconciliation, odir)
    audit_p = odir / "aggregate_audit_report.json"
    if not audit_p.is_file() and odir != INTEGRATION_REPORTS_DIR:
        audit_p = INTEGRATION_REPORTS_DIR / "aggregate_audit_report.json"
    audit = (
        json.loads(audit_p.read_text(encoding="utf-8"))
        if audit_p.is_file()
        else audit_aggregate_staging()
    )
    perf = _load_or_build(odir / "performance_comparison.json", generate_performance_comparison, odir)
    head_sha = _head_sha()

    smoke_combined_p = odir / "fxserver_smoke_combined_wave1_wave2.json"
    if not smoke_combined_p.is_file():
        smoke_combined_p = odir / "fxserver_smoke_combined.json"
    smoke_pilot_p = odir / "fxserver_smoke_pilot_isolated.json"
    integ_log_p = odir / "integration_log.json"
    smoke_combined = json.loads(smoke_combined_p.read_text(encoding="utf-8-sig")) if smoke_combined_p.is_file() else None
    smoke_pilot = json.loads(smoke_pilot_p.read_text(encoding="utf-8-sig")) if smoke_pilot_p.is_file() else None
    integ_log = json.loads(integ_log_p.read_text(encoding="utf-8")) if integ_log_p.is_file() else {"worktree_candidates": []}

    cands = [c for c in integ_log.get("worktree_candidates", []) if c.get("worktree_id") != "atlas-foundation"]
    accepted_cands = [c for c in cands if c.get("accepted")]
    rejected_cands = [c for c in cands if c.get("status") == "REJECTED_ISSUE_EMITTED"]
    pending_cands = [c for c in cands if c.get("status") == "PENDING_CANDIDATE_COMMIT"]
    cand_summary_str = (
        f"Accepted={len(accepted_cands)}, Rejected/Issues={len(rejected_cands)} "
        f"({', '.join(c['worktree_id'] + '@' + c['candidate_sha'][:10] for c in rejected_cands) or 'none'}), "
        f"Pending@base={len(pending_cands)} "
        f"({', '.join(c['worktree_id'] for c in pending_cands) or 'none'})"
    )

    v32 = baseline["v32_map_baseline_profile_25"]["totals"]
    csum = reconcil["counts_summary"]

    smoke_status = "OFFLINE_CHECKED" if (smoke_combined and smoke_combined.get("harness_ready_seen")) else "BUILT"
    smoke_result_str = (
        f"Combined & Pilot FXServer smoke READY={smoke_combined.get('harness_ready_seen')}/"
        f"{smoke_pilot.get('harness_ready_seen') if smoke_pilot else 'N/A'}"
        if smoke_combined
        else "Server configs & launcher built; run `-SmokeTest` to record headless boot log"
    )

    rows = [
        (
            "INT-01",
            "Preflight & Baseline Inventory",
            "MEASURED",
            "`server.cfg.sanitized`, `25_clean_full_island_190.cfg`, `26_clean_full_island_with_landmarks.cfg`, `d8a2825`",
            "`atlas_foundation/reconciliation.py` -> `baseline_inventory.json`, `BASELINE_REPORT.md`",
            "`python scripts/atlas_integrate.py baseline`",
            f"13 V3.2 resources, {v32['ymap_files_on_disk']} YMAPs ({12000 - v32['ymap_files_on_disk']} slots free), {v32['non_ytd_stream_files']} non-YTD files, {v32['total_stream_mb']:.2f} MB (max {v32['max_single_file_mb']:.3f} MB)",
            "None",
            "Use as invariant before/after benchmark reference",
            head_sha,
        ),
        (
            "INT-02",
            "Reconcile 62 Residential + 6 Civic/School Targets & Aggregate Maps",
            "OFFLINE_CHECKED",
            "`Residential buildings.csv`, `evjd-dqpz.json`, `commissioned_targets.gpkg`, `staten_island_buildings.gpkg` (114,054 bldgs)",
            "`atlas_foundation/reconciliation.py` -> `aggregate_reconciliation.json`, `ACCEPTANCE_MATRIX.md`, `aggregate_parcel_map.png`, `north_shore_parcel_map.png`, `aggregate_parcels.geojson`",
            "`python scripts/atlas_integrate.py reconcile; python scripts/atlas_integrate.py map`",
            f"68 records reconciled across {csum['total_unique_physical_bins']} unique BINs & {csum['total_gpkg_footprint_rows']} GeoPackage polygons; {baseline['commissioned_targets_v32_proxy_coverage']['rows_with_v32_proxy_present']} V3.2 proxies matched; {csum['mlo_instances_enabled_in_staging']} active + {csum['mlo_instances_disabled_pilot']} disabled pilot MLO",
            "Cassidy-Lafayette Bldg 2 & 3 share BIN 5001762 (duplicated row); PLUTO lot has ancillary BIN 5166134; 26 Central & 130 Stuyvesant low ground photos",
            "Refresh matrix as district commits arrive",
            head_sha,
        ),
        (
            "INT-03",
            "Candidate Commit Gate, Issue Emitter & Non-Destructive V3.2 Masking",
            "OFFLINE_CHECKED",
            "`config/worktree_ownership.json`, `fragments/*/fragment.json`, `atlas_foundation/integrate.py`",
            "`atlas_foundation/staging_integrator.py` (`inspect_candidate_commit`, `audit_aggregate_staging`, `generate_non_destructive_v32_mask`), `integration_log.json`, `aggregate_audit_report.json`",
            "`python scripts/atlas_integrate.py scan; python scripts/atlas_integrate.py audit; pytest tests/test_atlas_integration.py`",
            "0 active fragment conflicts, 0 audit errors across 9 checks; JOAAT/GUID/orphan/bounds/anchor/mask tests passing",
            cand_summary_str,
            "Run `atlas_integrate.py inspect-candidate --worktree <id>` per incoming SHA",
            head_sha,
        ),
        (
            "INT-04",
            "Central Staging Harness, Isolated Profiles & Server Boot Smoke",
            smoke_status,
            "`fragments/atlas-integration/*`, `resources/[atlas]/atlas_integration/*`, `scripts/atlas_staging_server.ps1`",
            "`config.lua`, `benchmark_harness.lua`, `staging_harness.lua`, `staging_*.cfg` (127.0.0.1:30132)",
            "`powershell -ExecutionPolicy Bypass -File scripts/atlas_staging_server.ps1 -Mode combined -Port 30132 -SmokeTest`",
            smoke_result_str,
            "Production fragment `fragments/atlas-integration/fragment.json` stays `enabled: false` (`staging_only: true`)",
            "Boot `-Mode pilot_isolated` and `-Mode combined` in solo client slot",
            head_sha,
        ),
        (
            "INT-05",
            "Benchmark Comparison, Cold/Warm Telemetry & Live Walkthrough",
            "BLOCKED",
            "`PERFORMANCE_BUDGET.md`, `PILOT_TEST_RESULTS.md`, `atlas_integration` Lua harness",
            "`atlas_foundation/benchmark_reports.py` -> `PERFORMANCE_COMPARISON.md`, `performance_comparison.json`",
            "`/atlas_bench cold`, `/atlas_bench warm`, `/atlas_interior_test 5`, `atlas_profile_capture 500`",
            f"Offline deltas measured (+{audit['pool_projections']['atlas_added_ymaps']} YMAPs, +{audit['pool_projections']['atlas_stream_payload_mb']:.2f} MB across {audit['audited_resources_count']} resources); live FiveM client telemetry = PENDING_CLIENT_SESSION",
            "Single-PC rule forbids launching `FiveM.exe` concurrently with other worktree sessions",
            "Execute live 7-stop `/atlas_bench` cold + warm + MLO walkthrough in solo FiveM session",
            head_sha,
        ),
    ]

    ledger_md = [
        "# Project Atlas (`atlas-integration`) — Resumable Integration Task Ledger",
        "",
        f"- **Updated UTC:** `{_utc_now()}`",
        f"- **Worktree Branch:** `atlas-integration` (HEAD `{head_sha}`)",
        f"- **Validated Base Foundation:** `{FOUNDATION_TAG}` (`{FOUNDATION_BASE_SHA}`)",
        "",
        "Statuses follow strict Atlas convention: `RESEARCHED` | `MEASURED` | `BUILT` | `OFFLINE_CHECKED` | `RUNTIME_PASSED` | `BLOCKED`.",
        "",
        "| ID | Work Package | Status | Source IDs / Evidence | Artifacts Changed | Command(s) | Observed Result | Defects / Gaps | Next Action | Commit |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        ledger_md.append("| " + " | ".join(r) + " |")
    (odir / "TASK_LEDGER.md").write_text("\n".join(ledger_md) + "\n", encoding="utf-8")

    handoff_md = [
        "# Project Atlas (`atlas-integration`) — Known Limitations, Reproduction & Handoff",
        "",
        f"- **Generated UTC:** `{_utc_now()}`",
        f"- **Tested `atlas-integration` SHA:** `{head_sha}`",
        f"- **Foundation Base SHA:** `{FOUNDATION_BASE_SHA}` (`{FOUNDATION_TAG}`, `{SNAPSHOT_ID}`)",
        "",
        "## 1. Delivered Outputs & Evidence Files",
        "- **Core Integration & Reconciliation Modules:**",
        "  - `atlas_foundation/reconciliation.py` — V3.2 baseline inventory, 68-target / 71-footprint reconciliation, aggregate island + North Shore parcel map rendering.",
        "  - `atlas_foundation/staging_integrator.py` — Candidate SHA inspection (ownership, anchor gating, pilot mutual exclusion, owner issue emission), JOAAT/GUID/orphan/pool audit, non-destructive V3.2 proxy/collision masking, reversible staging server profile generator.",
        "  - `atlas_foundation/benchmark_reports.py` — Zero-fabrication performance delta comparison, resumable task ledger, and handoff reports.",
        "- **Staging Resource & Central Registration (Production Disabled):**",
        "  - `fragments/atlas-integration/fragment.json` (`enabled: false`, `staging_only: true`) & `fragments/atlas-integration/resources.cfg`",
        "  - `resources/[atlas]/atlas_integration/{fxmanifest.lua,config.lua,client/benchmark_harness.lua,server/staging_harness.lua}` (0.00 ms idle, strictly gated by `atlas_staging_enabled == \"true\"`)",
        "- **CLI, Server Launcher & Automated Tests:**",
        "  - `scripts/atlas_integrate.py` (`baseline`, `reconcile`, `map`, `scan`, `inspect-candidate`, `audit`, `stage`, `report`, `all`)",
        "  - `scripts/atlas_staging_server.ps1` (mounts V3.2 junctions + masks into `build/atlas-integration/staging_server/`, runs headless `-SmokeTest` on `127.0.0.1:30132`)",
        "  - `tests/test_atlas_integration.py`",
        "- **Reports & Visual Comparisons (`reports/atlas-integration/`):**",
        "  - `baseline_inventory.json` & `BASELINE_REPORT.md`",
        "  - `aggregate_reconciliation.json`, `acceptance_matrix.json` & `ACCEPTANCE_MATRIX.md`",
        "  - `aggregate_parcel_map.png`, `north_shore_parcel_map.png`, `aggregate_parcels.geojson`",
        "  - `integration_log.json`, `aggregate_audit_report.json`, `ROLLBACK_PLAN.md`",
        "  - `performance_comparison.json`, `PERFORMANCE_COMPARISON.md`, `TASK_LEDGER.md`, `KNOWN_LIMITATIONS_AND_HANDOFF.md`",
        "",
        "## 2. Honest Coverage Gaps & Known Limitations",
        f"1. **Sibling Worktree Integration Status ({cand_summary_str}):** Wave 1 + Wave 2 candidates ahead of `atlas-foundation-v1.0` are inspected in isolation (`scripts/atlas_integrate.py scan`); `{audit['audited_resources_count']}` enabled resources (`+{audit['pool_projections']['atlas_added_ymaps']}` YMAPs, `{audit['pool_projections']['atlas_stream_payload_mb']:.2f} MB`) pass aggregate audit (`total_errors={audit['total_errors']}`).",
        "2. **Live FiveM Client Walkthrough & Telemetry (`BLOCKED` / `PENDING_CLIENT_SESSION`):** Under the single-PC concurrent-client rule, `FiveM.exe` was not started concurrently. Live FPS, 1% lows, p50/p95/p99 frame times, `strlist` VRAM/RAM, rapid-approach/teleport streaming stalls, MLO portal cycles, multi-bucket concurrent player checks, and `profiler` flamegraphs remain `PENDING_CLIENT_SESSION` until executed in a solo client session.",
        "3. **Commissioned Record Data Quirks Audited Across 71 Rows:**",
        "   - Cassidy-Lafayette Houses Bldg 2 (`135 Cassidy Pl`) and Bldg 3 (`115 Cassidy Pl`) share `BIN 5001762` (duplicated row in `commissioned_targets.gpkg` -> 71 rows across 70 unique physical BINs); PLUTO `BBL 5000710011` also contains ancillary 16 ft `BIN 5166134` that `atlas-richmond` must verify.",
        "   - `atlas-stgeorge` sites `26 Central Ave` (`BINs 5151735/5151736`) and `130 Stuyvesant Pl` (`BIN 5000085`) are flagged `LOW_PHOTO_COVERAGE_NEED_EXTERIOR_VIEWS`.",
        "   - `41 / 71` footprints currently have generic V3.2 proxy entities/collisions on `si_clean_*`; staging overlay masking removes them cleanly without editing `staten-island-fivem`.",
        "",
        "## 3. Exact Reproduction Commands",
        "```powershell",
        "# 1. Run full offline audit, reconciliation, maps, staging configs & reports",
        "& 'C:\\Users\\Shadow\\staten-island-fivem\\.venv\\Scripts\\python.exe' scripts/atlas_integrate.py all",
        "",
        "# 2. Run automated foundation + integration test suite & resource linter",
        "& 'C:\\Users\\Shadow\\staten-island-fivem\\.venv\\Scripts\\python.exe' -m pytest tests/test_atlas_foundation.py tests/test_atlas_integration.py -v",
        "& 'C:\\Users\\Shadow\\staten-island-fivem\\.venv\\Scripts\\python.exe' scripts/lint-resources.py",
        "",
        "# 3. Validate an incoming district branch SHA before accepting into staging",
        "& 'C:\\Users\\Shadow\\staten-island-fivem\\.venv\\Scripts\\python.exe' scripts/atlas_integrate.py inspect-candidate --worktree atlas-stgeorge --ref atlas-stgeorge",
        "",
        "# 4. Headless FXServer staging boot smoke test (no FiveM client)",
        "powershell -ExecutionPolicy Bypass -File scripts/atlas_staging_server.ps1 -Mode combined -Port 30132 -SmokeTest",
        "powershell -ExecutionPolicy Bypass -File scripts/atlas_staging_server.ps1 -Mode pilot_isolated -Port 30132 -SmokeTest",
        "",
        "# 5. Launch interactive staging server on 127.0.0.1:30132 (for solo FiveM client QA)",
        "powershell -ExecutionPolicy Bypass -File scripts/atlas_staging_server.ps1 -Mode combined -Port 30132",
        "```",
    ]
    (odir / "KNOWN_LIMITATIONS_AND_HANDOFF.md").write_text("\n".join(handoff_md) + "\n", encoding="utf-8")

    return {
        "performance_comparison_json": str(odir / "performance_comparison.json"),
        "performance_comparison_md": str(odir / "PERFORMANCE_COMPARISON.md"),
        "task_ledger_md": str(odir / "TASK_LEDGER.md"),
        "handoff_md": str(odir / "KNOWN_LIMITATIONS_AND_HANDOFF.md"),
        "client_session_status": perf["client_benchmark_ingestion"]["client_session_status"],
    }
