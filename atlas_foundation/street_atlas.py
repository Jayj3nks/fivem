"""Project Atlas — Staten Island Street-by-Street Visual & Procedural Reference Atlas.

Builds a 100% legal, public-domain / open-licensed (zero Google Maps scraping)
reference atlas covering EVERY street segment (16,717 segments) and EVERY unique
named street (3,505 streets) on Staten Island inside:

    C:\\Users\\Shadow\\atlas-gis-cache\\street_reference_atlas\\

Data & Imagery Sources (Strictly Permitted / Open-Licensed):
  1. NYC Open Data CSCL Street Centerlines (`inkn-q76z`, Public Domain)
  2. NYC Open Data Street Tree Census (`uvpi-gqnh`, Public Domain, 105k SI trees)
  3. NYS ITS 2024 6-inch Aerial Orthoimagery (`orthos.its.ny.gov`, Public Domain, EPSG:32118)
  4. Panoramax Open Street-Level Photos (`api.panoramax.xyz`, CC-BY-SA-4.0 / CC0)
  5. Wikimedia Commons Geotagged Photos (`commons.wikimedia.org`, CC-BY-SA / CC0 / PD)
  6. Local Phase 0 114,054-Building GeoPackage (`db/staten_island_buildings.gpkg`),
     1m LiDAR DEM, and OSM Traffic Signals (`staten_island_osm_signals.json`)

Outputs (Machine-Readable for AI / Procedural Generators + Human Visual Atlas):
  - `staten_island_street_atlas.gpkg` (OGC GeoPackage 1.3 w/ R-Tree indexes)
  - `streets_ai_catalog.jsonl` (16,717 segment records for AI / procedural readers)
  - `named_streets_ai_catalog.jsonl` (3,505 named street dossiers)
  - `procedural_street_grammar.json` (archetype rules & corridor distributions by neighborhood/road class)
  - `ortho_2024/o_<gx>_<gy>.jpg` (2048x2048 @ 24.6 cm/px covering 100% of Staten Island streets)
  - `photos/panoramax/` & `photos/wikimedia/` (deduplicated open-licensed ground-level photos)
  - `street_cards/<street_slug>.jpg` (1280x720 composite visual reference card for EVERY named street)
  - `webmap/index.html` + GeoJSON + `serve_atlas.py` (interactive Staten Island Street Atlas map)
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import io
import json
import math
import re
import sqlite3
import struct
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps
from shapely.geometry import LineString, MultiLineString, MultiPolygon, Point, Polygon, box, shape
from shapely.ops import linemerge, unary_union
from shapely.strtree import STRtree

from atlas_foundation import (
    CACHE_ROOT,
    EXISTING_RAW_GIS_DIR,
    REPORTS_DIR,
)
from atlas_foundation.building_db import FULL_GPKG_PATH, from_gpkg_geom_blob, to_gpkg_geom_blob
from atlas_foundation.coords import (
    GRID_ORIGIN_E_M,
    GRID_ORIGIN_N_M,
    TILE_SIZE_M,
    epsg32118_to_fivem,
    epsg32118_to_wgs84,
    tile_bounds_epsg32118,
    wgs84_to_epsg32118,
)
from atlas_foundation.worktree_registry import WorktreeOwnershipRegistry

_DEM_CACHE: dict[str, np.ndarray | None] = {}


def _fast_sample_dem_m(e_m: float, n_m: float) -> float | None:
    tid = _v32_tile_id(e_m, n_m)
    if tid not in _DEM_CACHE:
        p = Path(r"C:\Users\Shadow\Desktop\Staten_Island\generated\tiles") / tid / "terrain" / "elevation_m.npy"
        _DEM_CACHE[tid] = np.load(str(p)) if p.is_file() else None
    arr = _DEM_CACHE[tid]
    if arr is None:
        return None
    min_e, min_n, max_e, max_n = tile_bounds_epsg32118(tid)
    rows, cols = arr.shape
    fx = float(np.clip((e_m - min_e) / TILE_SIZE_M * (cols - 1), 0.0, cols - 1.0))
    fy = float(np.clip((max_n - n_m) / TILE_SIZE_M * (rows - 1), 0.0, rows - 1.0))
    c0, r0 = int(math.floor(fx)), int(math.floor(fy))
    c1, r1 = min(c0 + 1, cols - 1), min(r0 + 1, rows - 1)
    dx, dy = fx - c0, fy - r0
    return (
        float(arr[r0, c0]) * (1 - dx) * (1 - dy)
        + float(arr[r0, c1]) * dx * (1 - dy)
        + float(arr[r1, c0]) * (1 - dx) * dy
        + float(arr[r1, c1]) * dx * dy
    )

ATLAS_ROOT = CACHE_ROOT / "street_reference_atlas"
RAW_DIR = ATLAS_ROOT / "raw"
ORTHO_DIR = ATLAS_ROOT / "ortho_2024"
PHOTOS_DIR = ATLAS_ROOT / "photos"
CARDS_DIR = ATLAS_ROOT / "street_cards"
WEBMAP_DIR = ATLAS_ROOT / "webmap"

CSCL_PATH = RAW_DIR / "cscl_staten_island.json"
TREES_PATH = RAW_DIR / "trees_staten_island.json"
PANORAMAX_INDEX_PATH = RAW_DIR / "panoramax_si_index.json"
WIKIMEDIA_INDEX_PATH = RAW_DIR / "wikimedia_si_index.json"
GPKG_PATH = ATLAS_ROOT / "staten_island_street_atlas.gpkg"
SEGMENTS_JSONL = ATLAS_ROOT / "streets_ai_catalog.jsonl"
NAMED_JSONL = ATLAS_ROOT / "named_streets_ai_catalog.jsonl"
GRAMMAR_JSON = ATLAS_ROOT / "procedural_street_grammar.json"
MANIFEST_JSON = ATLAS_ROOT / "atlas_manifest.json"

# Canonical 504m x 504m ortho grid aligned cleanly to V3.2 1008m tile origin (278000, 35600)
ORTHO_ORIGIN_E = 278000.0
ORTHO_ORIGIN_N = 35600.0
ORTHO_TILE_M = 504.0
ORTHO_PX = 2048  # 504m / 2048px = 0.246 m/px (~9.7 inch/px, crisp cars/crosswalks/roofs)

# Staten Island geographic bounding box (WGS84)
SI_BBOX_WGS84 = (-74.2590, 40.4950, -74.0480, 40.6520)

USER_AGENT = "ProjectAtlasStatenIslandGIS/1.0 (Open-Data Reference Atlas; Contact: local-dev)"

RW_TYPE_LABELS = {
    "1": "street",
    "2": "highway",
    "3": "bridge",
    "4": "tunnel",
    "5": "boardwalk",
    "6": "path_trail",
    "7": "step_street",
    "8": "driveway",
    "9": "ramp",
    "10": "alley",
    "11": "unknown",
    "12": "non_physical",
    "13": "u_turn",
    "14": "ferry_route",
}

ARCH_COLORS_RGB = {
    "detached_residential": (92, 168, 224),
    "attached_rowhouse_or_duplex": (235, 179, 82),
    "residential_general": (132, 198, 232),
    "multifamily_apartment": (224, 118, 72),
    "nycha_brick_apartment": (214, 72, 62),
    "nycha_senior_highrise_apt": (196, 52, 92),
    "commercial_mixed": (184, 108, 224),
    "commercial_or_institutional": (166, 98, 214),
    "industrial_garage": (146, 154, 166),
    "civic_institutional": (72, 206, 152),
    "civic_school_educational": (68, 196, 128),
    "civic_school_campus": (58, 186, 118),
    "civic_courthouse": (46, 216, 184),
    "civic_borough_hall": (46, 216, 184),
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")
    return s or "unnamed_street"


def _sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _http_get(url: str, timeout: int = 30, retries: int = 4) -> bytes:
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            last_err = exc
            if exc.code == 429:
                ra = exc.headers.get("Retry-After") if exc.headers else None
                wait_s = min(15.0, float(ra)) if (ra and ra.isdigit()) else min(12.0, 2.0 * (attempt + 1))
                time.sleep(wait_s)
            elif exc.code in (400, 403, 404, 410):
                break
            else:
                time.sleep(min(8.0, 0.75 * (2 ** attempt)))
        except Exception as exc:
            last_err = exc
            time.sleep(min(8.0, 0.75 * (2 ** attempt)))
    raise RuntimeError(f"HTTP GET failed after {retries} tries: {url} -> {last_err}")


def _http_get_json(url: str, timeout: int = 30, retries: int = 4) -> Any:
    return json.loads(_http_get(url, timeout=timeout, retries=retries).decode("utf-8"))


def _load_si_land_polygon_wgs84() -> Polygon | MultiPolygon:
    """Load Staten Island official borough boundary polygon in WGS84 (cached locally)."""
    bp = EXISTING_RAW_GIS_DIR / "staten_island_borough_boundary.json"
    if bp.is_file():
        gj = json.loads(bp.read_text(encoding="utf-8"))
        geoms = []
        if gj.get("type") == "FeatureCollection":
            for feat in gj.get("features", []):
                geoms.append(shape(feat["geometry"]))
        elif "geometry" in gj and isinstance(gj["geometry"], dict):
            geoms.append(shape(gj["geometry"]))
        elif isinstance(gj, dict) and gj.get("type"):
            geoms.append(shape(gj))
        if geoms:
            return unary_union(geoms).buffer(0.002)
    return box(*SI_BBOX_WGS84)


def _ortho_cell_for_en(e: float, n: float) -> tuple[int, int]:
    gx = int(math.floor((e - ORTHO_ORIGIN_E) / ORTHO_TILE_M))
    gy = int(math.floor((n - ORTHO_ORIGIN_N) / ORTHO_TILE_M))
    return gx, gy


def _ortho_bbox_for_cell(gx: int, gy: int) -> tuple[float, float, float, float]:
    e0 = ORTHO_ORIGIN_E + gx * ORTHO_TILE_M
    n0 = ORTHO_ORIGIN_N + gy * ORTHO_TILE_M
    return (e0, n0, e0 + ORTHO_TILE_M, n0 + ORTHO_TILE_M)


def _v32_tile_id(e: float, n: float) -> str:
    tx = int(math.floor((e - 278000.0) / 1008.0))
    ty = int(math.floor((n - 35600.0) / 1008.0))
    return f"tile_{tx:03d}_{ty:03d}"


def _ensure_dirs() -> None:
    for d in (ATLAS_ROOT, RAW_DIR, ORTHO_DIR, PHOTOS_DIR / "panoramax", PHOTOS_DIR / "wikimedia", CARDS_DIR, WEBMAP_DIR):
        d.mkdir(parents=True, exist_ok=True)


# =============================================================================
# STEP 1: ACQUIRE NYC CSCL STREETS (16,717) & STREET TREE CENSUS (105,318)
# =============================================================================
def step_acquire_gis(force: bool = False) -> dict[str, Any]:
    _ensure_dirs()
    t0 = time.time()

    # 1A. Download all Staten Island CSCL street centerlines (boroughcode='5')
    if force or not CSCL_PATH.is_file():
        print("[Step 1A] Downloading NYC CSCL Staten Island street segments (inkn-q76z)...", flush=True)
        all_rows: list[dict[str, Any]] = []
        limit = 5000
        offset = 0
        fields = (
            "physicalid,full_street_name,street_name,stname_label,l_zip,r_zip,status,"
            "trafdir,rw_type,posted_speed,segmentlength,streetwidth,truck_route_type,"
            "number_travel_lanes,number_park_lanes,number_total_lanes,snow_priority,"
            "boroughcode,the_geom"
        )
        while True:
            q = urllib.parse.urlencode({
                "$select": fields,
                "$where": "boroughcode='5'",
                "$order": "physicalid ASC",
                "$limit": str(limit),
                "$offset": str(offset),
            })
            batch = _http_get_json(f"https://data.cityofnewyork.us/resource/inkn-q76z.json?{q}", timeout=45)
            if not batch:
                break
            all_rows.extend(batch)
            print(f"  CSCL fetched {len(all_rows)} rows...", flush=True)
            if len(batch) < limit:
                break
            offset += limit
        CSCL_PATH.write_text(json.dumps(all_rows), encoding="utf-8")
    else:
        all_rows = json.loads(CSCL_PATH.read_text(encoding="utf-8"))
        print(f"[Step 1A] Using cached CSCL ({len(all_rows)} segments)", flush=True)

    # 1B. Download Staten Island Street Tree Census (uvpi-gqnh)
    if force or not TREES_PATH.is_file():
        print("[Step 1B] Downloading NYC Street Tree Census for Staten Island (uvpi-gqnh)...", flush=True)
        trees: list[dict[str, Any]] = []
        limit = 20000
        offset = 0
        tfields = "tree_id,latitude,longitude,spc_common,tree_dbh,status,health,curb_loc,nta_name,zipcode"
        while True:
            q = urllib.parse.urlencode({
                "$select": tfields,
                "$where": "boroname='Staten Island'",
                "$order": "tree_id ASC",
                "$limit": str(limit),
                "$offset": str(offset),
            })
            batch = _http_get_json(f"https://data.cityofnewyork.us/resource/uvpi-gqnh.json?{q}", timeout=60)
            if not batch:
                break
            trees.extend(batch)
            print(f"  Trees fetched {len(trees)} rows...", flush=True)
            if len(batch) < limit:
                break
            offset += limit
        TREES_PATH.write_text(json.dumps(trees), encoding="utf-8")
    else:
        trees = json.loads(TREES_PATH.read_text(encoding="utf-8"))
        print(f"[Step 1B] Using cached Trees ({len(trees)} trees)", flush=True)

    names = {str(r.get("full_street_name") or r.get("stname_label") or "").strip().upper() for r in all_rows}
    names.discard("")
    return {
        "cscl_segments": len(all_rows),
        "unique_named_streets": len(names),
        "trees_count": len(trees),
        "elapsed_s": round(time.time() - t0, 2),
    }


# =============================================================================
# STEP 2: HARVEST OPEN-LICENSED STREET-LEVEL PHOTOS (PANORAMAX + WIKIMEDIA)
# =============================================================================
def step_harvest_open_photos(
    force_index: bool = False,
    download_images: bool = True,
    panoramax_spacing_m: float = 95.0,
    max_workers: int = 2,
) -> dict[str, Any]:
    _ensure_dirs()
    t0 = time.time()
    si_poly = _load_si_land_polygon_wgs84()

    # 2A. Grid-harvest Panoramax CC-BY-SA / CC0 street-level photos across Staten Island
    if force_index or not PANORAMAX_INDEX_PATH.is_file():
        print("[Step 2A] Harvesting Panoramax (CC-BY-SA-4.0 / CC0) street-level index across Staten Island...", flush=True)
        # Partition SI into 16x16 grid cells (~1.1 km each) so we bypass the 100-item per-request ceiling cleanly
        lon0, lat0, lon1, lat1 = SI_BBOX_WGS84
        nx, ny = 18, 18
        dlon = (lon1 - lon0) / nx
        dlat = (lat1 - lat0) / ny
        cells: list[tuple[float, float, float, float]] = []
        for ix in range(nx):
            for iy in range(ny):
                cbox = box(lon0 + ix * dlon, lat0 + iy * dlat, lon0 + (ix + 1) * dlon, lat0 + (iy + 1) * dlat)
                if cbox.intersects(si_poly):
                    cells.append(cbox.bounds)

        def _query_panoramax_cell(bb: tuple[float, float, float, float]) -> list[dict[str, Any]]:
            # If a cell saturates 100 items, subdivide into 2x2 subcells (depth 1) for complete corridor density!
            def _fetch(b: tuple[float, float, float, float], depth: int) -> list[dict[str, Any]]:
                url = f"https://api.panoramax.xyz/api/search?bbox={b[0]:.5f},{b[1]:.5f},{b[2]:.5f},{b[3]:.5f}&limit=100"
                try:
                    data = _http_get_json(url, timeout=20, retries=3)
                except Exception:
                    return []
                feats = data.get("features") or []
                if len(feats) >= 100 and depth < 1:
                    mx = 0.5 * (b[0] + b[2])
                    my = 0.5 * (b[1] + b[3])
                    sub_out = []
                    for sb in [(b[0], b[1], mx, my), (mx, b[1], b[2], my), (b[0], my, mx, b[3]), (mx, my, b[2], b[3])]:
                        sub_out.extend(_fetch(sb, depth + 1))
                    return sub_out
                return feats

            return _fetch(bb, 0)

        by_id: dict[str, dict[str, Any]] = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
            for feats in ex.map(_query_panoramax_cell, cells):
                for f in feats:
                    fid = str(f.get("id") or "")
                    if not fid or fid in by_id:
                        continue
                    geom = f.get("geometry") or {}
                    coords = geom.get("coordinates")
                    if not coords or len(coords) < 2:
                        continue
                    lon, lat = float(coords[0]), float(coords[1])
                    if not si_poly.contains(Point(lon, lat)):
                        continue
                    props = f.get("properties") or {}
                    assets = f.get("assets") or {}
                    sd_url = ((assets.get("sd") or {}).get("href") or (assets.get("hd") or {}).get("href") or "")
                    th_url = ((assets.get("thumb") or {}).get("href") or sd_url)
                    if not sd_url:
                        continue
                    by_id[fid] = {
                        "photo_id": f"pnx_{fid}",
                        "raw_id": fid,
                        "source": "panoramax",
                        "license": str(props.get("license") or "CC-BY-SA-4.0"),
                        "attribution": str(props.get("geovisio:producer") or "Panoramax Contributor"),
                        "captured_date": str(props.get("datetime") or ""),
                        "lat": lat,
                        "lon": lon,
                        "heading_deg": props.get("view:azimuth"),
                        "remote_url": sd_url,
                        "thumb_url": th_url,
                    }

        pnx_list = list(by_id.values())
        PANORAMAX_INDEX_PATH.write_text(json.dumps(pnx_list), encoding="utf-8")
        print(f"[Step 2A] Harvested {len(pnx_list)} unique Panoramax photos strictly on Staten Island!", flush=True)
    else:
        pnx_list = json.loads(PANORAMAX_INDEX_PATH.read_text(encoding="utf-8"))
        print(f"[Step 2A] Using cached Panoramax index ({len(pnx_list)} photos)", flush=True)

    # 2B. Grid-harvest Wikimedia Commons geotagged photos across Staten Island
    if force_index or not WIKIMEDIA_INDEX_PATH.is_file():
        print("[Step 2B] Harvesting Wikimedia Commons (CC-BY-SA / PD) geotagged photos across Staten Island...", flush=True)
        # 2.5 km overlapping sample centers across SI land polygon (radius=2200m, gslimit=500)
        centers: list[tuple[float, float]] = []
        lat = 40.500
        while lat <= 40.650:
            lon = -74.255
            while lon <= -74.055:
                if si_poly.contains(Point(lon, lat)):
                    centers.append((lat, lon))
                lon += 0.022
            lat += 0.018

        wm_pages: dict[int, dict[str, Any]] = {}
        for clat, clon in centers:
            url = (
                "https://commons.wikimedia.org/w/api.php?"
                + urllib.parse.urlencode({
                    "action": "query",
                    "list": "geosearch",
                    "gscoord": f"{clat:.5f}|{clon:.5f}",
                    "gsradius": "2200",
                    "gsnamespace": "6",
                    "gslimit": "500",
                    "format": "json",
                })
            )
            try:
                d = _http_get_json(url, timeout=20, retries=3)
                for item in (d.get("query") or {}).get("geosearch") or []:
                    pid = int(item["pageid"])
                    if pid not in wm_pages:
                        ilat, ilon = float(item["lat"]), float(item["lon"])
                        if si_poly.contains(Point(ilon, ilat)):
                            wm_pages[pid] = {
                                "pageid": pid,
                                "title": str(item.get("title") or ""),
                                "lat": ilat,
                                "lon": ilon,
                            }
            except Exception:
                continue

        # Enrich Wikimedia pages with real thumbnail URLs & license metadata (batches of 40 pageids)
        page_ids = sorted(wm_pages.keys())
        wm_list: list[dict[str, Any]] = []
        for i in range(0, len(page_ids), 40):
            batch_ids = "|".join(str(x) for x in page_ids[i : i + 40])
            url = (
                "https://commons.wikimedia.org/w/api.php?"
                + urllib.parse.urlencode({
                    "action": "query",
                    "pageids": batch_ids,
                    "prop": "imageinfo",
                    "iiprop": "url|extmetadata|mime|timestamp",
                    "iiurlwidth": "800",
                    "format": "json",
                })
            )
            try:
                d = _http_get_json(url, timeout=25, retries=3)
                pages = (d.get("query") or {}).get("pages") or {}
                for pid_s, pdata in pages.items():
                    pid = int(pid_s)
                    iilist = pdata.get("imageinfo") or []
                    if not iilist:
                        continue
                    ii = iilist[0]
                    mime = str(ii.get("mime") or "")
                    if not mime.startswith("image/") or "svg" in mime or "tiff" in mime:
                        continue
                    turl = str(ii.get("thumburl") or ii.get("url") or "")
                    if not turl:
                        continue
                    ext = ii.get("extmetadata") or {}
                    lic = str((ext.get("LicenseShortName") or {}).get("value") or "CC-BY-SA")
                    art = re.sub(r"<[^>]+>", "", str((ext.get("Artist") or {}).get("value") or "Wikimedia Contributor")).strip()[:120]
                    dt = str((ext.get("DateTimeOriginal") or {}).get("value") or ii.get("timestamp") or "")[:32]
                    base_p = wm_pages[pid]
                    wm_list.append({
                        "photo_id": f"wmc_{pid}",
                        "raw_id": str(pid),
                        "title": base_p["title"],
                        "source": "wikimedia_commons",
                        "license": lic,
                        "attribution": art or "Wikimedia Commons",
                        "captured_date": dt,
                        "lat": base_p["lat"],
                        "lon": base_p["lon"],
                        "heading_deg": None,
                        "remote_url": turl,
                        "thumb_url": turl,
                    })
            except Exception:
                continue
            time.sleep(0.12)

        WIKIMEDIA_INDEX_PATH.write_text(json.dumps(wm_list), encoding="utf-8")
        print(f"[Step 2B] Harvested {len(wm_list)} licensed Wikimedia Commons photos on Staten Island!", flush=True)
    else:
        wm_list = json.loads(WIKIMEDIA_INDEX_PATH.read_text(encoding="utf-8"))
        print(f"[Step 2B] Using cached Wikimedia index ({len(wm_list)} photos)", flush=True)

    # 2C. Spatially deduplicate Panoramax (1 crisp frame per 95m street block x 180° axis) + keep all Wikimedia
    # Also include any Panoramax photo already cached locally from prior runs so zero work is wasted!
    existing_pnx_ids = {p.stem for p in (PHOTOS_DIR / "panoramax").glob("pnx_*.jpg") if p.stat().st_size > 2048}
    selected_pnx: list[dict[str, Any]] = []
    seen_buckets: set[tuple[int, int, int]] = set()
    # Sort already-cached first, then newest first so we reuse local cache and get freshest 2025/2024 captures!
    for p in sorted(
        pnx_list,
        key=lambda x: (0 if x["photo_id"] in existing_pnx_ids else 1, str(x.get("captured_date") or "")),
    ):
        e, n, _ = wgs84_to_epsg32118(p["lat"], p["lon"], 0.0)
        bx = int(math.floor(e / panoramax_spacing_m))
        by = int(math.floor(n / panoramax_spacing_m))
        hdg = p.get("heading_deg")
        hb = int((float(hdg) % 360.0) // 180.0) if hdg is not None else 0
        key = (bx, by, hb)
        if key not in seen_buckets or p["photo_id"] in existing_pnx_ids:
            seen_buckets.add(key)
            p["epsg32118_e"] = round(e, 3)
            p["epsg32118_n"] = round(n, 3)
            selected_pnx.append(p)

    for w in wm_list:
        e, n, _ = wgs84_to_epsg32118(w["lat"], w["lon"], 0.0)
        w["epsg32118_e"] = round(e, 3)
        w["epsg32118_n"] = round(n, 3)

    all_selected = selected_pnx + wm_list
    downloaded = 0
    cached_ok = 0
    failed = 0

    if download_images:
        print(
            f"[Step 2C] Politely caching {len(all_selected)} deduplicated open-licensed ground photos "
            f"({len(selected_pnx)} Panoramax + {len(wm_list)} Wikimedia)...",
            flush=True,
        )

        def _dl_one(rec: dict[str, Any], delay_s: float = 0.0) -> tuple[str, bool, bool]:
            sub = "panoramax" if rec["source"] == "panoramax" else "wikimedia"
            out_p = PHOTOS_DIR / sub / f"{rec['photo_id']}.jpg"
            if out_p.is_file() and out_p.stat().st_size > 2048:
                return (str(out_p.relative_to(ATLAS_ROOT)).replace("\\", "/"), True, True)
            if delay_s > 0:
                time.sleep(delay_s)
            try:
                raw = _http_get(rec["remote_url"], timeout=20, retries=3)
                im = Image.open(io.BytesIO(raw))
                im = ImageOps.exif_transpose(im).convert("RGB")
                if im.width > 960:
                    nh = max(1, int(round(im.height * (960.0 / im.width))))
                    im = im.resize((960, nh), Image.Resampling.LANCZOS)
                im.save(out_p, format="JPEG", quality=82, optimize=True)
                return (str(out_p.relative_to(ATLAS_ROOT)).replace("\\", "/"), True, False)
            except Exception:
                return ("", False, False)

        # Polite concurrency for Panoramax & Wikimedia to avoid HTTP 429
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as ex:
            futs = [(rec, ex.submit(_dl_one, rec, 0.25)) for rec in selected_pnx]
            for idx, (rec, fut) in enumerate(futs, start=1):
                rel, ok, was_cached = fut.result()
                rec["local_image_rel"] = rel
                if ok:
                    if was_cached:
                        cached_ok += 1
                    else:
                        downloaded += 1
                else:
                    failed += 1
                if idx % 150 == 0 or idx == len(futs):
                    print(f"  Panoramax progress: {idx}/{len(futs)} (new={downloaded}, cached={cached_ok}, fail={failed})", flush=True)

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
            futs = [(rec, ex.submit(_dl_one, rec, 0.15)) for rec in wm_list]
            for idx, (rec, fut) in enumerate(futs, start=1):
                rel, ok, was_cached = fut.result()
                rec["local_image_rel"] = rel
                if ok:
                    if was_cached:
                        cached_ok += 1
                    else:
                        downloaded += 1
                else:
                    failed += 1
                if idx % 150 == 0 or idx == len(futs):
                    print(f"  Wikimedia progress: {idx}/{len(futs)} (new={downloaded}, cached={cached_ok}, fail={failed})", flush=True)

    # Save curated photo catalog
    (RAW_DIR / "curated_open_photos.json").write_text(json.dumps(all_selected), encoding="utf-8")
    return {
        "panoramax_raw_total": len(pnx_list),
        "panoramax_dedup_selected": len(selected_pnx),
        "wikimedia_selected": len(wm_list),
        "downloaded_new": downloaded,
        "already_cached": cached_ok,
        "download_failed": failed,
        "elapsed_s": round(time.time() - t0, 2),
    }


# =============================================================================
# STEP 3: CACHE ISLAND-WIDE 2024 6-INCH AERIAL ORTHOIMAGERY (100% OF STREETS)
# =============================================================================
def step_cache_ortho_tiles(max_workers: int = 10, force: bool = False) -> dict[str, Any]:
    _ensure_dirs()
    t0 = time.time()
    if not CSCL_PATH.is_file():
        step_acquire_gis()
    cscl = json.loads(CSCL_PATH.read_text(encoding="utf-8"))

    # Collect EVERY 504m x 504m cell touched by any Staten Island street segment (+ 60m corridor buffer)
    needed_cells: set[tuple[int, int]] = set()
    for r in cscl:
        g = r.get("the_geom")
        if not g:
            continue
        geom = shape(g)
        minx, miny, maxx, maxy = geom.bounds
        e0, n0, _ = wgs84_to_epsg32118(miny, minx, 0.0)
        e1, n1, _ = wgs84_to_epsg32118(maxy, maxx, 0.0)
        gx0, gy0 = _ortho_cell_for_en(min(e0, e1) - 80.0, min(n0, n1) - 80.0)
        gx1, gy1 = _ortho_cell_for_en(max(e0, e1) + 80.0, max(n0, n1) + 80.0)
        for gx in range(gx0, gx1 + 1):
            for gy in range(gy0, gy1 + 1):
                needed_cells.add((gx, gy))

    sorted_cells = sorted(needed_cells)
    print(f"[Step 3] Caching NYS ITS 2024 6-inch Public-Domain Ortho ({len(sorted_cells)} tiles @ 504m / {ORTHO_PX}px)...", flush=True)

    def _dl_cell(cell: tuple[int, int]) -> tuple[tuple[int, int], bool, bool, int]:
        gx, gy = cell
        out_p = ORTHO_DIR / f"o_{gx:03d}_{gy:03d}.jpg"
        if (not force) and out_p.is_file() and out_p.stat().st_size > 12000:
            return (cell, True, True, out_p.stat().st_size)
        e0, n0, e1, n1 = _ortho_bbox_for_cell(gx, gy)
        url = (
            "https://orthos.its.ny.gov/arcgis/rest/services/wms/2024/MapServer/export?"
            f"bbox={e0:.2f},{n0:.2f},{e1:.2f},{n1:.2f}&bboxSR=32118&imageSR=32118"
            f"&size={ORTHO_PX},{ORTHO_PX}&format=jpg&f=image"
        )
        try:
            blob = _http_get(url, timeout=35, retries=4)
            if not blob.startswith(b"\xff\xd8"):
                return (cell, False, False, 0)
            out_p.write_bytes(blob)
            return (cell, True, False, len(blob))
        except Exception:
            return (cell, False, False, 0)

    ok_new = 0
    ok_cached = 0
    failed = 0
    total_bytes = 0
    tile_records: list[dict[str, Any]] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as ex:
        futs = [ex.submit(_dl_cell, c) for c in sorted_cells]
        for idx, fut in enumerate(concurrent.futures.as_completed(futs), start=1):
            cell, ok, was_cached, sz = fut.result()
            gx, gy = cell
            e0, n0, e1, n1 = _ortho_bbox_for_cell(gx, gy)
            if ok:
                total_bytes += sz
                if was_cached:
                    ok_cached += 1
                else:
                    ok_new += 1
                tile_records.append({
                    "cell_id": f"o_{gx:03d}_{gy:03d}",
                    "gx": gx,
                    "gy": gy,
                    "bbox_epsg32118": [e0, n0, e1, n1],
                    "rel_path": f"ortho_2024/o_{gx:03d}_{gy:03d}.jpg",
                    "size_bytes": sz,
                })
            else:
                failed += 1
            if idx % 50 == 0 or idx == len(futs):
                print(
                    f"  Ortho progress: {idx}/{len(futs)} (new={ok_new}, cached={ok_cached}, fail={failed}, "
                    f"total={total_bytes/1048576:.1f} MB)",
                    flush=True,
                )

    (RAW_DIR / "ortho_tiles_index.json").write_text(json.dumps(sorted(tile_records, key=lambda x: x["cell_id"]), indent=2), encoding="utf-8")
    return {
        "needed_cells": len(sorted_cells),
        "downloaded_new": ok_new,
        "already_cached": ok_cached,
        "failed": failed,
        "total_mb": round(total_bytes / 1048576.0, 2),
        "elapsed_s": round(time.time() - t0, 2),
    }


# =============================================================================
# STEP 4: BUILD AI / PROCEDURAL STREET DATABASE, GEOPACKAGE & GRAMMAR
# =============================================================================
def _init_street_gpkg(path: Path) -> sqlite3.Connection:
    if path.exists():
        path.unlink()
    conn = sqlite3.connect(str(path))
    conn.execute("PRAGMA application_id = 1196444487")
    conn.execute("PRAGMA user_version = 10300")
    conn.executescript(
        """
        CREATE TABLE gpkg_spatial_ref_sys (
            srs_name TEXT NOT NULL,
            srs_id INTEGER NOT NULL PRIMARY KEY,
            organization TEXT NOT NULL,
            organization_coordsys_id INTEGER NOT NULL,
            definition TEXT NOT NULL,
            description TEXT
        );
        INSERT INTO gpkg_spatial_ref_sys VALUES
            ('Undefined cartesian SRS', -1, 'NONE', -1, 'undefined', NULL),
            ('Undefined geographic SRS', 0, 'NONE', 0, 'undefined', NULL),
            ('WGS 84 geodetic', 4326, 'EPSG', 4326, 'GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,298.257223563]],PRIMEM["Greenwich",0],UNIT["degree",0.0174532925199433]]', NULL),
            ('NAD83 / New York Long Island', 32118, 'EPSG', 32118, 'PROJCS["NAD83 / New York Long Island",GEOGCS["NAD83",DATUM["North_American_Datum_1983",SPHEROID["GRS 1980",6378137,298.257222101]],PRIMEM["Greenwich",0],UNIT["degree",0.0174532925199433]],PROJECTION["Lambert_Conformal_Conic_2SP"],PARAMETER["standard_parallel_1",41.03333333333333],PARAMETER["standard_parallel_2",40.66666666666667],PARAMETER["latitude_of_origin",40.16666666666666],PARAMETER["central_meridian",-74],PARAMETER["false_easting",300000],PARAMETER["false_northing",0],UNIT["metre",1]]', 'Canonical Project Atlas CRS');

        CREATE TABLE gpkg_contents (
            table_name TEXT NOT NULL PRIMARY KEY,
            data_type TEXT NOT NULL,
            identifier TEXT UNIQUE,
            description TEXT DEFAULT '',
            last_change DATETIME NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
            min_x DOUBLE, min_y DOUBLE, max_x DOUBLE, max_y DOUBLE,
            srs_id INTEGER
        );
        CREATE TABLE gpkg_geometry_columns (
            table_name TEXT NOT NULL,
            column_name TEXT NOT NULL,
            geometry_type_name TEXT NOT NULL,
            srs_id INTEGER NOT NULL,
            z TINYINT NOT NULL,
            m TINYINT NOT NULL,
            CONSTRAINT pk_gc PRIMARY KEY (table_name, column_name)
        );
        CREATE TABLE gpkg_extensions (
            table_name TEXT, column_name TEXT, extension_name TEXT NOT NULL,
            definition TEXT NOT NULL, scope TEXT NOT NULL
        );

        CREATE TABLE street_segments (
            fid INTEGER PRIMARY KEY AUTOINCREMENT,
            physicalid TEXT NOT NULL,
            full_street_name TEXT NOT NULL,
            street_slug TEXT NOT NULL,
            zip_code TEXT,
            rw_type TEXT,
            trafdir TEXT,
            street_width_m REAL,
            travel_lanes INTEGER,
            park_lanes INTEGER,
            posted_speed_mph INTEGER,
            segment_length_m REAL,
            bearing_deg REAL,
            center_lat REAL,
            center_lon REAL,
            epsg32118_e REAL,
            epsg32118_n REAL,
            fivem_x REAL,
            fivem_y REAL,
            fivem_z REAL,
            slope_pct REAL,
            tile_id TEXT,
            assigned_worktree TEXT,
            ortho_cell_id TEXT,
            building_count INTEGER,
            dominant_arch_category TEXT,
            median_height_m REAL,
            median_floors REAL,
            median_year_built INTEGER,
            tree_count INTEGER,
            dominant_tree_species TEXT,
            signal_count INTEGER,
            open_photo_count INTEGER,
            nearest_photo_ids_json TEXT,
            arch_mix_json TEXT,
            google_maps_inspect_url TEXT,
            geom BLOB NOT NULL
        );

        CREATE TABLE named_streets (
            fid INTEGER PRIMARY KEY AUTOINCREMENT,
            street_slug TEXT UNIQUE NOT NULL,
            full_street_name TEXT NOT NULL,
            segment_count INTEGER,
            total_length_m REAL,
            zips_json TEXT,
            worktrees_json TEXT,
            tile_ids_json TEXT,
            road_class TEXT,
            median_width_m REAL,
            median_lanes REAL,
            median_speed_mph REAL,
            median_slope_pct REAL,
            center_lat REAL,
            center_lon REAL,
            fivem_x REAL,
            fivem_y REAL,
            fivem_z REAL,
            building_count INTEGER,
            dominant_arch_category TEXT,
            arch_mix_json TEXT,
            median_bldg_height_m REAL,
            median_bldg_floors REAL,
            median_year_built INTEGER,
            tree_count INTEGER,
            trees_per_100m REAL,
            dominant_tree_species TEXT,
            signal_count INTEGER,
            open_photo_count INTEGER,
            sample_photo_rel_paths_json TEXT,
            card_rel_path TEXT,
            ortho_cells_json TEXT,
            google_maps_inspect_url TEXT,
            geom BLOB NOT NULL
        );

        CREATE TABLE street_level_photos (
            fid INTEGER PRIMARY KEY AUTOINCREMENT,
            photo_id TEXT UNIQUE NOT NULL,
            source TEXT NOT NULL,
            license TEXT NOT NULL,
            attribution TEXT,
            captured_date TEXT,
            lat REAL,
            lon REAL,
            epsg32118_e REAL,
            epsg32118_n REAL,
            fivem_x REAL,
            fivem_y REAL,
            heading_deg REAL,
            matched_physicalid TEXT,
            matched_street_name TEXT,
            matched_street_slug TEXT,
            distance_to_street_m REAL,
            tile_id TEXT,
            remote_url TEXT,
            local_image_rel TEXT,
            geom BLOB NOT NULL
        );

        CREATE VIRTUAL TABLE rtree_street_segments_geom USING rtree(id, minx, maxx, miny, maxy);
        CREATE VIRTUAL TABLE rtree_named_streets_geom USING rtree(id, minx, maxx, miny, maxy);
        CREATE VIRTUAL TABLE rtree_street_level_photos_geom USING rtree(id, minx, maxx, miny, maxy);
        """
    )
    return conn


def _register_gpkg_layer(conn: sqlite3.Connection, table: str, geom_type: str, bbox: tuple[float, float, float, float]) -> None:
    conn.execute(
        "INSERT INTO gpkg_contents VALUES (?, 'features', ?, ?, strftime('%Y-%m-%dT%H:%M:%fZ','now'), ?, ?, ?, ?, 32118)",
        (table, table, f"Project Atlas Staten Island {table}", bbox[0], bbox[1], bbox[2], bbox[3]),
    )
    conn.execute("INSERT INTO gpkg_geometry_columns VALUES (?, 'geom', ?, 32118, 0, 0)", (table, geom_type))
    conn.execute(
        "INSERT INTO gpkg_extensions VALUES (?, 'geom', 'gpkg_rtree_index', 'http://www.geopackage.org/spec120/#extension_rtree', 'write-only')",
        (table,),
    )


def _line_bearing_deg(line: LineString) -> float:
    c = list(line.coords)
    if len(c) < 2:
        return 0.0
    dx = c[-1][0] - c[0][0]
    dy = c[-1][1] - c[0][1]
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        return 0.0
    # Compass bearing clockwise from North (0..180 for undirected street axis)
    ang = (math.degrees(math.atan2(dx, dy)) + 360.0) % 180.0
    return round(ang, 2)


def step_build_database() -> dict[str, Any]:
    _ensure_dirs()
    t0 = time.time()
    print("[Step 4] Building AI-readable Staten Island Street Database & Procedural Grammar...", flush=True)

    cscl = json.loads(CSCL_PATH.read_text(encoding="utf-8"))
    trees = json.loads(TREES_PATH.read_text(encoding="utf-8")) if TREES_PATH.is_file() else []
    photos_path = RAW_DIR / "curated_open_photos.json"
    photos = json.loads(photos_path.read_text(encoding="utf-8")) if photos_path.is_file() else []

    reg = WorktreeOwnershipRegistry()

    # Load 114,054 Staten Island buildings from our Phase 0 GeoPackage for fast spatial join!
    print("  Loading 114,054 Staten Island buildings into R-Tree...", flush=True)
    b_pts: list[Point] = []
    b_meta: list[tuple[str, float, float, int]] = []
    if FULL_GPKG_PATH.is_file():
        bconn = sqlite3.connect(str(FULL_GPKG_PATH))
        for row in bconn.execute(
            "SELECT epsg32118_e_m, epsg32118_n_m, architectural_category, height_m, floor_count, year_built FROM buildings"
        ):
            be, bn = row[0], row[1]
            if be is None or bn is None:
                continue
            b_pts.append(Point(float(be), float(bn)))
            b_meta.append((
                str(row[2] or "residential_general"),
                float(row[3] or 0.0),
                float(row[4] or 0.0),
                int(row[5] or 0),
            ))
        bconn.close()
    b_tree = STRtree(b_pts) if b_pts else None
    print(f"  Indexed {len(b_pts)} buildings.", flush=True)

    # Load 105k Street Trees into R-Tree (vectorized CRS transform for speed!)
    print("  Projecting & indexing Staten Island street trees...", flush=True)
    from pyproj import Transformer
    tf_wgs_to_32118 = Transformer.from_crs("EPSG:4326", "EPSG:32118", always_xy=True)

    t_lons, t_lats, t_spcs = [], [], []
    for tr in trees:
        try:
            la, lo = float(tr["latitude"]), float(tr["longitude"])
            t_lats.append(la)
            t_lons.append(lo)
            t_spcs.append(str(tr.get("spc_common") or "unknown").strip().lower() or "unknown")
        except Exception:
            continue
    t_pts: list[Point] = []
    if t_lons:
        te_arr, tn_arr = tf_wgs_to_32118.transform(np.asarray(t_lons), np.asarray(t_lats))
        t_pts = [Point(float(x), float(y)) for x, y in zip(te_arr, tn_arr)]
    t_tree = STRtree(t_pts) if t_pts else None
    print(f"  Indexed {len(t_pts)} trees.", flush=True)

    # Load local OSM Traffic Signals into R-Tree
    sig_pts: list[Point] = []
    sig_p = EXISTING_RAW_GIS_DIR / "staten_island_osm_signals.json"
    if sig_p.is_file():
        try:
            sdata = json.loads(sig_p.read_text(encoding="utf-8"))
            els = sdata.get("elements") if isinstance(sdata, dict) else (sdata if isinstance(sdata, list) else [])
            slons, slats = [], []
            for el in els:
                la = el.get("lat")
                lo = el.get("lon")
                if la is not None and lo is not None:
                    slats.append(float(la))
                    slons.append(float(lo))
            if slons:
                se_arr, sn_arr = tf_wgs_to_32118.transform(np.asarray(slons), np.asarray(slats))
                sig_pts = [Point(float(x), float(y)) for x, y in zip(se_arr, sn_arr)]
        except Exception:
            pass
    sig_tree = STRtree(sig_pts) if sig_pts else None
    print(f"  Indexed {len(sig_pts)} OSM traffic signals.", flush=True)

    # Project all CSCL segments to EPSG:32118
    print("  Projecting 16,717 CSCL street segments...", flush=True)
    seg_geoms: list[LineString] = []
    seg_rows_raw: list[dict[str, Any]] = []
    for r in cscl:
        g = r.get("the_geom")
        if not g:
            continue
        geom_wgs = shape(g)
        lines_in = list(geom_wgs.geoms) if isinstance(geom_wgs, MultiLineString) else ([geom_wgs] if isinstance(geom_wgs, LineString) else [])
        if not lines_in:
            continue
        # Use longest part if MultiLineString
        best_line = max(lines_in, key=lambda ln: ln.length)
        coords = np.asarray(best_line.coords, dtype=np.float64)
        if len(coords) < 2:
            continue
        ex_arr, ny_arr = tf_wgs_to_32118.transform(coords[:, 0], coords[:, 1])
        proj_line = LineString(np.column_stack([ex_arr, ny_arr]))
        if proj_line.length < 0.5:
            continue
        seg_geoms.append(proj_line)
        seg_rows_raw.append(r)

    seg_tree = STRtree(seg_geoms)

    # Snap open-licensed photos to nearest CSCL street segment (within 65m)
    print(f"  Snapping {len(photos)} open-licensed ground photos to nearest streets...", flush=True)
    photos_by_pid: dict[str, list[dict[str, Any]]] = defaultdict(list)
    photos_by_slug: dict[str, list[dict[str, Any]]] = defaultdict(list)
    snapped_photos: list[dict[str, Any]] = []

    for ph in photos:
        pe = float(ph.get("epsg32118_e") or 0.0)
        pn = float(ph.get("epsg32118_n") or 0.0)
        if pe == 0.0:
            pe, pn, _ = wgs84_to_epsg32118(ph["lat"], ph["lon"], 0.0)
        pt = Point(pe, pn)
        n_idx = int(seg_tree.nearest(pt))
        dist = float(pt.distance(seg_geoms[n_idx]))
        srow = seg_rows_raw[n_idx]
        sname = str(srow.get("full_street_name") or srow.get("stname_label") or "UNNAMED STREET").strip().upper()
        sslug = _slugify(sname)
        pid = str(srow.get("physicalid") or f"seg_{n_idx}")
        fx, fy, _ = epsg32118_to_fivem(pe, pn, 0.0)
        tid = _v32_tile_id(pe, pn)
        rec = {
            **ph,
            "epsg32118_e": round(pe, 3),
            "epsg32118_n": round(pn, 3),
            "fivem_x": round(fx, 3),
            "fivem_y": round(fy, 3),
            "matched_physicalid": pid if dist <= 85.0 else "",
            "matched_street_name": sname if dist <= 85.0 else "",
            "matched_street_slug": sslug if dist <= 85.0 else "",
            "distance_to_street_m": round(dist, 2),
            "tile_id": tid,
        }
        snapped_photos.append(rec)
        if dist <= 85.0 and rec.get("local_image_rel"):
            photos_by_pid[pid].append(rec)
            photos_by_slug[sslug].append(rec)

    # Assemble enriched segment records & aggregate named streets
    conn = _init_street_gpkg(GPKG_PATH)
    named_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    named_lines: dict[str, list[LineString]] = defaultdict(list)

    seg_records_for_jsonl: list[dict[str, Any]] = []
    min_e, min_n, max_e, max_n = 1e12, 1e12, -1e12, -1e12

    print("  Computing architectural, tree, slope & signal profiles per street segment...", flush=True)
    for idx, (line, r) in enumerate(zip(seg_geoms, seg_rows_raw)):
        pid = str(r.get("physicalid") or f"seg_{idx}")
        sname = str(r.get("full_street_name") or r.get("stname_label") or "UNNAMED STREET").strip().upper()
        sslug = _slugify(sname)
        mid = line.interpolate(0.5, normalized=True)
        me, mn = float(mid.x), float(mid.y)
        lat, lon, _ = epsg32118_to_wgs84(me, mn, 0.0)
        z_mid = _fast_sample_dem_m(me, mn)
        z_mid_f = float(z_mid) if z_mid is not None else 5.0
        # Slope from start to end of segment
        c0, c1 = line.coords[0], line.coords[-1]
        z0 = _fast_sample_dem_m(float(c0[0]), float(c0[1]))
        z1 = _fast_sample_dem_m(float(c1[0]), float(c1[1]))
        seg_len = float(line.length)
        slope_pct = round(abs((float(z1) - float(z0)) / max(seg_len, 1.0)) * 100.0, 2) if (z0 is not None and z1 is not None) else 0.0

        fx, fy, fz = epsg32118_to_fivem(me, mn, z_mid_f)
        tid = _v32_tile_id(me, mn)
        gx, gy = _ortho_cell_for_en(me, mn)
        ocell = f"o_{gx:03d}_{gy:03d}"
        wt_id = reg.assign_point_epsg32118(me, mn) or "atlas-environment"

        # Spatial query: buildings within 42m of street segment
        b_buf = line.buffer(42.0)
        arch_c: Counter[str] = Counter()
        b_heights: list[float] = []
        b_floors: list[float] = []
        b_years: list[int] = []
        if b_tree is not None:
            for bi in b_tree.query(b_buf, predicate="intersects"):
                cat, h, fl, yr = b_meta[int(bi)]
                arch_c[cat] += 1
                if h > 0:
                    b_heights.append(h)
                if fl > 0:
                    b_floors.append(fl)
                if 1700 <= yr <= 2026:
                    b_years.append(yr)

        dom_arch = arch_c.most_common(1)[0][0] if arch_c else "open_space_or_corridor"
        med_h = round(float(np.median(b_heights)), 2) if b_heights else 0.0
        med_fl = round(float(np.median(b_floors)), 1) if b_floors else 0.0
        med_yr = int(round(float(np.median(b_years)))) if b_years else 0

        # Spatial query: street trees within 22m
        t_buf = line.buffer(22.0)
        t_c: Counter[str] = Counter()
        t_cnt = 0
        if t_tree is not None:
            for ti in t_tree.query(t_buf, predicate="intersects"):
                t_cnt += 1
                t_c[t_spcs[int(ti)]] += 1
        dom_tree = t_c.most_common(1)[0][0] if t_c else "none"

        # Spatial query: traffic signals within 25m
        sig_cnt = 0
        if sig_tree is not None:
            sig_cnt = len(sig_tree.query(line.buffer(25.0), predicate="intersects"))

        # Roadway attributes
        w_ft = float(r.get("streetwidth") or 0.0)
        w_m = round(w_ft * 0.3048, 2) if w_ft > 0 else 0.0
        tr_lanes = int(float(r.get("number_travel_lanes") or 0))
        pk_lanes = int(float(r.get("number_park_lanes") or 0))
        spd = int(float(r.get("posted_speed") or 25))
        rw_code = str(r.get("rw_type") or "1")
        rw_lbl = RW_TYPE_LABELS.get(rw_code, "street")
        traf = str(r.get("trafdir") or "TW")
        zipc = str(r.get("l_zip") or r.get("r_zip") or "").strip()
        brg = _line_bearing_deg(line)

        seg_phs = photos_by_pid.get(pid, [])
        ph_ids = [p["photo_id"] for p in seg_phs[:12]]
        gmaps_url = f"https://www.google.com/maps/@?api=1&map_action=pano&viewpoint={lat:.6f},{lon:.6f}"

        bnds = line.bounds
        min_e, min_n = min(min_e, bnds[0]), min(min_n, bnds[1])
        max_e, max_n = max(max_e, bnds[2]), max(max_n, bnds[3])

        gblob = to_gpkg_geom_blob(line, srs_id=32118)
        cur = conn.execute(
            """INSERT INTO street_segments (
                physicalid, full_street_name, street_slug, zip_code, rw_type, trafdir,
                street_width_m, travel_lanes, park_lanes, posted_speed_mph, segment_length_m,
                bearing_deg, center_lat, center_lon, epsg32118_e, epsg32118_n,
                fivem_x, fivem_y, fivem_z, slope_pct, tile_id, assigned_worktree, ortho_cell_id,
                building_count, dominant_arch_category, median_height_m, median_floors, median_year_built,
                tree_count, dominant_tree_species, signal_count, open_photo_count,
                nearest_photo_ids_json, arch_mix_json, google_maps_inspect_url, geom
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                pid, sname, sslug, zipc, rw_lbl, traf, w_m, tr_lanes, pk_lanes, spd,
                round(seg_len, 2), brg, round(lat, 6), round(lon, 6), round(me, 3), round(mn, 3),
                round(fx, 3), round(fy, 3), round(fz, 3), slope_pct, tid, wt_id, ocell,
                sum(arch_c.values()), dom_arch, med_h, med_fl, med_yr,
                t_cnt, dom_tree, sig_cnt, len(seg_phs),
                json.dumps(ph_ids), json.dumps(dict(arch_c.most_common(6))), gmaps_url, gblob,
            ),
        )
        fid = cur.lastrowid
        conn.execute("INSERT INTO rtree_street_segments_geom VALUES (?,?,?,?,?)", (fid, bnds[0], bnds[2], bnds[1], bnds[3]))

        srec = {
            "physicalid": pid,
            "full_street_name": sname,
            "street_slug": sslug,
            "zip_code": zipc,
            "road_class": rw_lbl,
            "trafdir": traf,
            "street_width_m": w_m,
            "travel_lanes": tr_lanes,
            "park_lanes": pk_lanes,
            "posted_speed_mph": spd,
            "segment_length_m": round(seg_len, 2),
            "bearing_deg": brg,
            "wgs84": [round(lat, 6), round(lon, 6)],
            "epsg32118": [round(me, 3), round(mn, 3)],
            "fivem_xyz": [round(fx, 3), round(fy, 3), round(fz, 3)],
            "slope_pct": slope_pct,
            "tile_id": tid,
            "assigned_worktree": wt_id,
            "ortho_cell_id": ocell,
            "ortho_rel_path": f"ortho_2024/{ocell}.jpg",
            "building_count": sum(arch_c.values()),
            "dominant_arch_category": dom_arch,
            "arch_mix": dict(arch_c.most_common(6)),
            "median_height_m": med_h,
            "median_floors": med_fl,
            "median_year_built": med_yr,
            "tree_count": t_cnt,
            "dominant_tree_species": dom_tree,
            "signal_count": sig_cnt,
            "open_photo_count": len(seg_phs),
            "open_photos": [
                {
                    "photo_id": p["photo_id"],
                    "source": p["source"],
                    "license": p["license"],
                    "heading_deg": p.get("heading_deg"),
                    "local_image_rel": p.get("local_image_rel", ""),
                }
                for p in seg_phs[:6]
            ],
            "google_maps_inspect_url": gmaps_url,
        }
        seg_records_for_jsonl.append(srec)
        named_groups[sslug].append(srec)
        named_lines[sslug].append(line)

        if (idx + 1) % 3000 == 0 or (idx + 1) == len(seg_geoms):
            print(f"  Segments enriched: {idx + 1}/{len(seg_geoms)}", flush=True)

    # Insert all snapped photos into GeoPackage
    pmin_e, pmin_n, pmax_e, pmax_n = min_e, min_n, max_e, max_n
    for ph in snapped_photos:
        pt = Point(ph["epsg32118_e"], ph["epsg32118_n"])
        pb = to_gpkg_geom_blob(pt, srs_id=32118)
        cur = conn.execute(
            """INSERT INTO street_level_photos (
                photo_id, source, license, attribution, captured_date,
                lat, lon, epsg32118_e, epsg32118_n, fivem_x, fivem_y, heading_deg,
                matched_physicalid, matched_street_name, matched_street_slug,
                distance_to_street_m, tile_id, remote_url, local_image_rel, geom
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                ph["photo_id"], ph["source"], ph["license"], ph.get("attribution", ""),
                ph.get("captured_date", ""), ph["lat"], ph["lon"], ph["epsg32118_e"], ph["epsg32118_n"],
                ph["fivem_x"], ph["fivem_y"], ph.get("heading_deg"),
                ph["matched_physicalid"], ph["matched_street_name"], ph["matched_street_slug"],
                ph["distance_to_street_m"], ph["tile_id"], ph["remote_url"], ph.get("local_image_rel", ""), pb,
            ),
        )
        fid = cur.lastrowid
        conn.execute(
            "INSERT INTO rtree_street_level_photos_geom VALUES (?,?,?,?,?)",
            (fid, ph["epsg32118_e"], ph["epsg32118_e"], ph["epsg32118_n"], ph["epsg32118_n"]),
        )

    # Aggregate 3,505 unique named streets!
    print(f"  Aggregating {len(named_groups)} unique named Staten Island streets...", flush=True)
    named_records: list[dict[str, Any]] = []
    grammar_by_class: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    grammar_arch_by_wt: dict[str, Counter[str]] = defaultdict(Counter)

    for sslug in sorted(named_groups.keys()):
        segs = named_groups[sslug]
        lines = named_lines[sslug]
        sname = segs[0]["full_street_name"]
        tot_len = round(sum(s["segment_length_m"] for s in segs), 2)
        zips = sorted({s["zip_code"] for s in segs if s["zip_code"]})
        wts = sorted({s["assigned_worktree"] for s in segs})
        tids = sorted({s["tile_id"] for s in segs})
        ocells = sorted({s["ortho_cell_id"] for s in segs})
        rclass = Counter(s["road_class"] for s in segs).most_common(1)[0][0]

        widths = [s["street_width_m"] for s in segs if s["street_width_m"] > 0]
        lanes = [s["travel_lanes"] for s in segs if s["travel_lanes"] > 0]
        speeds = [s["posted_speed_mph"] for s in segs if s["posted_speed_mph"] > 0]
        slopes = [s["slope_pct"] for s in segs]

        med_w = round(float(np.median(widths)), 2) if widths else 9.14
        med_l = round(float(np.median(lanes)), 1) if lanes else 2.0
        med_spd = round(float(np.median(speeds)), 0) if speeds else 25.0
        med_slp = round(float(np.median(slopes)), 2) if slopes else 0.0

        arch_tot: Counter[str] = Counter()
        for s in segs:
            for k, v in s["arch_mix"].items():
                arch_tot[k] += v
        dom_arch = arch_tot.most_common(1)[0][0] if arch_tot else "open_space_or_corridor"
        b_cnt = sum(arch_tot.values())
        bh = [s["median_height_m"] for s in segs if s["median_height_m"] > 0]
        bf = [s["median_floors"] for s in segs if s["median_floors"] > 0]
        by = [s["median_year_built"] for s in segs if s["median_year_built"] > 0]
        med_bh = round(float(np.median(bh)), 2) if bh else 0.0
        med_bf = round(float(np.median(bf)), 1) if bf else 0.0
        med_by = int(round(float(np.median(by)))) if by else 0

        tree_tot = sum(s["tree_count"] for s in segs)
        trees_100m = round((tree_tot / max(tot_len, 10.0)) * 100.0, 2)
        tree_sp = Counter(s["dominant_tree_species"] for s in segs if s["dominant_tree_species"] != "none")
        dom_tree = tree_sp.most_common(1)[0][0] if tree_sp else "none"
        sig_tot = sum(s["signal_count"] for s in segs)

        # Representative center segment (middle segment by index)
        mid_seg = segs[len(segs) // 2]
        mlat, mlon = mid_seg["wgs84"]
        mfx, mfy, mfz = mid_seg["fivem_xyz"]
        gmaps_url = f"https://www.google.com/maps/@?api=1&map_action=pano&viewpoint={mlat:.6f},{mlon:.6f}"

        # Matched local open-licensed ground photos for this named street
        st_photos = sorted(
            photos_by_slug.get(sslug, []),
            key=lambda x: (0 if x["source"] == "panoramax" else 1, x["distance_to_street_m"]),
        )
        sample_rels = [p["local_image_rel"] for p in st_photos[:8] if p.get("local_image_rel")]
        card_rel = f"street_cards/{sslug}.jpg"

        multi = MultiLineString(lines)
        mb = multi.bounds
        mblob = to_gpkg_geom_blob(multi, srs_id=32118)
        cur = conn.execute(
            """INSERT INTO named_streets (
                street_slug, full_street_name, segment_count, total_length_m,
                zips_json, worktrees_json, tile_ids_json, road_class,
                median_width_m, median_lanes, median_speed_mph, median_slope_pct,
                center_lat, center_lon, fivem_x, fivem_y, fivem_z,
                building_count, dominant_arch_category, arch_mix_json,
                median_bldg_height_m, median_bldg_floors, median_year_built,
                tree_count, trees_per_100m, dominant_tree_species, signal_count,
                open_photo_count, sample_photo_rel_paths_json, card_rel_path,
                ortho_cells_json, google_maps_inspect_url, geom
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                sslug, sname, len(segs), tot_len, json.dumps(zips), json.dumps(wts), json.dumps(tids),
                rclass, med_w, med_l, med_spd, med_slp, mlat, mlon, mfx, mfy, mfz,
                b_cnt, dom_arch, json.dumps(dict(arch_tot.most_common(6))),
                med_bh, med_bf, med_by, tree_tot, trees_100m, dom_tree, sig_tot,
                len(st_photos), json.dumps(sample_rels), card_rel, json.dumps(ocells), gmaps_url, mblob,
            ),
        )
        fid = cur.lastrowid
        conn.execute("INSERT INTO rtree_named_streets_geom VALUES (?,?,?,?,?)", (fid, mb[0], mb[2], mb[1], mb[3]))

        nrec = {
            "street_slug": sslug,
            "full_street_name": sname,
            "segment_count": len(segs),
            "total_length_m": tot_len,
            "zips": zips,
            "worktrees": wts,
            "tile_ids": tids,
            "road_class": rclass,
            "median_width_m": med_w,
            "median_lanes": med_l,
            "median_speed_mph": med_spd,
            "median_slope_pct": med_slp,
            "center_wgs84": [mlat, mlon],
            "fivem_xyz": [mfx, mfy, mfz],
            "building_count": b_cnt,
            "dominant_arch_category": dom_arch,
            "arch_mix": dict(arch_tot.most_common(6)),
            "median_bldg_height_m": med_bh,
            "median_bldg_floors": med_bf,
            "median_year_built": med_by,
            "tree_count": tree_tot,
            "trees_per_100m": trees_100m,
            "dominant_tree_species": dom_tree,
            "signal_count": sig_tot,
            "open_photo_count": len(st_photos),
            "sample_photo_rel_paths": sample_rels,
            "card_rel_path": card_rel,
            "ortho_cells": ocells,
            "bbox_epsg32118": [round(x, 2) for x in mb],
            "google_maps_inspect_url": gmaps_url,
        }
        named_records.append(nrec)

        grammar_by_class[rclass]["width_m"].append(med_w)
        grammar_by_class[rclass]["lanes"].append(med_l)
        grammar_by_class[rclass]["speed_mph"].append(med_spd)
        grammar_by_class[rclass]["trees_per_100m"].append(trees_100m)
        if med_bh > 0:
            grammar_by_class[rclass]["bldg_height_m"].append(med_bh)
        for w in wts:
            grammar_arch_by_wt[w][dom_arch] += 1

    _register_gpkg_layer(conn, "street_segments", "LINESTRING", (min_e, min_n, max_e, max_n))
    _register_gpkg_layer(conn, "named_streets", "MULTILINESTRING", (min_e, min_n, max_e, max_n))
    _register_gpkg_layer(conn, "street_level_photos", "POINT", (pmin_e, pmin_n, pmax_e, pmax_n))
    conn.commit()
    conn.close()

    # Write AI-readable JSONL catalogs
    with SEGMENTS_JSONL.open("w", encoding="utf-8") as f:
        for rec in seg_records_for_jsonl:
            f.write(json.dumps(rec) + "\n")
    with NAMED_JSONL.open("w", encoding="utf-8") as f:
        for rec in named_records:
            f.write(json.dumps(rec) + "\n")

    # Write procedural street grammar summary
    grammar = {
        "schema_version": "1.0.0",
        "generated_utc": _utc_now(),
        "crs": "EPSG:32118 (NAD83 / NY Long Island meters); FiveM origin=(287000, 45200, 0)",
        "total_segments": len(seg_records_for_jsonl),
        "total_named_streets": len(named_records),
        "total_open_photos_indexed": len(snapped_photos),
        "named_streets_with_open_ground_photos": sum(1 for n in named_records if n["open_photo_count"] > 0),
        "road_class_profiles": {
            rc: {
                "street_count": len(vals["width_m"]),
                "median_width_m": round(float(np.median(vals["width_m"])), 2),
                "p90_width_m": round(float(np.percentile(vals["width_m"], 90)), 2),
                "median_lanes": round(float(np.median(vals["lanes"])), 1),
                "median_speed_mph": round(float(np.median(vals["speed_mph"])), 0),
                "median_trees_per_100m": round(float(np.median(vals["trees_per_100m"])), 2),
                "median_bldg_height_m": round(float(np.median(vals["bldg_height_m"])), 2) if vals["bldg_height_m"] else 0.0,
            }
            for rc, vals in sorted(grammar_by_class.items())
        },
        "dominant_street_architecture_by_worktree": {
            w: dict(cnt.most_common(8)) for w, cnt in sorted(grammar_arch_by_wt.items())
        },
    }
    GRAMMAR_JSON.write_text(json.dumps(grammar, indent=2), encoding="utf-8")

    return {
        "gpkg_mb": round(GPKG_PATH.stat().st_size / 1048576.0, 2),
        "segments_indexed": len(seg_records_for_jsonl),
        "named_streets_indexed": len(named_records),
        "open_photos_indexed": len(snapped_photos),
        "named_streets_with_ground_photos": grammar["named_streets_with_open_ground_photos"],
        "elapsed_s": round(time.time() - t0, 2),
    }


# =============================================================================
# STEP 5: RENDER ALL 3,505 PER-STREET VISUAL SNAPSHOT CARDS (1280x720)
# =============================================================================
def _crop_ortho_region(
    e_min: float,
    n_min: float,
    e_max: float,
    n_max: float,
    out_w: int,
    out_h: int,
    tile_cache: dict[tuple[int, int], Image.Image | None],
) -> Image.Image:
    """Stitch & crop an exact EPSG:32118 bounding box directly from cached 2048px 2024 orthos."""
    # Expand bbox to match target aspect ratio without distortion
    bw = max(e_max - e_min, 20.0)
    bh = max(n_max - n_min, 20.0)
    target_ar = out_w / float(out_h)
    cur_ar = bw / bh
    ce = 0.5 * (e_min + e_max)
    cn = 0.5 * (n_min + n_max)
    if cur_ar < target_ar:
        bw = bh * target_ar
    else:
        bh = bw / target_ar
    e0, e1 = ce - 0.5 * bw, ce + 0.5 * bw
    n0, n1 = cn - 0.5 * bh, cn + 0.5 * bh

    gx0, gy0 = _ortho_cell_for_en(e0, n0)
    gx1, gy1 = _ortho_cell_for_en(e1, n1)
    # Cap tile span to prevent huge memory allocations on 15km expressways (sample representative middle window!)
    if (gx1 - gx0 + 1) * (gy1 - gy0 + 1) > 16:
        # Fallback to 420m window centered on street midpoint
        hw = 210.0 * target_ar
        hh = 210.0
        e0, e1 = ce - hw, ce + hw
        n0, n1 = cn - hh, cn + hh
        gx0, gy0 = _ortho_cell_for_en(e0, n0)
        gx1, gy1 = _ortho_cell_for_en(e1, n1)

    canvas = Image.new("RGB", (out_w, out_h), (24, 30, 38))
    scale_x = out_w / (e1 - e0)
    scale_y = out_h / (n1 - n0)

    for gx in range(gx0, gx1 + 1):
        for gy in range(gy0, gy1 + 1):
            key = (gx, gy)
            if key not in tile_cache:
                tp = ORTHO_DIR / f"o_{gx:03d}_{gy:03d}.jpg"
                if tp.is_file():
                    try:
                        # Keep LRU cache bounded
                        if len(tile_cache) > 48:
                            tile_cache.clear()
                        tile_cache[key] = Image.open(tp).convert("RGB")
                    except Exception:
                        tile_cache[key] = None
                else:
                    tile_cache[key] = None
            im = tile_cache[key]
            if im is None:
                continue
            te0, tn0, te1, tn1 = _ortho_bbox_for_cell(gx, gy)
            # Intersection in world meters
            ie0 = max(e0, te0)
            ie1 = min(e1, te1)
            in0 = max(n0, tn0)
            in1 = min(n1, tn1)
            if ie1 <= ie0 or in1 <= in0:
                continue
            # Source pixel crop (note Y flips: north is y=0!)
            sx0 = int(round(((ie0 - te0) / ORTHO_TILE_M) * im.width))
            sx1 = int(round(((ie1 - te0) / ORTHO_TILE_M) * im.width))
            sy0 = int(round(((tn1 - in1) / ORTHO_TILE_M) * im.height))
            sy1 = int(round(((tn1 - in0) / ORTHO_TILE_M) * im.height))
            if sx1 <= sx0 or sy1 <= sy0:
                continue
            crop = im.crop((sx0, sy0, sx1, sy1))
            dx0 = int(round((ie0 - e0) * scale_x))
            dy0 = int(round((n1 - in1) * scale_y))
            dw = max(1, int(round((ie1 - ie0) * scale_x)))
            dh = max(1, int(round((in1 - in0) * scale_y)))
            crop_r = crop.resize((dw, dh), Image.Resampling.BILINEAR)
            canvas.paste(crop_r, (dx0, dy0))

    return canvas, (e0, n0, e1, n1)


def step_render_street_cards(force: bool = False, limit: int | None = None) -> dict[str, Any]:
    _ensure_dirs()
    t0 = time.time()
    print("[Step 5] Rendering per-street visual reference cards (1280x720) for ALL Staten Island streets...", flush=True)

    conn = sqlite3.connect(str(GPKG_PATH))
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM named_streets ORDER BY street_slug").fetchall()
    conn.close()
    if limit:
        rows = rows[:limit]

    # Open Phase 0 building GeoPackage for fast R-Tree footprint overlay drawing!
    bconn = sqlite3.connect(str(FULL_GPKG_PATH)) if FULL_GPKG_PATH.is_file() else None

    try:
        font_title = ImageFont.truetype("arialbd.ttf", 22)
        font_sub = ImageFont.truetype("arial.ttf", 14)
        font_small = ImageFont.truetype("consola.ttf", 13)
    except Exception:
        font_title = ImageFont.load_default()
        font_sub = ImageFont.load_default()
        font_small = ImageFont.load_default()

    tile_cache: dict[tuple[int, int], Image.Image | None] = {}
    rendered = 0
    skipped = 0
    with_ground_photo = 0

    for idx, row in enumerate(rows, start=1):
        slug = row["street_slug"]
        out_p = CARDS_DIR / f"{slug}.jpg"
        if (not force) and out_p.is_file() and out_p.stat().st_size > 10000:
            skipped += 1
            continue

        geom = from_gpkg_geom_blob(row["geom"])
        b_e0, b_n0, b_e1, b_n1 = geom.bounds
        span = max(b_e1 - b_e0, b_n1 - b_n0)
        # If street > 900m long (major boulevard), focus left aerial on a crisp 480m representative corridor around midpoint
        ce, cn, _ = wgs84_to_epsg32118(row["center_lat"], row["center_lon"], 0.0)
        if span > 900.0:
            ae0, an0, ae1, an1 = ce - 260.0, cn - 220.0, ce + 260.0, cn + 220.0
        else:
            pad = max(55.0, span * 0.25)
            ae0, an0, ae1, an1 = b_e0 - pad, b_n0 - pad, b_e1 + pad, b_n1 + pad

        # Card layout: 1280 x 720
        # Top header bar: 54px | Bottom procedural HUD strip: 86px | Middle height: 580px
        # Left panel (740x580): 2024 6-inch Aerial Corridor + Footprints + Street Centerline
        # Right panel (520x580): Open-Licensed Ground Street Photo(s) OR 110m High-Zoom Intersection Ortho
        card = Image.new("RGB", (1280, 720), (16, 20, 28))
        left_im, (we0, wn0, we1, wn1) = _crop_ortho_region(ae0, an0, ae1, an1, 740, 580, tile_cache)

        # Draw subtle building footprints & highlighted street centerline on left aerial!
        overlay = left_im.convert("RGBA")
        odraw = ImageDraw.Draw(overlay, "RGBA")
        sx = 740.0 / (we1 - we0)
        sy = 580.0 / (wn1 - wn0)

        def _w2px(e: float, n: float) -> tuple[float, float]:
            return ((e - we0) * sx, (wn1 - n) * sy)

        if bconn is not None:
            brows = bconn.execute(
                """SELECT b.architectural_category, b.geom
                   FROM buildings b JOIN rtree_buildings_geom r ON b.fid = r.id
                   WHERE r.maxx >= ? AND r.minx <= ? AND r.maxy >= ? AND r.miny <= ?
                   LIMIT 350""",
                (we0, we1, wn0, wn1),
            ).fetchall()
            for bcat, bblob in brows:
                bg = from_gpkg_geom_blob(bblob)
                if bg is None:
                    continue
                polys = list(bg.geoms) if isinstance(bg, MultiPolygon) else ([bg] if isinstance(bg, Polygon) else [])
                col = ARCH_COLORS_RGB.get(str(bcat or ""), (130, 190, 230))
                for poly in polys:
                    pts = [_w2px(x, y) for x, y in poly.exterior.coords]
                    if len(pts) >= 3:
                        odraw.polygon(pts, fill=(col[0], col[1], col[2], 52), outline=(col[0], col[1], col[2], 195))

        # Highlight target street centerline in bright cyan-yellow
        lines = list(geom.geoms) if isinstance(geom, MultiLineString) else ([geom] if isinstance(geom, LineString) else [])
        for ln in lines:
            pts = [_w2px(x, y) for x, y in ln.coords]
            if len(pts) >= 2:
                odraw.line(pts, fill=(0, 0, 0, 200), width=6)
                odraw.line(pts, fill=(255, 224, 64, 245), width=3)

        # Midpoint crosshair
        mx, my = _w2px(ce, cn)
        odraw.ellipse((mx - 7, my - 7, mx + 7, my + 7), fill=(255, 64, 80, 220), outline=(255, 255, 255, 255), width=2)
        card.paste(overlay.convert("RGB"), (10, 56))

        # Right panel (520x580 at x=754, y=56): open ground photo(s) OR explicit 110m close-up ortho
        photo_rels = json.loads(row["sample_photo_rel_paths_json"] or "[]")
        valid_photos = [ATLAS_ROOT / pr for pr in photo_rels if (ATLAS_ROOT / pr).is_file()]
        draw = ImageDraw.Draw(card)

        if valid_photos:
            with_ground_photo += 1
            # Show up to 2 ground-level street photos stacked cleanly (or 1 large + 1 close-up ortho)
            if len(valid_photos) >= 2:
                for pi, vp in enumerate(valid_photos[:2]):
                    pim = ImageOps.fit(Image.open(vp).convert("RGB"), (516, 286), Image.Resampling.LANCZOS)
                    card.paste(pim, (754, 56 + pi * 294))
                    src_tag = "PANORAMAX CC-BY-SA" if "pnx_" in vp.name else "WIKIMEDIA COMMONS"
                    draw.rectangle((754, 56 + pi * 294, 965, 78 + pi * 294), fill=(12, 16, 24))
                    draw.text((760, 60 + pi * 294), f"GROUND VIEW #{pi+1} | {src_tag}", fill=(120, 235, 165), font=font_small)
            else:
                pim = ImageOps.fit(Image.open(valid_photos[0]).convert("RGB"), (516, 330), Image.Resampling.LANCZOS)
                card.paste(pim, (754, 56))
                src_tag = "PANORAMAX CC-BY-SA" if "pnx_" in valid_photos[0].name else "WIKIMEDIA COMMONS"
                draw.rectangle((754, 56, 980, 78), fill=(12, 16, 24))
                draw.text((760, 60), f"GROUND VIEW | {src_tag}", fill=(120, 235, 165), font=font_small)

                # Bottom right: 100m crisp detail zoom
                zoom_im, _ = _crop_ortho_region(ce - 58.0, cn - 36.0, ce + 58.0, cn + 36.0, 516, 242, tile_cache)
                card.paste(zoom_im, (754, 394))
                draw.rectangle((754, 394, 1020, 416), fill=(12, 16, 24))
                draw.text((760, 398), "NYS 2024 6-IN AERIAL DETAIL (116m)", fill=(255, 224, 96), font=font_small)
        else:
            # No open-licensed ground photo yet -> show honest 110m high-zoom intersection detail + 250m context!
            zoom_im, _ = _crop_ortho_region(ce - 56.0, cn - 56.0, ce + 56.0, cn + 56.0, 516, 516, tile_cache)
            card.paste(zoom_im, (754, 56))
            draw.rectangle((754, 576, 1270, 636), fill=(26, 32, 44))
            draw.text((764, 584), "OPEN STREET-LEVEL PHOTO: NONE IN ARCHIVE YET", fill=(255, 180, 80), font=font_small)
            draw.text((764, 606), "Showing NYS 2024 6-inch Public-Domain Ortho Closeup (112m)", fill=(185, 198, 215), font=font_small)

        # Header bar
        draw.rectangle((0, 0, 1280, 52), fill=(12, 16, 24))
        zips = ",".join(json.loads(row["zips_json"] or "[]")[:3]) or "SI"
        wts = ",".join(json.loads(row["worktrees_json"] or "[]")[:2])
        draw.text((14, 12), f"{row['full_street_name']}  (Staten Island, NY {zips})", fill=(245, 248, 255), font=font_title)
        draw.text(
            (850, 18),
            f"{row['road_class'].upper()} | {row['segment_count']} segs | {row['total_length_m']:.0f} m | {wts}",
            fill=(140, 210, 255),
            font=font_sub,
        )

        # Bottom procedural design dossier strip (human + OCR/AI readable)
        draw.rectangle((0, 642, 1280, 720), fill=(12, 16, 24))
        line1 = (
            f"ROAD: width={row['median_width_m']}m  lanes={row['median_lanes']}  speed={int(row['median_speed_mph'])}mph  "
            f"slope={row['median_slope_pct']}%  signals={row['signal_count']}  |  "
            f"TREES: {row['tree_count']} ({row['trees_per_100m']}/100m, {row['dominant_tree_species']})"
        )
        line2 = (
            f"ARCH: dominant={row['dominant_arch_category']} ({row['building_count']} bldgs)  "
            f"med_height={row['median_bldg_height_m']}m  med_floors={row['median_bldg_floors']}  med_year={row['median_year_built']}  |  "
            f"OPEN PHOTOS: {row['open_photo_count']}"
        )
        line3 = (
            f"COORDS: WGS84=({row['center_lat']:.5f}, {row['center_lon']:.5f})  "
            f"FiveM=({row['fivem_x']:.1f}, {row['fivem_y']:.1f}, {row['fivem_z']:.1f})  |  "
            f"SOURCES: NYS ITS 2024 Ortho (PD) + NYC CSCL/PLUTO/Trees + Panoramax/Wikimedia"
        )
        draw.text((14, 650), line1[:155], fill=(232, 238, 248), font=font_small)
        draw.text((14, 672), line2[:155], fill=(165, 230, 185), font=font_small)
        draw.text((14, 694), line3[:155], fill=(155, 180, 210), font=font_small)

        card.save(out_p, format="JPEG", quality=84, optimize=True)
        rendered += 1

        if idx % 250 == 0 or idx == len(rows):
            print(f"  Street cards rendered: {idx}/{len(rows)} (new={rendered}, skipped={skipped}, with_ground_photo={with_ground_photo})", flush=True)

    if bconn is not None:
        bconn.close()

    return {
        "total_streets": len(rows),
        "rendered_new": rendered,
        "skipped_existing": skipped,
        "cards_with_open_ground_photo": with_ground_photo,
        "elapsed_s": round(time.time() - t0, 2),
    }


# =============================================================================
# STEP 6: BUILD INTERACTIVE STATEN ISLAND STREET REFERENCE ATLAS WEB MAP
# =============================================================================
def step_build_webmap() -> dict[str, Any]:
    _ensure_dirs()
    t0 = time.time()
    print("[Step 6] Generating Interactive Staten Island Street Reference Atlas Web Map...", flush=True)

    from pyproj import Transformer
    tf_32118_to_wgs = Transformer.from_crs("EPSG:32118", "EPSG:4326", always_xy=True)

    conn = sqlite3.connect(str(GPKG_PATH))
    conn.row_factory = sqlite3.Row

    # Export simplified WGS84 GeoJSON of all 3,505 named streets (compact & super fast in browser!)
    feats: list[dict[str, Any]] = []
    for row in conn.execute("SELECT * FROM named_streets ORDER BY full_street_name"):
        g = from_gpkg_geom_blob(row["geom"])
        lines = list(g.geoms) if isinstance(g, MultiLineString) else ([g] if isinstance(g, LineString) else [])
        wgs_lines = []
        for ln in lines:
            simp = ln.simplify(2.5, preserve_topology=False)
            c = np.asarray(simp.coords, dtype=np.float64)
            lons, lats = tf_32118_to_wgs.transform(c[:, 0], c[:, 1])
            wgs_lines.append([[round(float(x), 5), round(float(y), 5)] for x, y in zip(lons, lats)])
        feats.append({
            "type": "Feature",
            "geometry": {"type": "MultiLineString", "coordinates": wgs_lines},
            "properties": {
                "slug": row["street_slug"],
                "name": row["full_street_name"],
                "segs": row["segment_count"],
                "len_m": row["total_length_m"],
                "cls": row["road_class"],
                "w_m": row["median_width_m"],
                "lanes": row["median_lanes"],
                "spd": int(row["median_speed_mph"]),
                "slp": row["median_slope_pct"],
                "arch": row["dominant_arch_category"],
                "bldgs": row["building_count"],
                "bh": row["median_bldg_height_m"],
                "bf": row["median_bldg_floors"],
                "yr": row["median_year_built"],
                "trees": row["tree_count"],
                "tspc": row["dominant_tree_species"],
                "sigs": row["signal_count"],
                "ph": row["open_photo_count"],
                "photos": json.loads(row["sample_photo_rel_paths_json"] or "[]")[:4],
                "card": row["card_rel_path"],
                "fx": row["fivem_x"],
                "fy": row["fivem_y"],
                "fz": row["fivem_z"],
                "lat": row["center_lat"],
                "lon": row["center_lon"],
                "gmaps": row["google_maps_inspect_url"],
            },
        })

    # Export GeoJSON of all cached local open-licensed street-level photos
    pfeats: list[dict[str, Any]] = []
    for prow in conn.execute("SELECT * FROM street_level_photos WHERE local_image_rel != ''"):
        pfeats.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [round(float(prow["lon"]), 5), round(float(prow["lat"]), 5)]},
            "properties": {
                "id": prow["photo_id"],
                "src": prow["source"],
                "lic": prow["license"],
                "dt": prow["captured_date"][:10],
                "hdg": prow["heading_deg"],
                "st": prow["matched_street_name"],
                "img": prow["local_image_rel"],
            },
        })
    conn.close()

    (WEBMAP_DIR / "named_streets.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": feats}), encoding="utf-8")
    (WEBMAP_DIR / "photos.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": pfeats}), encoding="utf-8")

    # Self-contained interactive HTML explorer (serves cleanly from ATLAS_ROOT via serve_atlas.py!)
    html = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>Project Atlas — Staten Island Street-by-Street Visual & Procedural Reference Atlas</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
  * { box-sizing: border-box; }
  body { margin: 0; font-family: Inter, Segoe UI, system-ui, sans-serif; background: #0d1117; color: #e6edf3; display: flex; height: 100vh; overflow: hidden; }
  #sidebar { width: 470px; background: #131922; border-right: 1px solid #263042; display: flex; flex-direction: column; overflow: hidden; }
  #header { padding: 14px 16px; border-bottom: 1px solid #263042; background: #0f141d; }
  #header h1 { margin: 0 0 4px; font-size: 16px; color: #7cc4ff; }
  #header .sub { font-size: 12px; color: #8b9bb4; }
  #searchbar { padding: 10px 14px; border-bottom: 1px solid #263042; display: flex; gap: 8px; }
  #q { flex: 1; padding: 8px 10px; border-radius: 6px; border: 1px solid #303d52; background: #0d1117; color: #fff; font-size: 13px; }
  #filterPh { padding: 6px 8px; border-radius: 6px; border: 1px solid #303d52; background: #0d1117; color: #c9d4e4; font-size: 12px; }
  #list { max-height: 210px; overflow-y: auto; border-bottom: 1px solid #263042; }
  .item { padding: 7px 14px; border-bottom: 1px solid #1d2635; cursor: pointer; font-size: 12.5px; display: flex; justify-content: space-between; }
  .item:hover { background: #1c2738; }
  .badge { font-size: 11px; padding: 1px 6px; border-radius: 10px; background: #1f334d; color: #8ad0ff; }
  .badge.ph { background: #1b402c; color: #7ef0a8; }
  #detail { flex: 1; overflow-y: auto; padding: 12px 14px; }
  #detail img.card { width: 100%; border-radius: 6px; border: 1px solid #2a364a; margin-bottom: 10px; }
  .pgrid { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; margin-bottom: 10px; }
  .pgrid img { width: 100%; height: 118px; object-fit: cover; border-radius: 5px; border: 1px solid #2a364a; cursor: pointer; }
  .kv { font-size: 12px; line-height: 1.55; color: #c4d0e0; background: #0e131b; padding: 10px; border-radius: 6px; border: 1px solid #222d3e; font-family: Consolas, monospace; }
  .btns { display: flex; gap: 8px; margin: 8px 0 10px; flex-wrap: wrap; }
  .btn { font-size: 12px; padding: 6px 10px; border-radius: 5px; background: #1d4ed8; color: #fff; text-decoration: none; border: none; cursor: pointer; }
  .btn.alt { background: #263348; }
  #map { flex: 1; }
</style>
</head>
<body>
<div id="sidebar">
  <div id="header">
    <h1>Staten Island Street Reference Atlas</h1>
    <div class="sub" id="stats">Loading 3,505 streets &amp; open-licensed photos...</div>
  </div>
  <div id="searchbar">
    <input id="q" placeholder="Search any Staten Island street (e.g. BAY, HYLAN, VICTORY)..." />
    <select id="filterPh">
      <option value="all">All Streets</option>
      <option value="photos">Has Ground Photos</option>
    </select>
  </div>
  <div id="list"></div>
  <div id="detail">
    <div style="color:#8b9bb4;font-size:13px;padding:14px 4px;">
      Click any street on the map or search above to view its <b>2024 6-inch Public-Domain Aerial Corridor Card</b>,
      <b>Panoramax / Wikimedia CC-BY-SA Ground Photos</b>, <b>Procedural Architecture Grammar</b>, and <b>FiveM Teleport Coordinates</b>.
    </div>
  </div>
</div>
<div id="map"></div>
<script>
const map = L.map('map').setView([40.5795, -74.1502], 12);
const osm = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19, attribution: '&copy; OpenStreetMap' }).addTo(map);
const nysOrtho = L.tileLayer.wms('https://orthos.its.ny.gov/arcgis/rest/services/wms/2024/MapServer/WMSServer', {
  layers: '0', format: 'image/jpeg', transparent: false, maxZoom: 20, attribution: 'NYS ITS 2024 6-inch Ortho (Public Domain)'
});
L.control.layers({ 'OpenStreetMap': osm, 'NYS 2024 6-inch Aerial': nysOrtho }).addTo(map);

let allStreets = [];
let streetLayers = {};
let activeLayer = null;

function selectStreet(p, layer) {
  if (activeLayer) activeLayer.setStyle({ color: activeLayer.feature.properties.ph > 0 ? '#3ee68a' : '#4da3ff', weight: activeLayer.feature.properties.ph > 0 ? 3 : 2 });
  if (layer) {
    activeLayer = layer;
    layer.setStyle({ color: '#ffe040', weight: 6 });
    map.fitBounds(layer.getBounds().pad(0.25), { maxZoom: 17 });
  }
  const photosHtml = (p.photos || []).map(rel => `<a href="/${rel}" target="_blank"><img src="/${rel}" title="Open full ground photo" /></a>`).join('');
  document.getElementById('detail').innerHTML = `
    <h2 style="margin:0 0 6px;font-size:15px;color:#ffe066;">${p.name}</h2>
    <div class="btns">
      <a class="btn" href="/${p.card}" target="_blank">Full 1280x720 Card</a>
      <a class="btn alt" href="${p.gmaps}" target="_blank">Inspect in Google Street View</a>
      <button class="btn alt" onclick="navigator.clipboard.writeText('tp ${p.fx.toFixed(1)} ${p.fy.toFixed(1)} ${p.fz.toFixed(1)}')">Copy FiveM /tp</button>
    </div>
    <a href="/${p.card}" target="_blank"><img class="card" src="/${p.card}" /></a>
    ${photosHtml ? `<div style="font-size:12px;color:#7ef0a8;margin-bottom:4px;">Open-Licensed Ground Photos (${p.ph} total):</div><div class="pgrid">${photosHtml}</div>` : ''}
    <div class="kv">
      <b>Class:</b> ${p.cls} | <b>Segments:</b> ${p.segs} | <b>Length:</b> ${p.len_m} m<br/>
      <b>Road:</b> width=${p.w_m}m | lanes=${p.lanes} | speed=${p.spd}mph | slope=${p.slp}% | signals=${p.sigs}<br/>
      <b>Buildings (${p.bldgs}):</b> ${p.arch} | med_h=${p.bh}m (${p.bf} fl) | med_yr=${p.yr}<br/>
      <b>Street Trees:</b> ${p.trees} (${p.tspc})<br/>
      <b>FiveM XYZ:</b> (${p.fx}, ${p.fy}, ${p.fz})<br/>
      <b>WGS84:</b> (${p.lat}, ${p.lon})
    </div>`;
}

function renderList() {
  const q = document.getElementById('q').value.trim().toUpperCase();
  const mode = document.getElementById('filterPh').value;
  const filtered = allStreets.filter(f => {
    const p = f.properties;
    if (mode === 'photos' && p.ph <= 0) return false;
    return !q || p.name.includes(q);
  }).slice(0, 120);
  const el = document.getElementById('list');
  el.innerHTML = filtered.map(f => {
    const p = f.properties;
    return `<div class="item" data-slug="${p.slug}"><span>${p.name}</span><span class="badge ${p.ph > 0 ? 'ph' : ''}">${p.ph > 0 ? p.ph + ' photos' : p.bldgs + ' bldgs'}</span></div>`;
  }).join('');
  el.querySelectorAll('.item').forEach(node => {
    node.onclick = () => {
      const slug = node.getAttribute('data-slug');
      const lyr = streetLayers[slug];
      if (lyr) selectStreet(lyr.feature.properties, lyr);
    };
  });
}

Promise.all([
  fetch('/webmap/named_streets.geojson').then(r => r.json()),
  fetch('/webmap/photos.geojson').then(r => r.json()),
]).then(([sdata, pdata]) => {
  allStreets = sdata.features;
  const withPh = allStreets.filter(f => f.properties.ph > 0).length;
  document.getElementById('stats').textContent = `${allStreets.length.toLocaleString()} Staten Island streets | ${withPh.toLocaleString()} w/ open ground photos | ${pdata.features.length.toLocaleString()} cached ground photos`;
  L.geoJSON(sdata, {
    style: f => ({ color: f.properties.ph > 0 ? '#3ee68a' : '#4da3ff', weight: f.properties.ph > 0 ? 3 : 2, opacity: 0.8 }),
    onEachFeature: (f, lyr) => {
      streetLayers[f.properties.slug] = lyr;
      lyr.bindTooltip(`${f.properties.name} (${f.properties.arch})`, { sticky: true });
      lyr.on('click', () => selectStreet(f.properties, lyr));
    }
  }).addTo(map);
  const pGroup = L.layerGroup();
  pdata.features.forEach(pf => {
    const [lon, lat] = pf.geometry.coordinates;
    const pp = pf.properties;
    L.circleMarker([lat, lon], { radius: 3.5, color: pp.src === 'panoramax' ? '#22c55e' : '#f59e0b', fillOpacity: 0.85, weight: 1 })
      .bindPopup(`<b>${pp.st || 'Staten Island'}</b><br/>${pp.src} (${pp.lic}, ${pp.dt})<br/><a href="/${pp.img}" target="_blank"><img src="/${pp.img}" style="width:240px;border-radius:4px;margin-top:4px;"/></a>`)
      .addTo(pGroup);
  });
  pGroup.addTo(map);
  renderList();
});
document.getElementById('q').addEventListener('input', renderList);
document.getElementById('filterPh').addEventListener('change', renderList);
</script>
</body>
</html>
"""
    (WEBMAP_DIR / "index.html").write_text(html, encoding="utf-8")

    # Zero-dependency local HTTP viewer launcher
    serve_py = f'''"""Launch local interactive viewer for Project Atlas Staten Island Street Reference Atlas."""
import http.server, os, socketserver, webbrowser
from pathlib import Path

ROOT = Path(r"{ATLAS_ROOT}")
os.chdir(ROOT)
PORT = 8765
with socketserver.TCPServer(("127.0.0.1", PORT), http.server.SimpleHTTPRequestHandler) as httpd:
    url = f"http://127.0.0.1:{{PORT}}/webmap/index.html"
    print(f"Serving Staten Island Street Reference Atlas at {{url}}")
    webbrowser.open(url)
    httpd.serve_forever()
'''
    (ATLAS_ROOT / "serve_atlas.py").write_text(serve_py, encoding="utf-8")

    return {
        "named_streets_geojson_features": len(feats),
        "photos_geojson_features": len(pfeats),
        "index_html": str(WEBMAP_DIR / "index.html"),
        "serve_script": str(ATLAS_ROOT / "serve_atlas.py"),
        "elapsed_s": round(time.time() - t0, 2),
    }


def write_manifest(step_results: dict[str, Any]) -> Path:
    manifest = {
        "schema_version": "1.0.0",
        "generated_utc": _utc_now(),
        "atlas_root": str(ATLAS_ROOT),
        "crs": "EPSG:32118 (NAD83 / NY Long Island meters); FiveM origin=(287000, 45200, 0)",
        "licensing_compliance": {
            "google_maps_scraped": False,
            "note": "Zero Google Maps / Google Street View imagery scraped or archived. Only public-domain government data (NYC Open Data, NYS ITS) and CC-BY-SA / CC0 / PD open imagery (Panoramax, Wikimedia Commons) are cached. Interactive outbound Google Street View inspection URLs are provided for human visual cross-check only.",
        },
        "sources": [
            {"id": "nyc_cscl", "url": "https://data.cityofnewyork.us/resource/inkn-q76z.json", "license": "Public Domain (NYC Open Data)"},
            {"id": "nyc_street_trees", "url": "https://data.cityofnewyork.us/resource/uvpi-gqnh.json", "license": "Public Domain (NYC Open Data)"},
            {"id": "nys_its_2024_ortho", "url": "https://orthos.its.ny.gov/arcgis/rest/services/wms/2024/MapServer/export", "license": "Public Domain (NYS ITS GIS)"},
            {"id": "panoramax", "url": "https://api.panoramax.xyz/api/search", "license": "CC-BY-SA-4.0 / CC0"},
            {"id": "wikimedia_commons", "url": "https://commons.wikimedia.org/w/api.php", "license": "CC-BY-SA / CC0 / Public Domain"},
            {"id": "atlas_phase0_buildings", "path": str(FULL_GPKG_PATH), "license": "Public Domain (NYC OTI + DCP PLUTO)"},
        ],
        "results": step_results,
    }
    MANIFEST_JSON.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "street_reference_atlas_summary.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return MANIFEST_JSON


def main() -> int:
    ap = argparse.ArgumentParser(description="Build Staten Island Street-by-Street Visual & Procedural Reference Atlas")
    ap.add_argument("--step", choices=["acquire", "photos", "ortho", "database", "cards", "webmap", "all"], default="all")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--card-limit", type=int, default=None)
    args = ap.parse_args()

    res: dict[str, Any] = {}
    if args.step in ("acquire", "all"):
        res["acquire"] = step_acquire_gis(force=args.force)
    if args.step in ("photos", "all"):
        res["photos"] = step_harvest_open_photos(force_index=args.force)
    if args.step in ("ortho", "all"):
        res["ortho"] = step_cache_ortho_tiles(force=args.force)
    if args.step in ("database", "all"):
        res["database"] = step_build_database()
    if args.step in ("cards", "all"):
        res["cards"] = step_render_street_cards(force=args.force, limit=args.card_limit)
    if args.step in ("webmap", "all"):
        res["webmap"] = step_build_webmap()

    write_manifest(res)
    print("\n=== STATEN ISLAND STREET REFERENCE ATLAS SUMMARY ===")
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
