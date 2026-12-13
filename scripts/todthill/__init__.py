"""Project Atlas Worktree 07 — Todt Hill Houses (`atlas-todthill`) Constants & Metadata."""

from __future__ import annotations

from pathlib import Path

WORKTREE_ID = "atlas-todthill"
BRANCH_NAME = "atlas-todthill"
ASSET_PREFIX = "atth_"
RESOURCE_NAME = "atlas_todthill"
FOUNDATION_SNAPSHOT_ID = "ATLAS-SNAPSHOT-2026-12-13-V1"

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
BUILD_DIR = REPO_ROOT / "build" / "atlas-todthill"
REPORTS_DIR = REPO_ROOT / "reports" / "atlas-todthill"
FRAGMENTS_DIR = REPO_ROOT / "fragments" / "atlas-todthill"
REFERENCES_DIR = REPO_ROOT / "references" / "atlas-todthill"
RESOURCE_DIR = REPO_ROOT / "resources" / "[atlas]" / RESOURCE_NAME

# Ordered steepest-first by measured corner-to-corner LiDAR DEM slope
TODTHILL_BUILDINGS_SPEC: list[dict] = [
    {
        "building_num": 6,
        "nyc_bin": "5108961",
        "slug": "b06_bin5108961",
        "ref_slug": "todt_hill_houses_b06",
        "addresses_res": "34 LA GUARDIA AVENUE / 204 SCHMIDTS LANE",
        "stairhall_west": {"stairhall_id": "012", "address": "204 SCHMIDTS LANE", "facility": "Staten Island Heating Staff / Elevator Service Division (200 Schmidts Ln)"},
        "stairhall_east": {"stairhall_id": "011", "address": "34 LA GUARDIA AVENUE", "facility": "Staten Island Skilled Trades Shops (30 La Guardia Ave)"},
        "entrance_sign_y": -1,  # SW courtyard faces -Y
        "level1_floor_z_m": 77.90,
        "common_space_role": "skilled_trades_and_resident_lounge",
        "common_space_label": "Trades Service Office & Resident Lounge (30 La Guardia / 200 Schmidts)",
        "has_senior_annex": False,
    },
    {
        "building_num": 3,
        "nyc_bin": "5108964",
        "slug": "b03_bin5108964",
        "ref_slug": "todt_hill_houses_b03",
        "addresses_res": "275 WESTWOOD AVENUE / 289 WESTWOOD AVENUE",
        "stairhall_west": {"stairhall_id": "006", "address": "289 WESTWOOD AVENUE", "facility": "Development Management Office (815 Manor Rd) & Janitorial Storeroom"},
        "stairhall_east": {"stairhall_id": "005", "address": "275 WESTWOOD AVENUE", "facility": "Development Maintenance Office (819 Manor Rd) & Main Storeroom"},
        "entrance_sign_y": +1,  # NW Management Office parking court faces +Y (also Westwood Ave -Y access)
        "level1_floor_z_m": 78.30,
        "common_space_role": "management_office",
        "common_space_label": "NYCHA Todt Hill Development Management Office (815 Manor Rd)",
        "has_senior_annex": False,
    },
    {
        "building_num": 2,
        "nyc_bin": "5108963",
        "slug": "b02_bin5108963",
        "ref_slug": "todt_hill_houses_b02",
        "addresses_res": "801 MANOR ROAD / 791 MANOR ROAD",
        "stairhall_west": {"stairhall_id": "004", "address": "791 MANOR ROAD", "facility": "Carpenters / Paint / Grounds Shops & Storerooms"},
        "stairhall_east": {"stairhall_id": "003", "address": "801 MANOR ROAD", "facility": "Plasterers / Electricians Shop & Storeroom"},
        "entrance_sign_y": +1,  # NE interior courtyard path faces +Y
        "level1_floor_z_m": 77.85,
        "common_space_role": "maintenance_and_mailroom",
        "common_space_label": "Building 2 Mailroom & Maintenance Workroom (791/801 Manor Rd)",
        "has_senior_annex": False,
    },
    {
        "building_num": 7,
        "nyc_bin": "5108960",
        "slug": "b07_bin5108960",
        "ref_slug": "todt_hill_houses_b07",
        "addresses_res": "20 LA GUARDIA AVENUE / 176 SCHMIDTS LANE",
        "stairhall_west": {"stairhall_id": "014", "address": "176 SCHMIDTS LANE", "facility": "Todt Hill Senior Center (184 Schmidts Ln) & Carpenter/Plumbing Storage (180 Schmidts Ln)"},
        "stairhall_east": {"stairhall_id": "013", "address": "20 LA GUARDIA AVENUE", "facility": "Residential Stairhall & Rooftop Lease Equipment Access"},
        "entrance_sign_y": +1,  # East La Guardia Ave courtyard faces +Y; Senior Center annex sits on -Y!
        "level1_floor_z_m": 76.85,
        "common_space_role": "senior_center",
        "common_space_label": "Todt Hill Senior Center (184 Schmidts Lane, 1-Story Annex)",
        "has_senior_annex": True,
        "senior_annex_floor_z_m": 74.90,
        "senior_annex_roof_z_m": 78.61,
    },
    {
        "building_num": 4,
        "nyc_bin": "5108965",
        "slug": "b04_bin5108965",
        "ref_slug": "todt_hill_houses_b04",
        "addresses_res": "247 WESTWOOD AVENUE / 263 WESTWOOD AVENUE",
        "stairhall_west": {"stairhall_id": "008", "address": "263 WESTWOOD AVENUE", "facility": "Todt Hill Community Center (255 Westwood Ave)"},
        "stairhall_east": {"stairhall_id": "007", "address": "247 WESTWOOD AVENUE", "facility": "Residential Stairhall"},
        "entrance_sign_y": +1,  # NE central paved plaza faces +Y
        "level1_floor_z_m": 78.90,
        "common_space_role": "community_center",
        "common_space_label": "Todt Hill Community Center (255 Westwood Ave)",
        "has_senior_annex": False,
    },
    {
        "building_num": 1,
        "nyc_bin": "5110030",
        "slug": "b01_bin5110030",
        "ref_slug": "todt_hill_houses_b01",
        "addresses_res": "773 MANOR ROAD / 761 MANOR ROAD",
        "stairhall_west": {"stairhall_id": "002", "address": "761 MANOR ROAD", "facility": "Residential Stairhall"},
        "stairhall_east": {"stairhall_id": "001", "address": "773 MANOR ROAD", "facility": "Residential Stairhall"},
        "entrance_sign_y": -1,  # SW Manor Rd side faces -Y
        "level1_floor_z_m": 77.95,
        "common_space_role": "resident_lounge",
        "common_space_label": "Tenant Association Lounge & Mail Room (761/773 Manor Rd)",
        "has_senior_annex": False,
    },
    {
        "building_num": 5,
        "nyc_bin": "5108962",
        "slug": "b05_bin5108962",
        "ref_slug": "todt_hill_houses_b05",
        "addresses_res": "231 WESTWOOD AVENUE / 235 WESTWOOD AVENUE",
        "stairhall_west": {"stairhall_id": "010", "address": "235 WESTWOOD AVENUE", "facility": "Residential Stairhall & Central Boiler Plant"},
        "stairhall_east": {"stairhall_id": "009", "address": "231 WESTWOOD AVENUE", "facility": "Residential Stairhall"},
        "entrance_sign_y": -1,  # SW interior courtyard faces -Y
        "level1_floor_z_m": 78.80,
        "common_space_role": "boiler_and_super_office",
        "common_space_label": "Superintendent Alcove & Resident Commons (231/235 Westwood Ave)",
        "has_senior_annex": False,
    },
]

SPEC_BY_BIN: dict[str, dict] = {s["nyc_bin"]: s for s in TODTHILL_BUILDINGS_SPEC}
