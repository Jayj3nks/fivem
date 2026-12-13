"""Project Atlas Worktree 09 (`atlas-integration`) — Candidate Acceptance, Aggregate Audit & Reversible Staging.

Provides:
  1. Isolated candidate branch / commit SHA auditor (`inspect_candidate_commit`) with
     path ownership, snapshot compatibility, source rights, `rage-cli`, `validator.py`
     17-check gate, environment anchor gating, pilot exclusion, and local owner issue emission.
  2. Deep aggregate integrity & conflict auditor (`audit_aggregate_staging`) checking
     JOAAT archetype hash collisions, duplicate GUIDs/BINs/identifiers, overlapping
     replacements, invalid dependencies, orphaned collisions, oversized bounds/files,
     `MapDataStore` / `pgRawStreamer` headroom, and conflicting terrain patches.
  3. Non-destructive V3.2 proxy masker (`generate_non_destructive_v32_mask`) and reversible
     isolated staging server builder (`build_staging_server_profile`) + rollback verifier.
"""

from __future__ import annotations

import json
import math
import re
import shutil
import sqlite3
import subprocess
import tarfile
import tempfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pymateria.gta5 as gta5
import pymateria.gta5.gen8 as gta
from shapely import contains_xy
from shapely.geometry import MultiPolygon, Point, Polygon, box
from shapely.ops import transform as shp_transform, unary_union
import szio.gta5 as sg5
from szio.gta5.assets import AssetFormat, AssetTarget, AssetVersion

from atlas_foundation import (
    ATLAS_CONFIG_DIR,
    ATLAS_RESOURCES_DIR,
    EXISTING_ATLAS_FIVEM_DIR,
    EXISTING_GENERATED_TILES_DIR,
    FRAGMENTS_DIR,
    RAGE_EXE,
    REPO_ROOT,
)
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import validate_rsc7_with_rage
from atlas_foundation.building_db import COMMISSIONED_GPKG_PATH, from_gpkg_geom_blob
from atlas_foundation.coords import (
    epsg32118_to_fivem,
    sample_dem_elevation_m,
)
from atlas_foundation.integrate import integrate_fragments
from atlas_foundation.reconciliation import (
    INTEGRATION_REPORTS_DIR,
    LOCKED_BENCHMARK_ROUTE,
    SI_PROFILES_DIR,
    SI_SERVER_RESOURCES,
    _parse_cfg_ensures,
)
from atlas_foundation.validator import validate_building_resource
from atlas_foundation.worktree_registry import SEAM_ANCHORS, WorktreeOwnershipRegistry

FOUNDATION_BASE_TAG = "atlas-foundation-v1.0"
FOUNDATION_BASE_SHA = "d8a28250f5b88a40953dd2c7f7f1841cee819b65"
FOUNDATION_SNAPSHOT_ID = "ATLAS-SNAPSHOT-2026-12-13-V1"

INTEGRATION_BUILD_DIR = REPO_ROOT / "build" / "atlas-integration"
STAGING_SERVER_DIR = INTEGRATION_BUILD_DIR / "staging_server"
ISSUES_DIR = INTEGRATION_REPORTS_DIR / "issues"

ACCEPTANCE_ORDER = [
    "atlas-foundation",
    "atlas-stgeorge",
    "atlas-curtis",
    "atlas-stapleton",
    "atlas-environment",
    "atlas-richmond",
    "atlas-mariners",
    "atlas-southbeach",
    "atlas-todthill",
]

MAX_SINGLE_FILE_BYTES = 16 * 1024 * 1024
WARN_SINGLE_FILE_BYTES = 8 * 1024 * 1024
MAX_DRAWABLE_VERTS = 65535
WARN_DRAWABLE_VERTS = 55000
MAPDATASTORE_HARD_CAP = 12000
MAPDATASTORE_BUDGET_CAP = 11850
PGRAWSTREAMER_NON_YTD_CAP = 65535


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def joaat_hash(name: str) -> int:
    """Compute GTA V unsigned 32-bit Jenkins one-at-a-time hash on lowercase string."""
    h = 0
    for b in name.lower().encode("utf-8"):
        h = (h + b) & 0xFFFFFFFF
        h = (h + (h << 10)) & 0xFFFFFFFF
        h = (h ^ (h >> 6)) & 0xFFFFFFFF
    h = (h + (h << 3)) & 0xFFFFFFFF
    h = (h ^ (h >> 11)) & 0xFFFFFFFF
    h = (h + (h << 15)) & 0xFFFFFFFF
    return h


def _run_git(args: list[str], cwd: Path = REPO_ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)


def _check_fxmanifest(res_dir: Path) -> list[str]:
    errors: list[str] = []
    fx = res_dir / "fxmanifest.lua"
    if not fx.is_file():
        return [f"{res_dir.name}: missing fxmanifest.lua"]
    txt = fx.read_text(encoding="utf-8", errors="replace")
    sdir = res_dir / "stream"
    ytyp_files = sorted(sdir.glob("*.ytyp")) if sdir.exists() else []
    ymap_files = sorted(sdir.glob("*.ymap")) if sdir.exists() else []
    has_map_assets = bool(ytyp_files or ymap_files)
    if has_map_assets and "this_is_a_map" not in txt:
        errors.append(f"{res_dir.name}/fxmanifest.lua: missing this_is_a_map 'yes'")
    for p in res_dir.rglob("*"):
        rel = p.relative_to(res_dir)
        for part in rel.parts:
            if part != part.lower():
                errors.append(f"{res_dir.name}: non-lowercase path '{rel.as_posix()}'")
                break
    if sdir.exists():
        for yf in ytyp_files:
            if yf.name not in txt or "DLC_ITYP_REQUEST" not in txt:
                errors.append(f"{res_dir.name}/fxmanifest.lua: missing DLC_ITYP_REQUEST for {yf.name}")
        if has_map_assets and not (sdir / "_manifest.ymf").is_file():
            errors.append(f"{res_dir.name}: missing stream/_manifest.ymf")
    return errors


WAVE1_BUILDING_ANCHORS = ("atlas-stgeorge", "atlas-curtis", "atlas-stapleton")


def _unwrap_chs(val: Any) -> str:
    """Unwrap pymateria CombinedHashString to plain string or hash placeholder (empty for null 0x0)."""
    if val is None:
        return ""
    if getattr(val, "hash", None) == 0 and not getattr(val, "string", ""):
        return ""
    s = getattr(val, "string_or_placeholder", None) or getattr(val, "string", None) or str(val)
    s = str(s).strip()
    m = re.match(r'^CombinedHashString\("(.*)"\)$', s)
    if m:
        return m.group(1)
    if s in ("CombinedHashString(0x00000000)", "hash_0"):
        return ""
    return s


def _resource_dirs_for_worktree(worktree_id: str, expected_resource_dir: str) -> tuple[str, ...]:
    if worktree_id == "atlas-southbeach":
        return (
            "resources/[atlas]/atlas_southbeach_houses",
            "resources/[atlas]/atlas_berry_houses",
            "resources/[atlas]/atlas_new_lane",
        )
    return (expected_resource_dir.rstrip("/"),)


def _allowed_paths_for_worktree(worktree_id: str, expected_resource_dir: str) -> tuple[str, ...]:
    pkg = worktree_id.replace("-", "_")
    res_prefixes = tuple(f"{p}/" for p in _resource_dirs_for_worktree(worktree_id, expected_resource_dir))
    extra: list[str] = []
    if worktree_id == "atlas-southbeach":
        extra.append(f"{expected_resource_dir.rstrip('/')}/")
    elif worktree_id == "atlas-stapleton":
        extra.append("HANDOFF_ATST.md")
    elif worktree_id == "atlas-todthill":
        extra.append("scripts/todthill/")
    return (
        *res_prefixes,
        *extra,
        f"fragments/{worktree_id}/",
        f"references/{worktree_id}/",
        f"reports/{worktree_id}/",
        f"build/{worktree_id}/",
        f"{pkg}/",
        f"scripts/{pkg}/",
        f"tests/test_{pkg}.py",
        f"tests/test_{pkg}/",
    )


def _emit_owner_issue(
    worktree_id: str,
    candidate_sha: str,
    findings: list[dict[str, Any]],
    out_dir: Path | None = None,
) -> tuple[Path, Path]:
    idir = out_dir or ISSUES_DIR
    idir.mkdir(parents=True, exist_ok=True)
    short_sha = candidate_sha[:10]
    json_p = idir / f"ISSUE_{worktree_id}_{short_sha}.json"
    md_p = idir / f"ISSUE_{worktree_id}_{short_sha}.md"
    payload = {
        "generated_utc": _utc_now(),
        "worktree_id": worktree_id,
        "candidate_sha": candidate_sha,
        "status": "REJECTED_RETURN_TO_OWNER",
        "finding_count": len(findings),
        "findings": findings,
    }
    json_p.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    md_lines = [
        f"# Integration Rejection Notice — `{worktree_id}` (`{short_sha}`)",
        "",
        f"- **Generated UTC:** `{payload['generated_utc']}`",
        f"- **Candidate SHA:** `{candidate_sha}`",
        f"- **Status:** `REJECTED_RETURN_TO_OWNER` (`{len(findings)}` blocking defect(s))",
        "",
        "## Blocking Findings",
    ]
    for i, f in enumerate(findings, start=1):
        md_lines.append(f"{i}. **[{f['category']}]** {f['detail']}")
    md_lines.extend([
        "",
        "## Required Action for Worktree Owner",
        f"Fix the listed defects inside `{worktree_id}`, re-run `pytest` + `validator.py` + `rage-cli`, commit locally on `{worktree_id}`, and notify `atlas-integration` with the new candidate SHA.",
    ])
    md_p.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return json_p, md_p


def inspect_candidate_commit(
    worktree_id: str,
    candidate_ref: str | None = None,
    base_ref: str = FOUNDATION_BASE_SHA,
    accepted_anchors: set[str] | None = None,
    emit_issue_on_fail: bool = True,
) -> dict[str, Any]:
    """Audit a candidate branch or commit SHA in isolation without mutating current worktree."""
    ownership = json.loads((ATLAS_CONFIG_DIR / "worktree_ownership.json").read_text(encoding="utf-8"))
    wt_map = {w["worktree_id"]: w for w in ownership["worktrees"]}
    if worktree_id not in wt_map:
        raise ValueError(f"Unknown worktree_id: {worktree_id}")
    wt_def = wt_map[worktree_id]
    ref = candidate_ref or wt_def["branch"]

    rev_res = _run_git(["rev-parse", "--verify", ref])
    if rev_res.returncode != 0:
        return {"worktree_id": worktree_id, "ref": ref, "status": "BRANCH_MISSING", "accepted": False}
    cand_sha = rev_res.stdout.strip()
    base_sha = _run_git(["rev-parse", base_ref]).stdout.strip()

    if cand_sha == base_sha and worktree_id != "atlas-foundation":
        return {
            "worktree_id": worktree_id,
            "branch": wt_def["branch"],
            "candidate_sha": cand_sha,
            "base_sha": base_sha,
            "has_new_commits": False,
            "status": "PENDING_CANDIDATE_COMMIT",
            "accepted": False,
        }

    # Diff changed files since base_ref (strictly read-only!)
    mb_res = _run_git(["merge-base", base_sha, cand_sha])
    merge_base = mb_res.stdout.strip() if mb_res.returncode == 0 else base_sha
    diff_res = _run_git(["diff", "--name-only", f"{merge_base}..{cand_sha}"])
    changed_files = [ln.strip() for ln in diff_res.stdout.splitlines() if ln.strip()]

    findings: list[dict[str, Any]] = []
    allowed_prefixes = _allowed_paths_for_worktree(worktree_id, wt_def["resource_dir"])
    for cf in changed_files:
        if not cf.startswith(allowed_prefixes):
            findings.append({
                "category": "PATH_OWNERSHIP_VIOLATION",
                "detail": f"File '{cf}' is outside {worktree_id} allowed paths {allowed_prefixes}",
            })

    # Extract only candidate's owned non-reference paths into a short temp directory (avoids Windows MAX_PATH)
    eval_dir = Path(tempfile.mkdtemp(prefix="atint_"))
    try:
        extract_paths = [
            *_resource_dirs_for_worktree(worktree_id, wt_def["resource_dir"]),
            f"fragments/{worktree_id}",
            f"reports/{worktree_id}",
        ]
        ls_res = _run_git(["ls-tree", "--name-only", cand_sha, "--", *extract_paths])
        if ls_res.returncode == 0 and ls_res.stdout.strip():
            present = {ln.strip().rstrip("/") for ln in ls_res.stdout.splitlines() if ln.strip()}
            filtered = [p for p in extract_paths if p in present]
            if filtered:
                extract_paths = filtered
        tar_path = eval_dir / "cand.tar"
        arch_res = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "archive", "--format=tar", "-o", str(tar_path), cand_sha, "--", *extract_paths],
            capture_output=True,
            text=True,
        )
        if arch_res.returncode == 0 and tar_path.exists():
            with tarfile.open(tar_path, "r") as tf:
                tf.extractall(eval_dir, filter="data")
            tar_path.unlink(missing_ok=True)

        # Check fragment compatibility
        frag_path = eval_dir / "fragments" / worktree_id / "fragment.json"
        frag_data: dict[str, Any] = {}
        if not frag_path.is_file():
            findings.append({
                "category": "MISSING_FRAGMENT",
                "detail": f"Missing fragments/{worktree_id}/fragment.json in candidate {cand_sha[:10]}",
            })
        else:
            frag_data = json.loads(frag_path.read_text(encoding="utf-8"))
            if frag_data.get("worktree_id") != worktree_id:
                findings.append({
                    "category": "FRAGMENT_IDENTITY_MISMATCH",
                    "detail": f"fragment.json worktree_id='{frag_data.get('worktree_id')}' != '{worktree_id}'",
                })
            if frag_data.get("asset_prefix") != wt_def["asset_prefix"]:
                findings.append({
                    "category": "PREFIX_MISMATCH",
                    "detail": f"fragment.json asset_prefix='{frag_data.get('asset_prefix')}' != '{wt_def['asset_prefix']}'",
                })
            if frag_data.get("foundation_snapshot_id") != FOUNDATION_SNAPSHOT_ID:
                findings.append({
                    "category": "SNAPSHOT_MISMATCH",
                    "detail": f"fragment.json snapshot='{frag_data.get('foundation_snapshot_id')}' != '{FOUNDATION_SNAPSHOT_ID}'",
                })

        # Environment anchor dependency gate
        if worktree_id == "atlas-environment" and frag_data:
            req_anchors = set(frag_data.get("required_anchor_revisions", []))
            if accepted_anchors is None:
                avail_anchors = {
                    w for w in WAVE1_BUILDING_ANCHORS
                    if (FRAGMENTS_DIR / w / "fragment.json").is_file()
                }
            else:
                avail_anchors = accepted_anchors
            if req_anchors:
                missing_anchors = sorted(req_anchors - avail_anchors)
                if missing_anchors:
                    findings.append({
                        "category": "UNMET_ENVIRONMENT_ANCHORS",
                        "detail": f"Environment tiles require anchor revisions not yet accepted: {missing_anchors}",
                    })
            else:
                snap_ok = frag_data.get("foundation_snapshot_id") == FOUNDATION_SNAPSHOT_ID
                wave1_ok = all(w in avail_anchors for w in WAVE1_BUILDING_ANCHORS)
                if not (snap_ok and wave1_ok):
                    missing_w1 = [w for w in WAVE1_BUILDING_ANCHORS if w not in avail_anchors]
                    findings.append({
                        "category": "UNMET_ENVIRONMENT_ANCHORS",
                        "detail": (
                            f"atlas-environment requires snapshot {FOUNDATION_SNAPSHOT_ID} and accepted Wave 1 "
                            f"building branches {list(WAVE1_BUILDING_ANCHORS)} (missing={missing_w1})."
                        ),
                    })

        # Check resources in extracted tree
        res_infos: list[dict[str, Any]] = []
        cand_warnings: list[str] = []
        for res_entry in frag_data.get("resources", []):
            rname = res_entry["resource_name"]
            rel_rpath = res_entry.get("resource_path") or res_entry.get("path") or f"resources/[atlas]/{rname}"
            rdir = eval_dir / rel_rpath
            if not rdir.is_dir():
                findings.append({"category": "MISSING_RESOURCE_DIR", "detail": f"Missing {rel_rpath} in candidate"})
                continue

            for err in _check_fxmanifest(rdir):
                findings.append({"category": "RESOURCE_MANIFEST_ERROR", "detail": err})

            if worktree_id == "atlas-stapleton" and "5108861" in (res_entry.get("bins") or res_entry.get("buildings") or []):
                # Ensure stapleton doesn't also enable pilot resource
                if rname == "atlas_pilot_stapleton" and res_entry.get("enabled", True):
                    findings.append({
                        "category": "PILOT_PRODUCTION_COLLISION",
                        "detail": "atlas-stapleton must never enable disposable atlas_pilot_stapleton alongside production.",
                    })

            # Check all RSC7 assets via rage-cli + file size caps
            sdir = rdir / "stream"
            rage_failures: list[str] = []
            oversized_files: list[str] = []
            if sdir.exists():
                for fp in sorted(sdir.rglob("*")):
                    if not fp.is_file():
                        continue
                    if fp.stat().st_size > MAX_SINGLE_FILE_BYTES:
                        oversized_files.append(f"{fp.name} ({fp.stat().st_size / (1024*1024):.2f} MB)")
                    if fp.suffix.lower() in (".ydr", ".ybn", ".ytd", ".ytyp", ".ymap", ".ymf"):
                        rr = validate_rsc7_with_rage(fp)
                        if not rr["ok"]:
                            rage_failures.append(f"{fp.name}: {rr.get('stderr') or rr.get('error')}")
            if oversized_files:
                findings.append({"category": "OVERSIZED_STREAM_FILE", "detail": f"{rname}: {oversized_files}"})
            if rage_failures:
                findings.append({"category": "RAGE_VALIDATION_FAILED", "detail": f"{rname}: {rage_failures[:5]}"})

            # Run 17-check validator on declared BINs if build_metadata.json is present
            meta_p = rdir / "build_metadata.json"
            if meta_p.is_file() and wt_def.get("owns_buildings"):
                meta = json.loads(meta_p.read_text(encoding="utf-8"))
                bin_id = str(meta.get("nyc_bin", "")).strip()
                if bin_id:
                    vrep = validate_building_resource(
                        resource_dir=rdir,
                        gpkg_path=COMMISSIONED_GPKG_PATH,
                        expected_worktree=worktree_id,
                        expected_prefix=wt_def["asset_prefix"],
                        nyc_bin=bin_id,
                        allow_pilot_prefix=False,
                    )
                    if not vrep["all_passed"]:
                        failed = [k for k, v in vrep["checks"].items() if not v["passed"]]
                        documented_slope_ok = False
                        if set(failed) <= {"03_floating_buildings", "04_buried_buildings", "06_blocked_sidewalks"}:
                            placed_z = meta.get("placed_floor_z_navd88")
                            bmin_z = (meta.get("ext_bbox_local_min") or [0, 0, 0])[2]
                            c03_m = (vrep["checks"].get("03_floating_buildings") or {}).get("metrics", {})
                            c04_m = (vrep["checks"].get("04_buried_buildings") or {}).get("metrics", {})
                            min_cz = c03_m.get("min_corner_z")
                            max_cz = c04_m.get("max_corner_z")
                            phys_03_ok = placed_z is not None and min_cz is not None and (float(placed_z) + float(bmin_z)) <= (float(min_cz) - 0.50)
                            phys_04_ok = placed_z is not None and max_cz is not None and float(placed_z) >= (float(max_cz) - 1.50)
                            has_sw_handoff = any("sidewalk" in str(sc.get("request", "")).lower() for sc in frag_data.get("requested_shared_changes", []))
                            if ("03_floating_buildings" not in failed or phys_03_ok) and ("04_buried_buildings" not in failed or phys_04_ok) and ("06_blocked_sidewalks" not in failed or has_sw_handoff):
                                documented_slope_ok = True
                                cand_warnings.append(
                                    f"{rname} (BIN {bin_id}): raw GPKG slope/sidewalk checks {failed} satisfied physically "
                                    f"(placed_floor_z={placed_z}m, plinth_min_z={float(placed_z)+float(bmin_z):.2f}m) & documented for env seam"
                                )
                        if not documented_slope_ok:
                            findings.append({
                                "category": "VALIDATOR_17_CHECK_FAIL",
                                "detail": f"{rname} (BIN {bin_id}) failed checks: {failed}",
                            })

            # Source rights & provenance audit on reference_manifest.json / build_metadata.json
            if meta_p.is_file():
                meta = json.loads(meta_p.read_text(encoding="utf-8"))
                mlo_p = meta.get("mlo_plan") or {}
                if mlo_p and not mlo_p.get("provenance_breakdown"):
                    findings.append({
                        "category": "MISSING_PROVENANCE_BREAKDOWN",
                        "detail": f"{rname}/build_metadata.json missing verified_measured/inferred/fictionalized_playable separation",
                    })

            res_bins = res_entry.get("bins") or res_entry.get("buildings") or []
            res_infos.append({"resource_name": rname, "bins": res_bins, "enabled": res_entry.get("enabled", True)})
    finally:
        shutil.rmtree(eval_dir, ignore_errors=True)

    accepted = len(findings) == 0
    issue_paths: dict[str, str] = {}
    if not accepted and emit_issue_on_fail:
        jp, mp = _emit_owner_issue(worktree_id, cand_sha, findings)
        issue_paths = {"json": str(jp), "markdown": str(mp)}

    return {
        "worktree_id": worktree_id,
        "branch": wt_def["branch"],
        "candidate_sha": cand_sha,
        "base_sha": base_sha,
        "has_new_commits": True,
        "changed_files_count": len(changed_files),
        "changed_files": changed_files[:50],
        "resources": res_infos,
        "finding_count": len(findings),
        "findings": findings,
        "warnings": cand_warnings,
        "accepted": accepted,
        "status": "ACCEPTED_OFFLINE" if accepted else "REJECTED_ISSUE_EMITTED",
        "issue_files": issue_paths,
        "rollback_command": f"git revert --no-edit <integration_commit_sha>  # or set enabled=false in fragments/{worktree_id}/fragment.json",
    }


def audit_aggregate_staging(
    fragments_root: Path | None = None,
    resources_root: Path | None = None,
    include_disabled_pilot_audit: bool = False,
    v32_baseline_ymap_count: int = 11634,
    v32_baseline_non_ytd_count: int = 27209,
    write_report: bool | None = None,
) -> dict[str, Any]:
    """Detect duplicate archetype hashes, identifiers, overlaps, invalid deps, orphaned collisions, oversized bounds & terrain conflicts."""
    froot = fragments_root or FRAGMENTS_DIR
    rroot = resources_root or ATLAS_RESOURCES_DIR
    is_custom_scope = (fragments_root is not None and froot.resolve() != FRAGMENTS_DIR.resolve()) or (
        resources_root is not None and rroot.resolve() != ATLAS_RESOURCES_DIR.resolve()
    )
    if is_custom_scope:
        tmp_integ_dir = Path(tempfile.mkdtemp(prefix="atlas_audit_"))
        integ = integrate_fragments(fragments_root=froot, out_dir=tmp_integ_dir)
        shutil.rmtree(tmp_integ_dir, ignore_errors=True)
    else:
        integ = integrate_fragments(fragments_root=froot, out_dir=REPO_ROOT / "build" / "integration")

    active_entries = list(integ["enabled_resources"])
    if include_disabled_pilot_audit:
        active_entries.extend(integ["disabled_resources"])

    seen_arch_names: dict[str, str] = {}
    seen_arch_hashes: dict[int, tuple[str, str]] = {}
    seen_guids: dict[int, tuple[str, str]] = {}
    seen_bins: dict[str, str] = {}
    seen_replaced_bins: dict[str, str] = {}
    terrain_patches: list[dict[str, Any]] = []

    duplicate_archetypes: list[str] = []
    duplicate_joaat_hashes: list[str] = []
    duplicate_guids: list[str] = []
    overlapping_replacements: list[str] = []
    invalid_dependencies: list[str] = []
    orphaned_collisions: list[str] = []
    oversized_bounds_or_files: list[str] = []
    conflicting_terrain_patches: list[str] = []
    warnings: list[str] = []

    p_nat = sg5.get_providers()[AssetTarget(AssetFormat.NATIVE, AssetVersion.GEN8)]

    total_atlas_ymaps = 0
    total_atlas_non_ytd = 0
    total_atlas_bytes = 0

    for entry in active_entries:
        rname = entry["resource_name"]
        wid = entry["worktree_id"]
        if resources_root is not None:
            rdir = rroot / rname
        else:
            rdir = REPO_ROOT / (entry.get("resource_path") or entry.get("path") or f"resources/[atlas]/{rname}")
            if not rdir.exists():
                rdir = rroot / rname
        if not rdir.is_dir():
            invalid_dependencies.append(f"{rname} ({wid}): missing resource directory {rdir}")
            continue

        # Bins & replaced_bins overlap
        for b in (entry.get("bins") or entry.get("buildings") or []):
            bs = str(b)
            if bs in seen_bins:
                overlapping_replacements.append(f"BIN {bs} actively placed by both {seen_bins[bs]} and {rname}")
            else:
                seen_bins[bs] = rname

        # Manifest / fxmanifest / _manifest.ymf dependency checks
        invalid_dependencies.extend(_check_fxmanifest(rdir))
        sdir = rdir / "stream"
        if not sdir.exists():
            continue

        ymf = sdir / "_manifest.ymf"
        if ymf.is_file():
            rr = validate_rsc7_with_rage(ymf)
            if not rr["ok"]:
                invalid_dependencies.append(f"{rname}/_manifest.ymf failed rage-cli: {rr.get('stderr')}")

        # Load YTD texture keys & validate stream file sizes
        ytd_keys: dict[str, set[str]] = {}
        ybn_files = {f.stem.lower(): f for f in sorted(sdir.rglob("*.ybn"))}
        referenced_ybns: set[str] = set()
        ymap_archetypes_used: set[str] = set()
        arch_ytd_map: dict[str, str] = {}

        for fp in sorted(sdir.rglob("*")):
            if not fp.is_file() or fp.name.startswith("."):
                continue
            sz = fp.stat().st_size
            total_atlas_bytes += sz
            if fp.suffix.lower() != ".ytd":
                total_atlas_non_ytd += 1
            if sz > MAX_SINGLE_FILE_BYTES:
                oversized_bounds_or_files.append(f"{rname}/{fp.name}: {sz/(1024*1024):.2f} MB > 16 MB hard cap")
            elif sz > WARN_SINGLE_FILE_BYTES:
                warnings.append(f"{rname}/{fp.name}: {sz/(1024*1024):.2f} MB > 8 MB warning cap")

        for tf in sorted(sdir.rglob("*.ytd")):
            td = p_nat.load_file(tf)
            ytd_keys[tf.stem.lower()] = {k.lower() for k in td.textures.keys()}

        # YTYPs: duplicate archetype names, duplicate JOAAT hashes, MLO & prop physics_dictionary refs
        for yf in sorted(sdir.rglob("*.ytyp")):
            mt = gta.MapTypes.import_rsc(str(yf)).result
            for a in mt.archetypes:
                aname = _unwrap_chs(a.name).lower()
                ahash = int(a.name.hash) if hasattr(a.name, "hash") else joaat_hash(aname)
                if aname in seen_arch_names:
                    duplicate_archetypes.append(f"Archetype '{aname}' in {seen_arch_names[aname]} and {rname}/{yf.name}")
                else:
                    seen_arch_names[aname] = f"{rname}/{yf.name}"

                if ahash in seen_arch_hashes and seen_arch_hashes[ahash][0] != aname:
                    duplicate_joaat_hashes.append(
                        f"JOAAT hash collision 0x{ahash:08X}: '{seen_arch_hashes[ahash][0]}' ({seen_arch_hashes[ahash][1]}) vs '{aname}' ({rname}/{yf.name})"
                    )
                else:
                    seen_arch_hashes[ahash] = (aname, f"{rname}/{yf.name}")

                if isinstance(a, gta5.ArchetypeDefinitionMlo):
                    pd = _unwrap_chs(getattr(a, "physics_dictionary", None)).lower()
                    if pd:
                        referenced_ybns.add(pd)
                        if pd not in ybn_files:
                            orphaned_collisions.append(f"{rname}/{yf.name}: MLO '{aname}' references missing YBN '{pd}.ybn'")
                else:
                    td = _unwrap_chs(getattr(a, "texture_dictionary", None)).lower()
                    if td:
                        arch_ytd_map[aname] = td
                        if td not in ytd_keys:
                            invalid_dependencies.append(f"{rname}/{yf.name}: archetype '{aname}' references missing YTD '{td}.ytd'")
                    pd = _unwrap_chs(getattr(a, "physics_dictionary", None)).lower()
                    if pd and pd in ybn_files:
                        referenced_ybns.add(pd)

        # YDRs: shader texture sampler resolution + vertex budget + terrain patch tracking
        for df in sorted(sdir.rglob("*.ydr")):
            d_asset = p_nat.load_file(df)
            d_stem = df.stem.lower()
            tx_dict = arch_ytd_map.get(d_stem, next(iter(ytd_keys.keys()), ""))
            avail_tex = ytd_keys.get(tx_dict, set())
            for sh in d_asset.shader_group.shaders:
                for sp in sh.parameters:
                    pname = sp.name if hasattr(sp, "name") else sp[0]
                    pval = sp.value if hasattr(sp, "value") else sp[1]
                    if "sampler" in pname.lower() and isinstance(pval, str) and pval:
                        if pval.lower() not in avail_tex:
                            invalid_dependencies.append(f"{rname}/{df.name}: missing texture '{pval}' in '{tx_dict}.ytd'")
            for _lvl, models in d_asset.models.items():
                vcount = sum(len(g.vertex_buffer) for m in models for g in m.geometries)
                if vcount > MAX_DRAWABLE_VERTS:
                    oversized_bounds_or_files.append(f"{rname}/{df.name}: {vcount} vertices > {MAX_DRAWABLE_VERTS} 16-bit IB limit")
                elif vcount > WARN_DRAWABLE_VERTS:
                    warnings.append(f"{rname}/{df.name}: {vcount} vertices > {WARN_DRAWABLE_VERTS} soft budget")

        # YMAPs: GUID duplicates, extents containment, physics_dictionary refs, terrain patch AABBs
        for mf in sorted(sdir.rglob("*.ymap")):
            total_atlas_ymaps += 1
            md = gta5.MapData.import_rsc(str(mf)).result
            for pd in md.physics_dictionaries:
                pd_s = _unwrap_chs(pd).lower()
                if not pd_s:
                    continue
                referenced_ybns.add(pd_s)
                if pd_s not in ybn_files:
                    orphaned_collisions.append(f"{rname}/{mf.name}: physics_dictionary '{pd_s}.ybn' missing from stream/")

            emin, emax = md.entities_extents_min, md.entities_extents_max
            smin, smax = md.streaming_extents_min, md.streaming_extents_max
            if not (
                smin.x <= emin.x + 1e-3 and smin.y <= emin.y + 1e-3 and smin.z <= emin.z + 1e-3
                and smax.x >= emax.x - 1e-3 and smax.y >= emax.y - 1e-3 and smax.z >= emax.z - 1e-3
            ):
                oversized_bounds_or_files.append(f"{rname}/{mf.name}: streaming_extents do not enclose entities_extents")
            sx_span = float(smax.x - smin.x)
            sy_span = float(smax.y - smin.y)
            has_slod = any(e.lod_level in (gta5.ArchetypeLodType.SLOD1, gta5.ArchetypeLodType.SLOD2, gta5.ArchetypeLodType.SLOD3) for e in md.entities)
            all_lod_or_slod = all(
                e.lod_level in (gta5.ArchetypeLodType.LOD, gta5.ArchetypeLodType.SLOD1, gta5.ArchetypeLodType.SLOD2, gta5.ArchetypeLodType.SLOD3)
                for e in md.entities
            )
            if (not has_slod) and (sx_span > 2400.0 or sy_span > 2400.0):
                if all_lod_or_slod:
                    warnings.append(f"{rname}/{mf.name}: distant LOD/SLOD streaming extents ({sx_span:.0f}m x {sy_span:.0f}m)")
                else:
                    oversized_bounds_or_files.append(f"{rname}/{mf.name}: non-SLOD streaming extents oversized ({sx_span:.0f}m x {sy_span:.0f}m)")

            for idx, e in enumerate(md.entities):
                guid = int(e.guid)
                earchn = _unwrap_chs(e.archetype_name)
                ymap_archetypes_used.add(earchn.lower())
                if guid in seen_guids:
                    duplicate_guids.append(f"Duplicate GUID {guid} in {seen_guids[guid][0]} and {rname}/{mf.name}[{idx}]")
                else:
                    seen_guids[guid] = (f"{rname}/{mf.name}[{idx}]", earchn)

            if "_gnd" in mf.stem.lower() or wid == "atlas-environment":
                terrain_patches.append({
                    "resource_name": rname,
                    "worktree_id": wid,
                    "ymap": mf.name,
                    "box": box(float(emin.x), float(emin.y), float(emax.x), float(emax.y)),
                })

        # Orphaned YBN check (every .ybn in stream/ must be referenced by a .ymap or .ytyp AND pass rage-cli!)
        superseded_proto_ybns: set[str] = set()
        meta_p = rdir / "build_metadata.json"
        if meta_p.is_file() and referenced_ybns:
            try:
                meta_d = json.loads(meta_p.read_text(encoding="utf-8"))
                vb_list = meta_d.get("variants_built")
                if isinstance(vb_list, dict):
                    vb_iter = vb_list.values()
                elif isinstance(vb_list, list):
                    vb_iter = vb_list
                else:
                    vb_iter = []
                for vb in vb_iter:
                    if isinstance(vb, dict):
                        cname = str(vb.get("col_name", "")).lower()
                        hname = str(vb.get("hd_name", "")).lower()
                        if cname and hname in ymap_archetypes_used:
                            superseded_proto_ybns.add(cname)
            except Exception:
                pass

        for ybn_stem, ybn_path in ybn_files.items():
            if ybn_stem not in referenced_ybns:
                if ybn_stem in superseded_proto_ybns:
                    warnings.append(f"{rname}/{ybn_path.name}: prototype-local .ybn superseded by world-baked per-instance collisions")
                else:
                    orphaned_collisions.append(f"{rname}/{ybn_path.name}: orphaned .ybn not referenced in any YMAP physics_dictionaries or MLO YTYP")
            rr = validate_rsc7_with_rage(ybn_path)
            if not rr["ok"]:
                orphaned_collisions.append(f"{rname}/{ybn_path.name}: failed rage-cli check")

        # Check unauthorized water.xml edits
        if wid != "atlas-environment":
            for wx in rdir.rglob("water.xml"):
                conflicting_terrain_patches.append(f"{rname}: non-environment resource ships water.xml ({wx.name})")

    # Check overlapping terrain patches across distinct resources
    for i, tp1 in enumerate(terrain_patches):
        for tp2 in terrain_patches[i + 1 :]:
            if tp1["resource_name"] == tp2["resource_name"]:
                continue
            inter = tp1["box"].intersection(tp2["box"])
            if inter.area > 25.0:
                conflicting_terrain_patches.append(
                    f"Terrain patch overlap ({inter.area:.1f} m^2): {tp1['resource_name']}/{tp1['ymap']} vs {tp2['resource_name']}/{tp2['ymap']}"
                )

    # Check replaced_bins overlap across fragments
    for ff in sorted(froot.glob("*/fragment.json")):
        frag = json.loads(ff.read_text(encoding="utf-8"))
        wid = frag["worktree_id"]
        any_enabled = any(r.get("enabled", True) for r in frag.get("resources", []))
        if not any_enabled and not include_disabled_pilot_audit:
            continue
        for rb in frag.get("replaced_bins", []):
            rbs = str(rb)
            if rbs in seen_replaced_bins:
                overlapping_replacements.append(f"replaced_bin {rbs} claimed by both {seen_replaced_bins[rbs]} and {wid}")
            else:
                seen_replaced_bins[rbs] = wid

    total_mapdatastore = v32_baseline_ymap_count + total_atlas_ymaps
    total_non_ytd = v32_baseline_non_ytd_count + total_atlas_non_ytd
    if total_mapdatastore > MAPDATASTORE_HARD_CAP:
        oversized_bounds_or_files.append(f"MapDataStore exceeded hard cap: {total_mapdatastore} > {MAPDATASTORE_HARD_CAP}")
    elif total_mapdatastore > MAPDATASTORE_BUDGET_CAP:
        warnings.append(f"MapDataStore exceeded target budget: {total_mapdatastore} > {MAPDATASTORE_BUDGET_CAP}")
    if total_non_ytd > PGRAWSTREAMER_NON_YTD_CAP:
        oversized_bounds_or_files.append(f"pgRawStreamer non-YTD cap exceeded: {total_non_ytd} > {PGRAWSTREAMER_NON_YTD_CAP}")

    all_errors = (
        integ["conflicts"]
        + duplicate_archetypes
        + duplicate_joaat_hashes
        + duplicate_guids
        + overlapping_replacements
        + invalid_dependencies
        + orphaned_collisions
        + oversized_bounds_or_files
        + conflicting_terrain_patches
    )

    report = {
        "schema_version": "1.0.0",
        "generated_utc": _utc_now(),
        "audited_resources_count": len(active_entries),
        "include_disabled_pilot_audit": include_disabled_pilot_audit,
        "valid": len(all_errors) == 0,
        "total_errors": len(all_errors),
        "total_warnings": len(warnings),
        "pool_projections": {
            "v32_baseline_ymaps": v32_baseline_ymap_count,
            "atlas_added_ymaps": total_atlas_ymaps,
            "projected_mapdatastore_used": total_mapdatastore,
            "mapdatastore_budget_cap": MAPDATASTORE_BUDGET_CAP,
            "mapdatastore_hard_cap": MAPDATASTORE_HARD_CAP,
            "mapdatastore_headroom_remaining": MAPDATASTORE_HARD_CAP - total_mapdatastore,
            "atlas_non_ytd_files": total_atlas_non_ytd,
            "projected_pgrawstreamer_non_ytd": total_non_ytd,
            "atlas_stream_payload_mb": round(total_atlas_bytes / (1024 * 1024), 3),
        },
        "checks": {
            "fragment_conflicts": integ["conflicts"],
            "duplicate_archetypes": duplicate_archetypes,
            "duplicate_joaat_hashes": duplicate_joaat_hashes,
            "duplicate_guids": duplicate_guids,
            "overlapping_replacements": overlapping_replacements,
            "invalid_dependencies": invalid_dependencies,
            "orphaned_collisions": orphaned_collisions,
            "oversized_bounds_or_files": oversized_bounds_or_files,
            "conflicting_terrain_patches": conflicting_terrain_patches,
        },
        "warnings": warnings,
    }
    if (write_report is True) or (write_report is None and not is_custom_scope):
        INTEGRATION_REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        (INTEGRATION_REPORTS_DIR / "aggregate_audit_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def generate_non_destructive_v32_mask(
    replaced_bins: list[str],
    mask_resource_dir: Path,
    gpkg_path: Path = COMMISSIONED_GPKG_PATH,
) -> dict[str, Any]:
    """Create a staging-only override pack removing V3.2 proxy entities & paired building collisions for `replaced_bins`.

    Never modifies `C:\\Users\\Shadow\\staten-island-fivem`! If `replaced_bins` is empty, removes the mask cleanly.
    """
    if mask_resource_dir.exists():
        shutil.rmtree(mask_resource_dir, ignore_errors=True)
    if not replaced_bins:
        return {"enabled": False, "replaced_bins": [], "masked_ymaps": 0, "masked_ybns": 0}

    bins_set = {str(b).strip() for b in replaced_bins if str(b).strip()}
    conn = sqlite3.connect(str(gpkg_path))
    conn.row_factory = sqlite3.Row
    target_polys_fivem: dict[str, tuple[Polygon, float, str]] = {}
    affected_tiles: set[str] = set()
    for b in sorted(bins_set):
        row = conn.execute("SELECT geom, ground_elevation_m, tile_id FROM buildings WHERE nyc_bin = ? LIMIT 1", (b,)).fetchone()
        if not row:
            continue
        gm = from_gpkg_geom_blob(row["geom"])
        if isinstance(gm, MultiPolygon):
            gm = max(gm.geoms, key=lambda p: p.area)
        gf = shp_transform(lambda x, y, z=None: epsg32118_to_fivem(x, y)[:2], gm)
        target_polys_fivem[b] = (gf, float(row["ground_elevation_m"]), str(row["tile_id"]))
        affected_tiles.add(str(row["tile_id"]))
    conn.close()

    if not target_polys_fivem:
        return {"enabled": False, "replaced_bins": sorted(bins_set), "masked_ymaps": 0, "masked_ybns": 0}

    cut_union = unary_union([p.buffer(1.25) for p, _, _ in target_polys_fivem.values()])
    min_cut_z = min(gz for _, gz, _ in target_polys_fivem.values()) + 0.35

    stream_dir = mask_resource_dir / "stream"
    stream_dir.mkdir(parents=True, exist_ok=True)
    clean_dir = SI_SERVER_RESOURCES / "[clean]"

    masked_ymaps: list[dict[str, Any]] = []
    masked_ybns: list[dict[str, Any]] = []

    for tid in sorted(affected_tiles):
        t_short = tid.replace("tile_", "t")
        for bld_ymap in clean_dir.glob(f"si_clean_*/stream/si_v3_{t_short}_bldgs.ymap"):
            md = gta5.MapData.import_rsc(str(bld_ymap)).result
            kept_ents = []
            removed = 0
            for ent in md.entities:
                pt = Point(float(ent.position.x), float(ent.position.y))
                if cut_union.contains(pt):
                    removed += 1
                else:
                    kept_ents.append(ent)
            if removed > 0:
                md.entities = kept_ents
                out_ymap = stream_dir / bld_ymap.name
                gta5.MapData.export_rsc(md, str(out_ymap))
                masked_ymaps.append({"file": bld_ymap.name, "removed_entities": removed, "remaining": len(kept_ents)})

        for gnd_ybn in clean_dir.glob(f"si_clean_*/stream/col_si_v3_{t_short}_q*_gnd.ybn"):
            bnd = gta5.Bound.import_rsc(str(gnd_ybn)).result
            if not isinstance(bnd, gta5.BoundComposite):
                continue
            removed_prims = 0
            kept_children = []
            for ch in list(bnd.bounds):
                cb = ch.bound
                if not hasattr(cb, "primitives") or not hasattr(cb, "vertices"):
                    kept_children.append(ch)
                    continue
                verts = np.array([[v.position.x, v.position.y, v.position.z] for v in cb.vertices], dtype=np.float64)
                prims = list(cb.primitives)
                tri_idx, tri_objs, other_objs = [], [], []
                for pr in prims:
                    if isinstance(pr, gta5.BoundPrimitivePolygon):
                        tri_idx.append([pr.indices[0].index, pr.indices[1].index, pr.indices[2].index])
                        tri_objs.append(pr)
                    else:
                        other_objs.append(pr)
                kept_prims = list(other_objs)
                if tri_idx:
                    cents = verts[np.asarray(tri_idx, dtype=np.int64)].mean(axis=1)
                    in_xy = contains_xy(cut_union, cents[:, 0], cents[:, 1])
                    above_ground = cents[:, 2] > min_cut_z
                    drop_mask = in_xy & above_ground
                    removed_prims += int(drop_mask.sum())
                    for pr, drop in zip(tri_objs, drop_mask):
                        if not drop:
                            kept_prims.append(pr)
                if kept_prims:
                    cb.primitives.clear()
                    for kp in kept_prims:
                        cb.primitives.append(kp)
                    kept_children.append(ch)
            if removed_prims > 0:
                bnd.bounds.clear()
                for kc in kept_children:
                    bnd.bounds.append(kc)
                bnd.generate_bvh = True
                out_ybn = stream_dir / gnd_ybn.name
                gta5.Bound.export_rsc(bnd, str(out_ybn))
                masked_ybns.append({"file": gnd_ybn.name, "removed_building_col_prims": removed_prims})

    (mask_resource_dir / "fxmanifest.lua").write_text(
        "fx_version 'cerulean'\ngame 'gta5'\nthis_is_a_map 'yes'\n-- Auto-generated non-destructive V3.2 replacement mask\n",
        encoding="utf-8",
    )
    manifest = {
        "enabled": True,
        "replaced_bins": sorted(bins_set),
        "masked_ymaps": masked_ymaps,
        "masked_ybns": masked_ybns,
    }
    (mask_resource_dir / "mask_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def write_staging_harness_config(out_lua_path: Path | None = None) -> Path:
    """Generate `resources/[atlas]/atlas_integration/config.lua` from authoritative GeoPackage + seam anchors."""
    cfg_path = out_lua_path or (ATLAS_RESOURCES_DIR / "atlas_integration" / "config.lua")
    cfg_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(COMMISSIONED_GPKG_PATH))
    conn.row_factory = sqlite3.Row
    rows = [dict(r) for r in conn.execute("SELECT building_uid, nyc_bin, building_name, assigned_worktree, tile_id, fivem_x, fivem_y, fivem_z, entrance_fivem_x, entrance_fivem_y, entrance_fivem_z, orientation_deg FROM buildings ORDER BY assigned_worktree, nyc_bin")]
    conn.close()

    def _lua_esc(s: str) -> str:
        return s.replace("\\", "\\\\").replace("'", "\\'")

    lines = [
        "-- Auto-generated by atlas_foundation.staging_integrator (Worktree 09: atlas-integration)",
        "-- Strictly staging-only route, target anchors, and seam checkpoints (0.00 ms idle when inactive).",
        "AtlasIntegrationConfig = {",
        "    requiredConvar = 'atlas_staging_enabled',",
        "    benchmarkRoute = {",
    ]
    for s in LOCKED_BENCHMARK_ROUTE:
        x, y, z = s["fivem_xyz"]
        sx, sy, sz = s["skyline_view_xyz"]
        lines.append(
            f"        {{ id = '{s['stop_id']}', label = '{_lua_esc(s['label'])}', worktree = '{s['worktree']}', "
            f"coords = vector4({x:.2f}, {y:.2f}, {z:.2f}, {s['yaw_deg']:.1f}), "
            f"skyline = vector3({sx:.2f}, {sy:.2f}, {sz:.2f}) }},"
        )
    lines.append("    },")
    lines.append("    seamAnchors = {")
    for sa in SEAM_ANCHORS:
        gx, gy, _ = epsg32118_to_fivem(sa["epsg32118_m"][0], sa["epsg32118_m"][1], 0.0)
        lines.append(
            f"        {{ id = '{sa['anchor_id']}', coords = vector3({gx:.2f}, {gy:.2f}, 25.0), desc = '{_lua_esc(sa['description'])}' }},"
        )
    lines.append("    },")
    lines.append("    targets = {")
    for r in rows:
        lines.append(
            f"        {{ uid = '{r['building_uid']}', bin = '{r['nyc_bin']}', worktree = '{r['assigned_worktree']}', "
            f"tile = '{r['tile_id']}', name = '{_lua_esc(str(r['building_name']))}', "
            f"anchor = vector4({float(r['fivem_x']):.3f}, {float(r['fivem_y']):.3f}, {float(r['fivem_z']):.3f}, {float(r['orientation_deg'] or 0.0):.2f}), "
            f"entrance = vector3({float(r['entrance_fivem_x'] or r['fivem_x']):.3f}, {float(r['entrance_fivem_y'] or r['fivem_y']):.3f}, {float(r['entrance_fivem_z'] or r['fivem_z']):.3f}) }},"
        )
    lines.append("    },")
    lines.append("}")
    cfg_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return cfg_path


def build_staging_server_profile(
    disabled_worktrees: list[str] | None = None,
    port: int = 30132,
    out_dir: Path | None = None,
) -> dict[str, Any]:
    """Generate reversible isolated staging server profiles (`baseline_v32`, `combined`, `pilot_isolated`)."""
    if port in (30120, 30130):
        raise ValueError(f"Refusing to bind staging onto protected port {port} (30120 VPS / 30130 V3.2 dev).")
    sdir = out_dir or STAGING_SERVER_DIR
    sdir.mkdir(parents=True, exist_ok=True)
    if out_dir is None:
        write_staging_harness_config()
    else:
        write_staging_harness_config(out_lua_path=sdir / "atlas_integration_config.lua")

    disabled_set = set(disabled_worktrees or [])
    integ = integrate_fragments(out_dir=(sdir / "_frag_check") if out_dir else None)
    v32_ensures = _parse_cfg_ensures(SI_PROFILES_DIR / "25_clean_full_island_190.cfg")

    # Collect active resources & replaced_bins respecting temporary batch disablement
    active_atlas: list[dict[str, Any]] = []
    replaced_bins: list[str] = []
    for ff in sorted(FRAGMENTS_DIR.glob("*/fragment.json")):
        frag = json.loads(ff.read_text(encoding="utf-8"))
        wid = frag["worktree_id"]
        if wid in disabled_set:
            continue
        has_enabled = False
        for r in frag.get("resources", []):
            if r.get("enabled", True):
                active_atlas.append({"worktree_id": wid, **r})
                has_enabled = True
        if has_enabled:
            replaced_bins.extend(frag.get("replaced_bins", []))

    mask_dir = sdir / "resources" / "[atlas-v32-mask]" / "atlas_v32_mask"
    mask_manifest = generate_non_destructive_v32_mask(sorted(set(replaced_bins)), mask_dir)

    common_header = [
        "# Auto-generated by atlas_foundation.staging_integrator — DO NOT COMMIT OR EDIT PRODUCTION server.cfg",
        f"# Snapshot: {FOUNDATION_SNAPSHOT_ID} | Port: 127.0.0.1:{port}",
        f'endpoint_add_tcp "127.0.0.1:{port}"',
        f'endpoint_add_udp "127.0.0.1:{port}"',
        'increase_pool_size "MapDataLoadedNode" 1000',
        'increase_pool_size "CMoveObject" 500',
        'set sv_master1 ""',
        "set sv_lan 1",
        "sv_maxclients 8",
        "set onesync_population true",
        'set steam_webApiKey "none"',
        "set sv_enforceGameBuild 3258",
        '# sv_licenseKey "INJECTED_AT_RUNTIME_FROM_LOCAL_ENV"',
        'set atlas_staging_enabled "true"',
        "",
    ]

    # 1. Baseline V3.2 + atlas_integration harness (0 new Atlas map batches)
    baseline_lines = common_header + [
        'sv_hostname "Project Atlas Integration Staging — V3.2 Baseline"',
        'setr atlas_staging_mode "baseline_v32"',
    ] + [f"ensure {r}" for r in v32_ensures] + ["", "# Staging & Benchmark Harness", "ensure atlas_integration", ""]
    baseline_cfg = sdir / "staging_baseline_v32.cfg"
    baseline_cfg.write_text("\n".join(baseline_lines), encoding="utf-8")

    # 2. Combined staging (V3.2 + optional non-destructive mask + accepted Atlas batches + atlas_integration)
    combined_lines = common_header + [
        'sv_hostname "Project Atlas Integration Staging — Combined Batches"',
        f'setr atlas_staging_mode "combined"',
        f'setr atlas_disabled_worktrees "{",".join(sorted(disabled_set))}"',
    ] + [f"ensure {r}" for r in v32_ensures]
    if mask_manifest["enabled"]:
        combined_lines.append("ensure atlas_v32_mask")
    combined_lines.append("")
    combined_lines.append("# Accepted Project Atlas Worktree Resources (Canonical Order)")
    if active_atlas:
        for r in active_atlas:
            combined_lines.append(f"ensure {r['resource_name']}  # owner={r['worktree_id']}")
    else:
        combined_lines.append("# (0 accepted district batches enabled yet — baseline parity active)")
    combined_lines.extend(["", "# Staging & Benchmark Harness", "ensure atlas_integration", ""])
    combined_cfg = sdir / "staging_combined.cfg"
    combined_cfg.write_text("\n".join(combined_lines), encoding="utf-8")

    # 3. Isolated Pilot staging (enables disposable pilot ONLY when atlas_stapleton is NOT active!)
    stapleton_active = any(r["worktree_id"] == "atlas-stapleton" for r in active_atlas)
    pilot_lines = common_header + [
        'sv_hostname "Project Atlas Integration Staging — Isolated Pilot (BIN 5108861)"',
        'setr atlas_staging_mode "pilot_isolated"',
    ] + [f"ensure {r}" for r in v32_ensures]
    if stapleton_active:
        pilot_lines.append("# BLOCKED: atlas_pilot_stapleton CANNOT load alongside production atlas-stapleton!")
    else:
        pilot_lines.append("ensure atlas_pilot_stapleton  # disposable pilot only")
    pilot_lines.extend(["ensure atlas_integration", ""])
    pilot_cfg = sdir / "staging_pilot_isolated.cfg"
    pilot_cfg.write_text("\n".join(pilot_lines), encoding="utf-8")

    state = {
        "generated_utc": _utc_now(),
        "staging_dir": str(sdir),
        "port": port,
        "disabled_worktrees": sorted(disabled_set),
        "active_atlas_resources": [r["resource_name"] for r in active_atlas],
        "replaced_bins_masked": sorted(set(replaced_bins)),
        "v32_mask_manifest": mask_manifest,
        "profiles": {
            "baseline_v32": str(baseline_cfg),
            "combined": str(combined_cfg),
            "pilot_isolated": str(pilot_cfg),
        },
        "integration_valid": integ["valid"],
    }
    (sdir / "staging_state.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
    return state


def scan_all_worktree_branches() -> dict[str, Any]:
    """Inspect all 9 worktree branches in canonical dependency order and record integration ledger & rollback plan."""
    merge_by_second_parent: dict[str, str] = {}
    merges_res = _run_git(["log", "--merges", "--first-parent", "--format=%H %P", "HEAD"])
    if merges_res.returncode == 0:
        for ln in merges_res.stdout.splitlines():
            parts = ln.strip().split()
            if len(parts) >= 3:
                merge_sha = parts[0]
                for parent_sha in parts[2:]:
                    merge_by_second_parent.setdefault(parent_sha, merge_sha)

    results: list[dict[str, Any]] = []
    accepted_anchors: set[str] = {FOUNDATION_BASE_SHA}
    for wid in ACCEPTANCE_ORDER:
        if wid == "atlas-foundation":
            results.append({
                "worktree_id": wid,
                "branch": "atlas-foundation",
                "candidate_sha": FOUNDATION_BASE_SHA,
                "merge_commit_sha": FOUNDATION_BASE_SHA,
                "status": "ACCEPTED_BASE_FOUNDATION",
                "accepted": True,
                "dependency_order": 0,
                "rollback_command": f"git checkout {FOUNDATION_BASE_TAG}",
            })
            continue
        res = inspect_candidate_commit(wid, accepted_anchors=accepted_anchors, emit_issue_on_fail=True)
        res["dependency_order"] = ACCEPTANCE_ORDER.index(wid)
        csha = res.get("candidate_sha", "")
        if csha in merge_by_second_parent:
            msha = merge_by_second_parent[csha]
            res["merge_commit_sha"] = msha
            res["merged_into_integration"] = True
            res["rollback_command"] = f"git revert -m 1 --no-edit {msha[:10]}  # or set enabled=false in fragments/{wid}/fragment.json"
        if res.get("accepted"):
            accepted_anchors.add(res["candidate_sha"])
            accepted_anchors.add(wid)
        results.append(res)

    payload = {
        "schema_version": "1.0.0",
        "generated_utc": _utc_now(),
        "foundation_sha": FOUNDATION_BASE_SHA,
        "foundation_tag": FOUNDATION_BASE_TAG,
        "integration_branch_head": _run_git(["rev-parse", "HEAD"]).stdout.strip(),
        "acceptance_order": ACCEPTANCE_ORDER,
        "worktree_candidates": results,
    }
    INTEGRATION_REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (INTEGRATION_REPORTS_DIR / "integration_log.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    # Write ROLLBACK_PLAN.md
    rb_lines = [
        "# Project Atlas (`atlas-integration`) — Reversible Staging & Rollback Plan",
        "",
        f"- **Generated UTC:** `{payload['generated_utc']}`",
        f"- **Validated Foundation Base:** `{FOUNDATION_BASE_TAG}` (`{FOUNDATION_BASE_SHA}`)",
        "- **Rule:** Never merge to `main`, push, or deploy to live OVH VPS (`40.160.39.174:30120`) without explicit owner authorization.",
        "",
        "## 1. Per-Batch Reversible Removal / Regression Isolation",
        "1. **Temporary Staging Toggle (0-edit rollback):**",
        "   ```powershell",
        "   & 'C:\\Users\\Shadow\\staten-island-fivem\\.venv\\Scripts\\python.exe' -m scripts.atlas_integrate stage --disable-worktree <worktree_id>",
        "   ```",
        "   This omits `<worktree_id>` from `staging_combined.cfg` AND strips its `replaced_bins` from `atlas_v32_mask`, immediately restoring the exact prior V3.2 proxy entities and collision bounds.",
        "2. **Git Commit Rollback (on `atlas-integration`):**",
        "   ```powershell",
        "   git revert --no-edit <integration_commit_sha>",
        "   & 'C:\\Users\\Shadow\\staten-island-fivem\\.venv\\Scripts\\python.exe' -m atlas_foundation.integrate",
        "   ```",
        "3. **Hard Return to Foundation Baseline (`d8a2825`):**",
        "   Only `atlas-integration` files change; `staten-island-fivem`, `Desktop/fivem` (`main`), and all sibling worktrees remain isolated.",
        "",
        "## 2. Candidate Acceptance & Dependency Order Matrix",
        "| Order | Worktree | Candidate SHA | Merge Commit SHA | Status | Rollback Command |",
        "|---:|---|---|---|---|---|",
    ]
    for r in results:
        sha_s = str(r.get("candidate_sha", "—"))[:10]
        msha_s = str(r.get("merge_commit_sha", "—"))[:10]
        rb_lines.append(f"| {r['dependency_order']} | `{r['worktree_id']}` | `{sha_s}` | `{msha_s}` | `{r['status']}` | `{r.get('rollback_command', 'N/A')}` |")
    (INTEGRATION_REPORTS_DIR / "ROLLBACK_PLAN.md").write_text("\n".join(rb_lines) + "\n", encoding="utf-8")
    return payload
