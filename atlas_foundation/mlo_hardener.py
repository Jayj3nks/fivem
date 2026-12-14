"""Project Atlas — RAGE/FiveM MLO Resource Hardener & Crash-Prevention Auditor.

Fixes and prevents the exact GTA V / FiveM RAGE engine defects proven from crash dump
`GTA5_b3889.exe+942E83` (`low-lion-princess`, NULL dereference in
`CInteriorInst::CalcDistanceToNearestExitPortal` at `[CInteriorInst + 0xD8]`):

  1. Strictly 1 `ArchetypeEntityMloInstance` per `*_milo_.ymap`:
     - Splits any multi-MLO `*_milo_.ymap` into one dedicated `*_milo_.ymap` per instance,
       with tight per-building world `entities_extents`, generous `streaming_extents`,
       `lod_level = HD`, `flags = 1572865`, unique non-zero `guid`, and verified
       `num_exit_portals`.
  2. Strict 1:1 `mlo.name == mlo.physics_dictionary == <mlo_name>.ybn == _manifest.ymf`:
     - Aligns `mlo.physics_dictionary` to `mlo.name`, renames `<mlo_name>_col.ybn` to
       `<mlo_name>.ybn` (removing stale `_col.ybn` files so zero `fwStaticBoundsStore`
       slots are wasted), and assigns bit-packed `room_id` (`(room_id << 16) | (mat & 0xFFFF)`)
       to every collision primitive inside the MLO `.ybn` based on room bounding boxes.
     - Matches Polymorph/vanilla MLO flags (`mlo.flags = 0`, `Ent[0].flags = 0`,
       `Ent[1..].flags = 1572872`, deterministic non-zero `guid`s, `Room.flags = 96`,
       verified `portal_count` and `attached_objects`).
  3. Zero dangling or double-transformed `physics_dictionary` on non-MLO archetypes:
     - Clears `physics_dictionary` on interior shell archetypes (`*_int_shell`, `*_shell`),
       non-existent `.ybn` refs, and world-space `.ybn` refs already mounted via `*_ext.ymap`.
     - For local-space exterior `.ybn` files (like `atlas_todthill` / `atlas_curtis`), removes
       them from `*_ext.ymap.physics_dictionaries` (so they do not spawn at world `(0,0,0)`)
       and keeps each local-space `.ybn` referenced by at most ONE HD archetype.
  4. Rebuilds `_manifest.ymf` via `rage.exe manifest generate` (using `GTA5.exe` when present
     to resolve vanilla interior prop `.ytyp` dependencies) and validates 100% of binaries
     with `rage.exe resource info`.
"""

from __future__ import annotations

import hashlib
import math
import shutil
import struct
import subprocess
from pathlib import Path
from typing import Any

import pymateria
import pymateria.gta5 as gta5
import pymateria.gta5.gen8 as gta8

from atlas_foundation import RAGE_EXE

DEFAULT_GTA5_EXE = Path(r"C:\Program Files\Rockstar Games\Grand Theft Auto V Legacy\GTA5.exe")


def joaat(text: str) -> int:
    """Compute GTA V Jenkins one-at-a-time hash (case-insensitive ASCII)."""
    h = 0
    for b in text.lower().encode("ascii"):
        h = (h + b) & 0xFFFFFFFF
        h = (h + ((h << 10) & 0xFFFFFFFF)) & 0xFFFFFFFF
        h ^= (h >> 6)
    h = (h + ((h << 3) & 0xFFFFFFFF)) & 0xFFFFFFFF
    h ^= (h >> 11)
    h = (h + ((h << 15) & 0xFFFFFFFF)) & 0xFFFFFFFF
    return h


def _hash_name(val: Any) -> str | None:
    """Extract lowercase string name from `CombinedHashString`, or None if empty/unnamed hash."""
    s = str(val)
    if 'CombinedHashString("' in s:
        nm = s.split('"')[1].strip().lower()
        return nm if nm else None
    return None


def _det_guid(seed: str) -> int:
    """Deterministic non-zero 32-bit unsigned GUID in `[100_000_000, 3_999_999_999]`."""
    digest = hashlib.sha256(seed.encode("utf-8")).digest()
    val = struct.unpack_from("<I", digest, 0)[0]
    return (val % 3_800_000_000) + 100_000_000


def _qrot(v: tuple[float, float, float], qx: float, qy: float, qz: float, qw: float) -> tuple[float, float, float]:
    """Rotate 3D vector `v` by unit quaternion `(qx, qy, qz, qw)`."""
    x, y, z = v
    tx = 2.0 * (qy * z - qz * y)
    ty = 2.0 * (qz * x - qx * z)
    tz = 2.0 * (qx * y - qy * x)
    return (
        x + qw * tx + (qy * tz - qz * ty),
        y + qw * ty + (qz * tx - qx * tz),
        z + qw * tz + (qx * ty - qy * tx),
    )


def _compute_instance_world_aabb(
    mlo_arch: gta5.ArchetypeDefinitionMlo | None,
    inst: gta5.ArchetypeEntityMloInstance,
    pad_xy: float = 1.5,
    pad_z: float = 1.5,
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """Compute tight world-space AABB for a SINGLE `ArchetypeEntityMloInstance`."""
    px, py, pz = float(inst.position.x), float(inst.position.y), float(inst.position.z)
    if mlo_arch is None:
        return (px - 25.0, py - 25.0, pz - 4.0), (px + 25.0, py + 25.0, pz + 12.0)

    bmin = mlo_arch.bounding_box.min
    bmax = mlo_arch.bounding_box.max
    xs = (float(bmin.x), float(bmax.x))
    ys = (float(bmin.y), float(bmax.y))
    zs = (float(bmin.z), float(bmax.z))
    qx, qy, qz, qw = float(inst.rotation.x), float(inst.rotation.y), float(inst.rotation.z), float(inst.rotation.w)

    # GTA V .ymap entity rotation stores inverse rotation (conj(q) rotates local -> world).
    # Taking union of conj(q) and q covers both conventions tightly without ever under-sizing.
    wpts: list[tuple[float, float, float]] = []
    for lx in xs:
        for ly in ys:
            for lz in zs:
                rx1, ry1, rz1 = _qrot((lx, ly, lz), -qx, -qy, -qz, qw)
                wpts.append((px + rx1, py + ry1, pz + rz1))
                rx2, ry2, rz2 = _qrot((lx, ly, lz), qx, qy, qz, qw)
                wpts.append((px + rx2, py + ry2, pz + rz2))

    mn = (
        min(p[0] for p in wpts) - pad_xy,
        min(p[1] for p in wpts) - pad_xy,
        min(p[2] for p in wpts) - pad_z,
    )
    mx = (
        max(p[0] for p in wpts) + pad_xy,
        max(p[1] for p in wpts) + pad_xy,
        max(p[2] for p in wpts) + pad_z,
    )
    return mn, mx


def _is_ybn_world_space(ybn_path: Path) -> bool:
    """Return True if a `.ybn` file's collision geometry lives in world space (far from origin)."""
    b = gta5.Bound.import_rsc(str(ybn_path)).result
    # Check composite root position and child bounding boxes
    pos = b.position
    if math.hypot(float(pos.x), float(pos.y)) > 450.0:
        return True
    if hasattr(b, "bounds"):
        for ch in b.bounds:
            cb = ch.bound
            cpos = cb.position
            if math.hypot(float(cpos.x), float(cpos.y)) > 450.0:
                return True
            if hasattr(cb, "bounding_box"):
                bb = cb.bounding_box
                cx = 0.5 * (float(bb.min.x) + float(bb.max.x))
                cy = 0.5 * (float(bb.min.y) + float(bb.max.y))
                if math.hypot(cx, cy) > 450.0:
                    return True
    return False


def _point_aabb_dist_sq(pt: tuple[float, float, float], bmin: tuple[float, float, float], bmax: tuple[float, float, float]) -> float:
    dx = max(bmin[0] - pt[0], 0.0, pt[0] - bmax[0])
    dy = max(bmin[1] - pt[1], 0.0, pt[1] - bmax[1])
    dz = max(bmin[2] - pt[2], 0.0, pt[2] - bmax[2])
    return dx * dx + dy * dy + dz * dz


def _tag_mlo_ybn_room_ids(ybn_in: Path, ybn_out: Path, mlo_arch: gta5.ArchetypeDefinitionMlo) -> dict[str, Any]:
    """Tag every collision primitive in an MLO `.ybn` with bit-packed `room_id` (`1..N`) if currently 0."""
    b = gta5.Bound.import_rsc(str(ybn_in)).result
    room_boxes: list[tuple[int, tuple[float, float, float], tuple[float, float, float]]] = []
    for ri, rm in enumerate(mlo_arch.rooms):
        if ri == 0:
            continue
        bb = rm.bounding_box
        room_boxes.append((
            ri,
            (float(bb.min.x), float(bb.min.y), float(bb.min.z)),
            (float(bb.max.x), float(bb.max.y), float(bb.max.z)),
        ))

    tagged_prims = 0
    already_tagged = 0
    if isinstance(b, gta5.BoundComposite):
        b.generate_bvh = True
        for ch in b.bounds:
            cb = ch.bound
            if not hasattr(cb, "primitives") or not hasattr(cb, "vertices"):
                continue
            cb.generate_bvh = True
            verts = [(float(v.position.x), float(v.position.y), float(v.position.z)) for v in cb.vertices]
            for prim in cb.primitives:
                cur_mid = int(prim.material_id)
                cur_room = (cur_mid >> 16) & 0x1F
                if cur_room != 0:
                    already_tagged += 1
                    continue
                if not room_boxes:
                    continue
                idxs = [int(ix.index) for ix in prim.indices] if hasattr(prim, "indices") else []
                if idxs:
                    cx = sum(verts[i][0] for i in idxs) / len(idxs)
                    cy = sum(verts[i][1] for i in idxs) / len(idxs)
                    cz = sum(verts[i][2] for i in idxs) / len(idxs)
                else:
                    cx = cy = cz = 0.0
                # Choose containing room 1..N (or nearest interior room 1..N)
                best_room = room_boxes[0][0]
                best_d2 = float("inf")
                for ri, bmin, bmax in room_boxes:
                    d2 = _point_aabb_dist_sq((cx, cy, cz), bmin, bmax)
                    if d2 < best_d2:
                        best_d2 = d2
                        best_room = ri
                        if d2 == 0.0:
                            break
                # Pack room_id in bits 16..20, preserving material/procedural bits 0..15 (default concrete=1)
                base_low = cur_mid & 0xFFFF
                if (base_low & 0xFF) == 0:
                    base_low |= 1
                prim.material_id = (best_room << 16) | base_low
                tagged_prims += 1

    gta5.Bound.export_rsc(b, str(ybn_out))
    return {"tagged_prims": tagged_prims, "already_tagged": already_tagged}


def harden_mlo_resource(
    src_resource_dir: Path,
    dst_resource_dir: Path | None = None,
    rage_exe: Path = RAGE_EXE,
    gta5_exe: Path | None = DEFAULT_GTA5_EXE,
    validate_all_binaries: bool = True,
) -> dict[str, Any]:
    """Harden a FiveM MLO resource directory against RAGE `CInteriorInst` null-portal crashes.

    If `dst_resource_dir` differs from `src_resource_dir`, copies the full resource cleanly to
    `dst_resource_dir` first so the source worktree remains untouched.
    """
    src_resource_dir = Path(src_resource_dir)
    target_dir = Path(dst_resource_dir) if dst_resource_dir is not None else src_resource_dir

    if target_dir.resolve() != src_resource_dir.resolve():
        if target_dir.exists() or target_dir.is_symlink():
            if target_dir.is_symlink():
                target_dir.unlink()
            else:
                shutil.rmtree(target_dir)
        shutil.copytree(src_resource_dir, target_dir)

    stream_dir = target_dir / "stream"
    if not stream_dir.exists():
        return {"resource": target_dir.name, "skipped": True, "reason": "no stream/ directory"}

    report: dict[str, Any] = {
        "resource": target_dir.name,
        "target_dir": str(target_dir),
        "mlos_hardened": 0,
        "mlo_ybns_renamed": 0,
        "mlo_prims_room_tagged": 0,
        "dangling_phys_cleared": 0,
        "double_world_phys_cleared": 0,
        "local_ext_col_removed_from_ymap": 0,
        "milo_ymaps_before": 0,
        "milo_ymaps_after": 0,
        "milo_ymaps_split": [],
        "manifest_ok": False,
        "rage_checked": 0,
        "rage_failures": [],
    }

    # Index all existing .ybn files (case-insensitive stem -> Path) and classify world vs local space
    ybn_map: dict[str, Path] = {p.stem.lower(): p for p in stream_dir.rglob("*.ybn")}
    ybn_is_world: dict[str, bool] = {k: _is_ybn_world_space(p) for k, p in ybn_map.items()}

    # Collect which .ybn files are currently listed in non-MLO YMAP physics_dictionaries
    ext_ymap_paths: list[Path] = []
    milo_ymap_paths: list[Path] = []
    ymap_phys_refs: set[str] = set()
    for ym in sorted(stream_dir.rglob("*.ymap")):
        md = gta5.MapData.import_rsc(str(ym)).result
        has_mlo = any(isinstance(e, gta5.ArchetypeEntityMloInstance) for e in md.entities)
        if has_mlo:
            milo_ymap_paths.append(ym)
        else:
            ext_ymap_paths.append(ym)
            for pd in md.physics_dictionaries:
                nm = _hash_name(pd)
                if nm:
                    ymap_phys_refs.add(nm)

    report["milo_ymaps_before"] = len(milo_ymap_paths)

    # Step 1: Harden all .ytyp files and MLO .ybn files
    mlo_by_name: dict[str, gta5.ArchetypeDefinitionMlo] = {}
    mlo_by_hash: dict[int, gta5.ArchetypeDefinitionMlo] = {}
    local_ext_col_assigned: set[str] = set()
    stale_ybns_to_delete: set[Path] = set()

    for yp in sorted(stream_dir.rglob("*.ytyp")):
        mt = gta8.MapTypes.import_rsc(str(yp)).result
        changed = False
        for arch in mt.archetypes:
            aname = _hash_name(arch.name)
            if isinstance(arch, gta5.ArchetypeDefinitionMlo):
                if aname is None:
                    # Polymorph hash-only MLOs are already valid; still register by hash
                    mlo_by_hash[int(arch.name.hash)] = arch
                    continue

                mlo_by_name[aname] = arch
                mlo_by_hash[joaat(aname)] = arch
                old_phys = _hash_name(arch.physics_dictionary)

                # Locate MLO .ybn (prefer old_phys, else aname, else aname + "_col")
                src_ybn = None
                for cand in (old_phys, aname, f"{aname}_col"):
                    if cand and cand in ybn_map:
                        src_ybn = ybn_map[cand]
                        break

                if src_ybn is not None:
                    dst_ybn = src_ybn.parent / f"{aname}.ybn"
                    tag_res = _tag_mlo_ybn_room_ids(src_ybn, dst_ybn, arch)
                    report["mlo_prims_room_tagged"] += tag_res["tagged_prims"]
                    if src_ybn.resolve() != dst_ybn.resolve():
                        stale_ybns_to_delete.add(src_ybn)
                        report["mlo_ybns_renamed"] += 1
                    ybn_map[aname] = dst_ybn

                # Enforce 1:1 mlo.physics_dictionary == mlo.name
                arch.physics_dictionary = gta5.CombinedHashString(aname)
                arch.asset_type = gta5.ArchetypeAssetType.ASSETLESS
                arch.flags = 0
                arch.mlo_flags = 0
                arch.lod_distance = max(float(arch.lod_distance), 450.0)

                # Harden interior entities
                n_ents = len(arch.entities)
                for ei, ent in enumerate(arch.entities):
                    if ei == 0:
                        ent.flags = 0
                        ent.lod_distance = max(float(ent.lod_distance), 450.0)
                    else:
                        ent.flags = 1572872
                    if int(ent.guid) == 0:
                        ent.guid = _det_guid(f"{target_dir.name}:{aname}:ent:{ei}")

                # Harden rooms (Polymorph/vanilla flags=96, verified portal_count, entity 0 attached)
                for ri, rm in enumerate(arch.rooms):
                    rm.flags = 96
                    rm.portal_count = sum(1 for pt in arch.portals if pt.room_from == ri or pt.room_to == ri)
                    valid_att = [idx for idx in rm.attached_objects if 0 <= idx < n_ents]
                    if n_ents > 0 and 0 not in valid_att:
                        valid_att.insert(0, 0)
                    rm.attached_objects = valid_att

                report["mlos_hardened"] += 1
                changed = True
            else:
                # Non-MLO archetype: audit physics_dictionary
                pnm = _hash_name(arch.physics_dictionary)
                if not pnm:
                    continue
                is_shell = bool(aname and (aname.endswith("_int_shell") or aname.endswith("_shell")))
                is_lod = bool(aname and (aname.endswith("_lod1") or aname.endswith("_lod2") or aname.endswith("_slod1")))
                if is_shell or pnm not in ybn_map:
                    arch.physics_dictionary = gta5.CombinedHashString("")
                    report["dangling_phys_cleared"] += 1
                    changed = True
                elif ybn_is_world.get(pnm, False):
                    # World-space static collision is loaded by *_ext.ymap physics_dictionaries ONLY!
                    arch.physics_dictionary = gta5.CombinedHashString("")
                    report["double_world_phys_cleared"] += 1
                    changed = True
                else:
                    # Local-space exterior .ybn (e.g., atlas_todthill, atlas_curtis):
                    # attach ONLY to one HD archetype (never LOD1/LOD2, never duplicated 10x)
                    if is_lod or pnm in local_ext_col_assigned:
                        arch.physics_dictionary = gta5.CombinedHashString("")
                        changed = True
                    else:
                        local_ext_col_assigned.add(pnm)

        if changed:
            gta8.MapTypes.export_rsc(mt, str(yp))

    # Delete stale renamed *_mlo_col.ybn files
    for stale in stale_ybns_to_delete:
        if stale.exists():
            stale.unlink()

    # Step 2: Clean exterior YMAPs — remove any local-space .ybn from physics_dictionaries so it won't float at (0,0,0)
    for ym in ext_ymap_paths:
        md = gta5.MapData.import_rsc(str(ym)).result
        orig_pds = list(md.physics_dictionaries)
        kept_pds = []
        removed = 0
        for pd in orig_pds:
            pnm = _hash_name(pd)
            if pnm and pnm in ybn_is_world and not ybn_is_world[pnm]:
                removed += 1
                continue
            kept_pds.append(pd)
        if removed > 0:
            md.physics_dictionaries = kept_pds
            if not kept_pds:
                md.content_flags = int(md.content_flags) & (~64)
            gta5.MapData.export_rsc(md, str(ym))
            report["local_ext_col_removed_from_ymap"] += removed

    # Step 3: Split any multi-MLO *_milo_.ymap into strictly 1 ArchetypeEntityMloInstance per file
    # and harden every single-MLO *_milo_.ymap!
    used_guids: set[int] = set()
    used_milo_names: set[str] = set()
    new_milo_count = 0

    for ym in milo_ymap_paths:
        md = gta5.MapData.import_rsc(str(ym)).result
        mlo_ents = [e for e in md.entities if isinstance(e, gta5.ArchetypeEntityMloInstance)]
        is_multi = len(mlo_ents) > 1 or len(md.entities) > 1

        if is_multi:
            report["milo_ymaps_split"].append({"source": ym.name, "instances": len(mlo_ents)})
            # Remove the multi-MLO ymap file before emitting individual ones
            ym.unlink()

        # Count occurrences of each archetype in this file for clean naming
        arch_totals: dict[str, int] = {}
        for ent in mlo_ents:
            key = _hash_name(ent.archetype_name) or f"h_{int(ent.archetype_name.hash):08x}"
            arch_totals[key] = arch_totals.get(key, 0) + 1
        arch_seen: dict[str, int] = {}

        for ei, ent in enumerate(mlo_ents):
            enm = _hash_name(ent.archetype_name)
            mlo_arch = mlo_by_name.get(enm) if enm else mlo_by_hash.get(int(ent.archetype_name.hash))

            if is_multi:
                key = enm or f"h_{int(ent.archetype_name.hash):08x}"
                arch_seen[key] = arch_seen.get(key, 0) + 1
                base = key[:-4] if key.endswith("_mlo") else key
                if arch_totals[key] > 1:
                    ymap_stem = f"{base}_i{arch_seen[key]:02d}_milo_"
                else:
                    ymap_stem = f"{base}_milo_"
                # Guarantee unique stem
                while ymap_stem in used_milo_names:
                    ymap_stem = f"{base}_{ei:02d}_milo_"
                out_ymap = ym.parent / f"{ymap_stem}.ymap"
            else:
                ymap_stem = ym.stem
                out_ymap = ym

            used_milo_names.add(ymap_stem)

            # Build hardened single-instance MapData
            new_md = gta5.MapData()
            new_md.name = gta5.CombinedHashString(ymap_stem)
            new_md.flags = 0
            new_md.content_flags = 9  # HD (1) | MLO (8)
            new_md.physics_dictionaries = []

            # Harden entity fields to match Polymorph/vanilla GTA V
            ent.flags = 1572865
            ent.lod_level = gta5.ArchetypeLodType.HD
            ent.lod_distance = max(float(ent.lod_distance), 450.0)
            ent.parent_index = -1
            ent.num_children = 0
            ent.scale_xy = 1.0
            ent.scale_z = 1.0
            ent.group_id = 0
            ent.floor_id = 0
            ent.mlo_inst_flags = 0
            if mlo_arch is not None:
                ent.num_exit_portals = sum(1 for pt in mlo_arch.portals if pt.room_from == 0 or pt.room_to == 0)

            guid = int(ent.guid)
            if guid == 0 or guid in used_guids:
                guid = _det_guid(f"{target_dir.name}:{ymap_stem}:{ei}")
                while guid in used_guids:
                    guid += 1
            ent.guid = guid
            used_guids.add(guid)

            new_md.entities = [ent]

            # Tight per-building world-space entities_extents + generous streaming_extents
            ent_min, ent_max = _compute_instance_world_aabb(mlo_arch, ent, pad_xy=1.5, pad_z=1.5)
            new_md.entities_extents_min = pymateria.Vector3f(*ent_min)
            new_md.entities_extents_max = pymateria.Vector3f(*ent_max)
            new_md.streaming_extents_min = pymateria.Vector3f(ent_min[0] - 250.0, ent_min[1] - 250.0, ent_min[2] - 120.0)
            new_md.streaming_extents_max = pymateria.Vector3f(ent_max[0] + 250.0, ent_max[1] + 250.0, ent_max[2] + 150.0)

            gta5.MapData.export_rsc(new_md, str(out_ymap))
            new_milo_count += 1

    report["milo_ymaps_after"] = new_milo_count

    # Step 4: Regenerate _manifest.ymf via rage.exe manifest generate
    manifest_dir = stream_dir
    if (stream_dir / "mlo" / "_manifest.ymf").exists() and not (stream_dir / "_manifest.ymf").exists():
        manifest_dir = stream_dir / "mlo"
    out_ymf = manifest_dir / "_manifest.ymf"

    cmd = [str(rage_exe), "--no-update-check", "manifest", "generate", str(stream_dir), "-o", str(out_ymf)]
    if gta5_exe is not None and Path(gta5_exe).exists():
        cmd.extend(["--exe", str(gta5_exe)])
    mres = subprocess.run(cmd, capture_output=True, text=True)
    if mres.returncode != 0 and "--exe" in cmd:
        # Retry without --exe if game path unavailable
        cmd = [str(rage_exe), "--no-update-check", "manifest", "generate", str(stream_dir), "-o", str(out_ymf)]
        mres = subprocess.run(cmd, capture_output=True, text=True)
    report["manifest_ok"] = mres.returncode == 0 and out_ymf.exists() and out_ymf.stat().st_size > 0
    if not report["manifest_ok"]:
        report["manifest_stderr"] = mres.stderr.strip()[:500]

    # Step 5: Validate all compiled RSC7 binaries via rage.exe resource info
    if validate_all_binaries and rage_exe.exists():
        for ext in ("*.ytyp", "*.ymap", "*.ybn", "*.ydr", "*.ytd"):
            for fp in sorted(stream_dir.rglob(ext)):
                vr = subprocess.run(
                    [str(rage_exe), "--no-update-check", "resource", "info", str(fp)],
                    capture_output=True,
                    text=True,
                )
                report["rage_checked"] += 1
                if vr.returncode != 0:
                    report["rage_failures"].append({"file": str(fp.relative_to(stream_dir)), "err": vr.stderr.strip()[:250]})

    return report


def audit_mlo_resource(resource_dir: Path) -> dict[str, Any]:
    """Audit a FiveM MLO resource for ALL known RAGE crash/collision invariants (0 issues = PASS)."""
    resource_dir = Path(resource_dir)
    stream_dir = resource_dir / "stream"
    issues: list[str] = []
    if not stream_dir.exists():
        return {"resource": resource_dir.name, "ok": True, "mlo_count": 0, "milo_ymaps": 0, "issues": []}

    ybns = {p.stem.lower(): p for p in stream_dir.rglob("*.ybn")}
    ydrs = {p.stem.lower(): p for p in stream_dir.rglob("*.ydr")}
    mlo_defs: dict[str, gta5.ArchetypeDefinitionMlo] = {}
    mlo_by_hash: dict[int, gta5.ArchetypeDefinitionMlo] = {}

    for yp in sorted(stream_dir.rglob("*.ytyp")):
        mt = gta8.MapTypes.import_rsc(str(yp)).result
        for a in mt.archetypes:
            nm = _hash_name(a.name)
            if isinstance(a, gta5.ArchetypeDefinitionMlo):
                mlo_by_hash[int(a.name.hash)] = a
                if nm:
                    mlo_defs[nm] = a
                pnm = _hash_name(a.physics_dictionary)
                if nm and pnm != nm:
                    issues.append(f"MLO {nm}: physics_dictionary={pnm} != mlo_name")
                if nm and nm not in ybns:
                    issues.append(f"MLO {nm}: missing {nm}.ybn")
                elif nm and nm in ybns:
                    # Verify room_id tagging on MLO .ybn
                    b = gta5.Bound.import_rsc(str(ybns[nm])).result
                    if isinstance(b, gta5.BoundComposite):
                        has_nonzero_room = False
                        total_prims = 0
                        for ch in b.bounds:
                            if hasattr(ch.bound, "primitives"):
                                for pr in ch.bound.primitives:
                                    total_prims += 1
                                    if ((int(pr.material_id) >> 16) & 0x1F) != 0:
                                        has_nonzero_room = True
                                        break
                            if has_nonzero_room:
                                break
                        if total_prims > 0 and len(a.rooms) > 1 and not has_nonzero_room:
                            issues.append(f"MLO {nm}: all {total_prims} collision primitives have room_id=0 (limbo)")
                for ri, rm in enumerate(a.rooms):
                    actual_pc = sum(1 for pt in a.portals if pt.room_from == ri or pt.room_to == ri)
                    if rm.portal_count != actual_pc:
                        issues.append(f"MLO {nm or hex(a.name.hash)} rm[{ri}] portal_count={rm.portal_count} != {actual_pc}")
                    for obj_i in rm.attached_objects:
                        if obj_i < 0 or obj_i >= len(a.entities):
                            issues.append(f"MLO {nm} rm[{ri}] invalid attached_object {obj_i}")
                for pi, pt in enumerate(a.portals):
                    if not (0 <= pt.room_from < len(a.rooms) and 0 <= pt.room_to < len(a.rooms)):
                        issues.append(f"MLO {nm} pt[{pi}] invalid rooms {pt.room_from}->{pt.room_to}")
                    if len(pt.corners) != 4:
                        issues.append(f"MLO {nm} pt[{pi}] corners={len(pt.corners)}")
            else:
                pnm = _hash_name(a.physics_dictionary)
                if pnm:
                    if pnm not in ybns:
                        ydr_p = ydrs.get(nm or "")
                        has_eb = bool(ydr_p and gta8.Drawable.import_rsc(str(ydr_p)).result.bound is not None)
                        if not has_eb:
                            issues.append(f"ARCH {nm}: dangling physics_dictionary={pnm}")
                    elif _is_ybn_world_space(ybns[pnm]):
                        issues.append(f"ARCH {nm}: references world-space physics_dictionary={pnm}")

    milo_ymaps = 0
    seen_milo_stems: list[str] = []
    for ym in sorted(stream_dir.rglob("*.ymap")):
        md = gta5.MapData.import_rsc(str(ym)).result
        mlo_ents = [e for e in md.entities if isinstance(e, gta5.ArchetypeEntityMloInstance)]
        if mlo_ents:
            milo_ymaps += 1
            seen_milo_stems.append(ym.stem.lower())
            if len(md.entities) != 1:
                issues.append(f"YMAP {ym.name}: has {len(md.entities)} entities (MUST be exactly 1 MLO instance!)")
            for ei, e in enumerate(mlo_ents):
                if e.lod_level != gta5.ArchetypeLodType.HD:
                    issues.append(f"YMAP {ym.name}[{ei}]: lod_level={e.lod_level} != HD")
                if int(e.flags) != 1572865:
                    issues.append(f"YMAP {ym.name}[{ei}]: flags={e.flags} != 1572865")
                if int(e.guid) == 0:
                    issues.append(f"YMAP {ym.name}[{ei}]: guid=0")
                ma = mlo_by_hash.get(int(e.archetype_name.hash))
                if ma is not None:
                    actual_exit = sum(1 for pt in ma.portals if pt.room_from == 0 or pt.room_to == 0)
                    if e.num_exit_portals != actual_exit:
                        issues.append(f"YMAP {ym.name}[{ei}]: num_exit_portals={e.num_exit_portals} != {actual_exit}")
        else:
            for pd in md.physics_dictionaries:
                pnm = _hash_name(pd)
                if pnm and pnm in ybns and not _is_ybn_world_space(ybns[pnm]):
                    issues.append(f"YMAP {ym.name}: physics_dictionary {pnm} is local-space (would float at 0,0,0)")

    # Verify _manifest.ymf contains every MLO phys_dict and every milo ymap hash
    ymfs = sorted(stream_dir.rglob("_manifest.ymf"))
    if (mlo_defs or milo_ymaps) and not ymfs:
        issues.append("Missing _manifest.ymf")
    elif ymfs:
        words: set[int] = set()
        for mf in ymfs:
            raw = mf.read_bytes()
            words.update(struct.unpack_from(f">{len(raw) // 4}I", raw, 0))
        for mlo_nm in mlo_defs:
            if joaat(mlo_nm) not in words:
                issues.append(f"YMF: MLO {mlo_nm} missing from _manifest.ymf")
        for mstem in seen_milo_stems:
            if joaat(mstem) not in words:
                issues.append(f"YMF: milo ymap {mstem} missing from _manifest.ymf")

    return {
        "resource": resource_dir.name,
        "ok": len(issues) == 0,
        "mlo_count": len(mlo_by_hash),
        "milo_ymaps": milo_ymaps,
        "issues": issues,
    }
