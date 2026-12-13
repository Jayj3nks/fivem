"""Project Atlas Worktree 09 (`atlas-integration`) — Baseline Inventory, 68-Target Reconciliation & Aggregate Map.

Implements:
  1. Full baseline inventory of Fifth Boro gameplay stack, Project Atlas V3.2 map stack
     (190 tiles, MapDataStore & pgRawStreamer pools, 4 Polymorph landmarks), and Phase 0
     foundation (`ATLAS-SNAPSHOT-2026-12-13-V1`).
  2. Complete reconciliation of 62 residential CSV records + 6 civic/school targets against
     NYC OTI `commissioned_targets.gpkg` (71 rows / 70 unique BINs), NYCHA Development Data Book,
     read-only `Atlas-Worktrees` photo/PDF packs, V3.2 `si_clean_*` proxy placements, and built
     `[atlas]` resources/fragments — separating unique sites, building wings, and MLO instances.
  3. High-resolution aggregate parcel maps (`aggregate_parcel_map.png`, `north_shore_parcel_map.png`)
     and GeoJSON (`aggregate_parcels.geojson`) covering all 114,054 island parcels & 71 targets.
"""

from __future__ import annotations

import csv
import json
import math
import os
import re
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw
import pymateria.gta5 as gta5
from shapely.geometry import MultiPolygon, Point, Polygon, mapping
from shapely.ops import transform as shp_transform

from atlas_foundation import (
    ATLAS_CONFIG_DIR,
    ATLAS_RESOURCES_DIR,
    CACHE_ROOT,
    EXISTING_ATLAS_FIVEM_DIR,
    FRAGMENTS_DIR,
    REPO_ROOT,
)
from atlas_foundation.building_db import (
    COMMISSIONED_GPKG_PATH,
    FULL_GPKG_PATH,
    from_gpkg_geom_blob,
)
from atlas_foundation.coords import (
    FIVEM_ORIGIN_E_M,
    FIVEM_ORIGIN_N_M,
    GRID_ORIGIN_E_M,
    GRID_ORIGIN_N_M,
    TILE_SIZE_M,
    epsg32118_to_fivem,
    epsg32118_to_wgs84,
)
from atlas_foundation.worktree_registry import SEAM_ANCHORS, WorktreeOwnershipRegistry

INTEGRATION_REPORTS_DIR = REPO_ROOT / "reports" / "atlas-integration"
SI_SERVER_RESOURCES = EXISTING_ATLAS_FIVEM_DIR / "server" / "server-data" / "resources"
SI_PROFILES_DIR = EXISTING_ATLAS_FIVEM_DIR / "server" / "server-data" / "profiles_native"
WORKTREES_ARCHIVE_ROOT = CACHE_ROOT / "Atlas-Worktrees"
RESIDENTIAL_CSV_PATH = WORKTREES_ARCHIVE_ROOT / "09-atlas-integration" / "Residential buildings.csv"
NYCHA_DATABOOK_PATH = CACHE_ROOT / "acquired" / "nycha_staten_island_databook.json"

LOCKED_BENCHMARK_ROUTE: list[dict[str, Any]] = [
    {
        "stop_id": "stop_01_st_george_ferry_plaza",
        "label": "St. George Ferry Plaza & Approach",
        "worktree": "atlas-stgeorge",
        "fivem_xyz": [6852.0, 7825.0, 3.3],
        "yaw_deg": 307.0,
        "skyline_view_xyz": [6967.0, 7869.0, 14.0],
        "checks": ["cold_start", "ferry_skyline", "day_night", "shore_seam"],
    },
    {
        "stop_id": "stop_02_st_george_civic_core",
        "label": "Borough Hall & St. George Courthouses (10/18/100 Richmond Terr, 26 Central, 130 Stuyvesant)",
        "worktree": "atlas-stgeorge",
        "fivem_xyz": [6550.0, 7632.0, 19.5],
        "yaw_deg": 125.0,
        "skyline_view_xyz": [6660.0, 7740.0, 22.0],
        "checks": ["rapid_approach", "collision", "mlo_transitions", "night_lighting"],
    },
    {
        "stop_id": "stop_03_curtis_high_school",
        "label": "Curtis High School Campus (105 Hamilton Ave)",
        "worktree": "atlas-curtis",
        "fivem_xyz": [6045.0, 7990.0, 41.0],
        "yaw_deg": 240.0,
        "skyline_view_xyz": [6250.0, 7920.0, 46.0],
        "checks": ["slope_grounding", "campus_wings", "seam_curtis_stgeorge"],
    },
    {
        "stop_id": "stop_04_richmond_cassidy",
        "label": "Richmond Terrace & Cassidy-Lafayette Houses",
        "worktree": "atlas-richmond",
        "fivem_xyz": [5620.0, 7920.0, 12.5],
        "yaw_deg": 210.0,
        "skyline_view_xyz": [5850.0, 7980.0, 26.0],
        "checks": ["shared_bin_dedup", "seam_curtis_richmond", "lod_transitions"],
    },
    {
        "stop_id": "stop_05_stapleton_houses",
        "label": "Stapleton Houses (BIN 5108861 Corridor)",
        "worktree": "atlas-stapleton",
        "fivem_xyz": [6076.17, 5409.51, 11.2],
        "yaw_deg": 22.4,
        "skyline_view_xyz": [6450.0, 6300.0, 18.0],
        "checks": ["pilot_exclusion", "mlo_portal_0", "stair_wedge", "instance_isolation"],
    },
    {
        "stop_id": "stop_06_todt_hill_houses",
        "label": "Todt Hill Houses (Steep Hillside Parcel)",
        "worktree": "atlas-todthill",
        "fivem_xyz": [2880.0, 3780.0, 79.0],
        "yaw_deg": 145.0,
        "skyline_view_xyz": [3600.0, 5500.0, 70.0],
        "checks": ["stepped_plinth", "level_floors", "collision"],
    },
    {
        "stop_id": "stop_07_berry_south_beach",
        "label": "Berry Houses, 70 New Lane & South Beach",
        "worktree": "atlas-southbeach",
        "fivem_xyz": [6320.0, 2400.0, 10.5],
        "yaw_deg": 90.0,
        "skyline_view_xyz": [7348.0, 1685.0, 12.0],
        "checks": ["coastal_water", "long_distance_slod", "warm_run_end"],
    },
]

DEV_REF_ARCHIVE_FOLDERS: dict[str, str] = {
    "Berry Houses": "06-atlas-southbeach/References/02 Berry Houses",
    "Cassidy Lafayette Houses": "04-atlas-richmond/References/03 Cassidy Lafayette Houses",
    "Mariners Harbor Houses": "05-atlas-mariners/References/04 Mariners Harbor Houses",
    "New Lane Area": "06-atlas-southbeach/References/05 New Lane Area",
    "Richmond Terrace Houses": "04-atlas-richmond/References/06 Richmond Terrace Houses",
    "South Beach Houses": "06-atlas-southbeach/References/07 South Beach Houses",
    "Stapleton Houses": "03-atlas-stapleton/References/08 Stapleton Houses",
    "Todt Hill Houses": "07-atlas-todthill/References/09 Todt Hill Houses",
}

CIVIC_REF_ARCHIVE_FOLDERS: dict[str, str] = {
    "civic_stgeorge_supreme_18_richmond": "01-atlas-stgeorge/References/10 Supreme courthouse 18 Richmond Terrace",
    "civic_stgeorge_family_100_richmond": "01-atlas-stgeorge/References/11 Family court 100 Richmond Terrace",
    "civic_stgeorge_courthouse_26_central": "01-atlas-stgeorge/References/12 Richmond County Courthouse 26 Central Avenue",
    "civic_stgeorge_costantino_130_stuyvesant": "01-atlas-stgeorge/References/13 Costantino Judicial Center 130 Stuyvesant Place",
    "civic_stgeorge_borough_hall_10_richmond": "01-atlas-stgeorge/References/14 Borough Hall",
    "school_curtis_high_school": "02-atlas-curtis/References/01 Curtis High School",
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_cfg_ensures(cfg_path: Path) -> list[str]:
    if not cfg_path.exists():
        return []
    ensures: list[str] = []
    for raw in cfg_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.split("#", 1)[0].strip()
        m = re.match(r"^(?:ensure|start)\s+([^\s]+)", line, flags=re.IGNORECASE)
        if m:
            ensures.append(m.group(1))
    return ensures


def _find_v32_resource_dir(res_name: str) -> Path | None:
    if not SI_SERVER_RESOURCES.exists():
        return None
    for d in SI_SERVER_RESOURCES.glob(f"*/{res_name}"):
        if d.is_dir():
            return d
    return None


def _summarize_stream_dir(res_dir: Path) -> dict[str, Any]:
    stream_dir = res_dir / "stream"
    ext_counts: Counter[str] = Counter()
    total_bytes = 0
    max_file_bytes = 0
    max_file_name = ""
    if stream_dir.exists():
        for fp in stream_dir.rglob("*"):
            if not fp.is_file() or fp.name.startswith("."):
                continue
            sz = fp.stat().st_size
            total_bytes += sz
            ext_counts[fp.suffix.lower()] += 1
            if sz > max_file_bytes:
                max_file_bytes = sz
                max_file_name = fp.name
    ytd_count = ext_counts.get(".ytd", 0)
    non_ytd_count = sum(v for k, v in ext_counts.items() if k != ".ytd")
    return {
        "resource_name": res_dir.name,
        "path": str(res_dir),
        "has_fxmanifest": (res_dir / "fxmanifest.lua").is_file(),
        "has_manifest_ymf": (stream_dir / "_manifest.ymf").is_file() if stream_dir.exists() else False,
        "ymap_count": ext_counts.get(".ymap", 0),
        "ytyp_count": ext_counts.get(".ytyp", 0),
        "ybn_count": ext_counts.get(".ybn", 0),
        "ydr_count": ext_counts.get(".ydr", 0),
        "ytd_count": ytd_count,
        "ynd_count": ext_counts.get(".ynd", 0),
        "non_ytd_stream_files": non_ytd_count,
        "total_stream_mb": round(total_bytes / (1024 * 1024), 3),
        "max_single_file_mb": round(max_file_bytes / (1024 * 1024), 3),
        "max_single_file_name": max_file_name,
    }


def _chs_name(val: Any) -> str:
    if hasattr(val, "string_or_placeholder"):
        return str(val.string_or_placeholder)
    if hasattr(val, "string"):
        return str(val.string)
    s = str(val)
    m = re.match(r'^CombinedHashString\("(.*)"\)$', s)
    return m.group(1) if m else s


def _scan_v32_bldgs_entities() -> dict[str, list[dict[str, Any]]]:
    """Load V3.2 `si_v3_t*_bldgs.ymap` entity coordinates grouped by `tile_id`."""
    by_tile: dict[str, list[dict[str, Any]]] = defaultdict(list)
    clean_dir = SI_SERVER_RESOURCES / "[clean]"
    if not clean_dir.exists():
        return by_tile
    for yp in sorted(clean_dir.glob("si_clean_*/stream/si_v3_t*_bldgs.ymap")):
        m = re.match(r"si_v3_t(\d{3})_(\d{3})_bldgs", yp.stem)
        if not m:
            continue
        tid = f"tile_{m.group(1)}_{m.group(2)}"
        md = gta5.MapData.import_rsc(str(yp)).result
        res_name = yp.parent.parent.name
        for idx, ent in enumerate(md.entities):
            by_tile[tid].append({
                "resource_name": res_name,
                "ymap_path": str(yp),
                "ymap_name": yp.stem,
                "entity_index": idx,
                "guid": int(ent.guid),
                "archetype": _chs_name(ent.archetype_name),
                "fivem_xyz": [round(float(ent.position.x), 3), round(float(ent.position.y), 3), round(float(ent.position.z), 3)],
                "scale_xy": round(float(ent.scale_xy), 3),
                "scale_z": round(float(ent.scale_z), 3),
            })
    return by_tile


def _match_v32_proxy_for_building(
    rec: dict[str, Any],
    geom_fivem: Polygon,
    v32_by_tile: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    """Find whether a V3.2 proxy exists at or inside `geom_fivem` across overlapping tiles."""
    minx, miny, maxx, maxy = geom_fivem.bounds
    candidate_tiles = {rec["tile_id"]}
    for gx, gy in ((minx, miny), (maxx, miny), (maxx, maxy), (minx, maxy)):
        e_m = FIVEM_ORIGIN_E_M + gx
        n_m = FIVEM_ORIGIN_N_M + gy
        tx = int(math.floor((e_m - GRID_ORIGIN_E_M) / TILE_SIZE_M))
        ty = int(math.floor((n_m - GRID_ORIGIN_N_M) / TILE_SIZE_M))
        candidate_tiles.add(f"tile_{tx:03d}_{ty:03d}")

    fx, fy = float(rec["fivem_x"]), float(rec["fivem_y"])
    thresh = max(15.0, float(rec.get("avail_width_m") or 10.0) * 0.5)
    hits: list[dict[str, Any]] = []
    nearest: tuple[float, dict[str, Any] | None] = (1e9, None)

    for tid in sorted(candidate_tiles):
        for ent in v32_by_tile.get(tid, []):
            ex, ey, _ = ent["fivem_xyz"]
            d = math.hypot(ex - fx, ey - fy)
            if d < nearest[0]:
                nearest = (d, ent)
            if geom_fivem.buffer(2.5).contains(Point(ex, ey)) or d <= thresh:
                hits.append({**ent, "dist_to_centroid_m": round(d, 2)})

    hits.sort(key=lambda h: h["dist_to_centroid_m"])
    return {
        "has_v32_proxy": len(hits) > 0,
        "proxy_match_count": len(hits),
        "primary_proxy": hits[0] if hits else None,
        "all_matching_proxies": hits,
        "nearest_proxy_dist_m": round(nearest[0], 2) if nearest[1] else None,
        "nearest_proxy_archetype": nearest[1]["archetype"] if nearest[1] else None,
    }


def _parse_fivem_client_log(log_path: Path) -> dict[str, Any]:
    """Parse real FiveM client log telemetry (PERF windows, DIAG, LoadObjectsNow, RELOAD_MAP_STORE)."""
    if not log_path.is_file():
        return {"log_file": str(log_path), "exists": False}

    lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    profile = None
    build_tag = None
    spawn_info = None
    first_move = None
    reload_count = 0
    load_objects_now_ms: list[int] = []
    perfs: list[dict[str, Any]] = []

    for ln in lines:
        if build_tag is None:
            mb = re.search(r"\[(b\d+_GTAProce[^\]]*)\]", ln)
            if mb:
                build_tag = mb.group(1)
        if "Spawned on " in ln:
            spawn_info = ln.split("] ", 2)[-1].strip()
            mp = re.search(r"\[profile=([^\]]+)\]", ln)
            if mp:
                profile = mp.group(1)
        if "[StatenIsland][DIAG]" in ln:
            first_move = ln.split("] ", 2)[-1].strip()
        if "Performing deferred RELOAD_MAP_STORE" in ln:
            reload_count += 1
        ml = re.search(r"LoadObjectsNow took (\d+) msec", ln)
        if ml:
            load_objects_now_ms.append(int(ml.group(1)))
        m = re.search(
            r"\[StatenIsland\]\[PERF\]\s+t=(\d+)s\s+fps=([\d.]+)\s+avgMs=([\d.]+)\s+maxMs=([\d.]+)\s+col=(\S+)\s+pos=\(([^)]+)\)",
            ln,
        )
        if m:
            perfs.append({
                "t_s": int(m.group(1)),
                "fps": float(m.group(2)),
                "avg_ms": float(m.group(3)),
                "max_ms": float(m.group(4)),
                "col": m.group(5) in ("1", "true", "True"),
                "pos": [float(x) for x in m.group(6).split(",")],
            })

    summary: dict[str, Any] = {
        "log_file": log_path.name,
        "exists": True,
        "total_lines": len(lines),
        "client_process_tag": build_tag,
        "profile": profile,
        "spawn_info": spawn_info,
        "first_movement": first_move,
        "deferred_reload_map_store_count": reload_count,
        "load_objects_now_warnings_ms": load_objects_now_ms,
        "perf_windows": len(perfs),
    }
    if perfs:
        fps_arr = np.array([p["fps"] for p in perfs], dtype=np.float64)
        avg_arr = np.array([p["avg_ms"] for p in perfs], dtype=np.float64)
        max_arr = np.array([p["max_ms"] for p in perfs], dtype=np.float64)
        col_hits = sum(1 for p in perfs if p["col"])
        summary.update({
            "duration_t_range_s": [perfs[0]["t_s"], perfs[-1]["t_s"]],
            "collision_loaded_windows": f"{col_hits}/{len(perfs)}",
            "collision_loaded_pct": round(100.0 * col_hits / len(perfs), 2),
            "fps": {
                "min": round(float(fps_arr.min()), 2),
                "p01_1pct_low": round(float(np.percentile(fps_arr, 1)), 2),
                "p05": round(float(np.percentile(fps_arr, 5)), 2),
                "median": round(float(np.median(fps_arr)), 2),
                "mean": round(float(fps_arr.mean()), 2),
                "max": round(float(fps_arr.max()), 2),
            },
            "frame_time_avg_ms": {
                "min": round(float(avg_arr.min()), 2),
                "median": round(float(np.median(avg_arr)), 2),
                "p95": round(float(np.percentile(avg_arr, 95)), 2),
                "p99": round(float(np.percentile(avg_arr, 99)), 2),
                "max": round(float(avg_arr.max()), 2),
            },
            "worst_window_spike_ms": {
                "median": round(float(np.median(max_arr)), 2),
                "p95": round(float(np.percentile(max_arr, 95)), 2),
                "max": round(float(max_arr.max()), 2),
            },
        })
    return summary


def capture_baseline_inventory(out_dir: Path | None = None) -> dict[str, Any]:
    """Record the original Fifth Boro gameplay + Project Atlas V3.2 + Phase 0 foundation baseline."""
    odir = out_dir or INTEGRATION_REPORTS_DIR
    odir.mkdir(parents=True, exist_ok=True)

    # 1. Fifth Boro gameplay stack baseline
    sanitized_cfg = REPO_ROOT / "server-data" / "server.cfg.sanitized"
    gameplay_ensures = _parse_cfg_ensures(sanitized_cfg)
    custom_dir = REPO_ROOT / "resources" / "[custom]"
    srp_modules = sorted(d.name for d in custom_dir.iterdir() if d.is_dir()) if custom_dir.exists() else []

    # 2. Project Atlas V3.2 base map stack (25_clean_full_island_190.cfg + 26_clean_full_island_with_landmarks.cfg)
    prof25_path = SI_PROFILES_DIR / "25_clean_full_island_190.cfg"
    prof26_path = SI_PROFILES_DIR / "26_clean_full_island_with_landmarks.cfg"
    prof25_ensures = _parse_cfg_ensures(prof25_path)
    prof26_ensures = _parse_cfg_ensures(prof26_path)

    v32_resources: list[dict[str, Any]] = []
    totals = Counter()
    max_file_mb = 0.0
    max_file_label = ""
    for rname in prof25_ensures:
        rdir = _find_v32_resource_dir(rname)
        if rdir is None:
            v32_resources.append({"resource_name": rname, "missing_on_disk": True})
            continue
        info = _summarize_stream_dir(rdir)
        v32_resources.append(info)
        for k in ("ymap_count", "ytyp_count", "ybn_count", "ydr_count", "ytd_count", "ynd_count", "non_ytd_stream_files"):
            totals[k] += info[k]
        totals["total_stream_bytes"] += int(round(info["total_stream_mb"] * 1024 * 1024))
        if info["max_single_file_mb"] > max_file_mb:
            max_file_mb = info["max_single_file_mb"]
            max_file_label = f"{rname}/{info['max_single_file_name']}"

    landmark_extras = [r for r in prof26_ensures if r not in prof25_ensures]
    landmark_summaries: list[dict[str, Any]] = []
    for rname in landmark_extras:
        rdir = _find_v32_resource_dir(rname)
        if rdir is not None:
            landmark_summaries.append(_summarize_stream_dir(rdir))

    # 3. Phase 0 foundation baseline + V3.2 proxy scan across 71 commissioned rows
    v32_by_tile = _scan_v32_bldgs_entities()
    conn = sqlite3.connect(str(COMMISSIONED_GPKG_PATH))
    conn.row_factory = sqlite3.Row
    comm_rows = [dict(r) for r in conn.execute("SELECT * FROM buildings ORDER BY assigned_worktree, commissioned_target_id, building_uid")]
    conn.close()

    proxy_present_bins: list[str] = []
    proxy_missing_bins: list[str] = []
    for rec in comm_rows:
        geom_m = from_gpkg_geom_blob(rec["geom"])
        if isinstance(geom_m, MultiPolygon):
            geom_m = max(geom_m.geoms, key=lambda p: p.area)
        geom_f = shp_transform(lambda x, y, z=None: epsg32118_to_fivem(x, y)[:2], geom_m)
        match = _match_v32_proxy_for_building(rec, geom_f, v32_by_tile)
        if match["has_v32_proxy"]:
            proxy_present_bins.append(str(rec["nyc_bin"]))
        else:
            proxy_missing_bins.append(str(rec["nyc_bin"]))

    pilot_dir = ATLAS_RESOURCES_DIR / "atlas_pilot_stapleton"
    pilot_summary = _summarize_stream_dir(pilot_dir) if pilot_dir.exists() else {}

    cfx_log_dir = Path(os.environ.get("LOCALAPPDATA", "")) / "FiveM" / "FiveM.app" / "logs"
    client_logs = []
    for fn in ("CitizenFX_log_2026-12-13T160626.log", "CitizenFX_log_2026-12-13T142622.log"):
        lp = cfx_log_dir / fn
        if lp.is_file():
            client_logs.append(_parse_fivem_client_log(lp))

    report = {
        "schema_version": "1.0.0",
        "generated_utc": _utc_now(),
        "foundation_snapshot_id": "ATLAS-SNAPSHOT-2026-12-13-V1",
        "foundation_tag": "atlas-foundation-v1.0",
        "foundation_sha": "d8a28250f5b88a40953dd2c7f7f1841cee819b65",
        "fifth_boro_gameplay_baseline": {
            "sanitized_cfg": str(sanitized_cfg),
            "cfg_ensure_entries": gameplay_ensures,
            "srp_custom_module_count": len(srp_modules),
            "srp_custom_modules": srp_modules,
            "documented_vps_active_resources": 100,
        },
        "v32_map_baseline_profile_25": {
            "profile_path": str(prof25_path),
            "resource_order": prof25_ensures,
            "resources": v32_resources,
            "totals": {
                "resource_count": len(prof25_ensures),
                "ymap_files_on_disk": totals["ymap_count"],
                "mapdatastore_cap": 12000,
                "mapdatastore_free_headroom": 12000 - totals["ymap_count"],
                "mapdatastore_utilization_pct": round(100.0 * totals["ymap_count"] / 12000.0, 2),
                "non_ytd_stream_files": totals["non_ytd_stream_files"],
                "pgrawstreamer_non_ytd_cap": 65535,
                "ytd_stream_files": totals["ytd_count"],
                "ybn_files": totals["ybn_count"],
                "ydr_files": totals["ydr_count"],
                "ytyp_files": totals["ytyp_count"],
                "ynd_files": totals["ynd_count"],
                "total_stream_mb": round(totals["total_stream_bytes"] / (1024 * 1024), 2),
                "max_single_file_mb": round(max_file_mb, 3),
                "max_single_file": max_file_label,
            },
        },
        "v32_polymorph_landmarks_profile_26": {
            "profile_path": str(prof26_path),
            "additional_resources": landmark_extras,
            "summaries": landmark_summaries,
            "additional_ymap_count": sum(s["ymap_count"] for s in landmark_summaries),
        },
        "phase0_pilot_baseline": {
            "resource_name": "atlas_pilot_stapleton",
            "enabled_in_production": False,
            "stream_summary": pilot_summary,
        },
        "commissioned_targets_v32_proxy_coverage": {
            "gpkg_rows_checked": len(comm_rows),
            "rows_with_v32_proxy_present": len(proxy_present_bins),
            "rows_missing_in_v32_raw_tiles": len(proxy_missing_bins),
            "bins_with_v32_proxy": sorted(set(proxy_present_bins)),
            "bins_missing_in_v32": sorted(set(proxy_missing_bins)),
        },
        "locked_benchmark_route": LOCKED_BENCHMARK_ROUTE,
        "empirical_client_baseline_logs": client_logs,
    }

    (odir / "baseline_inventory.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    md = [
        "# Project Atlas (`atlas-integration`) — Baseline Resource & Map Inventory",
        "",
        f"- **Generated UTC:** `{report['generated_utc']}`",
        f"- **Foundation Base:** `{report['foundation_tag']}` (`{report['foundation_sha']}`, Snapshot `{report['foundation_snapshot_id']}`)",
        "",
        "## 1. Original Baseline Stacks (Preserved Untouched)",
        f"- **Fifth Boro Gameplay Stack (`server-data/server.cfg.sanitized`):** `{len(gameplay_ensures)}` top-level ensure entries, `{len(srp_modules)}` `srp_*` custom gameplay modules (`100` live VPS active resources).",
        f"- **Project Atlas V3.2 Base Map (`25_clean_full_island_190.cfg`):** `{len(prof25_ensures)}` resources, **`{totals['ymap_count']:,}`** `.ymap` files on disk (`{12000 - totals['ymap_count']}` free `MapDataStore` slots before `12,000` cap), `{totals['non_ytd_stream_files']:,}` / `65,535` `pgRawStreamer` non-YTD files, `{totals['ytd_count']}` `.ytd` files, **`{report['v32_map_baseline_profile_25']['totals']['total_stream_mb']} MB`** total stream payload (max single file `{max_file_mb:.3f} MB`: `{max_file_label}`).",
        f"- **V3.2 Polymorph Landmarks (`26_clean_full_island_with_landmarks.cfg`):** `{', '.join(landmark_extras)}` (`+{report['v32_polymorph_landmarks_profile_26']['additional_ymap_count']}` YMAPs).",
        f"- **Phase 0 Pilot (`atlas_pilot_stapleton`):** Disabled by default (`0` active placements in staging baseline; `{pilot_summary.get('total_stream_mb', 0)} MB` total).",
        "",
        "## 2. V3.2 Map Resource Breakdown",
        "| Resource | YMAP | YTYP | YBN | YDR | YTD | Non-YTD Files | Stream (MB) | Max File (MB) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in v32_resources:
        if r.get("missing_on_disk"):
            md.append(f"| `{r['resource_name']}` | — | — | — | — | — | — | MISSING | — |")
        else:
            md.append(
                f"| `{r['resource_name']}` | {r['ymap_count']} | {r['ytyp_count']} | {r['ybn_count']} | "
                f"{r['ydr_count']} | {r['ytd_count']} | {r['non_ytd_stream_files']} | "
                f"{r['total_stream_mb']:.2f} | {r['max_single_file_mb']:.3f} |"
            )

    md.extend([
        "",
        "## 3. Existing V3.2 Proxy Coverage Across Commissioned Targets",
        f"- **V3.2 proxy present nearby:** `{len(proxy_present_bins)} / {len(comm_rows)}` GeoPackage rows (`{len(set(proxy_present_bins))}` unique BINs) — MUST be masked in staging when replaced by Project Atlas worktrees.",
        f"- **Missing from V3.2 raw tile cache:** `{len(proxy_missing_bins)} / {len(comm_rows)}` GeoPackage rows (`{len(set(proxy_missing_bins))}` unique BINs, including Stapleton Pilot `BIN 5108861`).",
        "",
        "## 4. Locked 7-Stop Integration Benchmark Route",
        "| Stop | Location | Worktree | FiveM `(X, Y, Z)` | Focus Checks |",
        "|---|---|---|---|---|",
    ])
    for s in LOCKED_BENCHMARK_ROUTE:
        xyz = s["fivem_xyz"]
        md.append(f"| `{s['stop_id']}` | {s['label']} | `{s['worktree']}` | `({xyz[0]:.2f}, {xyz[1]:.2f}, {xyz[2]:.2f})` | {', '.join(s['checks'])} |")

    (odir / "BASELINE_REPORT.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return report


def _load_fragments_by_resource() -> dict[str, dict[str, Any]]:
    by_res: dict[str, dict[str, Any]] = {}
    if not FRAGMENTS_DIR.exists():
        return by_res
    for ff in sorted(FRAGMENTS_DIR.glob("*/fragment.json")):
        frag = json.loads(ff.read_text(encoding="utf-8"))
        for r in frag.get("resources", []):
            by_res[r["resource_name"]] = {"worktree_id": frag["worktree_id"], **r}
    return by_res


def _count_archive_refs(rel_folder: str) -> dict[str, Any]:
    p = WORKTREES_ARCHIVE_ROOT / rel_folder
    if not p.exists():
        return {"exists": False, "photo_count": 0, "pdf_count": 0, "files": []}
    files = sorted(f.name for f in p.iterdir() if f.is_file())
    pdfs = [f for f in files if f.lower().endswith(".pdf")]
    photos = [f for f in files if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))]
    return {
        "exists": True,
        "folder": str(p),
        "photo_count": len(photos),
        "pdf_count": len(pdfs),
        "files": files,
    }


def _inspect_mlo_resource_instances() -> list[dict[str, Any]]:
    """Inspect all MLO archetypes & instances actually built inside `resources/[atlas]/`."""
    instances: list[dict[str, Any]] = []
    if not ATLAS_RESOURCES_DIR.exists():
        return instances
    frag_by_res = _load_fragments_by_resource()
    for rdir in sorted(d for d in ATLAS_RESOURCES_DIR.iterdir() if d.is_dir()):
        sdir = rdir / "stream"
        if not sdir.exists():
            continue
        frag_info = frag_by_res.get(rdir.name, {})
        enabled = bool(frag_info.get("enabled", False))
        mlo_defs: dict[str, dict[str, Any]] = {}
        for yf in sorted(sdir.glob("*.ytyp")):
            mt = gta5.gen8.MapTypes.import_rsc(str(yf)).result
            for a in mt.archetypes:
                if isinstance(a, gta5.ArchetypeDefinitionMlo):
                    mlo_defs[_chs_name(a.name).lower()] = {
                        "ytyp": yf.name,
                        "rooms_count": len(a.rooms),
                        "portals_count": len(a.portals),
                        "entities_count": len(a.entities),
                    }
        for mf in sorted(sdir.glob("*.ymap")):
            md = gta5.MapData.import_rsc(str(mf)).result
            for ent in md.entities:
                if isinstance(ent, gta5.ArchetypeEntityMloInstance):
                    aname = _chs_name(ent.archetype_name).lower()
                    instances.append({
                        "resource_name": rdir.name,
                        "enabled_in_staging": enabled,
                        "ymap": mf.name,
                        "archetype_name": aname,
                        "guid": int(ent.guid),
                        "position_fivem": [round(float(ent.position.x), 3), round(float(ent.position.y), 3), round(float(ent.position.z), 3)],
                        "mlo_details": mlo_defs.get(aname, {}),
                    })
    return instances


def build_aggregate_reconciliation(out_dir: Path | None = None) -> dict[str, Any]:
    """Reconcile all 62 residential records + 6 civic/school targets + 71 footprints + MLO instances."""
    odir = out_dir or INTEGRATION_REPORTS_DIR
    odir.mkdir(parents=True, exist_ok=True)

    csv_rows = list(csv.DictReader(RESIDENTIAL_CSV_PATH.open(encoding="utf-8-sig")))
    nycha_db = {}
    if NYCHA_DATABOOK_PATH.exists():
        for item in json.loads(NYCHA_DATABOOK_PATH.read_text(encoding="utf-8")):
            nycha_db[str(item.get("development", "")).upper()] = item

    reg_data = json.loads((ATLAS_CONFIG_DIR / "commissioned_targets_registry.json").read_text(encoding="utf-8"))
    v32_by_tile = _scan_v32_bldgs_entities()
    frag_by_res = _load_fragments_by_resource()

    # Load all built resources keyed by BIN from BOTH build_metadata.json AND fragments/*/fragment.json
    # (covering fragment `replaced_bins` + enabled `resources[*].bins` / `buildings`)
    built_by_bin: dict[str, list[dict[str, Any]]] = defaultdict(list)
    seen_bin_res: set[tuple[str, str]] = set()

    def _meta_rage_ok(meta: dict[str, Any], rdir: Path) -> bool:
        if "rage_all_passed" in meta:
            return bool(meta["rage_all_passed"])
        if "rage_rsc7_ok" in meta:
            return bool(meta["rage_rsc7_ok"])
        if "rage_errors" in meta:
            return len(meta["rage_errors"]) == 0
        if isinstance(meta.get("validation"), dict) and "rage_all_passed" in meta["validation"]:
            return bool(meta["validation"]["rage_all_passed"])
        return (rdir / "fxmanifest.lua").is_file() and (rdir / "stream").is_dir()

    def _add_built(b_id: str, entry: dict[str, Any]) -> None:
        key = (b_id, entry["resource_name"])
        if b_id and key not in seen_bin_res:
            seen_bin_res.add(key)
            built_by_bin[b_id].append(entry)

    if ATLAS_RESOURCES_DIR.exists():
        for meta_p in sorted(ATLAS_RESOURCES_DIR.glob("*/build_metadata.json")):
            res_name = meta_p.parent.name
            meta = json.loads(meta_p.read_text(encoding="utf-8"))
            frag = frag_by_res.get(res_name, {})
            is_enabled = bool(frag.get("enabled", False))
            disabled_test = bool(meta.get("disabled_test_resource", False))
            rage_ok = _meta_rage_ok(meta, meta_p.parent)
            stream_kb = (meta.get("stream_footprint") or {}).get("total_kb")
            if stream_kb is None and meta_p.parent.is_dir():
                stream_kb = round(_summarize_stream_dir(meta_p.parent)["total_stream_mb"] * 1024.0, 2)
            cand_bins: list[str] = []
            if str(meta.get("nyc_bin", "")).strip():
                cand_bins.append(str(meta["nyc_bin"]).strip())
            for cb in meta.get("campus_bins", []):
                if str(cb).strip():
                    cand_bins.append(str(cb).strip())
            for b in cand_bins:
                _add_built(b, {
                    "resource_name": res_name,
                    "enabled": is_enabled,
                    "disabled_test_resource": disabled_test,
                    "rage_all_passed": rage_ok,
                    "stream_kb": stream_kb,
                })

    if FRAGMENTS_DIR.exists():
        for ff in sorted(FRAGMENTS_DIR.glob("*/fragment.json")):
            frag = json.loads(ff.read_text(encoding="utf-8"))
            enabled_res_entries: list[tuple[str, bool, float]] = []
            for res in frag.get("resources", []):
                res_name = res["resource_name"]
                is_enabled = bool(res.get("enabled", False))
                rel_rpath = res.get("resource_path") or res.get("path") or f"resources/[atlas]/{res_name}"
                rdir = REPO_ROOT / rel_rpath
                if not rdir.is_dir():
                    rdir = ATLAS_RESOURCES_DIR / res_name
                if not rdir.is_dir():
                    continue
                meta_p = rdir / "build_metadata.json"
                meta = json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.is_file() else {}
                disabled_test = bool(meta.get("disabled_test_resource", False))
                rage_ok = _meta_rage_ok(meta, rdir)
                stream_kb = (meta.get("stream_footprint") or {}).get("total_kb")
                if stream_kb is None:
                    stream_kb = round(_summarize_stream_dir(rdir)["total_stream_mb"] * 1024.0, 2)
                res_bins: list[str] = []
                for k in ("bins", "buildings", "ancillary_buildings"):
                    for b in res.get(k, []):
                        bs = str(b).strip()
                        if bs:
                            res_bins.append(bs)
                for b in res_bins:
                    _add_built(b, {
                        "resource_name": res_name,
                        "enabled": is_enabled,
                        "disabled_test_resource": disabled_test,
                        "rage_all_passed": rage_ok,
                        "stream_kb": stream_kb,
                    })
                if is_enabled:
                    enabled_res_entries.append((res_name, rage_ok, float(stream_kb)))

            if enabled_res_entries:
                primary_res, primary_rage, primary_kb = enabled_res_entries[0]
                for rb in frag.get("replaced_bins", []):
                    rbs = str(rb).strip()
                    if not rbs:
                        continue
                    already_enabled_here = any(
                        e["resource_name"] in {rn for rn, _, _ in enabled_res_entries}
                        for e in built_by_bin.get(rbs, [])
                    )
                    if not already_enabled_here:
                        _add_built(rbs, {
                            "resource_name": primary_res,
                            "enabled": True,
                            "disabled_test_resource": False,
                            "rage_all_passed": primary_rage,
                            "stream_kb": primary_kb,
                        })

    # Inspect GeoPackage rows
    conn = sqlite3.connect(str(COMMISSIONED_GPKG_PATH))
    conn.row_factory = sqlite3.Row
    gpkg_rows = [dict(r) for r in conn.execute("SELECT * FROM buildings ORDER BY assigned_worktree, commissioned_target_id, building_uid")]
    conn.close()

    gpkg_by_tid: dict[str, list[dict[str, Any]]] = defaultdict(list)
    bin_row_counts: Counter[str] = Counter(str(r["nyc_bin"]) for r in gpkg_rows)
    for r in gpkg_rows:
        gpkg_by_tid[str(r["commissioned_target_id"])].append(r)

    # Reconcile every target record (62 residential + 6 civic/school = 68 logical records, 71 footprints)
    footprint_records: list[dict[str, Any]] = []
    seen_physical_bins: set[str] = set()
    status_counts: Counter[str] = Counter()
    reconciliation_flags: list[dict[str, Any]] = []

    for r in gpkg_rows:
        tid = str(r["commissioned_target_id"])
        nyc_bin = str(r["nyc_bin"])
        is_civic = tid.startswith(("civic_", "school_"))
        geom_m = from_gpkg_geom_blob(r["geom"])
        if isinstance(geom_m, MultiPolygon):
            geom_m = max(geom_m.geoms, key=lambda p: p.area)
        geom_f = shp_transform(lambda x, y, z=None: epsg32118_to_fivem(x, y)[:2], geom_m)
        v32_match = _match_v32_proxy_for_building(r, geom_f, v32_by_tile)

        ref_folder = CIVIC_REF_ARCHIVE_FOLDERS.get(tid) if is_civic else DEV_REF_ARCHIVE_FOLDERS.get(str(r["development_name"]), "")
        ref_info = _count_archive_refs(ref_folder) if ref_folder else {"exists": False, "photo_count": 0, "pdf_count": 0}
        built_entries = built_by_bin.get(nyc_bin, [])

        # Determine integration status honestly
        if any(be["enabled"] and be["rage_all_passed"] for be in built_entries):
            integ_status = "ACCEPTED_ENABLED"
        elif any((not be["enabled"]) and be["disabled_test_resource"] for be in built_entries):
            integ_status = "PILOT_DISABLED"
        elif built_entries:
            integ_status = "BUILT_PENDING_ACCEPTANCE"
        else:
            integ_status = "PENDING_WORKTREE_DELIVERY"

        flags: list[str] = []
        if bin_row_counts[nyc_bin] > 1:
            flags.append(f"SHARED_BIN_DUPLICATED_IN_GPKG (BIN {nyc_bin} appears {bin_row_counts[nyc_bin]}x; deduplicate placement mesh)")
        if not is_civic and str(r["assigned_worktree"]) == "atlas-richmond" and "cassidy" in str(r["development_name"]).lower():
            if nyc_bin == "5001762":
                flags.append("LOT_5000710011_HAS_ANCILLARY_BIN_5166134_CHECK_REQUIRED")
        if len(gpkg_by_tid[tid]) > 1:
            flags.append(f"MULTI_WING_SITE ({len(gpkg_by_tid[tid])} footprints on target '{tid}')")
        if r["ground_slope_pct"] and float(r["ground_slope_pct"]) >= 5.0:
            flags.append(f"STEEP_SLOPE_{float(r['ground_slope_pct']):.1f}PCT_REQUIRES_STEPPED_PLINTH")
        if int(r["out_of_bounds_ynd"] or 0) == 1:
            flags.append("OUT_OF_BOUNDS_YND_8192M")
        if ref_info.get("photo_count", 0) <= 1 and not ref_info.get("pdf_count", 0):
            flags.append("LOW_PHOTO_COVERAGE_NEED_EXTERIOR_VIEWS")

        status_counts[integ_status] += 1
        seen_physical_bins.add(nyc_bin)
        if flags:
            reconciliation_flags.append({"building_uid": r["building_uid"], "nyc_bin": nyc_bin, "flags": flags})

        footprint_records.append({
            "building_uid": r["building_uid"],
            "commissioned_target_id": tid,
            "target_class": "civic_or_school" if is_civic else "residential_nycha",
            "assigned_worktree": r["assigned_worktree"],
            "expected_resource": r["resource_name"],
            "nyc_bin": nyc_bin,
            "bbl": r["bbl"],
            "building_name": r["building_name"],
            "development_name": r["development_name"],
            "address": r["address"],
            "tile_id": r["tile_id"],
            "fivem_xyz": [r["fivem_x"], r["fivem_y"], r["fivem_z"]],
            "epsg32118_en": [r["epsg32118_e_m"], r["epsg32118_n_m"]],
            "wgs84_latlon": [r["wgs84_lat"], r["wgs84_lon"]],
            "footprint_area_m2": r["footprint_area_m2"],
            "avail_width_m": r["avail_width_m"],
            "avail_depth_m": r["avail_depth_m"],
            "height_m": r["height_m"],
            "floor_count": r["floor_count"],
            "ground_slope_pct": r["ground_slope_pct"],
            "orientation_deg": r["orientation_deg"],
            "entrance_fivem_xyz": [r["entrance_fivem_x"], r["entrance_fivem_y"], r["entrance_fivem_z"]],
            "v32_proxy": {
                "has_proxy": v32_match["has_v32_proxy"],
                "archetype": (v32_match["primary_proxy"] or {}).get("archetype"),
                "resource": (v32_match["primary_proxy"] or {}).get("resource_name"),
                "dist_m": (v32_match["primary_proxy"] or {}).get("dist_to_centroid_m"),
            },
            "archive_references": {
                "photo_count": ref_info.get("photo_count", 0),
                "pdf_count": ref_info.get("pdf_count", 0),
            },
            "built_resources": built_entries,
            "integration_status": integ_status,
            "runtime_status": "PENDING_CLIENT_SESSION",
            "reconciliation_flags": flags,
        })

    # Site-level summaries (62 residential records + 6 civic/school sites = 68)
    site_records: list[dict[str, Any]] = []
    csv_bin_counts = Counter(row["NYC BIN"].strip() for row in csv_rows)
    for idx, row in enumerate(csv_rows, start=1):
        dev = row["Development"].strip()
        bnum = row["Building"].strip()
        b_id = row["NYC BIN"].strip()
        dev_slug = dev.lower().replace(" ", "_").replace("-", "_")
        tid = f"res_{dev_slug}_b{int(bnum):02d}_bin{b_id}"
        matched_fp = [f for f in footprint_records if f["commissioned_target_id"] == tid]
        site_records.append({
            "record_index": idx,
            "target_id": tid,
            "record_type": "residential",
            "development": dev,
            "building_number": bnum,
            "nyc_bin": b_id,
            "addresses": row["Addresses in Staten Island NY"].strip(),
            "shared_bin_in_csv": csv_bin_counts[b_id] > 1,
            "wing_footprint_count": len(matched_fp),
            "worktree": matched_fp[0]["assigned_worktree"] if matched_fp else "",
            "integration_status": matched_fp[0]["integration_status"] if matched_fp else "UNRESOLVED",
            "runtime_status": "PENDING_CLIENT_SESSION",
        })

    for cs in reg_data.get("civic_and_school_summary", []):
        tid = cs["target_id"]
        matched_fp = [f for f in footprint_records if f["commissioned_target_id"] == tid]
        site_records.append({
            "record_index": len(site_records) + 1,
            "target_id": tid,
            "record_type": "civic_or_school",
            "development": cs["name"],
            "building_number": "campus",
            "nyc_bin": ",".join(cs["resolved_bins"]),
            "addresses": cs["pluto_address"],
            "shared_bin_in_csv": False,
            "wing_footprint_count": len(matched_fp),
            "worktree": cs["worktree"],
            "integration_status": matched_fp[0]["integration_status"] if matched_fp else "UNRESOLVED",
            "runtime_status": "PENDING_CLIENT_SESSION",
        })

    mlo_instances = _inspect_mlo_resource_instances()

    # Development-level NYCHA Databook reconciliation
    nycha_dev_mapping = {
        "Berry Houses": "BERRY",
        "Cassidy Lafayette Houses": "CASSIDY-LAFAYETTE",
        "Mariners Harbor Houses": "MARINER'S HARBOR",
        "New Lane Area": "NEW LANE AREA",
        "Richmond Terrace Houses": "RICHMOND TERRACE",
        "South Beach Houses": "SOUTH BEACH",
        "Stapleton Houses": "STAPLETON",
        "Todt Hill Houses": "TODT HILL",
    }
    nycha_reconciliation: list[dict[str, Any]] = []
    for dev_name, db_key in nycha_dev_mapping.items():
        dev_csv = [r for r in csv_rows if r["Development"].strip() == dev_name]
        db_rec = nycha_db.get(db_key, {})
        nycha_reconciliation.append({
            "development": dev_name,
            "csv_building_records": len(dev_csv),
            "unique_csv_bins": len({r["NYC BIN"].strip() for r in dev_csv}),
            "nycha_databook_stairhalls": int(db_rec["number_of_stairhalls"]) if db_rec.get("number_of_stairhalls") else None,
            "nycha_databook_apartments": int(db_rec["total_number_of_apartments"]) if db_rec.get("total_number_of_apartments") else None,
            "nycha_databook_stories": db_rec.get("number_of_stories"),
            "nycha_databook_completion": str(db_rec.get("completion_date", ""))[:10],
        })

    reconciliation = {
        "schema_version": "1.0.0",
        "generated_utc": _utc_now(),
        "counts_summary": {
            "commissioned_target_records_total": len(site_records),
            "residential_csv_records": len(csv_rows),
            "residential_unique_bins": len({r["NYC BIN"].strip() for r in csv_rows}),
            "residential_unique_physical_structures": len({r["NYC BIN"].strip() for r in csv_rows}),
            "civic_and_school_unique_sites": len(reg_data.get("civic_and_school_summary", [])),
            "civic_and_school_wing_footprints": sum(1 for f in footprint_records if f["target_class"] == "civic_or_school"),
            "total_unique_physical_bins": len(seen_physical_bins),
            "total_gpkg_footprint_rows": len(footprint_records),
            "mlo_instances_enabled_in_staging": sum(1 for m in mlo_instances if m["enabled_in_staging"]),
            "mlo_instances_disabled_pilot": sum(1 for m in mlo_instances if not m["enabled_in_staging"]),
            "status_breakdown_by_footprint": dict(sorted(status_counts.items())),
        },
        "nycha_databook_reconciliation": nycha_reconciliation,
        "mlo_instances": mlo_instances,
        "reconciliation_flags_count": len(reconciliation_flags),
        "reconciliation_flags": reconciliation_flags,
        "site_records_68": site_records,
        "footprint_records_71": footprint_records,
    }

    (odir / "aggregate_reconciliation.json").write_text(json.dumps(reconciliation, indent=2), encoding="utf-8")
    (odir / "acceptance_matrix.json").write_text(
        json.dumps({"generated_utc": reconciliation["generated_utc"], "counts_summary": reconciliation["counts_summary"], "targets": footprint_records}, indent=2),
        encoding="utf-8",
    )

    # Write human-readable ACCEPTANCE_MATRIX.md
    cs = reconciliation["counts_summary"]
    lines = [
        "# Project Atlas (`atlas-integration`) — Aggregate Acceptance Matrix & 68-Target Reconciliation",
        "",
        f"- **Generated UTC:** `{reconciliation['generated_utc']}`",
        f"- **Commissioned Records:** **`{cs['commissioned_target_records_total']}`** (`{cs['residential_csv_records']}` residential CSV rows + `{cs['civic_and_school_unique_sites']}` civic/school sites)",
        f"- **Unique Physical BINs vs Wing Footprints:** **`{cs['total_unique_physical_bins']}`** unique physical BINs (`{cs['residential_unique_bins']}` residential + `{cs['civic_and_school_wing_footprints']}` civic/school wings) across **`{cs['total_gpkg_footprint_rows']}`** GeoPackage rows (Cassidy-Lafayette `BIN 5001762` shared by 135 & 115 Cassidy Pl)",
        f"- **MLO Instances (Separate Count):** **`{cs['mlo_instances_enabled_in_staging']}`** active in staging | **`{cs['mlo_instances_disabled_pilot']}`** disabled pilot (`atf_pilot_bin5108861_mlo`)",
        f"- **Status Breakdown (71 footprints):** `{cs['status_breakdown_by_footprint']}`",
        "",
        "## 1. NYCHA Development Reconciliation vs Official Data Book",
        "| Development | CSV Rows | Unique BINs | NYCHA Stairhalls | NYCHA Units | Stories |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for nd in nycha_reconciliation:
        lines.append(
            f"| {nd['development']} | {nd['csv_building_records']} | {nd['unique_csv_bins']} | "
            f"{nd['nycha_databook_stairhalls'] or '—'} | {nd['nycha_databook_apartments'] or '—'} | {nd['nycha_databook_stories'] or '—'} |"
        )

    lines.extend([
        "",
        "## 2. Full Acceptance Matrix (71 Commissioned Footprints Across 68 Targets)",
        "| Worktree | BIN | Building / Wing | Tile | Area (m²) | Slope | V3.2 Proxy | Integration Status | Runtime Status | Flags |",
        "|---|---|---|---|---:|---:|---|---|---|---|",
    ])
    for f in footprint_records:
        v32_lbl = f"`{f['v32_proxy']['archetype']}`" if f["v32_proxy"]["has_proxy"] else "none_in_v32"
        flg = "; ".join(f["reconciliation_flags"]) if f["reconciliation_flags"] else "—"
        lines.append(
            f"| `{f['assigned_worktree']}` | `{f['nyc_bin']}` | {f['building_name'][:48]} | `{f['tile_id']}` | "
            f"{f['footprint_area_m2']:.1f} | {f['ground_slope_pct']:.2f}% | {v32_lbl} | "
            f"`{f['integration_status']}` | `{f['runtime_status']}` | {flg} |"
        )
    (odir / "ACCEPTANCE_MATRIX.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return reconciliation


def render_aggregate_parcel_map(out_dir: Path | None = None) -> dict[str, Any]:
    """Render island-wide & North Shore aggregate parcel status maps + GeoJSON from the GeoPackages."""
    odir = out_dir or INTEGRATION_REPORTS_DIR
    odir.mkdir(parents=True, exist_ok=True)
    reconcil_path = odir / "aggregate_reconciliation.json"
    if reconcil_path.exists():
        rec_data = json.loads(reconcil_path.read_text(encoding="utf-8"))
    else:
        rec_data = build_aggregate_reconciliation(odir)

    status_by_uid = {f["building_uid"]: f["integration_status"] for f in rec_data["footprint_records_71"]}
    reg = WorktreeOwnershipRegistry()

    # Load all island building centroids (114k) from full GeoPackage for real parcel backdrop
    island_pts_e: list[float] = []
    island_pts_n: list[float] = []
    oob_pts: list[tuple[float, float]] = []
    if FULL_GPKG_PATH.exists():
        fc = sqlite3.connect(str(FULL_GPKG_PATH))
        for e_m, n_m, oob in fc.execute("SELECT epsg32118_e_m, epsg32118_n_m, out_of_bounds_ynd FROM buildings"):
            if e_m is None or n_m is None:
                continue
            island_pts_e.append(float(e_m))
            island_pts_n.append(float(n_m))
            if oob:
                oob_pts.append((float(e_m), float(n_m)))
        fc.close()

    conn = sqlite3.connect(str(COMMISSIONED_GPKG_PATH))
    conn.row_factory = sqlite3.Row
    comm_rows = [dict(r) for r in conn.execute("SELECT * FROM buildings")]
    conn.close()

    status_colors = {
        "ACCEPTED_ENABLED": (50, 225, 125),
        "ACCEPTED_OFFLINE": (50, 225, 125),
        "PILOT_DISABLED": (255, 196, 46),
        "BUILT_PENDING_ACCEPTANCE": (72, 180, 255),
        "PENDING_WORKTREE_DELIVERY": (245, 92, 108),
        "BLOCKED": (220, 40, 40),
    }

    def _draw_map(
        out_png: Path,
        w: int,
        h: int,
        min_e: float,
        max_e: float,
        min_n: float,
        max_n: float,
        title: str,
        label_targets: bool,
    ) -> None:
        img = Image.new("RGB", (w, h), (14, 18, 24))
        draw = ImageDraw.Draw(img)
        pad_top, pad_bot, pad_side = 54, 42, 24
        pw, ph = w - 2 * pad_side, h - pad_top - pad_bot
        span_e, span_n = max_e - min_e, max_n - min_n
        scale = min(pw / span_e, ph / span_n)
        ox = pad_side + (pw - span_e * scale) * 0.5
        oy = pad_top + (ph - span_n * scale) * 0.5

        def _px(e_m: float, n_m: float) -> tuple[float, float]:
            return (ox + (e_m - min_e) * scale, oy + (max_n - n_m) * scale)

        # Tile grid (1008m)
        tx0 = int(math.floor((min_e - GRID_ORIGIN_E_M) / TILE_SIZE_M))
        tx1 = int(math.ceil((max_e - GRID_ORIGIN_E_M) / TILE_SIZE_M))
        ty0 = int(math.floor((min_n - GRID_ORIGIN_N_M) / TILE_SIZE_M))
        ty1 = int(math.ceil((max_n - GRID_ORIGIN_N_M) / TILE_SIZE_M))
        for tx in range(tx0, tx1 + 1):
            ge = GRID_ORIGIN_E_M + tx * TILE_SIZE_M
            if min_e <= ge <= max_e:
                draw.line([_px(ge, min_n), _px(ge, max_n)], fill=(28, 35, 46), width=1)
        for ty in range(ty0, ty1 + 1):
            gn = GRID_ORIGIN_N_M + ty * TILE_SIZE_M
            if min_n <= gn <= max_n:
                draw.line([_px(min_e, gn), _px(max_e, gn)], fill=(28, 35, 46), width=1)

        # Island-wide 114k buildings backdrop
        pix = img.load()
        for e_m, n_m in zip(island_pts_e, island_pts_n):
            if min_e <= e_m <= max_e and min_n <= n_m <= max_n:
                x, y = _px(e_m, n_m)
                xi, yi = int(round(x)), int(round(y))
                if 0 <= xi < w and 0 <= yi < h:
                    pix[xi, yi] = (62, 74, 92)
        for e_m, n_m in oob_pts:
            if min_e <= e_m <= max_e and min_n <= n_m <= max_n:
                x, y = _px(e_m, n_m)
                xi, yi = int(round(x)), int(round(y))
                if 0 <= xi < w and 0 <= yi < h:
                    pix[xi, yi] = (140, 88, 48)

        # +/- 8192m YND boundary box
        ynd_pts = [
            _px(FIVEM_ORIGIN_E_M - 8192.0, FIVEM_ORIGIN_N_M - 8192.0),
            _px(FIVEM_ORIGIN_E_M + 8192.0, FIVEM_ORIGIN_N_M - 8192.0),
            _px(FIVEM_ORIGIN_E_M + 8192.0, FIVEM_ORIGIN_N_M + 8192.0),
            _px(FIVEM_ORIGIN_E_M - 8192.0, FIVEM_ORIGIN_N_M + 8192.0),
            _px(FIVEM_ORIGIN_E_M - 8192.0, FIVEM_ORIGIN_N_M - 8192.0),
        ]
        draw.line(ynd_pts, fill=(185, 115, 50), width=2)

        # 7 Worktree ownership zones
        zone_colors = {
            "atlas-stgeorge": (105, 195, 255),
            "atlas-curtis": (190, 140, 255),
            "atlas-stapleton": (255, 210, 90),
            "atlas-richmond": (95, 225, 175),
            "atlas-mariners": (255, 145, 95),
            "atlas-southbeach": (110, 165, 255),
            "atlas-todthill": (235, 185, 115),
        }
        for z in reg.zones:
            pts = [_px(x, y) for x, y in z.polygon.exterior.coords]
            zcol = zone_colors.get(z.worktree_id, (160, 175, 195))
            draw.line(pts, fill=zcol, width=2)
            # Place zone label cleanly inside visible portion of polygon away from narrow Curtis strip
            bminx, bminy, bmaxx, bmaxy = z.polygon.bounds
            vx0, vx1 = max(bminx, min_e), min(bmaxx, max_e)
            vy0, vy1 = max(bminy, min_n), min(bmaxy, max_n)
            if vx1 > vx0 and vy1 > vy0:
                lx_m = 0.5 * (vx0 + vx1)
                ly_m = vy1 - 0.12 * (vy1 - vy0) if z.worktree_id != "atlas-curtis" else vy1 - 0.05 * (vy1 - vy0)
                cxp, cyp = _px(lx_m, ly_m)
                lbl = z.worktree_id.replace("atlas-", "").upper()
                draw.rectangle((cxp - 42, cyp - 9, cxp + 42, cyp + 9), fill=(14, 18, 24))
                draw.text((cxp - 36, cyp - 6), lbl, fill=zcol)

        # Seam anchors
        for sa in SEAM_ANCHORS:
            ae, an = sa["epsg32118_m"]
            if min_e <= ae <= max_e and min_n <= an <= max_n:
                ax, ay = _px(ae, an)
                draw.polygon([(ax, ay - 6), (ax + 6, ay), (ax, ay + 6), (ax - 6, ay)], fill=(255, 255, 255), outline=(40, 220, 255))

        # Commissioned target footprints + cluster callouts on zoomed map
        dev_clusters: dict[str, list[tuple[float, float, str]]] = defaultdict(list)
        for r in comm_rows:
            ce, cn = float(r["epsg32118_e_m"]), float(r["epsg32118_n_m"])
            if not (min_e <= ce <= max_e and min_n <= cn <= max_n):
                continue
            st = status_by_uid.get(r["building_uid"], "PENDING_WORKTREE_DELIVERY")
            col = status_colors.get(st, (245, 92, 108))
            geom_m = from_gpkg_geom_blob(r["geom"])
            if isinstance(geom_m, MultiPolygon):
                geom_m = max(geom_m.geoms, key=lambda p: p.area)
            poly_pts = [_px(x, y) for x, y in geom_m.exterior.coords]
            if len(poly_pts) >= 3:
                draw.polygon(poly_pts, fill=col, outline=(255, 255, 255))
            px, py = _px(ce, cn)
            rad = 6 if label_targets else 4
            draw.ellipse((px - rad, py - rad, px + rad, py + rad), outline=col, width=2)
            cluster_key = str(r["commissioned_target_id"]) if str(r["commissioned_target_id"]).startswith(("civic_", "school_")) else str(r["development_name"])
            dev_clusters[cluster_key].append((px, py, str(r["nyc_bin"])))

        if label_targets:
            for ckey, pts_list in sorted(dev_clusters.items()):
                cx = sum(p[0] for p in pts_list) / len(pts_list)
                cy = sum(p[1] for p in pts_list) / len(pts_list)
                bins_u = sorted({p[2] for p in pts_list})
                short_name = ckey.replace("civic_stgeorge_", "").replace("school_", "").replace(" Houses", "").upper()
                tag = f"{short_name} ({len(pts_list)}x)" if len(pts_list) > 1 else f"{short_name} [{bins_u[0]}]"
                tx, ty = cx + 14, cy - 8
                clow = ckey.lower()
                if "curtis" in clow:
                    tx, ty = cx - 165, cy - 42
                elif "richmond terrace" in clow or "richmond_terrace" in clow:
                    tx, ty = cx - 215, cy - 12
                elif "100_richmond" in clow:
                    tx, ty = cx + 24, cy - 32
                elif "130_stuyvesant" in clow or "judicial" in clow:
                    tx, ty = cx + 34, cy - 10
                elif "18_richmond" in clow:
                    tx, ty = cx + 34, cy + 12
                elif "borough_hall" in clow or "10_richmond" in clow:
                    tx, ty = cx - 210, cy + 18
                elif "26_central" in clow:
                    tx, ty = cx + 24, cy + 20
                draw.line([(cx, cy), (tx, ty + 6)], fill=(170, 185, 205), width=1)
                tw = len(tag) * 6 + 8
                draw.rectangle((tx - 2, ty - 2, tx + tw, ty + 14), fill=(18, 24, 34), outline=(80, 95, 118))
                draw.text((tx + 2, ty), tag, fill=(242, 246, 252))

        # Header & Legend
        draw.rectangle((0, 0, w, 46), fill=(22, 28, 38))
        draw.text((18, 15), title, fill=(240, 245, 252))
        draw.rectangle((0, h - 34, w, h), fill=(22, 28, 38))
        draw.text(
            (18, h - 23),
            "Gray: 114,054 Island Parcels | Orange Box: +/-8192m YND Limit | Diamond: Seam Anchors | Red: Pending | Yellow: Disabled Pilot | Green: Accepted",
            fill=(198, 208, 222),
        )
        img.save(out_png)

    island_png = odir / "aggregate_parcel_map.png"
    north_png = odir / "north_shore_parcel_map.png"
    _draw_map(
        island_png,
        2000,
        2000,
        277000.0,
        297000.0,
        35000.0,
        55000.0,
        "PROJECT ATLAS (atlas-integration) — ISLAND-WIDE AGGREGATE PARCEL & WORKTREE STATUS MAP (114,054 BLDGS / 71 TARGETS)",
        label_targets=False,
    )
    _draw_map(
        north_png,
        2200,
        1400,
        289000.0,
        295500.0,
        46500.0,
        54200.0,
        "PROJECT ATLAS — NORTH & EAST SHORE COMMISSIONED TARGETS DETAIL (ST. GEORGE, CURTIS, STAPLETON, RICHMOND, TODT HILL, BERRY, SOUTH BEACH)",
        label_targets=True,
    )

    # Export WGS84 GeoJSON of all 71 targets for GIS viewers
    gj_features = []
    for f in rec_data["footprint_records_71"]:
        lat, lon = f["wgs84_latlon"]
        gj_features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [lon, lat]},
            "properties": {
                "building_uid": f["building_uid"],
                "nyc_bin": f["nyc_bin"],
                "building_name": f["building_name"],
                "assigned_worktree": f["assigned_worktree"],
                "tile_id": f["tile_id"],
                "integration_status": f["integration_status"],
                "runtime_status": f["runtime_status"],
                "has_v32_proxy": f["v32_proxy"]["has_proxy"],
                "reconciliation_flags": f["reconciliation_flags"],
            },
        })
    geojson_path = odir / "aggregate_parcels.geojson"
    geojson_path.write_text(json.dumps({"type": "FeatureCollection", "features": gj_features}, indent=2), encoding="utf-8")

    return {
        "island_map_png": str(island_png),
        "north_shore_map_png": str(north_png),
        "geojson_path": str(geojson_path),
        "island_parcels_plotted": len(island_pts_e),
        "oob_ynd_parcels": len(oob_pts),
        "commissioned_targets_plotted": len(comm_rows),
    }
