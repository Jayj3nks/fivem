"""Generate Integration Fragment (`fragments/atlas-curtis/`) and Enrich Provenance Reference Manifest."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from atlas_foundation import REPO_ROOT
from atlas_foundation.integrate import integrate_fragments, write_worktree_fragment
from scripts.atlas_curtis.campus_spec import V32_REPLACED_PLACEHOLDERS

RESOURCE_DIR = REPO_ROOT / "resources" / "[atlas]" / "atlas_curtis"
REF_MANIFEST_PATH = (
    REPO_ROOT / "references" / "atlas-curtis" / "BIN_5106483_curtis_high_school_campus" / "reference_manifest.json"
)


def write_curtis_integration_fragment(meta: dict[str, Any]) -> dict[str, Any]:
    """Export `fragments/atlas-curtis/fragment.json` + `resources.cfg` with reversible V3.2 placeholder replacement record."""
    archetypes = sorted(
        list(meta["hd_archetypes"]) + ["atcu_campus_lod1", "atcu_campus_slod1", "atcu_curtis_int_shell", "atcu_curtis_mlo"]
    )
    resources = [
        {
            "resource_name": "atlas_curtis",
            "resource_path": "resources/[atlas]/atlas_curtis",
            "enabled": True,
            "bins": ["5106483", "5165063", "5166146"],
            "bbls": ["5000220001"],
            "archetypes": archetypes,
            "handoff_owner": "atlas-curtis",
            "v32_placeholder_exclusions": V32_REPLACED_PLACEHOLDERS,
            "notes": (
                "Replaces V3.2 procedural placeholders GUID 1632207188 (BIN 5106483), "
                "4038302472 (BIN 5165063), and 109145892 (BIN 5166146) in si_clean_north_shore/stream/si_v3_t014_017_bldgs.ymap "
                "via reversible atlas-integration exclusion only; shared V3.2 files untouched."
            ),
        }
    ]
    frag_path = write_worktree_fragment(
        worktree_id="atlas-curtis",
        branch="atlas-curtis",
        asset_prefix="atcu_",
        resources=resources,
        replaced_bins=["5106483", "5165063", "5166146"],
    )
    # Persist explicit reversible replacement section inside fragment.json
    frag_data = json.loads(frag_path.read_text(encoding="utf-8"))
    frag_data["reversible_placeholder_replacement_record"] = V32_REPLACED_PLACEHOLDERS
    frag_data["requested_shared_changes"] = [
        {
            "target": "COORDINATE_SYSTEM.md / config/atlas/commissioned_targets.gpkg",
            "request": (
                "Document that BBL 5000220001 campus encompasses BINs 5106483, 5165063, and 5166146 "
                "(BIN 5000336 referenced as an example in COORDINATE_SYSTEM.md is an adjacent private dwelling across Hamilton Ave), "
                "and note the 11.8m hillslope span for Check 03/04 terrain evaluation."
            ),
        },
        {
            "target": "atlas-environment (St. Marks Pl / Hamilton Ave street corridor)",
            "request": "Coordinate final sidewalk/curb seam along sidewalk polygon 76 (1.30m2 NYC OTI footprint corner overlap) during atlas-integration.",
        },
    ]
    frag_path.write_text(json.dumps(frag_data, indent=2), encoding="utf-8")
    return integrate_fragments()


def enrich_reference_manifest() -> None:
    """Enrich `reference_manifest.json` cleanly separating historical vs current sources & missing angles."""
    data = json.loads(REF_MANIFEST_PATH.read_text(encoding="utf-8"))
    data["temporal_separation"] = {
        "historical_archive_sources": [
            {
                "id": "SRC-HIST-01",
                "title": "NYC Landmarks Preservation Commission Designation Report LP-1214: Curtis High School",
                "author": "NYC Landmarks Preservation Commission",
                "date": "1982-10-12",
                "url": "https://s-media.nyc.gov/agencies/lpc/lp/1214.pdf",
                "license": "NYC Public Document (Public Record)",
                "wings_documented": ["W1_1904", "W2_1922", "W3_1925", "W4_1937_pool", "W5_1937_ngym", "W6_1961"],
                "confidence": "HIGH",
            },
            {
                "id": "SRC-HIST-02",
                "title": "Curtis High School, Staten Island NY (Pre-1922 Original 1904 Core Postcard)",
                "author": "NYPL Irma and Paul Milstein Division of United States History",
                "date": "1904-1921",
                "url": "https://digitalcollections.nypl.org/items/510d47e1-c11a-a3d9-e040-e00a18064a99",
                "license": "NYPL Public Domain",
                "wings_documented": ["W1_1904"],
                "confidence": "HIGH",
            },
            {
                "id": "SRC-HIST-03",
                "title": "Curtis High School showing 1922 South & 1925 Auditorium additions",
                "author": "NYPL Irma and Paul Milstein Division",
                "date": "1926-1936",
                "url": "https://digitalcollections.nypl.org/items/510d47e2-51e7-a3d9-e040-e00a18064a99",
                "license": "NYPL Public Domain",
                "wings_documented": ["W1_1904", "W2_1922", "W3_1925"],
                "confidence": "HIGH",
            },
        ],
        "current_era_sources": [
            {
                "id": "SRC-CURR-01",
                "title": "Curtis High School East & North Facade (Wikimedia Commons jeh)",
                "author": "Jim.henderson (Wikimedia Commons)",
                "date": "2008-09-01",
                "url": "https://commons.wikimedia.org/wiki/File:Curtis_High_Sch_SI_jeh.JPG",
                "license": "CC0 / Public Domain",
                "wings_documented": ["W1_1904", "W3_1925"],
                "confidence": "HIGH",
            },
            {
                "id": "SRC-CURR-02",
                "title": "NYS ITS 2024 6-inch Aerial Orthoimagery (Staten Island)",
                "author": "NYS ITS Geospatial Services",
                "date": "2024",
                "url": "https://orthos.its.ny.gov/arcgis/rest/services/wms/2024/MapServer",
                "license": "Public Domain (NYS GIS)",
                "wings_documented": ["W1_1904", "W2_1922", "W3_1925", "W4_1937_pool", "W5_1937_ngym", "W6_1961", "W7_2017", "B2_5165063", "B3_5166146", "Field_Track"],
                "confidence": "HIGH",
            },
            {
                "id": "SRC-CURR-03",
                "title": "NYC 3D Building Model (LoD2) + NYC OTI Planimetrics + 1m LiDAR DEM + MapPLUTO BBL 5000220001",
                "author": "NYC Office of Technology and Innovation (OTI) / DCP",
                "date": "2014-2024",
                "url": "https://data.cityofnewyork.us/d/jh45-qr5r",
                "license": "NYC Open Data (Open License)",
                "wings_documented": ["All 3 BINs + 31 LoD2 Roof Surfaces"],
                "confidence": "HIGH",
            },
            {
                "id": "SRC-CURR-04",
                "title": "Archive Reference Leads 01.jpg - 06.jpg (East Plaza, 2017 STV Annex, 1925 Aud, Warriors Field)",
                "author": "See individual source_url entries in archive_references_readonly_links",
                "date": "2011-2023",
                "url": "See archive_references_readonly_links",
                "license": "Visual inspection lead ONLY (copyright retained by owners; zero bytes redistributed)",
                "wings_documented": ["W1_1904", "W3_1925", "W4_1937_pool", "W7_2017", "B2_5165063", "Field_Track"],
                "confidence": "HIGH",
            },
        ],
    }
    data["viewpoint_coverage"] = {
        "elevation_front": "COVERED (SRC-CURR-01 Wikimedia 2008, SRC-HIST-02/03 NYPL, Leads 01.jpg/02.jpg)",
        "elevation_north_st_marks": "COVERED (SRC-CURR-01 Wikimedia 2008, Lead 03.jpg 2017 STV Annex, Lead 04.jpg 1925 Aud)",
        "elevation_west_field": "COVERED (Lead 05.jpg, Lead 06.jpg, NYS 2024 Ortho, NYC LoD2)",
        "elevation_south_hamilton": "PARTIAL (Lead 01.jpg oblique, NYPL 105031, NYC LoD2 R01-R10, NYS 2024 Ortho; street-level eye view missing)",
        "roof": "COVERED (NYS 2024 6-in Ortho + 31 LoD2 Roof Surfaces)",
        "interior_layout": "FICTIONALIZED_CIVIC (Original school interior rooms kept anonymized per policy; public Collegiate Gothic scale & LP-1214 proportions used)",
    }
    data["missing_viewpoints"] = [
        "direct_street_level_photo_south_hamilton_1961_facade",
        "inner_courtyard_elevations_between_1904_and_1937_pool",
        "exact_historical_blueprints_and_room_assignments (explicitly omitted per privacy/non-reconstruction policy)",
    ]
    REF_MANIFEST_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


def main() -> None:
    meta = json.loads((RESOURCE_DIR / "build_metadata.json").read_text(encoding="utf-8"))
    manifest = write_curtis_integration_fragment(meta)
    enrich_reference_manifest()
    print(f"[Curtis Finalize] Integration valid={manifest['valid']}, conflicts={manifest['conflict_count']}, active_bins={manifest['active_bin_count']}")


if __name__ == "__main__":
    main()
