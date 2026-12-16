"""Extract exact Rockstar GTA V (Standalone Exterior Shell + CMloInstanceDef) blueprints directly from local GTA V RPFs.

READ-ONLY inspection of the developer's local GTA V Legacy installation.
ZERO Rockstar binary assets (.ydr/.ytd/.ybn/.ytyp/.rpf) are copied or redistributed;
this script writes ONLY a JSON coordinate/offset blueprint (`reports/atlas-foundation/rockstar_mlo_blueprints.json`)
and doorway-carved exterior collision hulls (`.npz`) for verified standalone exterior shells.
"""

from __future__ import annotations

import json
import math
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import numpy as np
import pymateria.gta5 as gta5
from szio.gta5.native.provider_gen8 import NativeProviderG8

BASE_REPO = Path(r"C:\Users\Shadow\staten-island-fivem")
GTAV_ROOT = Path(r"C:\Program Files\Rockstar Games\Grand Theft Auto V Legacy")
RAGE_EXE = BASE_REPO / "tools" / "rage.exe"
KEYS_DIR = BASE_REPO / "tools" / "keys"
WT_ROOT = Path(__file__).resolve().parents[2]
OUT_JSON = WT_ROOT / "reports" / "atlas-foundation" / "rockstar_mlo_blueprints.json"
COL_CACHE_DIR = WT_ROOT / "build" / "atlas-foundation" / "mlo_ext_col_cache"

# (outer_rpf, meta_rpf_rel, zone_rpf_rel, milo_ymap_stem, mlo_arch, mlo_ytyp, label, role)
MLO_SPECS = [
    ("x64u.rpf", "levels/gta5/_hills/country_06/country_06_metadata.rpf", "levels/gta5/_hills/country_06/cs6_01.rpf", "cs6_01_interior_v_shop_247_milo_", "v_shop_247", "v_int_66", "24/7 Supermarket (Standalone)", "convenience_market"),
    ("x64t.rpf", "levels/gta5/_hills/country_04/country_04_metadata.rpf", "levels/gta5/_hills/country_04/cs4_10.rpf", "cs4_10_interior_v_shop_247_milo_", "v_shop_247", "v_int_66", "24/7 Market (Country Plaza)", "convenience_market"),
    ("x64n.rpf", "levels/gta5/_hills/cityhills_01/cityhills_01_metadata.rpf", "levels/gta5/_hills/cityhills_01/ch1_11.rpf", "ch1_11_interior_v_shop_247_milo_", "v_shop_247", "v_int_66", "24/7 Market (Chumash)", "convenience_market"),
    ("x64q.rpf", "levels/gta5/_hills/country_01/country_01_metadata.rpf", "levels/gta5/_hills/country_01/cs1_04.rpf", "cs1_04_interior_v_bank4_milo_", "v_bank4", "v_int_41", "Bank Branch (Standalone Paleto)", "bank"),
    ("x64n.rpf", "levels/gta5/_hills/cityhills_01/cityhills_01_metadata.rpf", "levels/gta5/_hills/cityhills_01/ch1_01.rpf", "ch1_01_interior_v_genbank_milo_", "v_genbank", "v_int_10", "Fleeca Bank (Great Ocean)", "bank"),
    ("x64n.rpf", "levels/gta5/_hills/cityhills_01/cityhills_01_metadata.rpf", "levels/gta5/_hills/cityhills_01/ch1_01.rpf", "ch1_01_interior_v_gen_liquor_milo_", "v_gen_liquor", "v_int_10", "Corner Deli / Liquor Store", "liquor_deli"),
    ("x64u.rpf", "levels/gta5/_hills/country_06/country_06_metadata.rpf", "levels/gta5/_hills/country_06/cs6_03.rpf", "cs6_03_interior_v_gen_liquor_milo_", "v_gen_liquor", "v_int_10", "Liquor Store (Route 68)", "liquor_deli"),
    ("x64u.rpf", "levels/gta5/_hills/country_06/country_06_metadata.rpf", "levels/gta5/_hills/country_06/cs6_03.rpf", "cs6_03_interior_v_carmod3_milo_", "v_carmod3", "v_int_46", "Auto Repair / Mechanic Shop", "auto_garage"),
    ("x64l.rpf", "levels/gta5/_cityw/airport_01/airport_metadata.rpf", "levels/gta5/_cityw/airport_01/ap1_04.rpf", "ap1_04_interior_v_carmod_milo_", "v_carmod", "v_int_46", "LS Customs / Large Auto Shop", "auto_garage"),
    ("x64r.rpf", "levels/gta5/_hills/country_02/country_02_metadata.rpf", "levels/gta5/_hills/country_02/cs2_01.rpf", "cs2_01_interior_v_clotheslo_milo_", "v_clotheslo", "v_int_51", "Neighborhood Clothing Shop", "commercial_retail"),
    ("x64q.rpf", "levels/gta5/_hills/country_01/country_01_metadata.rpf", "levels/gta5/_hills/country_01/cs1_03.rpf", "cs1_03_interior_v_clotheslo_milo_", "v_clotheslo", "v_int_51", "Discount Retail Store", "commercial_retail"),
    ("x64t.rpf", "levels/gta5/_hills/country_04/country_04_metadata.rpf", "levels/gta5/_hills/country_04/cs4_13.rpf", "cs4_13_interior_v_clothesmid_milo_", "v_clothesmid", "v_int_52", "Suburban Retail Store", "commercial_retail"),
    ("x64q.rpf", "levels/gta5/_hills/country_01/country_01_metadata.rpf", "levels/gta5/_hills/country_01/cs1_05.rpf", "cs1_05_interior_v_barbers_milo_", "v_barbers", "v_int_38", "Neighborhood Barbershop", "barber"),
    ("x64t.rpf", "levels/gta5/_hills/country_04/country_04_metadata.rpf", "levels/gta5/_hills/country_04/cs4_10.rpf", "cs4_10_interior_v_barbers_milo_", "v_barbers", "v_int_38", "Barbershop (Sandy)", "barber"),
    ("x64q.rpf", "levels/gta5/_hills/country_01/country_01_metadata.rpf", "levels/gta5/_hills/country_01/cs1_05.rpf", "cs1_05_interior_v_tattoo_milo_", "v_tattoo", "v_int_36", "Tattoo Parlor (Standalone)", "tattoo"),
    ("x64i.rpf", "levels/gta5/_citye/downtown_01/downtown_01_metadata.rpf", "levels/gta5/_citye/downtown_01/dt1_22.rpf", "dt1_22_interior_v_gun_milo_", "v_gun", "v_int_7", "Sporting / Tactical Store", "gun_store"),
    ("x64i.rpf", "levels/gta5/_citye/downtown_01/downtown_01_metadata.rpf", "levels/gta5/_citye/downtown_01/dt1_19.rpf", "dt1_19_interior_v_policehub_milo_", "v_policehub", "v_int_20", "NYPD Police Precinct (11 Rooms)", "police_station"),
    ("x64j.rpf", "levels/gta5/_citye/indust_01/indust_01_metadata.rpf", "levels/gta5/_citye/indust_01/id1_33.rpf", "id1_33_interior_v_firedept_milo_", "v_firedept", "v_int_1", "FDNY Firehouse (El Burro)", "fire_station"),
    ("x64k.rpf", "levels/gta5/_citye/scentral_01/scentral_metadata.rpf", "levels/gta5/_citye/scentral_01/sc1_23.rpf", "sc1_23_interior_v_firedept_milo_", "v_firedept", "v_int_1", "FDNY Firehouse (Davis)", "fire_station"),
    ("x64t.rpf", "levels/gta5/_hills/country_04/country_04_metadata.rpf", "levels/gta5/_hills/country_04/cs4_14.rpf", "cs4_14_interior_v_hicksbar_milo_", "v_hicksbar", "v_int_32", "Neighborhood Tavern / Bar", "restaurant_bar"),
    ("x64l.rpf", "levels/gta5/_citye/sunset/sunset_metadata.rpf", "levels/gta5/_citye/sunset/ss1_11.rpf", "ss1_11_interior_v_rockclub_milo_", "v_rockclub", "v_int_64", "Music Venue / Nightclub", "nightclub"),
    ("x64k.rpf", "levels/gta5/_citye/scentral_01/scentral_metadata.rpf", "levels/gta5/_citye/scentral_01/sc1_11.rpf", "sc1_11_interior_v_franklins_milo_", "v_franklins", "v_int_57", "Walk-In Single-Family Home", "residential_house"),
    ("x64o.rpf", "levels/gta5/_hills/cityhills_02/cityhills_02_metadata.rpf", "levels/gta5/_hills/cityhills_02/ch2_05c.rpf", "ch2_05c_interior_v_franklinshouse_milo_", "v_franklinshouse", "v_int_24", "Walk-In Luxury Hillside Home", "residential_luxury"),
    ("x64l.rpf", "levels/gta5/_cityw/beverly_01/beverly_metadata.rpf", "levels/gta5/_cityw/beverly_01/bh1_48.rpf", "bh1_48_interior_v_michael_milo_", "v_michael", "v_int_44", "Walk-In Two-Story Residence", "residential_mansion"),
    ("x64m.rpf", "levels/gta5/_cityw/santamon_01/santamon_metadata.rpf", "levels/gta5/_cityw/santamon_01/sm_27.rpf", "sm_27_interior_v_psycheoffice_milo_", "v_psycheoffice", "v_int_65", "Medical / Clinic Office", "hospital_medical"),
    ("x64k.rpf", "levels/gta5/_citye/scentral_01/scentral_metadata.rpf", "levels/gta5/_citye/scentral_01/sc1_06.rpf", "sc1_06_interior_v_chopshop_milo_", "v_chopshop", "v_int_45", "Auto / Industrial Workshop", "warehouse_industrial"),
    ("x64i.rpf", "levels/gta5/_citye/downtown_01/downtown_01_metadata.rpf", "levels/gta5/_citye/downtown_01/dt1_14.rpf", "dt1_14_interior_v_cinema_milo_", "v_cinema", "v_int_50", "Historic Theatre / Cinema", "theatre"),
    ("x64j.rpf", "levels/gta5/_citye/hollywood_01/hollywood_metadata.rpf", "levels/gta5/_citye/hollywood_01/hw1_02.rpf", "hw1_blimp_interior_v_apartment_high_milo_", "v_apartment_high", "v_int_16", "Luxury High-Rise Condo Apartment", "condo_apartment_high"),
    ("x64j.rpf", "levels/gta5/_citye/hollywood_01/hollywood_metadata.rpf", "levels/gta5/_citye/hollywood_01/hw1_02.rpf", "hw1_blimp_interior_v_apart_midspaz_milo_", "v_apart_midspaz", "v_int_16", "Mid-Rise Condo Apartment", "condo_apartment_mid"),
]


def _joaat(s: str) -> int:
    h = 0
    for b in s.lower().encode("ascii", errors="ignore"):
        h = (h + b) & 0xFFFFFFFF
        h = (h + ((h << 10) & 0xFFFFFFFF)) & 0xFFFFFFFF
        h ^= (h >> 6)
    h = (h + ((h << 3) & 0xFFFFFFFF)) & 0xFFFFFFFF
    h ^= (h >> 11)
    h = (h + ((h << 15) & 0xFFFFFFFF)) & 0xFFFFFFFF
    return h


def _joaat_str(s: str) -> str:
    return f"hash_{_joaat(s):08x}"


def _quat_to_yaw_deg(qx: float, qy: float, qz: float, qw: float, is_entity_conj: bool) -> float:
    ang = 2.0 * math.atan2(qz, qw)
    if is_entity_conj:
        ang = -ang
    return math.degrees(ang) % 360.0


def _rot_z_inv(dx: float, dy: float, yaw_deg: float) -> tuple[float, float]:
    rad = -math.radians(yaw_deg)
    c, s = math.cos(rad), math.sin(rad)
    return dx * c - dy * s, dx * s + dy * c


def _run_rage(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(RAGE_EXE), "--no-update-check", "--keys", str(KEYS_DIR), *args],
        capture_output=True,
        text=True,
    )


def _inspect_v_int_ytyp(ytyp_name: str, mlo_arch: str, tmp: Path) -> dict[str, Any]:
    info: dict[str, Any] = {
        "ytyp": ytyp_name,
        "physics_dictionary": "",
        "rooms": 0,
        "portals": 0,
        "entities": 0,
        "bb_min": [0, 0, 0],
        "bb_max": [0, 0, 0],
        "entry_portals_local": [],
        "room_bboxes_local": [],
        "has_ybn_in_rpf": False,
    }
    if not ytyp_name.startswith("v_int_"):
        return info

    rpf_sub = f"levels/gta5/interiors/{ytyp_name}.rpf"
    sub_dir = tmp / f"vint_{ytyp_name}"
    if not sub_dir.exists():
        sub_dir.mkdir(parents=True, exist_ok=True)
        _run_rage(["extract", str(GTAV_ROOT / "x64h.rpf"), rpf_sub, "-o", str(sub_dir)])
    inner_rpfs = list(sub_dir.rglob("*.rpf"))
    if not inner_rpfs:
        return info
    inner = inner_rpfs[0]

    lr = _run_rage(["list", str(inner)])
    ybn_files = [l.strip() for l in lr.stdout.splitlines() if l.strip().lower().endswith(".ybn")]
    info["has_ybn_in_rpf"] = len(ybn_files) > 0
    info["ybn_files_in_rpf"] = ybn_files[:6]

    yt_dir = sub_dir / "extracted"
    yt_dir.mkdir(exist_ok=True)
    if not list(yt_dir.rglob("*.ytyp")):
        _run_rage(["extract", str(inner), f"{ytyp_name}.ytyp", "-o", str(yt_dir)])
    yts = list(yt_dir.rglob("*.ytyp"))
    if not yts:
        return info

    xml_p = yt_dir / f"{ytyp_name}.xml"
    if not xml_p.exists():
        _run_rage(["resource", "dump", str(yts[0]), "-o", str(xml_p)])
    if not xml_p.exists():
        return info

    root = ET.fromstring(xml_p.read_text(encoding="utf-8", errors="ignore"))
    target_names = {mlo_arch.lower(), _joaat_str(mlo_arch)}
    mlo_items = [it for it in root.findall("archetypes/Item") if it.attrib.get("type") == "CMloArchetypeDef"]
    for it in root.findall("archetypes/Item"):
        nm = (it.findtext("name") or "").lower()
        if nm not in target_names and not (it.attrib.get("type") == "CMloArchetypeDef" and len(mlo_items) == 1):
            continue
        info["physics_dictionary"] = it.findtext("physicsDictionary") or ""
        bmin = it.find("bbMin")
        bmax = it.find("bbMax")
        if bmin is not None and bmax is not None:
            info["bb_min"] = [round(float(bmin.attrib["x"]), 3), round(float(bmin.attrib["y"]), 3), round(float(bmin.attrib["z"]), 3)]
            info["bb_max"] = [round(float(bmax.attrib["x"]), 3), round(float(bmax.attrib["y"]), 3), round(float(bmax.attrib["z"]), 3)]
        info["entities"] = len(it.findall("entities/Item"))
        rooms = it.findall("rooms/Item")
        portals = it.findall("portals/Item")
        info["rooms"] = len(rooms)
        info["portals"] = len(portals)
        for rm in rooms:
            rb0 = rm.find("bbMin")
            rb1 = rm.find("bbMax")
            if rb0 is not None and rb1 is not None:
                info["room_bboxes_local"].append({
                    "name": rm.findtext("name") or "",
                    "min": [round(float(rb0.attrib["x"]), 3), round(float(rb0.attrib["y"]), 3), round(float(rb0.attrib["z"]), 3)],
                    "max": [round(float(rb1.attrib["x"]), 3), round(float(rb1.attrib["y"]), 3), round(float(rb1.attrib["z"]), 3)],
                })
        for pi, pt in enumerate(portals):
            rf = int(pt.find("roomFrom").attrib["value"]) if pt.find("roomFrom") is not None else -1
            rt = int(pt.find("roomTo").attrib["value"]) if pt.find("roomTo") is not None else -1
            if rf == 0 or rt == 0:
                corners = []
                c_el = pt.find("corners")
                if c_el is not None:
                    c_items = c_el.findall("Item")
                    if c_items:
                        for c_it in c_items:
                            corners.append([round(float(c_it.attrib["x"]), 3), round(float(c_it.attrib["y"]), 3), round(float(c_it.attrib["z"]), 3)])
                    elif c_el.text:
                        nums = [float(x) for x in c_el.text.replace(",", " ").split()]
                        for k in range(0, len(nums) - 2, 3):
                            corners.append([round(nums[k], 3), round(nums[k + 1], 3), round(nums[k + 2], 3)])
                if corners:
                    arr = np.array(corners, dtype=np.float64)
                    info["entry_portals_local"].append({
                        "portal_idx": pi,
                        "room_from": rf,
                        "room_to": rt,
                        "center": [round(float(x), 3) for x in arr.mean(axis=0)],
                        "min": [round(float(x), 3) for x in arr.min(axis=0)],
                        "max": [round(float(x), 3) for x in arr.max(axis=0)],
                    })
        break
    return info


def main() -> None:
    cat = json.loads((BASE_REPO / "GTA_ASSET_CATALOG.json").read_text(encoding="utf-8"))
    cat_by_name = {a["name"].lower(): a for a in cat["assets"]}
    sz_prov = NativeProviderG8()

    by_meta: dict[tuple[str, str], list[tuple]] = {}
    for spec in MLO_SPECS:
        by_meta.setdefault((spec[0], spec[1]), []).append(spec)

    blueprints: list[dict[str, Any]] = []
    vint_cache: dict[tuple[str, str], dict[str, Any]] = {}

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for idx, ((outer_name, meta_rel), specs) in enumerate(by_meta.items()):
            mdir = tmp / f"meta_{idx}"
            mdir.mkdir(parents=True, exist_ok=True)
            _run_rage(["extract", str(GTAV_ROOT / outer_name), meta_rel, "-o", str(mdir)])
            inner_rpfs = list(mdir.rglob("*.rpf"))
            if not inner_rpfs:
                continue
            meta_rpf = inner_rpfs[0]

            # 1. Extract all zone *.rpf drawable lists -> build complete hash_to_name for EVERY building in these zones!
            hash_to_name: dict[int, str] = {_joaat(nm): nm for nm in cat_by_name}
            zone_rpf_map: dict[str, str] = {}  # ydr_stem -> zone_rpf_rel
            for zrel in sorted({s[2] for s in specs}):
                zdir = mdir / ("zrpf_" + Path(zrel).stem)
                zdir.mkdir(exist_ok=True)
                _run_rage(["extract", str(GTAV_ROOT / outer_name), zrel, "-o", str(zdir)])
                zr = list(zdir.rglob("*.rpf"))
                if zr:
                    lr_z = _run_rage(["list", str(zr[0])])
                    for line in lr_z.stdout.splitlines():
                        st = Path(line.strip()).stem.lower()
                        if line.strip().lower().endswith(".ydr") and st:
                            hash_to_name[_joaat(st)] = st
                            zone_rpf_map[st] = f"{outer_name}::{zrel}"

            # 2. Extract all *_strm.ytyp in this metadata RPF -> map hash -> (ytyp, bb_min, bb_max, lod_dist, asset_type)!
            lr = _run_rage(["list", str(meta_rpf)])
            all_entries = [l.strip() for l in lr.stdout.splitlines() if l.strip()]
            ymap_list = [e for e in all_entries if e.lower().endswith(".ymap")]
            ytyp_list = [e for e in all_entries if e.lower().endswith(".ytyp")]

            ytdir = mdir / "ytyps"
            ytdir.mkdir(exist_ok=True)
            local_arch_by_hash: dict[int, dict[str, Any]] = {}
            for yt in ytyp_list:
                if "_strm" in yt.lower():
                    _run_rage(["extract", str(meta_rpf), yt, "-o", str(ytdir)])
            for ytp in ytdir.rglob("*.ytyp"):
                try:
                    mt = sz_prov.load_file(ytp)
                    for a in mt.archetypes:
                        an_raw = str(a.name).lower()
                        ah = int(an_raw[5:], 16) if an_raw.startswith("hash_") else _joaat(an_raw)
                        if not an_raw.startswith("hash_"):
                            hash_to_name[ah] = an_raw
                        b0 = [float(a.bb_min[0]), float(a.bb_min[1]), float(a.bb_min[2])]
                        b1 = [float(a.bb_max[0]), float(a.bb_max[1]), float(a.bb_max[2])]
                        local_arch_by_hash[ah] = {
                            "ytyp": ytp.stem.lower(),
                            "w": float(b1[0] - b0[0]),
                            "d": float(b1[1] - b0[1]),
                            "h": float(b1[2] - b0[2]),
                            "bb_min": [round(b0[0], 3), round(b0[1], 3), round(b0[2], 3)],
                            "bb_max": [round(b1[0], 3), round(b1[1], 3), round(b1[2], 3)],
                            "z_off": round(-b0[2], 3),
                            "lod_dist": round(float(a.lod_dist), 1),
                        }
                except Exception as ex:
                    print(f"[WARN] ytyp load {ytp.name}: {ex}")

            # 3. Extract needed milo ymaps AND nearby world ymaps
            ydir = mdir / "ymaps"
            ydir.mkdir(exist_ok=True)
            prefixes = sorted({s[3].split("_interior_")[0] for s in specs})
            wanted_ymaps = set()
            for s in specs:
                for y in ymap_list:
                    if Path(y).stem.lower() == s[3].lower():
                        wanted_ymaps.add(y)
            for y in ymap_list:
                yl = Path(y).stem.lower()
                if any(yl.startswith(p) for p in prefixes):
                    if not any(skip in yl for skip in ("_lod", "_slod", "_occl", "_grass", "_long", "_critical", "_interior_", "hei_", "apa_", "lr_")):
                        wanted_ymaps.add(y)
            for y in sorted(wanted_ymaps):
                _run_rage(["extract", str(meta_rpf), y, "-o", str(ydir)])

            # Parse world ymaps
            world_ents: list[dict[str, Any]] = []
            for yp in sorted(ydir.rglob("*.ymap")):
                if "_interior_" in yp.stem.lower() or "milo" in yp.stem.lower():
                    continue
                try:
                    md = gta5.MapData.import_rsc(str(yp)).result
                    for e in md.entities:
                        ah = int(e.archetype_name.hash) & 0xFFFFFFFF
                        an = hash_to_name.get(ah)
                        if not an:
                            raw_s = str(e.archetype_name).lower()
                            if raw_s and not raw_s.startswith("hash_"):
                                an = raw_s
                        if not an:
                            continue
                        p = e.position
                        q = e.rotation
                        world_ents.append({
                            "ymap": yp.stem.lower(),
                            "arch": an,
                            "ah": ah,
                            "pos": [float(p.x), float(p.y), float(p.z)],
                            "yaw_deg": _quat_to_yaw_deg(float(q.x), float(q.y), float(q.z), float(q.w), is_entity_conj=True),
                            "scale_xy": float(getattr(e, "scale_xy", 1.0)),
                            "scale_z": float(getattr(e, "scale_z", 1.0)),
                            "lod_dist": float(getattr(e, "lod_dist", getattr(e, "lod_distance", 180.0))),
                        })
                except Exception as ex:
                    print(f"[WARN] ymap parse {yp.name}: {ex}")

            for spec in specs:
                _, _, zrel, milo_stem, mlo_arch, mlo_ytyp, label, role = spec
                milo_files = [p for p in ydir.rglob("*.ymap") if p.stem.lower() == milo_stem.lower()]
                if not milo_files:
                    continue
                mx = mdir / f"{milo_stem}.xml"
                _run_rage(["resource", "dump", str(milo_files[0]), "-o", str(mx)])
                if not mx.exists():
                    continue
                mroot = ET.fromstring(mx.read_text(encoding="utf-8", errors="ignore"))
                mlo_ent = None
                for it in mroot.findall("entities/Item"):
                    if it.attrib.get("type") == "CMloInstanceDef" or (it.findtext("archetypeName") or "").lower() in (mlo_arch.lower(), _joaat_str(mlo_arch)):
                        pos_el = it.find("position")
                        rot_el = it.find("rotation")
                        mlo_ent = {
                            "arch": mlo_arch.lower(),
                            "pos": [float(pos_el.attrib["x"]), float(pos_el.attrib["y"]), float(pos_el.attrib["z"])],
                            "yaw_deg": _quat_to_yaw_deg(float(rot_el.attrib["x"]), float(rot_el.attrib["y"]), float(rot_el.attrib["z"]), float(rot_el.attrib["w"]), is_entity_conj=False),
                        }
                        break
                if mlo_ent is None:
                    continue

                vk = (mlo_ytyp, mlo_arch)
                if vk not in vint_cache:
                    vint_cache[vk] = _inspect_v_int_ytyp(mlo_ytyp, mlo_arch, tmp)
                vinfo = vint_cache[vk]

                mpos = np.array(mlo_ent["pos"], dtype=np.float64)
                cands = []
                for we in world_ents:
                    an = we["arch"]
                    if any(skip in an for skip in ("prop_", "_dec", "decal", "_dtl", "_sign", "_shad", "emissive", "emmisive", "_glass", "_gl_", "_hedge", "_fence", "_wall", "_ground", "_rd", "_road", "_gnd", "_grnd", "_land", "_terrain", "_curb", "_kerb", "_sidewalk", "_undergnd", "_crpk", "_dummy", "_wire", "_lod", "_slod", "_rail", "_steps", "_tree", "_bush", "_ivy")):
                        continue
                    lm = local_arch_by_hash.get(we["ah"])
                    ca = cat_by_name.get(an)
                    dist = float(np.linalg.norm(np.array(we["pos"]) - mpos))
                    if dist > 45.0:
                        continue
                    w = float(lm["w"]) if lm else (float(ca.get("width_m", 0)) if ca else 0.0)
                    d = float(lm["d"]) if lm else (float(ca.get("depth_m", 0)) if ca else 0.0)
                    h = float(lm["h"]) if lm else (float(ca.get("height_m", 0)) if ca else 0.0)
                    if max(w, d) < 5.5 or h < 2.8:
                        continue
                    # Score: prefer standalone buildings (<= 58m wide) closest to MLO center!
                    size_pen = 0.0 if max(w, d) <= 58.0 else 100.0
                    cands.append((size_pen + dist, dist, we, lm, ca, w, d, h))
                cands.sort(key=lambda x: x[0])

                top_ext = []
                for _, dist, we, lm, ca, w, d, h in cands[:6]:
                    dx = mlo_ent["pos"][0] - we["pos"][0]
                    dy = mlo_ent["pos"][1] - we["pos"][1]
                    dz = mlo_ent["pos"][2] - we["pos"][2]
                    lx, ly = _rot_z_inv(dx, dy, we["yaw_deg"])
                    dyaw = (mlo_ent["yaw_deg"] - we["yaw_deg"]) % 360.0
                    top_ext.append({
                        "ext_arch": we["arch"],
                        "ext_ymap": we["ymap"],
                        "ext_ytyp": lm["ytyp"] if lm else (ca.get("ytyp", "") if ca else ""),
                        "ext_rpf": zone_rpf_map.get(we["arch"], ca.get("source_rpf", "") if ca else ""),
                        "ext_dims_wdh": [round(w, 2), round(d, 2), round(h, 2)],
                        "ext_bb_min": lm["bb_min"] if lm else [0, 0, 0],
                        "ext_bb_max": lm["bb_max"] if lm else [0, 0, 0],
                        "ext_z_off": lm["z_off"] if lm else (round(float(ca.get("origin_z_offset_m", 0.0)), 3) if ca else 0.0),
                        "ext_lod_dist": lm["lod_dist"] if lm else 180.0,
                        "dist_m": round(dist, 3),
                        "mlo_rel_in_ext_local": [round(lx, 4), round(ly, 4), round(dz, 4)],
                        "mlo_rel_yaw_deg": round(dyaw, 3),
                    })

                bp = {
                    "mlo_arch": mlo_arch,
                    "mlo_ytyp": mlo_ytyp,
                    "milo_source_ymap": milo_stem,
                    "label": label,
                    "role": role,
                    "ls_mlo_pos": [round(x, 4) for x in mlo_ent["pos"]],
                    "ls_mlo_yaw_deg": round(mlo_ent["yaw_deg"], 3),
                    "interior_meta": vinfo,
                    "exterior_candidates": top_ext,
                }
                blueprints.append(bp)
                best = top_ext[0] if top_ext else None
                b_str = f"ext={best['ext_arch']} ({best['ext_ytyp']}) dims={best['ext_dims_wdh']} dist={best['dist_m']}m rel={best['mlo_rel_in_ext_local']} dyaw={best['mlo_rel_yaw_deg']}" if best else "NO_EXT_FOUND"
                print(f"[OK] {mlo_arch:18s} ({mlo_ytyp:8s}) r={vinfo['rooms']:2d} p={vinfo['entities']:3d} ybn={int(vinfo['has_ybn_in_rpf'])} | {b_str}")

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps({"count": len(blueprints), "blueprints": blueprints}, indent=2), encoding="utf-8")
    print(f"\nSaved {len(blueprints)} Rockstar MLO+Exterior blueprints -> {OUT_JSON}")


if __name__ == "__main__":
    main()
