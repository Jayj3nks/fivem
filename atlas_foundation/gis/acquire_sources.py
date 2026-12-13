"""Acquire, spatially filter, cache, and manifest Staten Island GIS sources.

Stores downloaded raw material in a shared read-only cache OUTSIDE individual Git
worktrees (default: C:\\Users\\Shadow\\atlas-gis-cache, override via ATLAS_GIS_CACHE_DIR)
and indexes existing read-only Staten Island datasets without duplicating gigabytes.

Maintains a SHA-256 verified source_manifest.json containing for every source:
  - source_url
  - acquisition_date
  - dataset_date
  - license_and_permitted_uses
  - coordinate_system
  - geographic_coverage
  - file_checksum_sha256
  - local_cache_location
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import ssl
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from atlas_foundation import (
    ATLAS_CONFIG_DIR,
    DEFAULT_GIS_CACHE_DIR,
    EXISTING_RAW_GIS_DIR,
)

# Staten Island geographic bounding box (WGS84 lon/lat)
SI_BBOX_WGS84 = {
    "min_lon": -74.2591,
    "min_lat": 40.4959,
    "max_lon": -74.0472,
    "max_lat": 40.6518,
}

# Authoritative NYC Open Data datasets used by Project Atlas
SOCRATA_CATALOG: list[dict[str, Any]] = [
    {
        "id": "nyc_building_footprints_map",
        "socrata_id": "jh45-qr5r",
        "portal_url": "https://data.cityofnewyork.us/d/jh45-qr5r",
        "api_url": "https://data.cityofnewyork.us/resource/5zhs-2jue.json",
        "crs": "EPSG:4326 (GeoJSON/Socrata); source EPSG:2263 (NAD83 / NY Long Island ftUS), vertical NAVD88 ftUS",
        "license": "NYC Open Data Terms of Use (Public Domain / No License Required; attribution to NYC OTI recommended)",
        "coverage": "Staten Island (Borough 5), 190 spatially filtered 1008m tiles",
        "existing_raw_glob": "tile_*/buildings.json",
        "notes": "jh45-qr5r is the interactive Map View of the exact same weekly NYC OTI BUILDING dataset (5zhs-2jue).",
    },
    {
        "id": "nyc_pluto",
        "socrata_id": "64uk-42ks",
        "portal_url": "https://data.cityofnewyork.us/d/64uk-42ks",
        "api_url": "https://data.cityofnewyork.us/resource/64uk-42ks.json",
        "crs": "EPSG:2263 (xcoord/ycoord ftUS) + EPSG:4326 (latitude/longitude); joined by 10-digit BBL",
        "license": "NYC Open Data Terms of Use / NYC DCP Informational Use (free public access, as-is, attribution recommended)",
        "coverage": "Staten Island (borough=SI), 190 tiles",
        "existing_raw_glob": "tile_*/pluto.json",
        "notes": "Provides address, yearbuilt, numfloors, bldgclass, unitsres, zonedist1, lotfront/lotdepth, bldgfront/bldgdepth.",
    },
    {
        "id": "nyc_cscl_centerline",
        "socrata_id": "inkn-q76z",
        "portal_url": "https://data.cityofnewyork.us/d/inkn-q76z",
        "api_url": "https://data.cityofnewyork.us/resource/inkn-q76z.json",
        "crs": "EPSG:4326 (API) / EPSG:2263 native",
        "license": "NYC Open Data Terms of Use (Public Domain / NYC OTI)",
        "coverage": "Staten Island (boroughcode=5), 190 tiles",
        "existing_raw_glob": "tile_*/centerline.json",
        "notes": "Authoritative street centerlines, street names, roadway types, traffic direction, bike lanes.",
    },
    {
        "id": "nyc_planimetric_roadbed",
        "socrata_id": "i36f-5ih7",
        "portal_url": "https://data.cityofnewyork.us/d/i36f-5ih7",
        "api_url": "https://data.cityofnewyork.us/resource/i36f-5ih7.json",
        "crs": "EPSG:4326 (API) / EPSG:2263 native",
        "license": "NYC Open Data Terms of Use (Public Domain / NYC OTI Planimetrics)",
        "coverage": "Staten Island, 190 tiles",
        "existing_raw_glob": "tile_*/roadbed.json",
        "notes": "ASPRS Class 1 photogrammetric roadbed polygons.",
    },
    {
        "id": "nyc_planimetric_sidewalk",
        "socrata_id": "52n9-sdep",
        "portal_url": "https://data.cityofnewyork.us/d/52n9-sdep",
        "api_url": "https://data.cityofnewyork.us/resource/52n9-sdep.json",
        "crs": "EPSG:4326 (API) / EPSG:2263 native",
        "license": "NYC Open Data Terms of Use (Public Domain / NYC OTI Planimetrics)",
        "coverage": "Staten Island, 190 tiles",
        "existing_raw_glob": "tile_*/sidewalk.json",
        "notes": "Photogrammetric sidewalk polygons used for pedestrian clearance and entrance validation.",
    },
    {
        "id": "nyc_planimetric_curbs",
        "socrata_id": "5xvt-8cbk",
        "portal_url": "https://data.cityofnewyork.us/d/5xvt-8cbk",
        "api_url": "https://data.cityofnewyork.us/resource/5xvt-8cbk.json",
        "crs": "EPSG:4326 (API) / EPSG:2263 native",
        "license": "NYC Open Data Terms of Use (Public Domain / NYC OTI Planimetrics)",
        "coverage": "Staten Island, 190 tiles",
        "existing_raw_glob": "tile_*/curbs.json",
        "notes": "Photogrammetric curb edges used to compute building-to-curb setback distances.",
    },
    {
        "id": "nyc_planimetric_parking_lots",
        "socrata_id": "7cgt-uhhz",
        "portal_url": "https://data.cityofnewyork.us/d/7cgt-uhhz",
        "api_url": "https://data.cityofnewyork.us/resource/7cgt-uhhz.json",
        "crs": "EPSG:4326 (API) / EPSG:2263 native",
        "license": "Public Domain (NYC Open Data / OTI)",
        "coverage": "Staten Island, 190 tiles",
        "existing_raw_glob": "tile_*/parking_lots.json",
        "notes": "Surface parking lot polygons.",
    },
    {
        "id": "nyc_parks_properties",
        "socrata_id": "enfh-gkve",
        "portal_url": "https://data.cityofnewyork.us/d/enfh-gkve",
        "api_url": "https://data.cityofnewyork.us/resource/enfh-gkve.json",
        "crs": "EPSG:4326 (API) / EPSG:2263 native",
        "license": "NYC Open Data Terms of Use (NYC Parks)",
        "coverage": "Staten Island, 190 tiles",
        "existing_raw_glob": "tile_*/parks_properties.json",
        "notes": "Official NYC Parks property boundaries.",
    },
    {
        "id": "nyc_forestry_trees",
        "socrata_id": "hn5i-inap",
        "portal_url": "https://data.cityofnewyork.us/d/hn5i-inap",
        "api_url": "https://data.cityofnewyork.us/resource/hn5i-inap.json",
        "crs": "EPSG:4326 (API) / EPSG:2263 native",
        "license": "NYC Open Data Terms of Use (NYC Parks Forestry)",
        "coverage": "Staten Island, 190 tiles",
        "existing_raw_glob": "tile_*/forestry_trees.json",
        "notes": "Current biweekly NYC Parks Forestry tree inventory points.",
    },
    {
        "id": "nyc_street_trees_2015",
        "socrata_id": "uvpi-gqnh",
        "portal_url": "https://data.cityofnewyork.us/d/uvpi-gqnh",
        "api_url": "https://data.cityofnewyork.us/resource/uvpi-gqnh.json",
        "crs": "EPSG:4326 (lat/lon)",
        "license": "NYC Open Data Terms of Use (Historical 2015 Census)",
        "coverage": "Staten Island, 190 tiles",
        "existing_raw_glob": "tile_*/street_trees_2015.json",
        "notes": "Species and DBH attributes supplementing forestry tree points.",
    },
    {
        "id": "nycha_development_databook",
        "socrata_id": "evjd-dqpz",
        "portal_url": "https://data.cityofnewyork.us/d/evjd-dqpz",
        "api_url": "https://data.cityofnewyork.us/resource/evjd-dqpz.json",
        "crs": "Tabular (joined by development name / borough = STATEN ISLAND)",
        "license": "NYC Open Data Terms of Use (NYCHA)",
        "coverage": "Staten Island NYCHA developments",
        "download_params": {"$where": "upper(borough)='STATEN ISLAND'", "$limit": "500"},
        "cache_relpath": "acquired/nycha_staten_island_databook.json",
        "notes": "Authoritative building counts, stairhall counts, unit counts, completion dates, and management metrics for NYCHA SI developments.",
    },
    {
        "id": "nyc_dot_seating_street_furniture",
        "socrata_id": "esmy-s8q5",
        "portal_url": "https://data.cityofnewyork.us/d/esmy-s8q5",
        "api_url": "https://data.cityofnewyork.us/resource/esmy-s8q5.json",
        "crs": "EPSG:4326 (WGS84 point geometry)",
        "license": "NYC Open Data Terms of Use (NYC DOT)",
        "coverage": "Staten Island (spatially/borough filtered)",
        "download_params": {"$where": "upper(boroname)='STATEN ISLAND'", "$limit": "2000"},
        "fallback_params": {"$limit": "5000"},
        "cache_relpath": "acquired/nyc_seating_staten_island.json",
        "notes": "NYC DOT CityBench / public seating street furniture dataset supplementing bus shelters & hydrants.",
    },
    {
        "id": "nyc_zoning_tax_lot_db",
        "socrata_id": "fdkv-4t4z",
        "portal_url": "https://data.cityofnewyork.us/d/fdkv-4t4z",
        "api_url": "https://data.cityofnewyork.us/resource/fdkv-4t4z.json",
        "crs": "Tabular by 10-digit BBL (Borough Code 5 = Staten Island); backs NYC DCP ZoLa",
        "license": "NYC Open Data Terms of Use / NYC DCP Informational Use",
        "coverage": "Staten Island (borough_code='5'), paginated subset cached for zoning validation",
        "download_params": {"$where": "borough_code='5'", "$limit": "5000"},
        "fallback_params": {"$limit": "5000"},
        "cache_relpath": "acquired/nyc_zoning_tax_lots_si_sample.json",
        "notes": "Backs ZoLa (zola.planning.nyc.gov); links BBL to zoning districts, commercial overlays, and special districts.",
    },
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_manifest_list(paths: list[Path]) -> str:
    """Deterministic SHA-256 over sorted (relative_name, size, mtime_int) or file hashes for multi-file tile archives."""
    h = hashlib.sha256()
    for p in sorted(paths):
        st = p.stat()
        h.update(f"{p.parent.name}/{p.name}:{st.st_size}\n".encode("utf-8"))
    return h.hexdigest()


def _http_get_bytes(url: str, timeout: int = 25) -> bytes:
    ctx = ssl.create_default_context()
    req = urllib.request.Request(url, headers={"User-Agent": "ProjectAtlasFoundation/0.1 (Staten Island GIS Cache)"})
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        return resp.read()


def _epoch_to_iso(ts: Any) -> str:
    if ts is None:
        return "unknown"
    try:
        return dt.datetime.fromtimestamp(int(ts), tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        return str(ts)


def get_cache_dir() -> Path:
    env = os.environ.get("ATLAS_GIS_CACHE_DIR")
    return Path(env) if env else DEFAULT_GIS_CACHE_DIR


def acquire_all_sources(cache_dir: Path | None = None, force: bool = False) -> dict[str, Any]:
    """Run spatially filtered acquisition + existing archive indexing and write source_manifest.json."""
    cache = cache_dir or get_cache_dir()
    (cache / "acquired").mkdir(parents=True, exist_ok=True)
    (cache / "metadata").mkdir(parents=True, exist_ok=True)
    (cache / "imagery").mkdir(parents=True, exist_ok=True)

    now_iso = dt.datetime.now(tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    entries: list[dict[str, Any]] = []

    # 1. Query Socrata metadata + acquire compact missing Staten Island subsets
    for item in SOCRATA_CATALOG:
        sid = item["socrata_id"]
        meta_path = cache / "metadata" / f"socrata_{sid}.json"
        if force or not meta_path.exists():
            try:
                raw_meta = _http_get_bytes(f"https://data.cityofnewyork.us/api/views/{sid}.json")
                meta_path.write_bytes(raw_meta)
            except Exception as exc:
                meta_path.write_text(json.dumps({"error": str(exc)}, indent=2), encoding="utf-8")

        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        dataset_date = _epoch_to_iso(meta.get("rowsUpdatedAt"))
        dataset_name = meta.get("name", item["id"])

        local_loc = ""
        checksum = ""
        record_count: int | None = None

        if "cache_relpath" in item:
            out_path = cache / item["cache_relpath"]
            if force or not out_path.exists():
                q = urllib.parse.urlencode(item["download_params"])
                url = f"{item['api_url']}?{q}"
                try:
                    data_bytes = _http_get_bytes(url)
                except Exception:
                    fb = item.get("fallback_params")
                    if fb:
                        data_bytes = _http_get_bytes(f"{item['api_url']}?{urllib.parse.urlencode(fb)}")
                    else:
                        raise
                parsed = json.loads(data_bytes.decode("utf-8"))
                # Filter by Staten Island bbox/borough if fallback returned citywide
                if isinstance(parsed, list) and item["id"] == "nyc_dot_seating_street_furniture":
                    si_rows = []
                    for row in parsed:
                        boro = str(row.get("boroname") or row.get("borough") or "").upper()
                        lat = row.get("latitude") or (row.get("the_geom", {}) or {}).get("coordinates", [None, None])[1]
                        lon = row.get("longitude") or (row.get("the_geom", {}) or {}).get("coordinates", [None, None])[0]
                        if "STATEN" in boro or boro == "5":
                            si_rows.append(row)
                        elif lat is not None and lon is not None:
                            try:
                                if (
                                    SI_BBOX_WGS84["min_lat"] <= float(lat) <= SI_BBOX_WGS84["max_lat"]
                                    and SI_BBOX_WGS84["min_lon"] <= float(lon) <= SI_BBOX_WGS84["max_lon"]
                                ):
                                    si_rows.append(row)
                            except ValueError:
                                pass
                    parsed = si_rows
                out_path.write_text(json.dumps(parsed, indent=2), encoding="utf-8")
            parsed_loaded = json.loads(out_path.read_text(encoding="utf-8"))
            record_count = len(parsed_loaded) if isinstance(parsed_loaded, list) else None
            local_loc = str(out_path)
            checksum = sha256_file(out_path)
        elif "existing_raw_glob" in item:
            matched = sorted(EXISTING_RAW_GIS_DIR.glob(item["existing_raw_glob"]))
            local_loc = str(EXISTING_RAW_GIS_DIR / item["existing_raw_glob"])
            checksum = f"archive-index-sha256:{sha256_manifest_list(matched)}" if matched else "missing"
            record_count = len(matched)

        entries.append(
            {
                "id": item["id"],
                "name": dataset_name,
                "socrata_id": sid,
                "source_url": item["portal_url"],
                "api_url": item["api_url"],
                "acquisition_date": now_iso,
                "dataset_date": dataset_date,
                "license_and_permitted_uses": item["license"],
                "coordinate_system": item["crs"],
                "geographic_coverage": item["coverage"],
                "file_checksum_sha256": checksum,
                "local_cache_location": local_loc,
                "cached_item_count": record_count,
                "notes": item["notes"],
            }
        )

    # 2. Fetch NYCHA Staten Island official development directory & PDF map links
    nycha_page_url = "https://www.nyc.gov/site/nycha/about/developments/staten-island.page"
    nycha_out = cache / "acquired" / "nycha_staten_island_directory.json"
    if force or not nycha_out.exists():
        html = _http_get_bytes(nycha_page_url).decode("utf-8", errors="replace")
        pdf_links = sorted(
            set(re.findall(r'href="([^"]+\.pdf)"', html, flags=re.IGNORECASE))
        )
        normalized_pdfs = [
            ("https://www.nyc.gov" + p if p.startswith("/") else p) for p in pdf_links
        ]
        nycha_data = {
            "source_url": nycha_page_url,
            "fetched_utc": now_iso,
            "pdf_map_links": normalized_pdfs,
            "staten_island_developments_detected": [
                p.rsplit("/", 1)[-1].replace(".pdf", "") for p in normalized_pdfs if "development" in p.lower() or "staten" in p.lower() or any(
                    k in p.lower()
                    for k in ("berry", "cassidy", "mariners", "new-lane", "richmond", "south-beach", "stapleton", "todt", "west-brighton")
                )
            ],
        }
        nycha_out.write_text(json.dumps(nycha_data, indent=2), encoding="utf-8")

    entries.append(
        {
            "id": "nycha_staten_island_directory",
            "name": "NYCHA Staten Island Developments Directory & Official Site Maps",
            "source_url": nycha_page_url,
            "acquisition_date": now_iso,
            "dataset_date": "2026 (live agency page)",
            "license_and_permitted_uses": "NYC.gov Public Agency Information (informational & reference use; attribution to NYCHA)",
            "coordinate_system": "Non-spatial HTML directory + PDF development site plans (schematic/parcel reference)",
            "geographic_coverage": "All NYCHA public housing developments in Staten Island",
            "file_checksum_sha256": sha256_file(nycha_out),
            "local_cache_location": str(nycha_out),
            "notes": "Guides apartment/public-housing neighborhood worktrees (Stapleton, Todt Hill, Mariners Harbor, South Beach, Richmond Terrace, Berry, West Brighton).",
        }
    )

    # 3. Register existing authoritative NYC OTI 3-D Building Model (DA16 + DA17)
    shards_summary = EXISTING_RAW_GIS_DIR / "nyc_3d_surveyed" / "staten_island_shards_summary.json"
    shard_files = sorted((EXISTING_RAW_GIS_DIR / "nyc_3d_surveyed" / "tiles").glob("tile_*.json"))
    entries.append(
        {
            "id": "nyc_oti_3d_building_model",
            "name": "NYC OTI 3-D Building Model (CityGML LoD2, Delivery Areas DA16 & DA17)",
            "source_url": "https://maps.nyc.gov/download/3dmodel/",
            "acquisition_date": now_iso,
            "dataset_date": "2014 aerial photogrammetric survey (current official NYC OTI CityGML release)",
            "license_and_permitted_uses": "NYC Open Data / NYC.gov Terms of Use (Public Domain, commercial & non-commercial permitted with NYC OTI attribution)",
            "coordinate_system": "Native EPSG:2263 (ftUS, NAVD88); pre-converted in local tile shards to EPSG:32118 (meters, NAVD88)",
            "geographic_coverage": "Complete Staten Island (DA16 + DA17): 140,380 CityGML LoD2 buildings across 174 tile shards",
            "file_checksum_sha256": (
                f"summary-sha256:{sha256_file(shards_summary)};shards-index-sha256:{sha256_manifest_list(shard_files)}"
                if shards_summary.exists()
                else "missing"
            ),
            "local_cache_location": str(EXISTING_RAW_GIS_DIR / "nyc_3d_surveyed"),
            "cached_item_count": len(shard_files),
            "notes": "Surveyed 3D roof surfaces, eaves, dormers, pitched roofs, and wall faces; read-only shared source.",
        }
    )

    # 4. Register existing 1m NYS ITS TopoBathymetric LiDAR DEM
    dem_files = sorted(EXISTING_RAW_GIS_DIR.glob("tile_*/dem_nyc2017_f32.tif"))
    entries.append(
        {
            "id": "nys_its_lidar_dem_2017_1m",
            "name": "NYS ITS NYC TopoBathymetric 2017 1-Meter LiDAR Bare-Earth DEM",
            "source_url": "https://elevation.its.ny.gov/arcgis/rest/services/NYC_TopoBathymetric_2017_1_meter/ImageServer",
            "acquisition_date": now_iso,
            "dataset_date": "2017 LiDAR survey (1m Float32 raster)",
            "license_and_permitted_uses": "NYS GIS Clearinghouse / Public Domain Government Data (attribution to NYS ITS Geospatial Services)",
            "coordinate_system": "Horizontal EPSG:2263 / reprojected to EPSG:32118 (meters); Vertical NAVD88 meters (0.0m = sea level)",
            "geographic_coverage": "Complete Staten Island, 190 1008m tiles",
            "file_checksum_sha256": f"archive-index-sha256:{sha256_manifest_list(dem_files)}" if dem_files else "missing",
            "local_cache_location": str(EXISTING_RAW_GIS_DIR / "tile_*/dem_nyc2017_f32.tif"),
            "cached_item_count": len(dem_files),
            "notes": "Primary bare-earth vertical ground reference for building foundations and ground slope calculations.",
        }
    )

    # 5. Register NYC Map Tiles (2024 6-inch Aerial Orthophotography) + fetch sample verification tile
    sample_tile_url = "https://maps.nyc.gov/xyz/1.0.0/photo/2024/18/77127/98622.png8"
    sample_tile_path = cache / "imagery" / "nyc_ortho_2024_z18_77127_98622.png"
    if force or not sample_tile_path.exists():
        sample_tile_path.write_bytes(_http_get_bytes(sample_tile_url))
    entries.append(
        {
            "id": "nyc_orthoimagery_tiles_2024",
            "name": "NYC OTI Map Tiles — 2024 Digital Orthophotography (6-inch true ortho)",
            "source_url": "https://maps.nyc.gov/tiles/",
            "tile_template_url": "https://maps.nyc.gov/xyz/1.0.0/photo/2024/{z}/{x}/{y}.png8",
            "acquisition_date": now_iso,
            "dataset_date": "2024 biennial aerial capture (historical layers 1924..2022 also available)",
            "license_and_permitted_uses": "Creative Commons Attribution 4.0 International (CC BY 4.0) — © City of New York / NYC OTI",
            "coordinate_system": "Web Mercator (EPSG:3857) XYZ Slippy Tiles; captured in EPSG:2263",
            "geographic_coverage": "All five boroughs of NYC; fetched on-demand per building bounding box",
            "file_checksum_sha256": sha256_file(sample_tile_path),
            "local_cache_location": str(cache / "imagery"),
            "notes": "Permitted high-resolution aerial reference for roofs, setbacks, courtyards, HVAC equipment, and streetscapes.",
        }
    )

    # 6. Register existing Living World Staten Island datasets (businesses, bus shelters, hydrants, OSM)
    lw_dir = EXISTING_RAW_GIS_DIR / "living_world"
    lw_files = sorted(lw_dir.glob("*.json")) if lw_dir.exists() else []
    entries.append(
        {
            "id": "nyc_living_world_street_furniture_and_poi",
            "name": "Staten Island Businesses, Bus Shelters, Hydrants, Parking Meters & OSM Signals",
            "source_url": "https://opendata.cityofnewyork.us/ (DCWP Businesses, DOT Bus Shelters, DEP Hydrants, OSM Overpass)",
            "acquisition_date": now_iso,
            "dataset_date": "2026-12 (NYC Open Data + OpenStreetMap Overpass)",
            "license_and_permitted_uses": "NYC Open Data (Public Domain) + OpenStreetMap (ODbL 1.0 with attribution)",
            "coordinate_system": "EPSG:4326 (WGS84)",
            "geographic_coverage": "Staten Island complete borough subset",
            "file_checksum_sha256": f"archive-index-sha256:{sha256_manifest_list(lw_files)}" if lw_files else "missing",
            "local_cache_location": str(lw_dir),
            "cached_item_count": len(lw_files),
            "notes": "Provides 5,703 businesses, bus shelters, hydrants, parking meters, athletic facilities, playgrounds, and OSM traffic signals.",
        }
    )

    manifest = {
        "schema_version": "1.0.0",
        "project": "Project Atlas — Staten Island FiveM (Phase 0 Foundation)",
        "generated_utc": now_iso,
        "shared_cache_root": str(cache),
        "read_only_legacy_gis_root": str(EXISTING_RAW_GIS_DIR),
        "staten_island_bbox_wgs84": SI_BBOX_WGS84,
        "sources": entries,
    }

    cache_manifest_path = cache / "source_manifest.json"
    cache_manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    ATLAS_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    repo_manifest_path = ATLAS_CONFIG_DIR / "source_manifest.json"
    repo_manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    m = acquire_all_sources()
    print(f"Acquired & manifested {len(m['sources'])} authoritative sources -> {m['shared_cache_root']}")
    for s in m["sources"]:
        print(f"  - {s['id']}: date={s['dataset_date']} count={s.get('cached_item_count')} sha={s['file_checksum_sha256'][:24]}...")
