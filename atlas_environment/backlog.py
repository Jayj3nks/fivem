"""Island-wide 190-tile reference index and explicit worktree backlog generator."""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
from shapely.geometry import Point
from shapely.ops import unary_union

from atlas_environment.config import (
    COMMISSIONED_GPKG_PATH,
    PRIORITY_ROUTE_TILES,
    PRIORITY_SEAM_TILES,
    REFERENCES_DIR,
    REPORTS_DIR,
    SI5M_SERVER_RES_DIR,
    SID_GRID_PATH,
    SID_RAW_DIR,
    SID_TILES_DIR,
    epsg32118_to_wgs84,
    load_raw_layer_epsg32118,
    sample_dem_elevation_m,
    tile_bounds_epsg32118,
)
from atlas_foundation.references import fetch_nyc_ortho_mosaic


# Permitted public reference anchors for priority corridors (no scraping; NYS ITS 2024 6-in WMS + public portal links)
PRIORITY_REFERENCE_ANCHORS: tuple[dict[str, Any], ...] = (
    {
        "target_id": "ENV-REF-015-017-FERRY",
        "tile_id": "tile_015_017",
        "name": "St. George Ferry Terminal & Richmond Terrace Plaza",
        "lat": 40.64355,
        "lon": -74.07385,
        "half_extent_m": 160.0,
    },
    {
        "target_id": "ENV-REF-015-017-CIVIC",
        "tile_id": "tile_015_017",
        "name": "Borough Hall, Richmond County Courthouse & Stuyvesant Place",
        "lat": 40.64160,
        "lon": -74.07690,
        "half_extent_m": 175.0,
    },
    {
        "target_id": "ENV-REF-014-017-CURTIS",
        "tile_id": "tile_014_017",
        "name": "Curtis High School Approaches (Hamilton Ave / St Marks Pl) & Seam",
        "lat": 40.64420,
        "lon": -74.08210,
        "half_extent_m": 160.0,
    },
    {
        "target_id": "ENV-REF-014-017-RICHMOND",
        "tile_id": "tile_014_017",
        "name": "Richmond Terrace Houses Frontages (Richmond Terr / Jersey St)",
        "lat": 40.64480,
        "lon": -74.08820,
        "half_extent_m": 170.0,
    },
    {
        "target_id": "ENV-REF-014-015-STAPLETON",
        "tile_id": "tile_014_015",
        "name": "Stapleton Houses Frontages West (Warren St / Hill St)",
        "lat": 40.62510,
        "lon": -74.08290,
        "half_extent_m": 165.0,
    },
    {
        "target_id": "ENV-REF-015-015-STAPLETON-BROAD",
        "tile_id": "tile_015_015",
        "name": "Stapleton Houses Broad St / Canal St / Bay St Approach & Seam",
        "lat": 40.62610,
        "lon": -74.07850,
        "half_extent_m": 165.0,
    },
)


def _classify_neighborhood(
    tile_id: str,
    is_coastal: bool,
    land_pct: float,
    median_sw_m: float,
    bldg_count: int,
    park_area_m2: float,
    median_width_m: float,
) -> str:
    if tile_id == "tile_015_017":
        return "civic_transit_waterfront_hub"
    if tile_id == "tile_014_017":
        return "urban_civic_school_and_nycha_hills"
    if tile_id in ("tile_014_015", "tile_015_015"):
        return "dense_nycha_and_commercial_corridor"
    if is_coastal and bldg_count < 80 and park_area_m2 > 200000:
        return "coastal_park_and_wetland"
    if park_area_m2 > 350000 and bldg_count < 250:
        return "greenbelt_parkland"
    if is_coastal and bldg_count >= 150 and median_width_m >= 32.0:
        return "industrial_or_port_waterfront"
    if bldg_count >= 900 or (median_sw_m > 0 and median_sw_m < 3.5 and bldg_count >= 500):
        return "urban_rowhouse_and_corridor"
    if bldg_count >= 350:
        return "suburban_residential_grid"
    if land_pct < 35.0:
        return "coastal_shoreline_fringe"
    return "low_density_suburban_open"


def _compute_tile_gis_profile(
    tile_entry: dict[str, Any],
    commissioned_by_tile: dict[str, list[dict[str, Any]]],
    deep_setback_sample: bool = False,
) -> dict[str, Any]:
    """Compute road widths, vegetation, parking, facade setbacks, waterfront, skyline from cached GIS."""
    tid = tile_entry["tile_id"]
    raw_dir = SID_RAW_DIR / tid
    has_raw = raw_dir.exists()

    # Fast Socrata attribute reads without expensive shape reprojection where not needed
    widths: list[float] = []
    travel_lanes: list[int] = []
    park_lanes: list[int] = []
    cs_path = raw_dir / "centerline.json"
    if cs_path.exists():
        for rec in json.loads(cs_path.read_text(encoding="utf-8")):
            w = rec.get("streetwidth")
            if w is not None:
                try:
                    fw = float(w) * 0.3048006096
                    if 2.0 <= fw <= 90.0:
                        widths.append(fw)
                except (TypeError, ValueError):
                    pass
            for lk, lst in (("number_travel_lanes", travel_lanes), ("number_park_lanes", park_lanes)):
                v = rec.get(lk)
                if v is not None:
                    try:
                        lst.append(int(float(v)))
                    except (TypeError, ValueError):
                        pass

    ft_count = 0
    species_counter: Counter[str] = Counter()
    for fname in ("forestry_trees.json", "street_trees_2015.json"):
        p = raw_dir / fname
        if p.exists():
            recs = json.loads(p.read_text(encoding="utf-8"))
            ft_count += len(recs)
            for rec in recs[:250]:
                sp = rec.get("genusspecies") or rec.get("spc_common")
                if sp:
                    species_counter[str(sp)] += 1

    parking_lots_n = 0
    parking_area_m2 = 0.0
    pl_path = raw_dir / "parking_lots.json"
    if pl_path.exists():
        pls = json.loads(pl_path.read_text(encoding="utf-8"))
        parking_lots_n = len(pls)
        for rec in pls:
            try:
                parking_area_m2 += float(rec.get("shape_area", 0.0)) * (0.3048006096 ** 2)
            except (TypeError, ValueError):
                pass

    shoreline_len_m = 0.0
    sh_path = raw_dir / "shoreline.json"
    if sh_path.exists():
        for rec in json.loads(sh_path.read_text(encoding="utf-8")):
            try:
                shoreline_len_m += float(rec.get("shape_leng", 0.0)) * 0.3048006096
            except (TypeError, ValueError):
                pass

    park_area_m2 = 0.0
    pk_path = raw_dir / "open_space_parks.json"
    if pk_path.exists():
        for rec in json.loads(pk_path.read_text(encoding="utf-8")):
            try:
                park_area_m2 += float(rec.get("shape_area", 0.0)) * (0.3048006096 ** 2)
            except (TypeError, ValueError):
                pass

    bldg_count = 0
    max_roof_m = 0.0
    p95_roof_m = 0.0
    bld_path = raw_dir / "buildings.json"
    if bld_path.exists():
        blds = json.loads(bld_path.read_text(encoding="utf-8"))
        bldg_count = len(blds)
        hs = []
        for rec in blds:
            try:
                h = float(rec.get("heightroof", 0.0)) * 0.3048006096
                if h > 0:
                    hs.append(h)
            except (TypeError, ValueError):
                pass
        if hs:
            max_roof_m = float(max(hs))
            p95_roof_m = float(np.percentile(hs, 95))

    # Elevation summary from 1m DEM numpy cache or sample
    dem_min_m = dem_med_m = dem_max_m = None
    npy_path = SID_TILES_DIR / tid / "terrain" / "elevation_m.npy"
    if npy_path.exists():
        arr = np.load(npy_path, mmap_mode="r")
        valid = arr[np.isfinite(arr)]
        if valid.size:
            dem_min_m = round(float(valid.min()), 2)
            dem_med_m = round(float(np.median(valid)), 2)
            dem_max_m = round(float(valid.max()), 2)
    else:
        min_e, min_n, max_e, max_n = tile_bounds_epsg32118(tid)
        z = sample_dem_elevation_m(0.5 * (min_e + max_e), 0.5 * (min_n + max_n), SID_TILES_DIR)
        if z is not None:
            dem_med_m = round(float(z), 2)

    # Facade setback lines (sample geometric distances vs sidewalk.json on priority/sampled tiles, fallback to commissioned_targets)
    median_sw_dist = None
    p10_sw_dist = None
    comm = commissioned_by_tile.get(tid, [])
    if deep_setback_sample and has_raw:
        sw_geoms = [g for g, _ in load_raw_layer_epsg32118(tid, "sidewalk.json")]
        bld_geoms = [g for g, _ in load_raw_layer_epsg32118(tid, "buildings.json")]
        if sw_geoms and bld_geoms:
            sw_u = unary_union(sw_geoms)
            step = max(1, len(bld_geoms) // 60)
            dists = [float(bg.distance(sw_u)) for bg in bld_geoms[::step]]
            if dists:
                median_sw_dist = round(float(np.median(dists)), 2)
                p10_sw_dist = round(float(np.percentile(dists, 10)), 2)
    elif comm:
        sw_dists = [float(c["nearest_sidewalk_dist_m"]) for c in comm if c.get("nearest_sidewalk_dist_m") is not None]
        if sw_dists:
            median_sw_dist = round(float(np.median(sw_dists)), 2)
            p10_sw_dist = round(float(np.min(sw_dists)), 2)

    land_km2 = float(tile_entry.get("land_area_km2", 0.0))
    med_w = round(float(np.median(widths)), 2) if widths else 0.0
    char = _classify_neighborhood(
        tid,
        bool(tile_entry.get("is_coastal")),
        float(tile_entry.get("land_coverage_pct", 0.0)),
        median_sw_dist if median_sw_dist is not None else -1.0,
        bldg_count,
        park_area_m2,
        med_w,
    )

    min_e, min_n, max_e, max_n = tile_bounds_epsg32118(tid)
    clat, clon = epsg32118_to_wgs84(0.5 * (min_e + max_e), 0.5 * (min_n + max_n), 0.0)[:2]
    # Note: epsg32118_to_wgs84 returns (lat, lon, z) or check! Wait: always verify coords signature: lat, lon = epsg32118_to_wgs84 -> coords.py returns (lat, lon, z_m).
    gmaps_url = f"https://www.google.com/maps/@?api=1&map_action=map&center={clat:.6f},{clon:.6f}&zoom=17&basemap=satellite"

    return {
        "tile_id": tid,
        "district": tile_entry.get("district"),
        "land_area_km2": round(land_km2, 4),
        "is_coastal": bool(tile_entry.get("is_coastal")),
        "neighborhood_character": char,
        "road_widths_m": {
            "segment_count": len(widths),
            "min": round(float(min(widths)), 2) if widths else None,
            "median": med_w if widths else None,
            "max": round(float(max(widths)), 2) if widths else None,
            "median_travel_lanes": round(float(np.median(travel_lanes)), 1) if travel_lanes else None,
            "median_park_lanes": round(float(np.median(park_lanes)), 1) if park_lanes else None,
        },
        "vegetation": {
            "raw_tree_records": ft_count,
            "trees_per_km2": round(ft_count / max(land_km2, 0.05), 1),
            "dominant_species": [s for s, _ in species_counter.most_common(3)],
            "open_space_park_m2": round(park_area_m2, 1),
        },
        "parking": {
            "off_street_lots": parking_lots_n,
            "off_street_area_m2": round(parking_area_m2, 1),
            "on_street_parking_segments": sum(1 for x in park_lanes if x > 0),
        },
        "facade_lines": {
            "building_count": bldg_count,
            "median_sidewalk_setback_m": median_sw_dist,
            "p10_sidewalk_setback_m": p10_sw_dist,
        },
        "waterfront_edges": {
            "shoreline_length_m": round(shoreline_len_m, 1),
            "waterfront_present": shoreline_len_m > 0.0,
        },
        "skyline": {
            "dem_min_m": dem_min_m,
            "dem_median_m": dem_med_m,
            "dem_max_m": dem_max_m,
            "p95_roof_height_m": round(p95_roof_m, 2),
            "max_roof_height_m": round(max_roof_m, 2),
        },
        "reference_links": {
            "google_maps_satellite_url": gmaps_url,
            "nyc_cscl_dataset": "https://data.cityofnewyork.us/d/inkn-q76z",
            "nys_2024_ortho_service": "https://orthos.its.ny.gov/arcgis/rest/services/wms/2024/MapServer/export",
        },
    }


def build_backlog_and_reference_index(
    rebuilt_tiles: set[str] | None = None,
    fetch_ortho: bool = True,
) -> dict[str, Any]:
    """Generate the 190-tile worktree backlog, island reference index, and priority NYS ortho caches."""
    rebuilt_tiles = rebuilt_tiles or set()
    grid_data = json.loads(SID_GRID_PATH.read_text(encoding="utf-8"))
    tiles = grid_data["tiles"]

    # Map commissioned targets per tile
    commissioned_by_tile: dict[str, list[dict[str, Any]]] = {}
    con = sqlite3.connect(str(COMMISSIONED_GPKG_PATH))
    con.row_factory = sqlite3.Row
    for row in con.execute(
        "SELECT nyc_bin, building_name, development_name, tile_id, assigned_worktree, nearest_sidewalk_dist_m FROM buildings"
    ):
        commissioned_by_tile.setdefault(row["tile_id"], []).append(dict(row))
    con.close()

    # Map clean & legacy streams per tile
    clean_ymaps: dict[str, list[str]] = {}
    clean_root = SI5M_SERVER_RES_DIR / "[clean]"
    if clean_root.exists():
        for p in clean_root.glob("si_clean_*/stream/si_v3_t*_props_0.ymap"):
            # si_v3_t015_017_props_0.ymap -> tile_015_017
            parts = p.stem.split("_")
            if len(parts) >= 4:
                tid = f"tile_{parts[2].lstrip('t')}_{parts[3]}"
                clean_ymaps.setdefault(tid, []).append(p.parent.parent.name)

    # Fetch NYS ITS 2024 6-inch orthophotos for priority anchors
    REFERENCES_DIR.mkdir(parents=True, exist_ok=True)
    ortho_refs: list[dict[str, Any]] = []
    for anchor in PRIORITY_REFERENCE_ANCHORS:
        out_png = REFERENCES_DIR / f"{anchor['target_id']}_nys_ortho_2024.png"
        if fetch_ortho or not (out_png.exists() and out_png.stat().st_size > 1000):
            if not fetch_ortho:
                ortho_refs.append({**anchor, "verified": False})
                continue
            try:
                res = fetch_nyc_ortho_mosaic(
                    lat=anchor["lat"],
                    lon=anchor["lon"],
                    out_png=out_png,
                    zoom=19,
                    year="2024",
                    half_extent_m=anchor["half_extent_m"],
                )
                wms_url = res.get("url") or "https://orthos.its.ny.gov/arcgis/rest/services/wms/2024/MapServer/export"
                ok = bool(res.get("ok") or (out_png.exists() and out_png.stat().st_size > 1000))
            except Exception as exc:
                ortho_refs.append({**anchor, "verified": False, "error": str(exc)})
                continue
        else:
            wms_url = "https://orthos.its.ny.gov/arcgis/rest/services/wms/2024/MapServer/export"
            ok = True

        ortho_refs.append(
            {
                **anchor,
                "source_name": "NYS ITS Statewide Orthoimagery 2024 (6-inch NYC)",
                "license": "Public domain government imagery (NYS ITS GIS)",
                "capture_year": 2024,
                "author": "New York State Office of Information Technology Services",
                "local_cached_png": str(out_png),
                "verified": ok,
                "wms_url": wms_url,
            }
        )

    ref_tiles = {a["tile_id"] for a in PRIORITY_REFERENCE_ANCHORS}
    backlog_rows: list[dict[str, Any]] = []
    ref_profiles: list[dict[str, Any]] = []

    deep_set = set(PRIORITY_ROUTE_TILES) | set(PRIORITY_SEAM_TILES)
    for t in tiles:
        tid = t["tile_id"]
        prof = _compute_tile_gis_profile(t, commissioned_by_tile, deep_setback_sample=(tid in deep_set))
        prof["commissioned_targets_count"] = len(commissioned_by_tile.get(tid, []))
        prof["ortho_2024_verified"] = tid in ref_tiles and any(
            r.get("tile_id") == tid and r.get("verified") for r in ortho_refs
        )
        prof["reference_status"] = "VERIFIED_ORTHO_2024" if prof["ortho_2024_verified"] else (
            "MEASURED_GIS_ONLY" if (SID_RAW_DIR / tid).exists() else "PENDING_GIS"
        )
        ref_profiles.append(prof)

        if tid in rebuilt_tiles:
            status = "OFFLINE_CHECKED"
            wave = "Wave_1_Rebuilt"
        elif tid in PRIORITY_ROUTE_TILES:
            status = "MEASURED"
            wave = "Wave_1_Priority_Route"
        elif tid in PRIORITY_SEAM_TILES:
            status = "MEASURED"
            wave = "Wave_1_Seam_Neighbor"
        elif commissioned_by_tile.get(tid):
            status = "RESEARCHED"
            wave = "Wave_2_Commissioned_Corridor"
        else:
            status = "PENDING"
            wave = "Wave_3_Island_Backlog"

        backlog_rows.append(
            {
                "tile_id": tid,
                "district": t.get("district"),
                "status": status,
                "wave": wave,
                "is_coastal": bool(t.get("is_coastal")),
                "commissioned_bins": [c["nyc_bin"] for c in commissioned_by_tile.get(tid, [])],
                "has_raw_gis": (SID_RAW_DIR / tid).exists(),
                "has_dem_npy": (SID_TILES_DIR / tid / "terrain" / "elevation_m.npy").exists(),
                "v3_clean_streams": clean_ymaps.get(tid, []),
                "neighborhood_character": prof["neighborhood_character"],
            }
        )

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    status_counts = Counter(r["status"] for r in backlog_rows)
    backlog_doc = {
        "total_active_tiles": len(backlog_rows),
        "status_counts": dict(status_counts),
        "priority_route_tiles": list(PRIORITY_ROUTE_TILES),
        "priority_seam_tiles": list(PRIORITY_SEAM_TILES),
        "tiles": backlog_rows,
    }
    (REPORTS_DIR / "tile_backlog.json").write_text(json.dumps(backlog_doc, indent=2), encoding="utf-8")

    ref_doc = {
        "dataset_sources": [
            {
                "id": "NYS-ITS-ORTHO-2024",
                "title": "NYS ITS 2024 Statewide Orthoimagery (NYC 6-inch EPSG:32118)",
                "url": "https://orthos.its.ny.gov/arcgis/rest/services/wms/2024/MapServer",
                "date": "2024",
                "license": "Public domain (NYS ITS)",
                "author": "New York State Office of Information Technology Services",
            },
            {
                "id": "NYC-CSCL-INKN-Q76Z",
                "title": "NYC Street Centerline (CSCL)",
                "url": "https://data.cityofnewyork.us/d/inkn-q76z",
                "date": "2025-2026",
                "license": "NYC Open Data Terms of Use",
                "author": "NYC Office of Technology and Innovation",
            },
            {
                "id": "NYC-PLANIMETRICS-ROADBED-SIDEWALK-CURB",
                "title": "NYC Planimetrics Roadbed (i36f-5ih7), Sidewalk (52n9-sdep), Curbs (5xvt-8cbk)",
                "url": "https://data.cityofnewyork.us/d/52n9-sdep",
                "date": "2024-2025",
                "license": "NYC Open Data Terms of Use",
                "author": "NYC DoITT / OTI",
            },
            {
                "id": "NYC-PARKS-FORESTRY-TREES",
                "title": "NYC Parks Forestry Tree Points (hn5i-inap) & 2015 Street Tree Census (uvpi-gqnh)",
                "url": "https://data.cityofnewyork.us/d/hn5i-inap",
                "date": "2025-2026",
                "license": "NYC Open Data Terms of Use",
                "author": "NYC Department of Parks & Recreation",
            },
            {
                "id": "NYS-NYC-DEM-2017-1M",
                "title": "NYC 2017 LiDAR TopoBathymetric 1m DEM",
                "url": "https://elevation.its.ny.gov/arcgis/rest/services/NYC_TopoBathymetric_2017_1_meter/ImageServer",
                "date": "2017",
                "license": "Public domain (NYS ITS / NYC DoITT)",
                "author": "NYS ITS GIS",
            },
        ],
        "priority_ortho_captures": ortho_refs,
        "tile_profiles_count": len(ref_profiles),
        "tiles": ref_profiles,
    }
    (REPORTS_DIR / "island_reference_index.json").write_text(json.dumps(ref_doc, indent=2), encoding="utf-8")
    (REFERENCES_DIR / "reference_manifest.json").write_text(
        json.dumps({"priority_ortho_captures": ortho_refs, "sources": ref_doc["dataset_sources"]}, indent=2),
        encoding="utf-8",
    )

    md = [
        "# Island-Wide Environment Tile Backlog (190 Active Tiles)",
        "",
        f"- **Total Active Tiles:** {len(backlog_rows)}",
        f"- **Status Summary:** {dict(status_counts)}",
        f"- **Orthoimagery Verified Captures:** {sum(1 for r in ortho_refs if r.get('verified'))} / {len(ortho_refs)} priority anchors",
        "",
        "| Tile | District | Status | Wave | Commissioned BINs | Neighborhood Character |",
        "|---|---|---|---|---|---|",
    ]
    for r in backlog_rows:
        bins = ", ".join(r["commissioned_bins"][:4]) + ("..." if len(r["commissioned_bins"]) > 4 else "")
        md.append(f"| `{r['tile_id']}` | {r['district']} | **{r['status']}** | {r['wave']} | {bins or '-'} | {r['neighborhood_character']} |")
    (REPORTS_DIR / "tile_backlog.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return {"backlog_status_counts": dict(status_counts), "ortho_verified": sum(1 for r in ortho_refs if r.get("verified")), "tile_count": len(ref_profiles)}
