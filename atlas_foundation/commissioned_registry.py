"""Project Atlas Phase 0 — Commissioned Targets Registry (62 Residential + 6 Civic/School).

Imports the supplied 62 residential records from `Atlas-Worktrees/00-atlas-foundation/Residential buildings.csv`
plus the 6 St. George civic and Curtis High School targets, resolves current NYC BINs, BBLs,
multi-wing campus footprints, construction dates, heights, and floor counts directly against
live NYC OTI Building Footprints (`5zhs-2jue`) + NYC DCP PLUTO (`64uk-42ks`), and caches the
verified JSON extracts outside Git in `C:/Users/Shadow/atlas-gis-cache/raw/commissioned_targets/`.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from atlas_foundation import ATLAS_CONFIG_DIR, CACHE_ROOT, EXISTING_RAW_GIS_DIR

WORKTREES_ARCHIVE_ROOT = CACHE_ROOT / "Atlas-Worktrees"
RESIDENTIAL_CSV = WORKTREES_ARCHIVE_ROOT / "00-atlas-foundation" / "Residential buildings.csv"
COMMISSIONED_CACHE_DIR = CACHE_ROOT / "raw" / "commissioned_targets"

# Authoritative mapping from Development / Civic Target -> Owner Worktree
DEVELOPMENT_TO_WORKTREE: dict[str, tuple[str, str]] = {
    "Stapleton Houses": ("atlas-stapleton", "atst_"),
    "Richmond Terrace Houses": ("atlas-richmond", "atrm_"),
    "Cassidy Lafayette Houses": ("atlas-richmond", "atrm_"),
    "Mariners Harbor Houses": ("atlas-mariners", "atmh_"),
    "South Beach Houses": ("atlas-southbeach", "atsb_"),
    "Berry Houses": ("atlas-southbeach", "atsb_"),
    "New Lane Area": ("atlas-southbeach", "atsb_"),
    "Todt Hill Houses": ("atlas-todthill", "atth_"),
}

# The 6 Civic and School commissioned targets from 01-atlas-stgeorge and 02-atlas-curtis
CIVIC_AND_SCHOOL_TARGETS: list[dict[str, Any]] = [
    {
        "target_id": "civic_stgeorge_supreme_18_richmond",
        "name": "Richmond County Supreme Courthouse (Historic, 18 Richmond Terrace)",
        "address_exact": "18 RICHMOND TERRACE",
        "authoritative_bbl": "5000070012",
        "known_bins": ["5000064"],
        "worktree": "atlas-stgeorge",
        "prefix": "atsg_",
        "resource_name": "atlas_stgeorge",
        "category": "civic_courthouse",
        "reference_folder": "01-atlas-stgeorge/References/10 Supreme courthouse 18 Richmond Terrace",
    },
    {
        "target_id": "civic_stgeorge_family_100_richmond",
        "name": "Staten Island Family Court (100 Richmond Terrace)",
        "address_exact": "100 RICHMOND TERRACE",
        "authoritative_bbl": "5000090022",
        "known_bins": ["5000090"],
        "worktree": "atlas-stgeorge",
        "prefix": "atsg_",
        "resource_name": "atlas_stgeorge",
        "category": "civic_courthouse",
        "reference_folder": "01-atlas-stgeorge/References/11 Family court 100 Richmond Terrace",
    },
    {
        "target_id": "civic_stgeorge_courthouse_26_central",
        "name": "Richmond County Courthouse (Contemporary, 26 Central Avenue / PLUTO 22 Central Ave)",
        "address_exact": "22 CENTRAL AVENUE",
        "authoritative_bbl": "5000060021",
        "known_bins": [],
        "worktree": "atlas-stgeorge",
        "prefix": "atsg_",
        "resource_name": "atlas_stgeorge",
        "category": "civic_courthouse",
        "reference_folder": "01-atlas-stgeorge/References/12 Richmond County Courthouse 26 Central Avenue",
    },
    {
        "target_id": "civic_stgeorge_costantino_130_stuyvesant",
        "name": "Mark A. Costantino Judicial Center (130 Stuyvesant Place)",
        "address_exact": "130 STUYVESANT PLACE",
        "authoritative_bbl": "5000080070",
        "known_bins": ["5000085"],
        "worktree": "atlas-stgeorge",
        "prefix": "atsg_",
        "resource_name": "atlas_stgeorge",
        "category": "civic_courthouse",
        "reference_folder": "01-atlas-stgeorge/References/13 Costantino Judicial Center 130 Stuyvesant Place",
    },
    {
        "target_id": "civic_stgeorge_borough_hall_10_richmond",
        "name": "Staten Island Borough Hall (10 Richmond Terrace)",
        "address_exact": "10 RICHMOND TERRACE",
        "authoritative_bbl": "5000070001",
        "known_bins": ["5000063"],
        "worktree": "atlas-stgeorge",
        "prefix": "atsg_",
        "resource_name": "atlas_stgeorge",
        "category": "civic_borough_hall",
        "reference_folder": "01-atlas-stgeorge/References/14 Borough Hall",
    },
    {
        "target_id": "school_curtis_high_school",
        "name": "Curtis High School Campus (105 Hamilton Avenue / PLUTO 105 St Marks Place)",
        "address_exact": "105 ST MARKS PLACE",
        "authoritative_bbl": "5000220001",
        "known_bins": [],
        "worktree": "atlas-curtis",
        "prefix": "atcu_",
        "resource_name": "atlas_curtis",
        "category": "civic_school_campus",
        "reference_folder": "02-atlas-curtis/References/01 Curtis High School",
    },
]


def _socrata_get(dataset_id: str, params: dict[str, str]) -> list[dict[str, Any]]:
    url = f"https://data.cityofnewyork.us/resource/{dataset_id}.json?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "ProjectAtlas-Foundation/1.0 (Staten Island GIS)"},
    )
    with urllib.request.urlopen(req, timeout=35) as resp:
        return json.loads(resp.read().decode("utf-8"))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def acquire_commissioned_targets(force_refresh: bool = False) -> dict[str, Any]:
    """Fetch & cache authoritative NYC OTI Footprints + PLUTO records for all 68 commissioned targets."""
    COMMISSIONED_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = COMMISSIONED_CACHE_DIR / "commissioned_68_targets_resolved.json"
    if cache_file.exists() and not force_refresh:
        return json.loads(cache_file.read_text(encoding="utf-8"))

    # 1. Read the 62 residential CSV rows
    res_rows = list(csv.DictReader(RESIDENTIAL_CSV.open(encoding="utf-8-sig")))
    unique_res_bins = sorted({r["NYC BIN"].strip() for r in res_rows})

    # Fetch all residential footprints in one clean Socrata IN-query
    in_bins = ",".join(f"'{b}'" for b in unique_res_bins)
    res_oti_list = _socrata_get("5zhs-2jue", {"$where": f"bin in ({in_bins})", "$limit": "500"})
    oti_by_bin: dict[str, dict[str, Any]] = {}
    for rec in res_oti_list:
        b = str(rec.get("bin", "")).strip()
        if b:
            oti_by_bin[b] = rec

    # Collect all residential BBLs and fetch PLUTO
    res_bbls = sorted({
        str(rec.get("mappluto_bbl") or rec.get("base_bbl") or "").split(".")[0].strip()
        for rec in res_oti_list
        if (rec.get("mappluto_bbl") or rec.get("base_bbl"))
    })
    pluto_by_bbl: dict[str, dict[str, Any]] = {}
    if res_bbls:
        # PLUTO bbl column can be numeric string with decimals in Socrata; query by block+lot or bbl
        # Safer: query by block list in borough='SI'
        blocks = sorted({int(bbl[1:6]) for bbl in res_bbls if len(bbl) == 10})
        blk_in = ",".join(str(x) for x in blocks)
        pluto_rows = _socrata_get("64uk-42ks", {"$where": f"borough='SI' AND block in ({blk_in})", "$limit": "2000"})
        for p in pluto_rows:
            pbbl = str(p.get("bbl", "")).split(".")[0].strip()
            if pbbl:
                pluto_by_bbl[pbbl] = p

    # 2. Resolve the 6 Civic & School targets via St. George/New Brighton PLUTO (blocks 1..40) + exact BIN lookup
    stgeorge_pluto = _socrata_get("64uk-42ks", {"$where": "borough='SI' AND block <= 40", "$limit": "1500"})
    for p in stgeorge_pluto:
        pbbl = str(p.get("bbl", "")).split(".")[0].strip()
        if pbbl:
            pluto_by_bbl[pbbl] = p

    civic_resolved: list[dict[str, Any]] = []
    for target in CIVIC_AND_SCHOOL_TARGETS:
        auth_bbl = target["authoritative_bbl"]
        best_pluto = pluto_by_bbl.get(auth_bbl)
        if best_pluto is None:
            blk, lot = int(auth_bbl[1:6]), int(auth_bbl[6:10])
            ph = _socrata_get("64uk-42ks", {"$where": f"borough='SI' AND block={blk} AND lot={lot}", "$limit": "5"})
            if ph:
                best_pluto = ph[0]
                pluto_by_bbl[auth_bbl] = best_pluto

        # Fetch ALL buildings on the authoritative BBL (captures multi-wing campuses like Curtis High School!)
        oti_hits = _socrata_get(
            "5zhs-2jue",
            {"$where": f"base_bbl='{auth_bbl}' OR mappluto_bbl='{auth_bbl}'", "$limit": "100"},
        )
        for h in oti_hits:
            b = str(h.get("bin", "")).strip()
            if b:
                oti_by_bin[b] = h

        civic_resolved.append({
            **target,
            "resolved_bbl": auth_bbl,
            "pluto": best_pluto,
            "resolved_bins": sorted({str(h.get("bin", "")).strip() for h in oti_hits if h.get("bin")}),
            "oti_records": oti_hits,
        })

    # 3. Build unified 62 residential record list (detecting duplicate/shared BINs like Cassidy-Lafayette 2 & 3!)
    bin_occurrences: dict[str, int] = {}
    for r in res_rows:
        b = r["NYC BIN"].strip()
        bin_occurrences[b] = bin_occurrences.get(b, 0) + 1

    residential_resolved: list[dict[str, Any]] = []
    for idx, r in enumerate(res_rows, start=1):
        dev = r["Development"].strip()
        bnum = r["Building"].strip()
        b_id = r["NYC BIN"].strip()
        addrs = r["Addresses in Staten Island NY"].strip()
        wt, prefix = DEVELOPMENT_TO_WORKTREE[dev]
        oti = oti_by_bin.get(b_id)
        bbl = str((oti or {}).get("mappluto_bbl") or (oti or {}).get("base_bbl") or "").split(".")[0] or None
        pluto = pluto_by_bbl.get(bbl) if bbl else None
        # Check if same BBL has extra wings / neighboring BINs on the tax lot (important for Cassidy-Lafayette!)
        notes = []
        if bin_occurrences[b_id] > 1:
            notes.append(f"SHARED_BIN_IN_CSV: BIN {b_id} appears {bin_occurrences[b_id]} times in Residential buildings.csv (verify multi-wing/adjacent BIN reconciliation).")
        if oti is None:
            notes.append(f"MISSING_IN_LIVE_OTI_5ZHS_2JUE: BIN {b_id} requires demolition/replacement check.")
        dev_slug = dev.lower().replace(" ", "_").replace("-", "_")
        residential_resolved.append({
            "csv_row": idx,
            "feature_id": f"res_{dev_slug}_b{int(bnum):02d}_bin{b_id}",
            "development": dev,
            "building_number": bnum,
            "nyc_bin": b_id,
            "bbl": bbl,
            "addresses_csv": addrs,
            "worktree": wt,
            "asset_prefix": prefix,
            "resource_name": wt.replace("-", "_"),
            "shared_bin_count": bin_occurrences[b_id],
            "oti_found": oti is not None,
            "oti_record": oti,
            "pluto_record": pluto,
            "reconciliation_notes": notes,
        })

    # Also check Cassidy-Lafayette tax lot BBL for any additional BINs (since CSV listed 5001762 twice!)
    cl_bbls = sorted({r["bbl"] for r in residential_resolved if r["development"] == "Cassidy Lafayette Houses" and r["bbl"]})
    cl_extra_bins: list[dict[str, Any]] = []
    if cl_bbls:
        cl_in = ",".join(f"'{x}'" for x in cl_bbls)
        cl_oti = _socrata_get("5zhs-2jue", {"$where": f"base_bbl in ({cl_in}) OR mappluto_bbl in ({cl_in})", "$limit": "50"})
        for h in cl_oti:
            cl_extra_bins.append({
                "bin": str(h.get("bin", "")),
                "base_bbl": str(h.get("base_bbl", "")),
                "height_roof_ft": h.get("height_roof"),
                "ground_elevation_ft": h.get("ground_elevation"),
                "construction_year": h.get("construction_year"),
            })

    payload = {
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_csv": str(RESIDENTIAL_CSV),
        "residential_csv_count": len(residential_resolved),
        "residential_unique_bins": len(unique_res_bins),
        "residential_oti_matched_unique_bins": sum(1 for b in unique_res_bins if b in oti_by_bin),
        "civic_and_school_target_count": len(civic_resolved),
        "cassidy_lafayette_lot_all_bins": cl_extra_bins,
        "residential_targets": residential_resolved,
        "civic_and_school_targets": civic_resolved,
    }
    cache_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    # Save a slim tracked summary (without full GeoJSON polygons) in config/atlas/
    slim = {
        "generated_utc": payload["generated_utc"],
        "cache_file": str(cache_file),
        "cache_file_sha256": sha256_file(cache_file),
        "residential_csv_count": payload["residential_csv_count"],
        "residential_unique_bins": payload["residential_unique_bins"],
        "residential_oti_matched_unique_bins": payload["residential_oti_matched_unique_bins"],
        "civic_and_school_target_count": payload["civic_and_school_target_count"],
        "cassidy_lafayette_lot_all_bins": cl_extra_bins,
        "civic_and_school_summary": [
            {
                "target_id": c["target_id"],
                "name": c["name"],
                "worktree": c["worktree"],
                "resolved_bbl": c["resolved_bbl"],
                "resolved_bins": c["resolved_bins"],
                "pluto_address": (c["pluto"] or {}).get("address"),
                "pluto_yearbuilt": (c["pluto"] or {}).get("yearbuilt"),
                "pluto_numfloors": (c["pluto"] or {}).get("numfloors"),
                "pluto_bldgclass": (c["pluto"] or {}).get("bldgclass"),
            }
            for c in civic_resolved
        ],
        "residential_summary": [
            {
                "feature_id": r["feature_id"],
                "development": r["development"],
                "building_number": r["building_number"],
                "nyc_bin": r["nyc_bin"],
                "bbl": r["bbl"],
                "addresses_csv": r["addresses_csv"],
                "worktree": r["worktree"],
                "oti_found": r["oti_found"],
                "shared_bin_count": r["shared_bin_count"],
                "height_roof_ft": (r["oti_record"] or {}).get("height_roof"),
                "ground_elevation_ft": (r["oti_record"] or {}).get("ground_elevation"),
                "construction_year": (r["oti_record"] or {}).get("construction_year"),
                "pluto_numfloors": (r["pluto_record"] or {}).get("numfloors"),
                "reconciliation_notes": r["reconciliation_notes"],
            }
            for r in residential_resolved
        ],
    }
    (ATLAS_CONFIG_DIR / "commissioned_targets_registry.json").write_text(
        json.dumps(slim, indent=2), encoding="utf-8"
    )
    return payload


if __name__ == "__main__":
    p = acquire_commissioned_targets(force_refresh=True)
    print(f"Residential CSV rows: {p['residential_csv_count']} | Unique BINs: {p['residential_unique_bins']} | Live OTI matched: {p['residential_oti_matched_unique_bins']}/{p['residential_unique_bins']}")
    print("Cassidy-Lafayette tax lot all BINs:", p["cassidy_lafayette_lot_all_bins"])
    print("Civic & School targets:")
    for c in p["civic_and_school_targets"]:
        pl = c["pluto"] or {}
        print(f"  {c['target_id']:40s} | wt={c['worktree']:15s} | bbl={c['resolved_bbl']} | bins={c['resolved_bins']} | addr={pl.get('address')} | yr={pl.get('yearbuilt')} | fl={pl.get('numfloors')}")
    print("Stapleton Houses (Pilot candidates):")
    for r in p["residential_targets"]:
        if r["development"] == "Stapleton Houses":
            o = r["oti_record"] or {}
            pl = r["pluto_record"] or {}
            print(f"  Bldg {r['building_number']} BIN={r['nyc_bin']} addrs={r['addresses_csv']} | roof_ft={o.get('height_roof')} gnd_ft={o.get('ground_elevation')} yr={o.get('construction_year')} fl={pl.get('numfloors')}")
