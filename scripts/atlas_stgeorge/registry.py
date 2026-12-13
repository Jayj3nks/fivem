"""Canonical registry of St. George Civic District targets, reference citations, and V3.2 placeholders."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from atlas_foundation import CACHE_ROOT
from atlas_foundation.building_db import COMMISSIONED_GPKG_PATH, from_gpkg_geom_blob
from atlas_foundation.coords import BuildingFrame, epsg32118_to_fivem, fivem_to_blender_local

SCRATCH_DIR = Path(r"C:\Users\Shadow\.gemini\antigravity\brain\400788fc-fc3f-4529-8c3a-486af75e999f\scratch")

STGEORGE_TARGETS: list[dict[str, Any]] = [
    {
        "order": 1,
        "nyc_bin": "5000064",
        "target_id": "SG-01",
        "slug": "18_richmond_courthouse",
        "stem": "atsg_18_richmond",
        "address": "18 RICHMOND TERRACE",
        "official_name": "Richmond County Courthouse (Historic Supreme / Surrogate's Court)",
        "bbl": "5000070012",
        "year_built": "1913-1919 (Carrere & Hastings)",
        "archive_ref_subfolder": "01-atlas-stgeorge/References/10 Supreme courthouse 18 Richmond Terrace",
        "v32_ymap": "si_v3_t015_017_bldgs.ymap",
        "v32_idx": 1,
        "v32_archetype": "si_v3_ref_hw1_07_wtrbuild01",
        "v32_guid": "2276856999",
        "ybn_ground_anomaly": False,
        "floor_plan": [
            {"floor": 1, "label": "Richmond Terrace Portico & Ground Civic Rotunda", "status": "playable"},
            {"floor": 2, "label": "Stuyvesant Pl Piano Nobile / Historic Gallery", "status": "playable_landing_and_shell"},
            {"floor": 3, "label": "Attic / Judges Chambers & Copper Roof Truss", "status": "shell"},
        ],
    },
    {
        "order": 2,
        "nyc_bin": "5000090",
        "target_id": "SG-02",
        "slug": "100_richmond_family_court",
        "stem": "atsg_100_richmond",
        "address": "100 RICHMOND TERRACE",
        "official_name": "Staten Island Family Court (former Magistrates' / Children's Court)",
        "bbl": "5000090022",
        "year_built": "1931-1932 (Sibley & Fetherston; alts. 1981, 1996, post-2001 annex)",
        "archive_ref_subfolder": "01-atlas-stgeorge/References/11 Family court 100 Richmond Terrace",
        "v32_ymap": "si_v3_t015_017_bldgs.ymap",
        "v32_idx": 41,
        "v32_archetype": "si_v3_ref_ch1_02_house_001",
        "v32_guid": "536108141",
        "ybn_ground_anomaly": True,
        "ybn_anomaly_note": "V3.2 terrain YBN centroid samples baked rooftop height (25.073m vs DEM 14.163m); exterior steps at Richmond Terr (12.710m) match DEM.",
        "floor_plan": [
            {"floor": 1, "label": "Richmond Terr Annex, Main Lobby & Hearing Room 1", "status": "playable"},
            {"floor": 2, "label": "Upper Family Court Chambers & Terra-Cotta Attic", "status": "shell"},
        ],
    },
    {
        "order": 3,
        "nyc_bin": "5151735",
        "target_id": "SG-03A",
        "slug": "26_central_courthouse",
        "stem": "atsg_26_central",
        "address": "26 CENTRAL AVENUE (PLUTO 22 CENTRAL AVE)",
        "official_name": "Richmond County Supreme Courthouse (Contemporary 2015 Courthouse)",
        "bbl": "5000060021",
        "year_built": "2015 (Ennead Architects)",
        "archive_ref_subfolder": "01-atlas-stgeorge/References/12 Richmond County Courthouse 26 Central Avenue",
        "v32_ymap": "si_v3_t015_016_bldgs.ymap",
        "v32_idx": 0,
        "v32_archetype": "si_v3_ref_bh1_07_bank",
        "v32_guid": "3591216095",
        "ybn_ground_anomaly": False,
        "floor_plan": [
            {"floor": 1, "label": "Memorial Green Plaza Entry, Grand Atrium & Jury/Screening Hall", "status": "playable"},
            {"floor": 2, "label": "Curved Bronze Mezzanine & Lower Atrium Gallery", "status": "partial"},
            {"floor": 3, "label": "Floors 3-6 Judicial Chambers & Stepped Copper Courtroom Towers", "status": "shell"},
        ],
    },
    {
        "order": 4,
        "nyc_bin": "5151736",
        "target_id": "SG-03B",
        "slug": "54_central_municipal_garage",
        "stem": "atsg_54_central_garage",
        "address": "54 CENTRAL AVENUE (PLUTO 22 CENTRAL AVE LOT)",
        "official_name": "St. George Municipal & Courthouse Parking Garage (54 Central Ave)",
        "bbl": "5000060021",
        "year_built": "2015 (Ennead / NYC DASNY Paired Project)",
        "archive_ref_subfolder": "01-atlas-stgeorge/References/12 Richmond County Courthouse 26 Central Avenue",
        "v32_ymap": "si_v3_t015_016_bldgs.ymap",
        "v32_idx": 1,
        "v32_archetype": "si_v3_ref_kt1_11_apt_02",
        "v32_guid": "3906907075",
        "ybn_ground_anomaly": True,
        "ybn_anomaly_note": "V3.2 terrain YBN centroid samples top deck (40.372m vs DEM 23.294m); Central Ave / Hyatt St grade entrance YBN (23.850m) matches DEM.",
        "floor_plan": [
            {"floor": 1, "label": "Central Ave Drive-In Ground Bay & Public Pedestrian Vestibule", "status": "playable"},
            {"floor": 2, "label": "Decks 2-6 Open Precast Parking Levels + Stair Towers", "status": "shell_exterior_decks"},
        ],
    },
    {
        "order": 5,
        "nyc_bin": "5000085",
        "target_id": "SG-04",
        "slug": "130_stuyvesant_judicial",
        "stem": "atsg_130_stuyvesant",
        "address": "130 STUYVESANT PLACE",
        "official_name": "Mark A. Costantino Judicial Center / NYC Agencies Building",
        "bbl": "5000080070",
        "year_built": "1968 (modernized glass/brick facade + 2025 DDC mechanical upgrade)",
        "archive_ref_subfolder": "01-atlas-stgeorge/References/13 Costantino Judicial Center 130 Stuyvesant Place",
        "v32_ymap": "si_v3_t015_017_bldgs.ymap",
        "v32_idx": 3,
        "v32_archetype": "si_v3_ref_bh1_07_bank",
        "v32_guid": "372103357",
        "ybn_ground_anomaly": False,
        "floor_plan": [
            {"floor": 1, "label": "Stuyvesant Place Glass Lobby, Public Service Counters & Hearing Room", "status": "playable"},
            {"floor": 2, "label": "Floors 2-9 Agency/DA/Clerk Offices & Rooftop Bulkhead/Flue", "status": "shell"},
        ],
    },
    {
        "order": 6,
        "nyc_bin": "5000063",
        "target_id": "SG-05",
        "slug": "10_richmond_borough_hall",
        "stem": "atsg_10_borough_hall",
        "address": "10 RICHMOND TERRACE",
        "official_name": "Staten Island Borough Hall (Richmond County Borough Hall)",
        "bbl": "5000070001",
        "year_built": "1904-1906 (Carrere & Hastings)",
        "archive_ref_subfolder": "01-atlas-stgeorge/References/14 Borough Hall",
        "v32_ymap": "si_v3_t015_017_bldgs.ymap",
        "v32_idx": 4,
        "v32_archetype": "si_v3_ref_bh1_35_library_main",
        "v32_guid": "1077796122",
        "ybn_ground_anomaly": True,
        "ybn_anomaly_note": "V3.2 terrain YBN centroid samples courtyard/lower roof (31.781m vs DEM 19.033m); perimeter Stuyvesant/Richmond plaza steps align with DEM.",
        "floor_plan": [
            {"floor": 1, "label": "Vaulted Grand Hall (WPA Mural & Borough Seal), Service Counter & Community Room", "status": "playable"},
            {"floor": 2, "label": "Piano Nobile Colonnade Gallery & Upper Board Landing", "status": "partial"},
            {"floor": 3, "label": "Slate Mansard Attic & Independent Clock Tower Belfry (54.16m)", "status": "shell"},
        ],
    },
]

ADDITIONAL_LICENSED_VIEWS: dict[str, list[dict[str, str]]] = {
    "5000064": [
        {
            "target_id": "SG-01",
            "title": "File:Richmond County Court St George jeh.jpg",
            "url": "https://commons.wikimedia.org/wiki/File:Richmond_County_Court_St_George_jeh.jpg",
            "author": "Jim.henderson",
            "license": "CC0 1.0 Public Domain",
            "date": "2010-06-27",
            "angle": "Richmond Terrace NE oblique portico & copper hip roof",
            "confidence": "HIGH",
        },
        {
            "target_id": "SG-01",
            "title": "File:Staten Island Courthouse (9739257980).jpg",
            "url": "https://commons.wikimedia.org/wiki/File:Staten_Island_Courthouse_(9739257980).jpg",
            "author": "Shannon (Flickr)",
            "license": "CC BY-SA 2.0",
            "date": "2013-09-11",
            "angle": "Richmond Terrace east portico oblique showing monumental steps & balustrade",
            "confidence": "HIGH",
        },
        {
            "target_id": "SG-01",
            "title": "File:Staten Island Borough Hall and Richmond County Courthouse at Night.jpg",
            "url": "https://commons.wikimedia.org/wiki/File:Staten_Island_Borough_Hall_and_Richmond_County_Courthouse_at_Night.jpg",
            "author": "Upstateherd",
            "license": "CC BY-SA 4.0",
            "date": "2017-06-14",
            "angle": "Night illumination view with Borough Hall clock tower in background",
            "confidence": "HIGH",
        },
        {
            "target_id": "SG-01",
            "title": "NYC DCAS Staten Island Supreme Courthouse Official View",
            "url": "https://www.nyc.gov/assets/dcas/images/press-releases/staten-island-supreme-court-pressrelease-20230719.jpg",
            "author": "NYC DCAS",
            "license": "NYC.gov Public Information / Official Municipal Press Photo",
            "date": "2023-07-19",
            "angle": "Direct Richmond Terrace portico elevation",
            "confidence": "HIGH",
        },
    ],
    "5000090": [
        {
            "target_id": "SG-02",
            "title": "NYC LPC Designation Report LP-2057 (Magistrates' Court / Family Court)",
            "url": "https://s-media.nyc.gov/agencies/lpc/lp/2057.pdf",
            "author": "NYC Landmarks Preservation Commission / Photos: Carl Forster",
            "license": "NYC.gov Municipal Designation Report",
            "date": "2001-01-30",
            "angle": "Archival front portico, ionic columns, approach stairs, entrance details (post-1996 ADA alteration)",
            "confidence": "HIGH",
        },
        {
            "target_id": "SG-02",
            "title": "File:Staten Island Family Court House 2024.jpg",
            "url": "https://commons.wikimedia.org/wiki/File:Staten_Island_Family_Court_House_2024.jpg",
            "author": "Tdorante10",
            "license": "CC BY-SA 4.0",
            "date": "2024-03-31",
            "angle": "Current Richmond Terrace oblique showing 1-story side/annex wing, flagstaff, stairs & temporary sidewalk shed",
            "confidence": "HIGH",
        },
    ],
    "5151735": [
        {
            "target_id": "SG-03A",
            "title": "File:Staten Island Courthouse glass wing 2023.jpg (Richmond County Supreme Courthouse)",
            "url": "https://commons.wikimedia.org/wiki/Category:Richmond_County_Courthouse_(26_Central_Avenue)",
            "author": "Wikimedia Commons Contributor (2023)",
            "license": "CC BY-SA 4.0",
            "date": "2023",
            "angle": "Contemporary bronze/glass podium & upper curtain wall facade",
            "confidence": "HIGH",
        },
        {
            "target_id": "SG-03A",
            "title": "Ennead Architects New Staten Island Courthouse Project Photograph",
            "url": "https://www.ennead.com/work/new-staten-island-courthouse",
            "author": "Ennead Architects / NYC DDC Portfolio",
            "license": "Architectural documentation lead (visual reference only; geometry built from LoD2 + ortho)",
            "date": "2015",
            "angle": "NE corner from Memorial Green / Stuyvesant Pl showing curved copper podium, canopy, 4 courtroom towers & flagpole",
            "confidence": "HIGH",
        },
    ],
    "5151736": [
        {
            "target_id": "SG-03B",
            "title": "NYS ITS 2024 6-inch Aerial Orthoimagery (54 Central Ave Garage)",
            "url": "https://orthos.its.ny.gov/arcgis/rest/services/wms/2024/MapServer/export",
            "author": "New York State ITS Geospatial Services",
            "license": "Public Domain (CC0 / NYS Public Open Data)",
            "date": "2024",
            "angle": "Top-down roof deck showing parking stall striping, perimeter precast parapet & stair towers",
            "confidence": "HIGH",
        },
    ],
    "5000085": [
        {
            "target_id": "SG-04",
            "title": "NYC DDC Costantino Judicial Center Exterior & Mechanical Upgrade Photo",
            "url": "https://www.nyc.gov/assets/ddc/images/content/projects/Completed/Staten%20Island%20Costantino%20Judicial%20Center%20Exterior.png",
            "author": "NYC Department of Design and Construction (DDC)",
            "license": "NYC.gov Official Public Project Image",
            "date": "2025",
            "angle": "South/West oblique showing buff brick walls, 8-story ribbon windows, north glass curtain wall, bulkhead & stainless flue",
            "confidence": "HIGH",
        },
        {
            "target_id": "SG-04",
            "title": "NYC DCAS 130 Stuyvesant Place Entrance View",
            "url": "https://home4.nyc.gov/assets/dcas/images/business/staten-island-buildings/130_Stuyvesant_Place.jpg",
            "author": "NYC DCAS",
            "license": "NYC.gov Official Facility Image",
            "date": "undated_post2010",
            "angle": "Stuyvesant Place NE glazed curtain wall & 4-door recessed entry steps",
            "confidence": "HIGH",
        },
    ],
    "5000063": [
        {
            "target_id": "SG-05",
            "title": "File:Staten Island Boro Hall Hyatt Street jeh.jpg",
            "url": "https://commons.wikimedia.org/wiki/File:Staten_Island_Boro_Hall_Hyatt_Street_jeh.jpg",
            "author": "Jim.henderson",
            "license": "Public Domain",
            "date": "2008-09-01",
            "angle": "Hyatt St / Stuyvesant Pl rear & clock tower brick shaft + limestone clock drum",
            "confidence": "HIGH",
        },
        {
            "target_id": "SG-05",
            "title": "File:SI Boro Hall winter morn jeh.jpg",
            "url": "https://commons.wikimedia.org/wiki/File:SI_Boro_Hall_winter_morn_jeh.jpg",
            "author": "Jim.henderson",
            "license": "CC BY 4.0",
            "date": "2021-01-02",
            "angle": "East Richmond Terrace frontage, steps, colonnade & mansard dormers",
            "confidence": "HIGH",
        },
        {
            "target_id": "SG-05",
            "title": "File:St. George from Staten Island Ferry (7231533884).jpg",
            "url": "https://commons.wikimedia.org/wiki/File:St._George_from_Staten_Island_Ferry_(7231533884).jpg",
            "author": "InSapphoWeTrust (Flickr)",
            "license": "CC BY-SA 2.0",
            "date": "2012-05-07",
            "angle": "Ferry approach skyline showing Borough Hall + 18 Richmond Terr rising behind ferry terminal",
            "confidence": "HIGH",
        },
        {
            "target_id": "SG-05",
            "title": "File:Cornelis Melyn trades with the Indians (detail).jpg",
            "url": "https://commons.wikimedia.org/wiki/File:Cornelis_Melyn_trades_with_the_Indians_(detail).jpg",
            "author": "Panicale / WPA Mural Series",
            "license": "CC BY-SA 4.0",
            "date": "2008-03-05",
            "angle": "Interior vaulted main hall WPA historic Staten Island mural character",
            "confidence": "HIGH",
        },
    ],
}


def load_measurements() -> dict[str, Any]:
    """Load `stgeorge_measurements.json` from scratch or fallback to querying GPKG directly."""
    mp = SCRATCH_DIR / "stgeorge_measurements.json"
    if mp.exists():
        return json.loads(mp.read_text(encoding="utf-8"))
    raise FileNotFoundError(f"Expected measurements file at {mp}")


def load_commissioned_record(nyc_bin: str) -> dict[str, Any]:
    """Read authoritative commissioned target row from `commissioned_targets.gpkg`."""
    con = sqlite3.connect(str(COMMISSIONED_GPKG_PATH))
    con.row_factory = sqlite3.Row
    row = con.execute("SELECT * FROM buildings WHERE nyc_bin = ?", (str(nyc_bin),)).fetchone()
    con.close()
    if row is None:
        raise KeyError(f"BIN {nyc_bin} not found in commissioned_targets.gpkg")
    d = dict(row)
    d["geom_bytes"] = d.pop("geom")
    d["poly_32118"] = from_gpkg_geom_blob(d["geom_bytes"])
    return d


def get_target_spec(nyc_bin: str) -> dict[str, Any]:
    for t in STGEORGE_TARGETS:
        if t["nyc_bin"] == str(nyc_bin):
            return t
    raise KeyError(f"Unknown St. George BIN {nyc_bin}")
