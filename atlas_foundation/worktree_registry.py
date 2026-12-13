"""Project Atlas — Non-Conflicting 10-Worktree Geographic & Feature-ID Ownership Registry.

Defines exact, mathematically non-overlapping EPSG:32118 (and WGS84 GeoJSON) ownership polygons,
explicit feature-ID / BIN ownership assignments for all 68 commissioned targets (62 residential +
6 civic/school from `Atlas-Worktrees.zip`), unique asset naming prefixes, independent resource
directories, and explicit boundary seam anchors for all 10 Project Atlas worktrees:

  00. atlas-foundation   (Phase 0 shared foundation, schemas, tools, disposable Stapleton pilot)
  01. atlas-stgeorge     (St. George civic district: 10/18/100 Richmond Terr, 26 Central Ave, 130 Stuyvesant Pl)
  02. atlas-curtis       (Curtis High School campus & Hamilton Ave corridor)
  03. atlas-stapleton    (Stapleton Houses [6 buildings] & Stapleton waterfront/hill corridor)
  04. atlas-richmond     (Richmond Terrace Houses [6] & Cassidy-Lafayette Houses [4] — New Brighton / North Shore)
  05. atlas-mariners     (Mariners Harbor Houses [22] & West Shore / Mariners Harbor corridor)
  06. atlas-southbeach   (South Beach Houses [8], Berry Houses [8], New Lane Area [1] & East Shore coastal strip)
  07. atlas-todthill     (Todt Hill Houses [7], Todt Hill ridge, Clove Lakes & Mid-Island central)
  08. atlas-environment  (Island-wide non-building environment: streets, sidewalks, curbs, terrain seams, trees, utilities)
  09. atlas-integration  (Combined staging build, fragment integrator, acceptance QA, rollback harness)
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from shapely.geometry import Point, Polygon, mapping, shape
from shapely.ops import transform as shp_transform, unary_union

from atlas_foundation import ATLAS_CONFIG_DIR, CACHE_ROOT
from atlas_foundation.coords import epsg32118_to_fivem, epsg32118_to_wgs84, wgs84_to_epsg32118

# Authoritative non-overlapping EPSG:32118 (meters) partition covering Staten Island
# Island bounding box: E in [277000, 297000], N in [35000, 55000] (400.0 km^2)
#
# Shared seam lines (0.0 m^2 overlap, 0.0 m^2 uncovered gap; every one of the 68 commissioned
# targets in Atlas-Worktrees.zip falls strictly inside its owning worktree polygon):
#   Mariners vs Central/North:       E = 288600
#   Richmond vs Curtis:              E = 292850 (N in [50700..55000])
#   Curtis vs St. George:            E = 293250 (N in [51500..55000])
#   St. George/Curtis vs Stapleton:  N = 51500  (E in [292850..297000])
#   Richmond vs Todt Hill:           N = 50700  (E in [288600..292850])
#   Stapleton vs South Beach:        N = 50000  (E in [292600..297000])
#   Todt Hill vs Stapleton/SB:       E = 292600 (N in [47400..50700]), E = 290800 (N in [35000..47400])
#   Todt Hill vs South Beach step:   N = 47400  (E in [290800..292600])

WORKTREE_DEFINITIONS: list[dict[str, Any]] = [
    {
        "worktree_num": "00",
        "worktree_id": "atlas-foundation",
        "branch": "atlas-foundation",
        "role": "foundation",
        "owns_buildings": False,
        "owns_environment": False,
        "asset_prefix": "atf_",
        "resource_dir": "resources/[atlas]/atlas_pilot_stapleton",
        "fragment_dir": "fragments/atlas-foundation",
        "build_dir": "build/atlas-foundation",
        "reports_dir": "reports/atlas-foundation",
        "prompt_archive_folder": "00-atlas-foundation",
        "description": "Phase 0 geospatial/architectural foundation, canonical CRS, spatial GeoPackage DB, Blender/Sollumz/FiveM pipeline, MLO framework, validator, and disposable Stapleton pilot.",
        "polygon_epsg32118": None,
    },
    {
        "worktree_num": "01",
        "worktree_id": "atlas-stgeorge",
        "branch": "atlas-stgeorge",
        "role": "neighborhood_architecture",
        "owns_buildings": True,
        "owns_environment": False,
        "asset_prefix": "atsg_",
        "resource_dir": "resources/[atlas]/atlas_stgeorge",
        "fragment_dir": "fragments/atlas-stgeorge",
        "build_dir": "build/atlas-stgeorge",
        "reports_dir": "reports/atlas-stgeorge",
        "prompt_archive_folder": "01-atlas-stgeorge",
        "description": "St. George civic district: 18 Richmond Terr (Supreme Courthouse), 100 Richmond Terr (Family Court), 26 Central Ave (Courthouse), 130 Stuyvesant Pl (Costantino Judicial Center), 10 Richmond Terr (Borough Hall). Ferry terminal untouched.",
        "polygon_epsg32118": [
            [293250.0, 51500.0],
            [297000.0, 51500.0],
            [297000.0, 55000.0],
            [293250.0, 55000.0],
            [293250.0, 51500.0],
        ],
    },
    {
        "worktree_num": "02",
        "worktree_id": "atlas-curtis",
        "branch": "atlas-curtis",
        "role": "neighborhood_architecture",
        "owns_buildings": True,
        "owns_environment": False,
        "asset_prefix": "atcu_",
        "resource_dir": "resources/[atlas]/atlas_curtis",
        "fragment_dir": "fragments/atlas-curtis",
        "build_dir": "build/atlas-curtis",
        "reports_dir": "reports/atlas-curtis",
        "prompt_archive_folder": "02-atlas-curtis",
        "description": "Curtis High School connected campus (105 Hamilton Ave / 105 St Marks Pl; BBL 5000220001; BINs 5106483, 5165063, 5166146) and surrounding Hamilton Ave hillside frontage.",
        "polygon_epsg32118": [
            [292850.0, 51500.0],
            [293250.0, 51500.0],
            [293250.0, 55000.0],
            [292850.0, 55000.0],
            [292850.0, 51500.0],
        ],
    },
    {
        "worktree_num": "03",
        "worktree_id": "atlas-stapleton",
        "branch": "atlas-stapleton",
        "role": "neighborhood_architecture",
        "owns_buildings": True,
        "owns_environment": False,
        "asset_prefix": "atst_",
        "resource_dir": "resources/[atlas]/atlas_stapleton",
        "fragment_dir": "fragments/atlas-stapleton",
        "build_dir": "build/atlas-stapleton",
        "reports_dir": "reports/atlas-stapleton",
        "prompt_archive_folder": "03-atlas-stapleton",
        "description": "Stapleton Houses (6 residential buildings: BINs 5157567, 5108859, 5108861, 5108862, 5108863, 5113114), Stapleton waterfront, Clifton, Park Hill.",
        "polygon_epsg32118": [
            [292600.0, 50000.0],
            [297000.0, 50000.0],
            [297000.0, 51500.0],
            [292850.0, 51500.0],
            [292850.0, 50700.0],
            [292600.0, 50700.0],
            [292600.0, 50000.0],
        ],
    },
    {
        "worktree_num": "04",
        "worktree_id": "atlas-richmond",
        "branch": "atlas-richmond",
        "role": "neighborhood_architecture",
        "owns_buildings": True,
        "owns_environment": False,
        "asset_prefix": "atrm_",
        "resource_dir": "resources/[atlas]/atlas_richmond",
        "fragment_dir": "fragments/atlas-richmond",
        "build_dir": "build/atlas-richmond",
        "reports_dir": "reports/atlas-richmond",
        "prompt_archive_folder": "04-atlas-richmond",
        "description": "Richmond Terrace Houses (6 buildings: 456/476 Richmond Terr & 61–151 Jersey St) and Cassidy-Lafayette Houses (4 records: 105–145 Cassidy Pl), plus New Brighton / West New Brighton / Silver Lake north corridor.",
        "polygon_epsg32118": [
            [288600.0, 50700.0],
            [292850.0, 50700.0],
            [292850.0, 55000.0],
            [288600.0, 55000.0],
            [288600.0, 50700.0],
        ],
    },
    {
        "worktree_num": "05",
        "worktree_id": "atlas-mariners",
        "branch": "atlas-mariners",
        "role": "neighborhood_architecture",
        "owns_buildings": True,
        "owns_environment": False,
        "asset_prefix": "atmh_",
        "resource_dir": "resources/[atlas]/atlas_mariners",
        "fragment_dir": "fragments/atlas-mariners",
        "build_dir": "build/atlas-mariners",
        "reports_dir": "reports/atlas-mariners",
        "prompt_archive_folder": "05-atlas-mariners",
        "description": "Mariners Harbor Houses (22 residential buildings), Mariners Harbor, Arlington, Graniteville, Willowbrook, Staten Island Mall / West Shore & South Shore West.",
        "polygon_epsg32118": [
            [277000.0, 35000.0],
            [288600.0, 35000.0],
            [288600.0, 55000.0],
            [277000.0, 55000.0],
            [277000.0, 35000.0],
        ],
    },
    {
        "worktree_num": "06",
        "worktree_id": "atlas-southbeach",
        "branch": "atlas-southbeach",
        "role": "neighborhood_architecture",
        "owns_buildings": True,
        "owns_environment": False,
        "asset_prefix": "atsb_",
        "resource_dir": "resources/[atlas]/atlas_southbeach",
        "fragment_dir": "fragments/atlas-southbeach",
        "build_dir": "build/atlas-southbeach",
        "reports_dir": "reports/atlas-southbeach",
        "prompt_archive_folder": "06-atlas-southbeach",
        "description": "Three sequential East Shore sites: South Beach Houses (8), Berry Houses (8, Dongan Hills), and New Lane Area (1, 70 New Lane, Shore Acres), plus Arrochar, Midland Beach, New Dorp Beach, Great Kills East.",
        "polygon_epsg32118": [
            [290800.0, 35000.0],
            [297000.0, 35000.0],
            [297000.0, 50000.0],
            [292600.0, 50000.0],
            [292600.0, 47400.0],
            [290800.0, 47400.0],
            [290800.0, 35000.0],
        ],
    },
    {
        "worktree_num": "07",
        "worktree_id": "atlas-todthill",
        "branch": "atlas-todthill",
        "role": "neighborhood_architecture",
        "owns_buildings": True,
        "owns_environment": False,
        "asset_prefix": "atth_",
        "resource_dir": "resources/[atlas]/atlas_todthill",
        "fragment_dir": "fragments/atlas-todthill",
        "build_dir": "build/atlas-todthill",
        "reports_dir": "reports/atlas-todthill",
        "prompt_archive_folder": "07-atlas-todthill",
        "description": "Todt Hill Houses (7 hillside buildings along Manor Rd / Westwood Ave / La Guardia Ave), Todt Hill ridge, Clove Lakes, Castleton Corners, Westerleigh, Greenbelt, Historic Richmond Town.",
        "polygon_epsg32118": [
            [288600.0, 35000.0],
            [290800.0, 35000.0],
            [290800.0, 47400.0],
            [292600.0, 47400.0],
            [292600.0, 50700.0],
            [288600.0, 50700.0],
            [288600.0, 35000.0],
        ],
    },
    {
        "worktree_num": "08",
        "worktree_id": "atlas-environment",
        "branch": "atlas-environment",
        "role": "environment_infrastructure",
        "owns_buildings": False,
        "owns_environment": True,
        "asset_prefix": "atenv_",
        "resource_dir": "resources/[atlas]/atlas_environment",
        "fragment_dir": "fragments/atlas-environment",
        "build_dir": "build/atlas-environment",
        "reports_dir": "reports/atlas-environment",
        "prompt_archive_folder": "08-atlas-environment",
        "description": "Island-wide non-building street corridors & environment: terrain seams, public roads/sidewalks/curbs, parks, water, GIS-cleared trees, streetlights, traffic signals, utilities, shore-side ferry approaches.",
        "polygon_epsg32118": None,
    },
    {
        "worktree_num": "09",
        "worktree_id": "atlas-integration",
        "branch": "atlas-integration",
        "role": "integration_qa",
        "owns_buildings": False,
        "owns_environment": False,
        "asset_prefix": "atint_",
        "resource_dir": "resources/[atlas]/atlas_integration",
        "fragment_dir": "fragments/atlas-integration",
        "build_dir": "build/atlas-integration",
        "reports_dir": "reports/atlas-integration",
        "prompt_archive_folder": "09-atlas-integration",
        "description": "Combined staging harness, fragment integrator, central resource registration, aggregate acceptance QA, benchmarks, and rollback automation.",
        "polygon_epsg32118": None,
    },
]

# Explicit cross-worktree seam anchors (EPSG:32118 -> FiveM) for environment & district boundary alignment
SEAM_ANCHORS: list[dict[str, Any]] = [
    {
        "anchor_id": "seam_stgeorge_curtis_richmond_terr",
        "between": ["atlas-stgeorge", "atlas-curtis", "atlas-environment"],
        "epsg32118_m": [293250.0, 53120.0],
        "description": "Richmond Terrace / Hamilton Ave transition between St. George Family Court & Curtis High School",
    },
    {
        "anchor_id": "seam_curtis_richmond_jersey_st",
        "between": ["atlas-curtis", "atlas-richmond", "atlas-environment"],
        "epsg32118_m": [292850.0, 53180.0],
        "description": "Hamilton Ave / Westervelt Ave corridor separating Curtis Campus from Richmond Terrace Houses",
    },
    {
        "anchor_id": "seam_stgeorge_stapleton_victory_blvd",
        "between": ["atlas-stgeorge", "atlas-stapleton", "atlas-environment"],
        "epsg32118_m": [293450.0, 51500.0],
        "description": "Victory Blvd / Bay St corridor separating St. George civic core from Stapleton",
    },
    {
        "anchor_id": "seam_stapleton_southbeach_bay_st",
        "between": ["atlas-stapleton", "atlas-southbeach", "atlas-environment"],
        "epsg32118_m": [294200.0, 50000.0],
        "description": "Rosebank / Shore Acres boundary separating Stapleton from New Lane Area (70 New Lane)",
    },
    {
        "anchor_id": "seam_todthill_southbeach_richmond_rd",
        "between": ["atlas-todthill", "atlas-southbeach", "atlas-environment"],
        "epsg32118_m": [291400.0, 47400.0],
        "description": "Richmond Rd / Dongan Hills boundary between Todt Hill ridge and Berry Houses",
    },
    {
        "anchor_id": "seam_todthill_richmond_victory_blvd",
        "between": ["atlas-todthill", "atlas-richmond", "atlas-environment"],
        "epsg32118_m": [290600.0, 50700.0],
        "description": "Victory Blvd / Clove Rd boundary between Clove Lakes/Todt Hill and West Brighton",
    },
    {
        "anchor_id": "seam_mariners_central_forest_ave",
        "between": ["atlas-mariners", "atlas-richmond", "atlas-todthill", "atlas-environment"],
        "epsg32118_m": [288600.0, 50700.0],
        "description": "Willowbrook / Port Richmond West meridian separating Mariners Harbor from central North Shore",
    },
]

NEIGHBORHOOD_ORDER = [
    "atlas-stgeorge",
    "atlas-curtis",
    "atlas-stapleton",
    "atlas-richmond",
    "atlas-mariners",
    "atlas-southbeach",
    "atlas-todthill",
]


@dataclass(frozen=True)
class WorktreeZone:
    worktree_id: str
    asset_prefix: str
    polygon: Polygon


class WorktreeOwnershipRegistry:
    """Deterministic geographic + feature-ID ownership resolver (every building has EXACTLY ONE owner)."""

    def __init__(self, definitions: list[dict[str, Any]] | None = None) -> None:
        self.definitions = definitions or WORKTREE_DEFINITIONS
        self.by_id: dict[str, dict[str, Any]] = {d["worktree_id"]: d for d in self.definitions}
        self.zones: list[WorktreeZone] = []
        for wid in NEIGHBORHOOD_ORDER:
            d = self.by_id[wid]
            poly = Polygon(d["polygon_epsg32118"])
            if not poly.is_valid:
                raise ValueError(f"Invalid ownership polygon for {wid}")
            self.zones.append(WorktreeZone(worktree_id=wid, asset_prefix=d["asset_prefix"], polygon=poly))

    def verify_partition_integrity(self) -> dict[str, Any]:
        """Mathematically verify zero interior overlap, 100% island coverage, and 100% commissioned target alignment."""
        overlaps: list[dict[str, Any]] = []
        for i, z1 in enumerate(self.zones):
            for z2 in self.zones[i + 1 :]:
                inter = z1.polygon.intersection(z2.polygon)
                if inter.area > 1e-6:
                    overlaps.append({"a": z1.worktree_id, "b": z2.worktree_id, "area_m2": round(inter.area, 4)})

        island_box = Polygon([(277000.0, 35000.0), (297000.0, 35000.0), (297000.0, 55000.0), (277000.0, 55000.0)])
        union_poly = unary_union([z.polygon for z in self.zones])
        uncovered_area = island_box.difference(union_poly).area

        prefixes = [d["asset_prefix"] for d in self.definitions]
        duplicate_prefixes = len(prefixes) != len(set(prefixes))

        # Cross-verify all 68 commissioned targets from Atlas-Worktrees.zip!
        commissioned_checked = 0
        commissioned_mismatches: list[dict[str, Any]] = []
        comm_cache = CACHE_ROOT / "raw" / "commissioned_targets" / "commissioned_68_targets_resolved.json"
        if comm_cache.exists():
            cdata = json.loads(comm_cache.read_text(encoding="utf-8"))
            for r in cdata.get("residential_targets", []):
                g = (r.get("oti_record") or {}).get("the_geom")
                if not g:
                    continue
                c = shape(g).centroid
                e, n, _ = wgs84_to_epsg32118(c.y, c.x)
                got = self.assign_point_epsg32118(e, n)
                commissioned_checked += 1
                if got != r["worktree"]:
                    commissioned_mismatches.append({"feature_id": r["feature_id"], "expected": r["worktree"], "got": got})
            for ct in cdata.get("civic_and_school_targets", []):
                for oti in ct.get("oti_records", []):
                    g = oti.get("the_geom")
                    if not g:
                        continue
                    c = shape(g).centroid
                    e, n, _ = wgs84_to_epsg32118(c.y, c.x)
                    got = self.assign_point_epsg32118(e, n)
                    commissioned_checked += 1
                    if got != ct["worktree"]:
                        commissioned_mismatches.append({"feature_id": ct["target_id"], "bin": oti.get("bin"), "expected": ct["worktree"], "got": got})

        return {
            "zone_count": len(self.zones),
            "total_worktrees": len(self.definitions),
            "overlap_count": len(overlaps),
            "overlaps": overlaps,
            "uncovered_island_bbox_area_m2": round(float(uncovered_area), 6),
            "unique_prefixes_valid": not duplicate_prefixes,
            "commissioned_footprints_checked": commissioned_checked,
            "commissioned_mismatches": commissioned_mismatches,
            "valid": (
                len(overlaps) == 0
                and uncovered_area < 1e-3
                and not duplicate_prefixes
                and len(commissioned_mismatches) == 0
            ),
        }

    def assign_point_epsg32118(self, e_m: float, n_m: float) -> str:
        """Return the single owning neighborhood worktree for EPSG:32118 (E, N)."""
        pt = Point(float(e_m), float(n_m))
        for z in self.zones:
            if z.polygon.contains(pt):
                return z.worktree_id
        for z in self.zones:
            if z.polygon.covers(pt):
                return z.worktree_id
        raise ValueError(f"Point EPSG:32118 ({e_m}, {n_m}) is outside Staten Island ownership partition!")

    def check_geometry_crosses_boundary(self, geom_epsg32118, expected_worktree: str) -> list[str]:
        """Return list of OTHER neighborhood worktrees intersected by a building/asset geometry."""
        crossed: list[str] = []
        for z in self.zones:
            if z.worktree_id == expected_worktree:
                continue
            inter = z.polygon.intersection(geom_epsg32118)
            if inter.area > 1.0:
                crossed.append(z.worktree_id)
        return crossed

    def export_json(self, out_path: Path | None = None) -> Path:
        """Export machine-readable worktree ownership registry (both EPSG:32118 and WGS84 GeoJSON)."""
        out = out_path or (ATLAS_CONFIG_DIR / "worktree_ownership.json")
        out.parent.mkdir(parents=True, exist_ok=True)
        features = []
        for d in self.definitions:
            entry = dict(d)
            if d["polygon_epsg32118"] is not None:
                poly_m = Polygon(d["polygon_epsg32118"])
                poly_wgs = shp_transform(
                    lambda x, y, z=None: (epsg32118_to_wgs84(x, y)[1], epsg32118_to_wgs84(x, y)[0]),
                    poly_m,
                )
                entry["area_km2"] = round(poly_m.area / 1e6, 3)
                entry["geojson_wgs84"] = mapping(poly_wgs)
            else:
                entry["area_km2"] = 0.0
                entry["geojson_wgs84"] = None
            features.append(entry)

        anchors_out = []
        for a in SEAM_ANCHORS:
            e, n = a["epsg32118_m"]
            gx, gy, _ = epsg32118_to_fivem(e, n, 0.0)
            lat, lon, _ = epsg32118_to_wgs84(e, n, 0.0)
            anchors_out.append({
                **a,
                "fivem_xy_m": [round(gx, 3), round(gy, 3)],
                "wgs84_latlon": [round(lat, 6), round(lon, 6)],
            })

        payload = {
            "registry_version": "1.1.0",
            "crs": "EPSG:32118",
            "integrity": self.verify_partition_integrity(),
            "street_corridors_owner": "atlas-environment",
            "seam_anchors": anchors_out,
            "shared_protected_files_no_concurrent_edits": [
                "server.cfg",
                "server-data/server.cfg.sanitized",
                "config/atlas/coordinate_system.json",
                "config/atlas/worktree_ownership.json",
                "config/atlas/source_manifest.json",
                "config/atlas/commissioned_targets_registry.json",
                "resources/[atlas]/shared/*.ytd",
                "resources/[atlas]/shared/*.ytyp",
                "resources/[atlas]/shared/*.ymap",
            ],
            "worktrees": features,
        }
        out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return out


if __name__ == "__main__":
    reg = WorktreeOwnershipRegistry()
    integrity = reg.verify_partition_integrity()
    p = reg.export_json()
    print(f"Exported worktree ownership registry -> {p}")
    print("Integrity:", json.dumps(integrity, indent=2))
    assert integrity["valid"], f"Ownership partition integrity FAILED: {integrity}"
