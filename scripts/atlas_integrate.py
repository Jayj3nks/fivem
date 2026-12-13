"""Project Atlas Worktree 09 (`atlas-integration`) — CLI Integration, Audit & Staging Runner."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from atlas_foundation.benchmark_reports import (
    generate_performance_comparison,
    generate_task_ledger_and_handoff,
)
from atlas_foundation.integrate import integrate_fragments
from atlas_foundation.reconciliation import (
    INTEGRATION_REPORTS_DIR,
    build_aggregate_reconciliation,
    capture_baseline_inventory,
    render_aggregate_parcel_map,
)
from atlas_foundation.staging_integrator import (
    audit_aggregate_staging,
    build_staging_server_profile,
    inspect_candidate_commit,
    scan_all_worktree_branches,
)


def main() -> int:
    ap = argparse.ArgumentParser(description="Project Atlas Integration & Staging CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("baseline", help="Record Fifth Boro + V3.2 + Phase 0 baseline inventory")
    sub.add_parser("reconcile", help="Reconcile 62 residential + 6 civic/school targets & MLOs")
    sub.add_parser("map", help="Render island-wide and North Shore aggregate parcel maps")
    sub.add_parser("scan", help="Scan all 9 worktree branches in dependency order")

    ic = sub.add_parser("inspect-candidate", help="Audit a single candidate branch or SHA in isolation")
    ic.add_argument("--worktree", required=True)
    ic.add_argument("--ref", default=None)

    au = sub.add_parser("audit", help="Run deep aggregate conflict/hash/collision/bounds/terrain audit")
    au.add_argument("--include-pilot", action="store_true")

    st = sub.add_parser("stage", help="Build reversible staging server profiles and V3.2 replacement mask")
    st.add_argument("--disable-worktree", action="append", default=[])
    st.add_argument("--port", type=int, default=30132)

    sub.add_parser("report", help="Generate performance comparison, task ledger, and handoff docs")

    all_p = sub.add_parser("all", help="Run full offline integration pipeline end-to-end")
    all_p.add_argument("--disable-worktree", action="append", default=[])
    all_p.add_argument("--port", type=int, default=30132)

    args = ap.parse_args()

    if args.cmd == "baseline":
        res = capture_baseline_inventory()
        print(json.dumps(res["v32_map_baseline_profile_25"]["totals"], indent=2))
        return 0

    if args.cmd == "reconcile":
        res = build_aggregate_reconciliation()
        print(json.dumps(res["counts_summary"], indent=2))
        return 0

    if args.cmd == "map":
        res = render_aggregate_parcel_map()
        print(json.dumps(res, indent=2))
        return 0

    if args.cmd == "scan":
        res = scan_all_worktree_branches()
        print(json.dumps({"worktrees_scanned": len(res["worktree_candidates"])}, indent=2))
        return 0

    if args.cmd == "inspect-candidate":
        res = inspect_candidate_commit(args.worktree, candidate_ref=args.ref)
        print(json.dumps(res, indent=2))
        return 0 if (res.get("accepted") or res.get("status") == "PENDING_CANDIDATE_COMMIT") else 1

    if args.cmd == "audit":
        res = audit_aggregate_staging(include_disabled_pilot_audit=args.include_pilot)
        print(json.dumps({k: res[k] for k in ("valid", "total_errors", "total_warnings", "pool_projections", "checks")}, indent=2))
        return 0 if res["valid"] else 1

    if args.cmd == "stage":
        res = build_staging_server_profile(disabled_worktrees=args.disable_worktree, port=args.port)
        print(json.dumps(res, indent=2))
        return 0

    if args.cmd == "report":
        p = generate_performance_comparison()
        h = generate_task_ledger_and_handoff()
        print(json.dumps({"performance_status": p["client_benchmark_ingestion"]["client_session_status"], "docs": h}, indent=2))
        return 0

    if args.cmd == "all":
        b = capture_baseline_inventory()
        r = build_aggregate_reconciliation()
        m = render_aggregate_parcel_map()
        s = scan_all_worktree_branches()
        integ = integrate_fragments()
        v32_totals = b["v32_map_baseline_profile_25"]["totals"]
        aud = audit_aggregate_staging(
            v32_baseline_ymap_count=v32_totals["ymap_files_on_disk"],
            v32_baseline_non_ytd_count=v32_totals["non_ytd_stream_files"],
        )
        stg = build_staging_server_profile(disabled_worktrees=args.disable_worktree, port=args.port)
        perf = generate_performance_comparison()
        handoff = generate_task_ledger_and_handoff()
        summary = {
            "baseline_ymaps": v32_totals["ymap_files_on_disk"],
            "reconciled_records": r["counts_summary"]["commissioned_target_records_total"],
            "reconciled_footprints": r["counts_summary"]["total_gpkg_footprint_rows"],
            "maps": m,
            "fragments_valid": integ["valid"],
            "aggregate_audit_valid": aud["valid"],
            "aggregate_audit_errors": aud["total_errors"],
            "staging_port": stg["port"],
            "branches_scanned": len(s["worktree_candidates"]),
            "client_benchmark_status": perf["client_benchmark_ingestion"]["client_session_status"],
            "handoff_docs": handoff,
        }
        (INTEGRATION_REPORTS_DIR / "pipeline_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(json.dumps(summary, indent=2))
        return 0 if (integ["valid"] and aud["valid"]) else 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
