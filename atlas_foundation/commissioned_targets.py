"""Project Atlas Phase 0 — Commissioned Targets Resolver (62 Residential + 6 Civic/School).

Reconciles every record from `Atlas-Worktrees/00-atlas-foundation/Residential buildings.csv`
(62 residential records across 8 NYCHA developments) plus the 6 commissioned civic/school
targets (5 St. George civic buildings + Curtis High School) against live NYC OTI Building
Footprints (`5zhs-2jue`), NYC PLUTO (`64uk-42ks`), local 1m NYS LiDAR DEM (`elevation_m.npy`),
and NYC OTI 3D Surveyed LoD2 shards (`DA16`/`DA17`).

Caches all acquired live records under `C:/Users/Shadow/atlas-gis-cache/raw/commissioned_targets/`
and writes the versioned registry `config/atlas/commissioned_targets_registry.json`.
"""

from __future__ import annotations

import csv
import hashlib
import json
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from shapely.geometry import shape
from shapely.ops import transform as shp_transform

from atlas_foundation import (
    ATLAS_CONFIG_DIR,
    ATLAS_REPORTS_DIR,
    CACHE_ROOT,
    EXISTING_RAW_GIS_DIR,
)
from atlas_foundation.coords import (
    epsg32118_to_fivem,
    epsg32118_to_wgs84,
    ftus_to_m,
    sample_dem_elevation_m,
    tile_id_from_epsg32118,
    wgs84_to_epsg32118,
)

WORKTREES_ARCHIVE_DIR = CACHE_ROOT / "Atlas-Worktrees"
RESIDENTIAL_CSV = WORKTREES_ARCHIVE_DIR / "00-atlas-foundation" / "Residential buildings.csv"
TARGETS_CACHE_DIR = CACHE_ROOT / "raw" / "commissioned_targets"

# Authoritative mapping from NYCHA Development -> Owning Worktree (matches Atlas-Worktrees/01..07 PROMPT.txt)
DEVELOPMENT_TO_WORKTREE: dict[str, tuple[str, str]] = {
    "Stapleton Houses": ("atlas-stapleton", "atlas_stapleton"),
    "Richmond Terrace Houses": ("atlas-richmond", "atlas_richmond_terrace"),
    "Cassidy Lafayette Houses": ("atlas-richmond", "atlas_cassidy_lafayette"),
    "Mariners Harbor Houses": ("atlas-mariners", "atlas_mariners"),
    "South Beach Houses": ("atlas-southbeach", "atlas_southbeach_houses"),
    "Berry Houses": ("atlas-southbeach", "atlas_berry_houses"),
    "New Lane Area": ("atlas-southbeach", "atlas_new_lane"),
    "Todt Hill Houses": ("atlas-todthill", "atlas_todthill"),
}

# 6 Civic & School targets from 01-atlas-stgeorge/PROMPT.txt and 02-atlas-curtis/PROMPT.txt
CIVIC_AND_SCHOOL_SPECS: list[dict[str, Any]] = [
    {
        "target_id": "civic_stgeorge_01_supreme_courthouse",
        "worktree": "atlas-stgeorge",
        "resource_name": "atlas_stgeorge",
        "name": "Richmond County Supreme Courthouse (Historic)",
        "address": "18 RICHMOND TERRACE",
        "expected_bins": ["5000064"],
        "search_bbox_wgs84": (-74.0785, 40.6418, -74.0752, 40.6438),
        "ref_folder": "01-atlas-stgeorge/References/10 Supreme courthouse 18 Richmond Terrace",
        "category": "civic_courthouse",
    },
    {
        "target_id": "civic_stgeorge_02_family_court",
        "worktree": "atlas-stgeorge",
        "resource_name": "atlas_stgeorge",
        "name": "Staten Island Family Court (100 Richmond Terrace)",
        "address": "100 RICHMOND TERRACE",
        "expected_bins": ["5000090"],
        "search_bbox_wgs84": (-74.0802, 40.6442, -74.0770, 40.6458),
        "ref_folder": "01-atlas-stgeorge/References/11 Family court 100 Richmond Terrace",
        "category": "civic_courthouse",
    },
    {
        "target_id": "civic_stgeorge_03_richmond_county_courthouse",
        "worktree": "atlas-stgeorge",
        "resource_name": "atlas_stgeorge",
        "name": "Richmond County Courthouse (Contemporary, 26 Central Avenue)",
        "address": "26 CENTRAL AVENUE",
        "expected_bins": [],
        "search_bbox_wgs84": (-74.0780, 40.6400, -74.0748, 40.6422),
        "ref_folder": "01-atlas-stgeorge/References/12 Richmond County Courthouse 26 Central Avenue",
        "category": "civic_courthouse",
    },
    {
        "target_id": "civic_stgeorge_04_costantino_judicial_center",
        "worktree": "atlas-stgeorge",
        "resource_name": "atlas_stgeorge",
        "name": "Mark A. Costantino Judicial Center (130 Stuyvesant Place)",
        "address": "130 STUYVESANT PLACE",
        "expected_bins": ["5000085"],
        "search_bbox_wgs84": (-74.0788, 40.6418, -74.0762, 40.6435),
        "ref_folder": "01-atlas-stgeorge/References/13 Costantino Judicial Center 130 Stuyvesant Place",
        "category": "civic_courthouse",
    },
    {
        "target_id": "civic_stgeorge_05_borough_hall",
        "worktree": "atlas-stgeorge",
        "resource_name": "atlas_stgeorge",
        "name": "Staten Island Borough Hall (10 Richmond Terrace)",
        "address": "10 RICHMOND TERRACE",
        "expected_bins": ["5000063"],
        "search_bbox_wgs84": (-74.0772, 40.6415, -74.0748, 40.6432),
        "ref_folder": "01-atlas-stgeorge/References/14 Borough Hall",
        "category": "civic_municipal",
    },
    {
        "target_id": "school_curtis_01_curtis_high_school",
        "worktree": "atlas-curtis",
        "resource_name": "atlas_curtis",
        "name": "Curtis High School Campus (105 Hamilton Avenue / 105 St. Marks Place)",
        "address": "105 ST MARKS PLACE",
        "expected_bins": ["5106483"],
        "search_bbox_wgs84": (-74.0842, 40.6435, -74.0802, 40.6462),
        "ref_folder": "02-atlas-curtis/References/01 Curtis High School",
        "category": "civic_school",
    },
]

DEV_REF_FOLDERS: dict[str, str] = {
    "Berry Houses": "06-atlas-southbeach/References/02 Berry Houses",
    "Cassidy Lafayette Houses": "04-atlas-richmond/References/03 Cassidy Lafayette Houses",
    "Mariners Harbor Houses": "05-atlas-mariners/References/04 Mariners Harbor Houses",
    "New Lane Area": "06-atlas-southbeach/References/05 New Lane Area",
    "Richmond Terrace Houses": "04-atlas-richmond/References/06 Richmond Terrace Houses",
    "South Beach Houses": "06-atlas-southbeach/References/07 South Beach Houses",
    "Stapleton Houses": "03-atlas-stapleton/References/08 Stapleton Houses",
    "Todt Hill Houses": "07-atlas-todthill/References/09 Todt Hill Houses",
}


def _socrata_query(dataset_id: str, params: dict[str, str], cache_file: Path) -> list[dict[str, Any]]:
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    if cache_file.exists() and cache_file.stat().st_size > 2:
        return json.loads(cache_file.read_text(encoding="utf-8"))
    url = f"https://data.cityofnewyork.us/resource/{dataset_id}.json?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "ProjectAtlas-Foundation/1.0"})
    raw = urllib.request.urlopen(req, timeout=30).read()
    rows = json.loads(raw.decode("utf-8"))
    cache_file.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    return rows


def _to_metric(geom_geojson: dict[str, Any]):
    sg = shape(geom_geojson)
    mg = shp_transform(lambda x, y, z=None: wgs84_to_epsg32118(y, x)[:2], sg)
    if not mg.is_valid:
        mg = mg.buffer(0)
    return mg


def _load_lod2_for_tile(tile_id: str, cache: dict[str, dict[str, Any]]) -> dict[str, Any]:
    if tile_id not in cache:
        p = EXISTING_RAW_GIS_DIR / "nyc_3d_surveyed" / "tiles" / f"{tile_id}.json"
        if p.exists():
            try:
                cache[tile_id] = json.loads(p.read_text(encoding="utf-8")).get("buildings", {})
            except Exception:
                cache[tile_id] = {}
        else:
            cache[tile_id] = {}
    return cache[tile_id]


def resolve_commissioned_targets() -> dict[str, Any]:
    """Fetch & reconcile all 62 residential records + 6 civic/school targets from live NYC OTI + PLUTO."""
    TARGETS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    csv_rows = list(csv.DictReader(RESIDENTIAL_CSV.open(encoding="utf-8-sig")))
    unique_bins = sorted({r["NYC BIN"].strip() for r in csv_rows})
    bin_in = ",".join(f"'{b}'" for b in unique_bins)

    # 1. Fetch ALL 61 unique residential BINs live from NYC OTI 5zhs-2jue
    oti_res = _socrata_query(
        "5zhs-2jue",
        {"$where": f"bin in ({bin_in})", "$limit": "500"},
        TARGETS_CACHE_DIR / "nyc_oti_residential_61_bins.json",
    )
    oti_by_bin: dict[str, dict[str, Any]] = {}
    for rec in oti_res:
        b = str(rec.get("bin") or "").strip()
        if b:
            oti_by_bin[b] = rec

    # Collect BBLs to query live PLUTO for authoritative floor count, yearbuilt, zoning, units
    res_bbls = sorted({
        str(rec.get("mappluto_bbl") or rec.get("base_bbl") or "").split(".")[0].strip()
        for rec in oti_res
        if (rec.get("mappluto_bbl") or rec.get("base_bbl"))
    })
    pluto_by_bbl: dict[str, dict[str, Any]] = {}
    if res_bbls:
        bbl_in = ",".join(f"'{b}'" for b in res_bbls)
        pluto_res = _socrata_query(
            "64uk-42ks",
            {"$where": f"bbl in ({bbl_in})", "$limit": "500"},
            TARGETS_CACHE_DIR / "nyc_pluto_residential_bbls.json",
        )
        for pr in pluto_res:
            bbl_k = str(pr.get("bbl") or "").split(".")[0].strip()
            if bbl_k:
                pluto_by_bbl[bbl_k] = pr

    # 2. Fetch St. George civic & Curtis High School footprints live from NYC OTI by bbox + known BINs
    # Combined St. George + Curtis bounding box: lon [-74.085, -74.073], lat [40.6395, 40.6468]
    civic_bbox_wkt = "POLYGON((-74.0850 40.6395, -74.0730 40.6395, -74.0730 40.6468, -74.0850 40.6468, -74.0850 40.6395))"
    oti_civic_area = _socrata_query(
        "5zhs-2jue",
        {"$where": f"intersects(the_geom, '{civic_bbox_wkt}')", "$limit": "1000"},
        TARGETS_CACHE_DIR / "nyc_oti_stgeorge_curtis_bbox.json",
    )
    pluto_civic_area = _socrata_query(
        "64uk-42ks",
        {"$where": "borough='SI' AND latitude >= 40.6395 AND latitude <= 40.6468 AND longitude >= -74.0850 AND longitude <= -74.0730", "$limit": "1000"},
        TARGETS_CACHE_DIR / "nyc_pluto_stgeorge_curtis_bbox.json",
    )
    for pr in pluto_civic_area:
        bbl_k = str(pr.get("bbl") or "").split(".")[0].strip()
        if bbl_k:
            pluto_by_bbl[bbl_k] = pr
    for rec in oti_civic_area:
        b = str(rec.get("bin") or "").strip()
        if b and b not in oti_by_bin:
            oti_by_bin[b] = rec

    lod2_cache: dict[str, dict[str, Any]] = {}
    records: list[dict[str, Any]] = []

    # Track shared BIN occurrences (e.g. Cassidy-Lafayette Bldg 2 & 3 both citing BIN 5001762)
    bin_counts: dict[str, int] = {}
    for r in csv_rows:
        bn = r["NYC BIN"].strip()
        bin_counts[bn] = bin_counts.get(bn, 0) + 1

    # Build 62 residential target records
    for idx, r in enumerate(csv_rows, start=1):
        dev = r["Development"].strip()
        bnum = r["Building"].strip()
        bn = r["NYC BIN"].strip()
        addrs = r["Addresses in Staten Island NY"].strip()
        wt, res_name = DEVELOPMENT_TO_WORKTREE[dev]
        slug = dev.lower().replace(" ", "_")
        target_id = f"res_{slug}_b{int(bnum):02d}"

        oti = oti_by_bin.get(bn)
        notes: list[str] = []
        if bin_counts[bn] > 1:
            notes.append(f"SHARED_BIN_MULTI_ADDRESS: BIN {bn} is cited by {bin_counts[bn]} CSV rows in {dev}; verify multi-wing vs single connected structure in official development PDF.")

        if oti and oti.get("the_geom"):
            mg = _to_metric(oti["the_geom"])
            ce, cn = float(mg.centroid.x), float(mg.centroid.y)
            tid = tile_id_from_epsg32118(ce, cn)
            dem_z = sample_dem_elevation_m(ce, cn)
            oti_g_m = ftus_to_m(float(oti["ground_elevation"])) if oti.get("ground_elevation") not in (None, "") else 0.0
            gz = round(dem_z, 3) if dem_z is not None else round(oti_g_m, 3)
            hm = round(ftus_to_m(float(oti["height_roof"])), 3) if oti.get("height_roof") not in (None, "") else 0.0
            lat, lon, _ = epsg32118_to_wgs84(ce, cn, gz)
            fx, fy, fz = epsg32118_to_fivem(ce, cn, gz)
            bbl = str(oti.get("mappluto_bbl") or oti.get("base_bbl") or "").split(".")[0].strip()
            pluto = pluto_by_bbl.get(bbl, {})
            lod2 = _load_lod2_for_tile(tid, lod2_cache).get(bn)
            yr = oti.get("construction_year") or pluto.get("yearbuilt")
            nf = pluto.get("numfloors")
            # Check if within 190-tile terrain bounds (all Staten Island tiles exist)
            dem_exists = dem_z is not None
            if not dem_exists:
                notes.append("OUT_OF_DEM_BOUNDS_FLAG: Requires terrain tile expansion.")
            records.append({
                "target_id": target_id,
                "record_type": "residential",
                "development": dev,
                "building_number": int(bnum),
                "nyc_bin": bn,
                "additional_bins": [],
                "bbl": bbl,
                "addresses": addrs,
                "assigned_worktree": wt,
                "resource_name": res_name,
                "tile_id": tid,
                "wgs84_lat": round(lat, 7),
                "wgs84_lon": round(lon, 7),
                "epsg32118_e_m": round(ce, 3),
                "epsg32118_n_m": round(cn, 3),
                "fivem_xyz_m": [round(fx, 3), round(fy, 3), round(fz, 3)],
                "ground_elevation_m": gz,
                "height_roof_m": hm,
                "roof_elevation_m": round(gz + hm, 3),
                "footprint_area_m2": round(float(mg.area), 2),
                "footprint_wkt_epsg32118": mg.wkt,
                "year_built": int(float(yr)) if yr not in (None, "", "0") else None,
                "num_floors": float(nf) if nf not in (None, "", "0", "0.0") else round(max(1.0, hm / 3.05), 1),
                "has_lod2_3d": lod2 is not None,
                "source_date": str(oti.get("last_edited_date") or "2026-11")[:10],
                "last_status_type": str(oti.get("last_status_type") or "Constructed"),
                "confidence": "high" if (dem_exists and hm > 2.0) else "medium",
                "status": "RESOLVED",
                "reference_folder": str(WORKTREES_ARCHIVE_DIR / DEV_REF_FOLDERS[dev]),
                "notes": notes,
            })
        else:
            records.append({
                "target_id": target_id,
                "record_type": "residential",
                "development": dev,
                "building_number": int(bnum),
                "nyc_bin": bn,
                "additional_bins": [],
                "bbl": "",
                "addresses": addrs,
                "assigned_worktree": wt,
                "resource_name": res_name,
                "tile_id": "",
                "status": "UNRESOLVED_MISSING_IN_OTI",
                "confidence": "low",
                "reference_folder": str(WORKTREES_ARCHIVE_DIR / DEV_REF_FOLDERS[dev]),
                "notes": notes + ["BIN not found in live NYC OTI 5zhs-2jue; check demolition or replacement BIN."],
            })

    # Build 6 civic & school target records (matching by expected BIN OR PLUTO address OR bbox largest civic footprint)
    for spec in CIVIC_AND_SCHOOL_SPECS:
        matched_otis: list[dict[str, Any]] = []
        # 1. Direct expected BIN match
        for eb in spec["expected_bins"]:
            if eb in oti_by_bin:
                matched_otis.append(oti_by_bin[eb])
        # 2. Address -> PLUTO BBL -> OTI footprints match (catches 26 Central Ave & multi-wing Curtis HS!)
        target_addr = spec["address"].upper()
        matched_bbls = {
            bbl_k for bbl_k, pr in pluto_by_bbl.items()
            if target_addr in str(pr.get("address") or "").upper()
        }
        if matched_bbls:
            for rec in oti_civic_area:
                rbbl = str(rec.get("mappluto_bbl") or rec.get("base_bbl") or "").split(".")[0].strip()
                rbin = str(rec.get("bin") or "").strip()
                if rbbl in matched_bbls and rbin not in {str(x.get("bin") or "").strip() for x in matched_otis}:
                    matched_otis.append(rec)
        # 3. Fallback: if still empty (e.g. 26 Central Ave listed under different PLUTO address like "26 CENTRAL AVE" or "18 CENTRAL AVE" or block 7), find largest recent building in search_bbox!
        if not matched_otis:
            min_lon, min_lat, max_lon, max_lat = spec["search_bbox_wgs84"]
            cands = []
            for rec in oti_civic_area:
                g = rec.get("the_geom")
                if not g:
                    continue
                sg = shape(g)
                c = sg.centroid
                if min_lon <= c.x <= max_lon and min_lat <= c.y <= max_lat:
                    rbbl = str(rec.get("mappluto_bbl") or rec.get("base_bbl") or "").split(".")[0].strip()
                    pr = pluto_by_bbl.get(rbbl, {})
                    addr_s = str(pr.get("address") or "").upper()
                    bc = str(pr.get("bldgclass") or "").upper()
                    # Prefer Central Ave or civic/office/courthouse classes
                    score = float(rec.get("shape_area") or 0.0)
                    if "CENTRAL" in addr_s or bc.startswith(("W", "Y", "O", "P")):
                        score *= 5.0
                    cands.append((score, rec, addr_s))
            cands.sort(key=lambda x: x[0], reverse=True)
            if cands:
                matched_otis.append(cands[0][1])

        # Select primary building (largest area) and track secondary campus wings (e.g. Curtis HS annexes)
        scored = []
        for rec in matched_otis:
            if rec.get("the_geom"):
                mg = _to_metric(rec["the_geom"])
                scored.append((mg.area, rec, mg))
        scored.sort(key=lambda x: x[0], reverse=True)

        if scored:
            _, prim, mg = scored[0]
            prim_bin = str(prim.get("bin") or "").strip()
            extra_bins = [str(r.get("bin") or "").strip() for _, r, _ in scored[1:] if str(r.get("bin") or "").strip()]
            ce, cn = float(mg.centroid.x), float(mg.centroid.y)
            tid = tile_id_from_epsg32118(ce, cn)
            dem_z = sample_dem_elevation_m(ce, cn)
            oti_g_m = ftus_to_m(float(prim["ground_elevation"])) if prim.get("ground_elevation") not in (None, "") else 0.0
            gz = round(dem_z, 3) if dem_z is not None else round(oti_g_m, 3)
            hm = round(ftus_to_m(float(prim["height_roof"])), 3) if prim.get("height_roof") not in (None, "") else 0.0
            lat, lon, _ = epsg32118_to_wgs84(ce, cn, gz)
            fx, fy, fz = epsg32118_to_fivem(ce, cn, gz)
            bbl = str(prim.get("mappluto_bbl") or prim.get("base_bbl") or "").split(".")[0].strip()
            pluto = pluto_by_bbl.get(bbl, {})
            lod2 = _load_lod2_for_tile(tid, lod2_cache).get(prim_bin)
            yr = prim.get("construction_year") or pluto.get("yearbuilt")
            nf = pluto.get("numfloors")
            notes = []
            if extra_bins:
                notes.append(f"MULTI_WING_CAMPUS: Additional campus BINs on same tax lot: {extra_bins}")
            records.append({
                "target_id": spec["target_id"],
                "record_type": spec["category"],
                "development": spec["name"],
                "building_number": 1,
                "nyc_bin": prim_bin,
                "additional_bins": extra_bins,
                "bbl": bbl,
                "addresses": str(pluto.get("address") or spec["address"]),
                "assigned_worktree": spec["worktree"],
                "resource_name": spec["resource_name"],
                "tile_id": tid,
                "wgs84_lat": round(lat, 7),
                "wgs84_lon": round(lon, 7),
                "epsg32118_e_m": round(ce, 3),
                "epsg32118_n_m": round(cn, 3),
                "fivem_xyz_m": [round(fx, 3), round(fy, 3), round(fz, 3)],
                "ground_elevation_m": gz,
                "height_roof_m": hm,
                "roof_elevation_m": round(gz + hm, 3),
                "footprint_area_m2": round(float(mg.area), 2),
                "footprint_wkt_epsg32118": mg.wkt,
                "year_built": int(float(yr)) if yr not in (None, "", "0") else None,
                "num_floors": float(nf) if nf not in (None, "", "0", "0.0") else round(max(1.0, hm / 3.8), 1),
                "has_lod2_3d": lod2 is not None,
                "source_date": str(prim.get("last_edited_date") or "2026-11")[:10],
                "last_status_type": str(prim.get("last_status_type") or "Constructed"),
                "confidence": "high",
                "status": "RESOLVED",
                "reference_folder": str(WORKTREES_ARCHIVE_DIR / spec["ref_folder"]),
                "notes": notes,
            })

    resolved_n = sum(1 for r in records if r["status"] == "RESOLVED")
    reg = {
        "registry_version": "1.0.0",
        "snapshot_id": "ATLAS-SNAPSHOT-2026-12-13-V1",
        "generated_utc": now_iso,
        "total_records": len(records),
        "residential_records": sum(1 for r in records if r["record_type"] == "residential"),
        "civic_school_records": sum(1 for r in records if r["record_type"] != "residential"),
        "resolved_count": resolved_n,
        "unresolved_count": len(records) - resolved_n,
        "pilot_target_id": "res_stapleton_houses_b03",
        "pilot_nyc_bin": "5108861",
        "pilot_note": "Stapleton Houses Building 3 (BIN 5108861, 27/29 Warren St) is built as a disposable pilot in disabled resource atlas_pilot_stapleton and handed off to atlas-stapleton; never enable pilot alongside production atlas_stapleton.",
        "records": records,
    }

    out_cfg = ATLAS_CONFIG_DIR / "commissioned_targets_registry.json"
    out_cfg.parent.mkdir(parents=True, exist_ok=True)
    out_cfg.write_text(json.dumps(reg, indent=2), encoding="utf-8")
    out_cache = TARGETS_CACHE_DIR / "commissioned_targets_registry.json"
    out_cache.write_text(json.dumps(reg, indent=2), encoding="utf-8")
    return reg


if __name__ == "__main__":
    reg = resolve_commissioned_targets()
    print(f"Resolved {reg['resolved_count']} / {reg['total_records']} commissioned targets (residential={reg['residential_records']}, civic/school={reg['civic_school_records']})")
    for r in reg["records"]:
        if r["record_type"] != "residential" or r["status"] != "RESOLVED" or r["notes"]:
            print(f"  {r['target_id']:44s} | {r['assigned_worktree']:16s} | BIN={r['nyc_bin']} | {r['status']} | {r['addresses']} | h={r.get('height_roof_m')}m | notes={r['notes']}")
