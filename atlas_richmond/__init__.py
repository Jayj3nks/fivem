"""Project Atlas Worktree 04 (atlas-richmond) — Architectural Specs, Paths & Constants.

Owns:
  - Richmond Terrace Houses (6 commissioned residential records + terraced retaining walls)
  - Cassidy-Lafayette Houses (4 commissioned CSV records reconciled into 3 residential buildings
    including unified H-complex BIN 5001762 + 125 Cassidy Pl Senior Center + courtyard pavilion BIN 5166134)

Strictly uses Foundation Snapshot ATLAS-SNAPSHOT-2026-12-13-V1 (`atlas_foundation.coords`)
and never touches `config/atlas/*`, `atlas_foundation/*`, other worktrees, or `server.cfg`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKTREE_ID = "atlas-richmond"
BRANCH_NAME = "atlas-richmond"
ASSET_PREFIX = "atrm_"
RESOURCE_NAME = "atlas_richmond"

RESOURCE_DIR = REPO_ROOT / "resources" / "[atlas]" / RESOURCE_NAME
STREAM_DIR = RESOURCE_DIR / "stream"
CWXML_DIR = RESOURCE_DIR / "cwxml"
HANDOFF_DIR = RESOURCE_DIR / "source_handoff"

BUILD_DIR = REPO_ROOT / "build" / "atlas-richmond"
REPORTS_DIR = REPO_ROOT / "reports" / "atlas-richmond"
REFERENCES_DIR = REPO_ROOT / "references" / "atlas-richmond"
FRAGMENTS_DIR = REPO_ROOT / "fragments" / "atlas-richmond"

SHARED_YTD_NAME = f"{ASSET_PREFIX}shared_arch"

# Authoritative verified architectural & entrance specifications for every physical building.
# Entrances are verified against NYCHA official site PDFs (richmond-terrace.pdf, cassidy-lafayette.pdf),
# street-level reference photos (01-03.jpg), and 2024 6-inch NYS ITS orthophotography.
BUILDING_SPECS: dict[str, dict[str, Any]] = {
    # --- Development 1: Richmond Terrace Houses (1963, LaPierre Litchfield & Partners, 8 stories) ---
    "5113004": {
        "development": "Richmond Terrace Houses",
        "dev_slug": "richmond_terrace",
        "building_number": 1,
        "csv_rows": [36],
        "slug": "rt_b01_bin5113004",
        "primary_address": "456 RICHMOND TERRACE",
        "all_addresses": ["456 RICHMOND TERRACE"],
        "style_family": "rt_tower",
        "mlo_type": "rt_standard",
        "floor_datum_z_m": 9.40,
        "roof_z_m": 33.43,
        "floors": 8,
        "ent_local_hint": (16.17, 5.90),  # NW Richmond Terrace step-in under 456 marquee (photo 03.jpg)
        "ent_normal_hint": (0.0, 1.0),
        "canopy_span_x": (12.6, 19.6),
        "canopy_y0": 5.90,
        "canopy_depth": 2.10,
        "lobby_sign": "456 RICHMOND TERRACE",
        "ref_subfolder": "04-atlas-richmond/References/06 Richmond Terrace Houses",
        "archive_photos_direct": ["01.jpg", "02.jpg", "03.jpg"],
        "notes": "NW Richmond Terrace frontage; verified in photo 03.jpg (`456 RICHMOND TERRACE` canopy at step-in); uphill retaining wall on SE rear terrace.",
    },
    "5108497": {
        "development": "Richmond Terrace Houses",
        "dev_slug": "richmond_terrace",
        "building_number": 2,
        "csv_rows": [37],
        "slug": "rt_b02_bin5108497",
        "primary_address": "476 RICHMOND TERRACE",
        "all_addresses": ["476 RICHMOND TERRACE", "486 RICHMOND TERRACE"],
        "style_family": "rt_tower",
        "mlo_type": "rt_standard",
        "floor_datum_z_m": 7.55,
        "roof_z_m": 30.87,
        "floors": 8,
        "ent_local_hint": (16.20, 5.83),  # NW Richmond Terrace step-in next to center projection (photo 01.jpg)
        "ent_normal_hint": (0.0, 1.0),
        "canopy_span_x": (13.4, 19.4),
        "canopy_y0": 5.83,
        "canopy_depth": 2.00,
        "lobby_sign": "476 RICHMOND TERRACE",
        "ref_subfolder": "04-atlas-richmond/References/06 Richmond Terrace Houses",
        "archive_photos_direct": ["01.jpg", "02.jpg"],
        "notes": "NW Richmond Terrace frontage; verified in photos 01.jpg (NW corner & bus shelter) & 02.jpg (SW dark brown end wall & basement windows).",
    },
    "5108498": {
        "development": "Richmond Terrace Houses",
        "dev_slug": "richmond_terrace",
        "building_number": 3,
        "csv_rows": [38],
        "slug": "rt_b03_bin5108498",
        "primary_address": "61 JERSEY STREET",
        "all_addresses": ["61 JERSEY STREET"],
        "style_family": "rt_tower",
        "mlo_type": "rt_standard",
        "floor_datum_z_m": 9.15,
        "roof_z_m": 31.80,
        "floors": 8,
        "ent_local_hint": (6.76, -6.03),  # SW Jersey St step-in next to center core
        "ent_normal_hint": (0.0, -1.0),
        "canopy_span_x": (4.2, 9.6),
        "canopy_y0": -6.03,
        "canopy_depth": 2.00,
        "lobby_sign": "61 JERSEY STREET",
        "ref_subfolder": "04-atlas-richmond/References/06 Richmond Terrace Houses",
        "archive_photos_direct": [],
        "notes": "SW Jersey St frontage; sits on intermediate terrace (courtyard 8.88m, Jersey St 10.2m, NW corner 7.35m) with entry terrace steps/ramp to sidewalk.",
    },
    "5108499": {
        "development": "Richmond Terrace Houses",
        "dev_slug": "richmond_terrace",
        "building_number": 4,
        "csv_rows": [39],
        "slug": "rt_b04_bin5108499",
        "primary_address": "81 JERSEY STREET",
        "all_addresses": ["81 JERSEY STREET", "71 JERSEY STREET (Community Center)"],
        "style_family": "rt_tower_community",
        "mlo_type": "rt_community",
        "floor_datum_z_m": 10.85,
        "roof_z_m": 34.76,
        "floors": 8,
        "ent_local_hint": (-8.0, -10.3),  # SW Jersey St residential lobby (81 Jersey St)
        "ent_normal_hint": (0.0, -1.0),
        "secondary_ent_hint": (-8.0, 17.0),  # NE courtyard Community Center (71 Jersey St)
        "secondary_ent_normal": (0.27, 0.96),
        "canopy_span_x": (-11.0, -4.5),
        "canopy_y0": -10.50,
        "canopy_depth": 2.00,
        "lobby_sign": "81 JERSEY STREET",
        "ref_subfolder": "04-atlas-richmond/References/06 Richmond Terrace Houses",
        "archive_photos_direct": [],
        "notes": "Multi-wing LoD2 structure: 8-story tower (`81 Jersey St`, roof 34.76m) + attached 1-story Community Center (`71 Jersey St`, roofs 15.15m & 13.95m) facing basketball plaza; SE terrace retaining edge up to 14.82m.",
    },
    "5113003": {
        "development": "Richmond Terrace Houses",
        "dev_slug": "richmond_terrace",
        "building_number": 5,
        "csv_rows": [40],
        "slug": "rt_b05_bin5113003",
        "primary_address": "131 JERSEY STREET",
        "all_addresses": ["131 JERSEY STREET", "121 JERSEY STREET (Management Office)", "111 JERSEY STREET (Maintenance)"],
        "style_family": "rt_tower_terrace",
        "mlo_type": "rt_terrace_office",
        "floor_datum_z_m": 20.30,  # Upper Jersey St residential entrance terrace
        "lower_terrace_z_m": 16.40,  # Walkout NE courtyard terrace (Management 121 / Maintenance 111)
        "roof_z_m": 43.33,
        "floors": 8,
        "ent_local_hint": (5.0, -5.98),  # SW Jersey St upper residential entrance (131)
        "ent_normal_hint": (0.0, -1.0),
        "secondary_ent_hint": (-7.96, 8.19),  # NE courtyard walkout Management entrance (121)
        "secondary_ent_normal": (0.0, 1.0),
        "canopy_span_x": (0.5, 9.5),
        "canopy_y0": -5.98,
        "canopy_depth": 2.00,
        "lobby_sign": "131 JERSEY STREET",
        "ref_subfolder": "04-atlas-richmond/References/06 Richmond Terrace Houses",
        "archive_photos_direct": [],
        "notes": "Steepest terrace slope (8.28%, 5.59m drop): 131 Jersey St residential lobby at upper terrace (~20.3m, ramp/step to 21.1m sidewalk) + walkout Lower Management Office (`121`) & Maintenance (`111`) at ~16.4m NE courtyard.",
    },
    "5108496": {
        "development": "Richmond Terrace Houses",
        "dev_slug": "richmond_terrace",
        "building_number": 6,
        "csv_rows": [41],
        "slug": "rt_b06_bin5108496",
        "primary_address": "151 JERSEY STREET",
        "all_addresses": ["151 JERSEY STREET"],
        "style_family": "rt_tower",
        "mlo_type": "rt_standard",
        "floor_datum_z_m": 23.60,
        "roof_z_m": 47.87,
        "floors": 8,
        "ent_local_hint": (2.86, -6.01),  # SW Jersey St step-in next to center core
        "ent_normal_hint": (0.0, -1.0),
        "canopy_span_x": (-1.5, 6.5),
        "canopy_y0": -6.01,
        "canopy_depth": 2.00,
        "lobby_sign": "151 JERSEY STREET",
        "ref_subfolder": "04-atlas-richmond/References/06 Richmond Terrace Houses",
        "archive_photos_direct": [],
        "notes": "SW Jersey St upper terrace (~23.6-24.1m); rear NE courtyard drops 5.2m to 18.83m with exposed dark-brick lower retaining plinth & stepped terrace wall.",
    },

    # --- Development 2: Cassidy-Lafayette Houses (1971, Elderly Turnkey, 6 stories) ---
    "5001763": {
        "development": "Cassidy Lafayette Houses",
        "dev_slug": "cassidy_lafayette",
        "building_number": 1,
        "csv_rows": [9],
        "slug": "cl_b01_bin5001763",
        "primary_address": "145 CASSIDY PLACE",
        "all_addresses": ["145 CASSIDY PLACE"],
        "style_family": "cl_serrated",
        "mlo_type": "cl_slab",
        "floor_datum_z_m": 18.00,
        "roof_z_m": 35.89,
        "floors": 6,
        "ent_local_hint": (-4.0, 7.31),  # East (+Y) courtyard walkway (triangle 145 on PDF)
        "ent_normal_hint": (0.0, 1.0),
        "canopy_span_x": (-8.5, 0.4),
        "canopy_y0": 7.31,
        "canopy_depth": 1.65,
        "lobby_sign": "145 CASSIDY PLACE",
        "ref_subfolder": "04-atlas-richmond/References/03 Cassidy Lafayette Houses",
        "archive_photos_direct": ["01.jpg"],
        "notes": "6-story serrated elderly slab; East courtyard walkway entry; 3 LoD2 rooftop bulkheads; vertical fin piers rising above parapet & screened recessed balconies.",
    },
    "5001762": {
        "development": "Cassidy Lafayette Houses",
        "dev_slug": "cassidy_lafayette",
        "building_number": 2,  # Reconciles CSV rows 2 (135) & 3 (115) + Bldg 5 Senior Center (125)
        "csv_rows": [10, 11],
        "slug": "cl_b02_b03_bin5001762",
        "primary_address": "135 & 115 CASSIDY PLACE (H-Complex w/ 125 Senior Center)",
        "all_addresses": ["135 CASSIDY PLACE", "115 CASSIDY PLACE", "125 CASSIDY PLACE (Senior Center)"],
        "style_family": "cl_h_complex",
        "mlo_type": "cl_h_complex",
        "floor_datum_z_m": 18.15,
        "roof_z_m": 35.80,
        "senior_center_roof_z_m": 22.24,
        "floors": 6,
        "ent_local_hint": (0.0, -19.22),  # Main south Senior Center entrance (125 Cassidy Pl, photo 02.jpg)
        "ent_normal_hint": (0.0, -1.0),
        "west_ent_hint": (-29.71, 4.35),  # 135 Cassidy Pl west wing courtyard entry
        "west_ent_normal": (-1.0, 0.0),
        "east_ent_hint": (30.02, 2.64),   # 115 Cassidy Pl east wing courtyard entry
        "east_ent_normal": (1.0, 0.0),
        "canopy_span_x": (-3.0, 3.0),
        "canopy_y0": -19.22,
        "canopy_depth": 1.65,
        "lobby_sign": "125 CASSIDY PLACE",
        "ref_subfolder": "04-atlas-richmond/References/03 Cassidy Lafayette Houses",
        "archive_photos_direct": ["02.jpg"],
        "notes": "RECONCILED SHARED BIN 5001762 (CSV rows 10 & 11): Single unified H-shaped complex joining 6-story West Wing (135), 6-story East Wing (115), and 1-story Senior Center Bridge (125, photo 02.jpg) with 3 exterior MLO entrances.",
    },
    "5001761": {
        "development": "Cassidy Lafayette Houses",
        "dev_slug": "cassidy_lafayette",
        "building_number": 4,
        "csv_rows": [12],
        "slug": "cl_b04_bin5001761",
        "primary_address": "105 CASSIDY PLACE",
        "all_addresses": ["105 CASSIDY PLACE", "100 LAFAYETTE AVENUE", "90 LAFAYETTE AVENUE"],
        "style_family": "cl_serrated",
        "mlo_type": "cl_slab",
        "floor_datum_z_m": 18.00,
        "roof_z_m": 35.70,
        "floors": 6,
        "ent_local_hint": (-0.1, -7.28),  # West (-Y) courtyard walkway (triangle 105 on PDF)
        "ent_normal_hint": (0.0, -1.0),
        "canopy_span_x": (-4.2, 4.0),
        "canopy_y0": -7.28,
        "canopy_depth": 1.65,
        "lobby_sign": "105 CASSIDY PLACE",
        "ref_subfolder": "04-atlas-richmond/References/03 Cassidy Lafayette Houses",
        "archive_photos_direct": [],
        "notes": "6-story serrated elderly slab along Lafayette Ave; West courtyard walkway entry (105 Cassidy Pl) + 90/100 Lafayette Ave service/office facade; 3 LoD2 rooftop bulkheads.",
    },
}

# Non-CSV ancillary structures verified on site parcels in NYC OTI / LoD2 / NYCHA PDFs
ANCILLARY_STRUCTURES: dict[str, dict[str, Any]] = {
    "5166134": {
        "development": "Cassidy Lafayette Houses",
        "dev_slug": "cassidy_lafayette",
        "slug": "cl_pavilion_bin5166134",
        "name": "Cassidy-Lafayette Courtyard Octagonal Pavilion",
        "bbl": "5000710011",
        "tile_id": "tile_013_017",
        "roof_type": "octagonal_hip",
        "notes": "1-story octagonal courtyard pavilion north of 125 Cassidy Pl Senior Center (LoD2 area=140.48m2, z=22.57m); included in Cassidy-Lafayette site layer.",
    },
    "5146062": {
        "development": "Richmond Terrace Houses",
        "dev_slug": "richmond_terrace",
        "slug": "rt_b07_garage_bin5146062",
        "name": "Richmond Terrace Building 7 Garage (131GAR Jersey St)",
        "bbl": "5000510001",
        "tile_id": "tile_014_017",
        "roof_type": "flat_garage",
        "notes": "1-story maintenance garage behind Bldg 5 (`131GAR Jersey St`, LoD2 area=127.16m2, z=22.46m); included in Richmond Terrace site layer.",
    },
}
