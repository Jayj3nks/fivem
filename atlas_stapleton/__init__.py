"""Project Atlas Worktree 03 (`atlas-stapleton`) — NYCHA Stapleton Houses Production Pipeline.

Reconciles, classifies, builds, validates, and packages all 6 commissioned Stapleton Houses
residential buildings (`BINs 5157567, 5108859, 5108861, 5108862, 5108863, 5113114`),
their on-parcel ancillary structures (`BINs 5108860, 5154565, 5154312`), and on-site grounds
(basketball/handball courts, pedestrian paths, lawns, perimeter steel fencing, benches, trees)
strictly inside owned parcel `BBL 5005450100` on branch `atlas-stapleton`.

Designed to publish cleanly as a reusable component library for other NYCHA housing worktrees
(`atlas-richmond`, `atlas-mariners`, `atlas-southbeach`, `atlas-todthill`) through `atlas-integration`.
"""

from __future__ import annotations

from pathlib import Path

from atlas_foundation import (
    ATLAS_CONFIG_DIR,
    ATLAS_RESOURCES_DIR,
    CACHE_ROOT,
    CC0_TEXTURES_DIR,
    EXISTING_ATLAS_FIVEM_DIR,
    EXISTING_GENERATED_TILES_DIR,
    EXISTING_RAW_GIS_DIR,
    FRAGMENTS_DIR,
    REPO_ROOT,
    RAGE_EXE,
    TEXCONV_EXE,
)

WORKTREE_ID = "atlas-stapleton"
BRANCH_NAME = "atlas-stapleton"
ASSET_PREFIX = "atst_"
RESOURCE_NAME = "atlas_stapleton"
RESOURCE_DIR = ATLAS_RESOURCES_DIR / RESOURCE_NAME
BUILD_DIR = REPO_ROOT / "build" / "atlas-stapleton"
REPORTS_DIR = REPO_ROOT / "reports" / "atlas-stapleton"
REFERENCES_DIR = REPO_ROOT / "references" / "atlas-stapleton"
GTAV_LEGACY_DIR = Path(r"C:\Program Files\Rockstar Games\Grand Theft Auto V Legacy")

STAPLETON_BBL = "5005450100"
STAPLETON_RESIDENTIAL_BINS = [
    "5157567",  # Building 1: 181/197 Gordon St
    "5108859",  # Building 2: 212/218 Broad St (incl. 210 Mgmt / 214 Maint)
    "5108861",  # Building 3: 27/29 Warren St (Pilot source adopted)
    "5108862",  # Building 4: 45/67 Warren St (incl. Boiler)
    "5108863",  # Building 5: 77/75 Hill St
    "5113114",  # Building 6: 67/51 Hill St
]
STAPLETON_ANCILLARY_BINS = [
    "5108860",  # Building 1 Senior/Day Care West Wing (189/195 Gordon St)
    "5154565",  # Building 7 Community Center (230 Broad St)
    "5154312",  # On-site Utility Shed
]
STAPLETON_PARCEL_GEOJSON = CACHE_ROOT / "raw" / "nycha" / "stapleton_bbl_5005450100.geojson"
