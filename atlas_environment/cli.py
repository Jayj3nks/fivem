"""CLI runner for Worktree 08 (`atlas-environment`) audit, build, and offline validation."""

from __future__ import annotations

import argparse
import json

from atlas_environment.auditor import run_baseline_audit
from atlas_environment.backlog import build_backlog_and_reference_index
from atlas_environment.builder import build_environment_wave1
from atlas_environment.ferry_audit import run_ferry_audit
from atlas_environment.validator import run_full_validation_and_finalize


def main() -> int:
    parser = argparse.ArgumentParser(description="Project Atlas atlas-environment pipeline")
    parser.add_argument("--all", action="store_true", help="Run ferry audit, backlog, baseline, build, and validation")
    parser.add_argument("--fetch-ortho", action="store_true", help="Download missing NYS 2024 6-in ortho tiles")
    args = parser.parse_args()

    out: dict[str, object] = {}
    if args.all:
        out["ferry"] = run_ferry_audit()["terminal_exterior_vs_mlo_mismatch"]["yaw_discrepancy_deg"]
        out["baseline"] = run_baseline_audit()["total_baseline_defects"]
        out["build"] = build_environment_wave1()
        out["validation"] = run_full_validation_and_finalize()
    else:
        out["backlog"] = build_backlog_and_reference_index(fetch_ortho=args.fetch_ortho)
    print(json.dumps(out, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
