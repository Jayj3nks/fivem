"""Project Atlas Worktree 04 (atlas-richmond) — Consolidated Dual-Development Resource Builder.

Builds the single worktree production resource `resources/[atlas]/atlas_richmond/` containing
TWO independent placement layers:
  1) `atrm_richmond_terrace.{ytyp,ext.ymap,milo_.ymap}`:
     - All 6 commissioned Richmond Terrace Houses residential BINs (`5113004`, `5108497`,
       `5108498`, `5108499` + 71 Jersey Community Center, `5113003` + 121/111 Jersey Walkout
       Management/Maintenance level, `5108496`)
     - Ancillary Bldg 7 Garage (`BIN 5146062`)
     - Surveyed terraced retaining walls (`atrm_rt_retaining_walls`)
  2) `atrm_cassidy_lafayette.{ytyp,ext.ymap,milo_.ymap}`:
     - Reconciled Cassidy-Lafayette Houses (`BIN 5001763` Bldg 1, unified H-complex
       `BIN 5001762` combining CSV Bldgs 2 & 3 + `125 Cassidy Pl` 1-story Senior Center bridge,
       `BIN 5001761` Bldg 4)
     - Ancillary Octagonal Courtyard Pavilion (`BIN 5166134`)
"""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from atlas_foundation import CACHE_ROOT, FRAGMENTS_DIR as GLOBAL_FRAGMENTS_ROOT
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import (
    generate_manifest_ymf,
    render_3d_preview_with_rage,
)
from atlas_foundation.coords import epsg32118_to_fivem
from atlas_foundation.integrate import integrate_fragments, write_worktree_fragment

from atlas_richmond import (
    ANCILLARY_STRUCTURES,
    ASSET_PREFIX,
    BRANCH_NAME,
    BUILDING_SPECS,
    CWXML_DIR,
    FRAGMENTS_DIR,
    HANDOFF_DIR,
    REFERENCES_DIR,
    REPORTS_DIR,
    RESOURCE_DIR,
    RESOURCE_NAME,
    SHARED_YTD_NAME,
    STREAM_DIR,
    WORKTREE_ID,
)
from atlas_richmond.geometry import (
    build_atrm_ybn_from_buckets,
    build_atrm_ydr_from_buckets,
    export_atrm_glb_preview,
    generate_ancillary_structure_geometry,
    generate_rt_site_retaining_walls,
)
from atlas_richmond.packaging import (
    _make_base_arch,
    build_single_building_assets,
    export_atrm_ox_doorlock,
    load_ancillary_record,
    run_rage_plot,
    write_placement_layer,
)
from atlas_richmond.textures import build_atrm_shared_ytd
from atlas_richmond.validator import run_17_check_resource_validation

REF_ARCHIVE = CACHE_ROOT / "Atlas-Worktrees" / "04-atlas-richmond" / "References"


def _fit_panel(img_path: Path, size: tuple[int, int] = (520, 400), bg=(22, 24, 30)) -> Image.Image:
    canvas = Image.new("RGB", size, bg)
    if img_path.exists() and img_path.stat().st_size > 1000:
        im = Image.open(img_path).convert("RGB")
        im.thumbnail((size[0] - 12, size[1] - 12), Image.Resampling.LANCZOS)
        canvas.paste(im, ((size[0] - im.width) // 2, (size[1] - im.height) // 2))
    return canvas


def _build_visual_board(title: str, rows: list[list[tuple[str, Path]]], out_png: Path) -> Path:
    col_w, row_h, pad = 520, 435, 16
    ncols = max((len(r) for r in rows), default=4)
    w = col_w * ncols + pad * (ncols + 1)
    h = row_h * len(rows) + pad * (len(rows) + 1) + 46
    board = Image.new("RGB", (w, h), (16, 18, 24))
    draw = ImageDraw.Draw(board)
    draw.text((pad, 14), title, fill=(235, 242, 248))
    for ri, row in enumerate(rows):
        y0 = 46 + pad + ri * (row_h + pad)
        for ci, (lbl, pth) in enumerate(row):
            x0 = pad + ci * (col_w + pad)
            draw.text((x0 + 4, y0), lbl, fill=(138, 214, 255))
            board.paste(_fit_panel(pth, (col_w, row_h - 30)), (x0, y0 + 22))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    board.save(out_png)
    return out_png


def build_all_developments() -> dict[str, Any]:
    """Build consolidated `resources/[atlas]/atlas_richmond`, validate all 17 checks, and write integration fragments."""
    for d in (STREAM_DIR, CWXML_DIR, HANDOFF_DIR):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)
    renders_dir = REPORTS_DIR / "renders"
    if renders_dir.exists():
        shutil.rmtree(renders_dir)
    renders_dir.mkdir(parents=True, exist_ok=True)

    # 1. Build single shared texture dictionary ONCE
    ytd_path = build_atrm_shared_ytd(STREAM_DIR, cwxml_dir=CWXML_DIR, ytd_name=SHARED_YTD_NAME)

    # 2. Build all 9 unique physical commissioned residential buildings
    rt_buildings: list[dict[str, Any]] = []
    cl_buildings: list[dict[str, Any]] = []
    for nyc_bin, spec in BUILDING_SPECS.items():
        built = build_single_building_assets(nyc_bin, STREAM_DIR, CWXML_DIR, SHARED_YTD_NAME, glb_dir=HANDOFF_DIR)
        if spec["dev_slug"] == "richmond_terrace":
            rt_buildings.append(built)
        else:
            cl_buildings.append(built)

    all_buildings = rt_buildings + cl_buildings

    # 3. Build Ancillary Site Structures (`BIN 5146062` RT Garage & `BIN 5166134` CL Octagonal Pavilion) + RT Retaining Walls
    ancillary_recs: list[dict[str, Any]] = []
    rt_extras: list[dict[str, Any]] = []
    cl_extras: list[dict[str, Any]] = []
    anc_by_bin: dict[str, dict[str, Any]] = {}

    for abin, aspec in ANCILLARY_STRUCTURES.items():
        arec = load_ancillary_record(abin)
        ancillary_recs.append(arec)
        stem = f"{ASSET_PREFIX}{aspec['slug']}"
        avis, acol = generate_ancillary_structure_geometry(abin, arec["local_poly"], arec["height_m"], arec["found_drop_m"])
        ydr_a, bmin_a, bmax_a, _ = build_atrm_ydr_from_buckets(stem, avis, STREAM_DIR, CWXML_DIR)
        ybn_a, _ = build_atrm_ybn_from_buckets(
            f"{stem}_col", acol, STREAM_DIR, CWXML_DIR, world_offset=arec["world_pos"], heading_deg_ccw=0.0, room_id=0
        )
        export_atrm_glb_preview(avis, HANDOFF_DIR / f"{stem}.glb")
        arch_a = _make_base_arch(stem, SHARED_YTD_NAME, f"{stem}_col", bmin_a, bmax_a, 450.0)
        ex_item = {
            "arch_name": stem,
            "col_dict": f"{stem}_col",
            "world_pos": arec["world_pos"],
            "heading_deg": 0.0,
            "bmin": bmin_a,
            "bmax": bmax_a,
            "archetypes": [arch_a],
            "ydr_path": ydr_a,
            "ybn_path": ybn_a,
        }
        anc_by_bin[abin] = ex_item
        if abin == "5146062":
            rt_extras.append(ex_item)
        else:
            cl_extras.append(ex_item)

    # Retaining walls along Richmond Terrace hillside (`retaining_walls.json`)
    rt_origin = rt_buildings[0]["record"]["world_pos"]
    rw_vis, rw_col, rw_stats = generate_rt_site_retaining_walls(rt_origin)
    if rw_stats["wall_segments"] > 0 and any(b.faces for b in rw_vis.values()):
        rw_stem = f"{ASSET_PREFIX}rt_retaining_walls"
        rw_ydr, rw_bmin, rw_bmax, _ = build_atrm_ydr_from_buckets(rw_stem, rw_vis, STREAM_DIR, CWXML_DIR)
        rw_ybn, _ = build_atrm_ybn_from_buckets(
            f"{rw_stem}_col", rw_col, STREAM_DIR, CWXML_DIR, world_offset=rt_origin, heading_deg_ccw=0.0, room_id=0
        )
        export_atrm_glb_preview(rw_vis, HANDOFF_DIR / f"{rw_stem}.glb")
        rt_extras.append({
            "arch_name": rw_stem,
            "col_dict": f"{rw_stem}_col",
            "world_pos": rt_origin,
            "heading_deg": 0.0,
            "bmin": rw_bmin,
            "bmax": rw_bmax,
            "archetypes": [_make_base_arch(rw_stem, SHARED_YTD_NAME, f"{rw_stem}_col", rw_bmin, rw_bmax, 450.0)],
            "ydr_path": rw_ydr,
            "ybn_path": rw_ybn,
        })

    # 4. Export TWO COMPLETELY INDEPENDENT PLACEMENT LAYERS
    layer_rt = write_placement_layer("atrm_richmond_terrace", rt_buildings, rt_extras, STREAM_DIR)
    layer_cl = write_placement_layer("atrm_cassidy_lafayette", cl_buildings, cl_extras, STREAM_DIR)
    layer_outputs = {"richmond_terrace": layer_rt, "cassidy_lafayette": layer_cl}

    # 5. Generate `_manifest.ymf` & `fxmanifest.lua`
    ymf_res = generate_manifest_ymf(STREAM_DIR)
    fx_lines = [
        "fx_version 'cerulean'",
        "game 'gta5'",
        "this_is_a_map 'yes'",
        "",
        "-- Project Atlas Worktree 04 (atlas-richmond): Richmond Terrace Houses & Cassidy-Lafayette Houses",
        "-- Two independent placement layers sharing a single compact texture dictionary (`atrm_shared_arch.ytd`)",
        "",
        "files {",
        "    'stream/atrm_richmond_terrace.ytyp',",
        "    'stream/atrm_cassidy_lafayette.ytyp',",
        "    'stream/_manifest.ymf',",
        "}",
        "",
        "data_file 'DLC_ITYP_REQUEST' 'stream/atrm_richmond_terrace.ytyp'",
        "data_file 'DLC_ITYP_REQUEST' 'stream/atrm_cassidy_lafayette.ytyp'",
        "",
    ]
    (RESOURCE_DIR / "fxmanifest.lua").write_text("\n".join(fx_lines), encoding="utf-8")
    export_atrm_ox_doorlock(all_buildings, RESOURCE_DIR / "ox_doorlock_richmond.json")

    # 6. Full 17-check Validation Suite
    val_report = run_17_check_resource_validation(RESOURCE_DIR, all_buildings, ancillary_recs, layer_outputs)
    (REPORTS_DIR / "validation_report.json").write_text(
        json.dumps(val_report, indent=2, default=lambda o: o.item() if hasattr(o, "item") else str(o)),
        encoding="utf-8",
    )

    # 7. Render Key Variant 3D Previews + MLO Plots & Separate Visual Comparison Boards for BOTH Sites
    render_targets = ["5113004", "5108499", "5113003", "5108496", "5001763", "5001762", "5001761"]
    rendered_files: dict[str, dict[str, Path]] = {}
    bmap = {b["nyc_bin"]: b for b in all_buildings}
    for nyc_bin in render_targets:
        b = bmap[nyc_bin]
        ly = layer_rt if b["record"]["spec"]["dev_slug"] == "richmond_terrace" else layer_cl
        r3d = renders_dir / f"{b['stem']}_ext_hd_3d.png"
        rplot = renders_dir / f"{b['stem']}_plot.png"
        render_3d_preview_with_rage(b["ydr_hd"], r3d, ytd_path)
        # Compute building world XY bounding box so rage.exe plot zooms squarely onto THIS MLO + exterior!
        fr = b["record"]["frame"]
        lpoly = b["record"]["local_poly"]
        from shapely.ops import transform as shp_t
        from atlas_foundation.coords import blender_local_to_fivem
        import tempfile, pymateria, pymateria.gta5 as _g5
        wpoly = shp_t(lambda x, y, z=None: blender_local_to_fivem(x, y, 0.0, fr)[:2], lpoly)
        bx0, by0, bx1, by1 = wpoly.bounds
        with tempfile.TemporaryDirectory() as tpd:
            tmp_milo = Path(tpd) / f"{b['stem']}_single_milo_.ymap"
            md1 = _g5.MapData()
            md1.name = _g5.CombinedHashString(f"{b['stem']}_milo_")
            md1.content_flags = 9
            md1.entities = [b["mlo_inst"]]
            md1.entities_extents_min = pymateria.Vector3f(bx0 - 5.0, by0 - 5.0, -20.0)
            md1.entities_extents_max = pymateria.Vector3f(bx1 + 5.0, by1 + 5.0, 80.0)
            md1.streaming_extents_min = pymateria.Vector3f(bx0 - 200.0, by0 - 200.0, -80.0)
            md1.streaming_extents_max = pymateria.Vector3f(bx1 + 200.0, by1 + 200.0, 150.0)
            _g5.MapData.export_rsc(md1, str(tmp_milo))
            run_rage_plot(
                STREAM_DIR,
                Path(ly["ytyp_path"]),
                tmp_milo,
                b["ydr_int"],
                b["ybn_int"],
                rplot,
                region_xy=(bx0 - 6.0, by0 - 6.0, bx1 + 6.0, by1 + 6.0),
                extra_inputs=[b["ybn_ext"], b["ydr_hd"]],
            )
        rendered_files[nyc_bin] = {"3d": r3d, "plot": rplot}

    # Also render 3D previews for ancillary pavilion (`5166134`) & garage (`5146062`)
    for abin, item in anc_by_bin.items():
        r3d = renders_dir / f"{item['arch_name']}_3d.png"
        render_3d_preview_with_rage(item["ydr_path"], r3d, ytd_path)
        rendered_files[abin] = {"3d": r3d}

    rt_board = _build_visual_board(
        "PROJECT ATLAS | RICHMOND TERRACE HOUSES (6 BINs + 71 Community Center + 121 Walkout + 131GAR) Visual Comparison",
        [
            [
                ("456 Richmond Terr Ref (03.jpg)", REF_ARCHIVE / "06 Richmond Terrace Houses" / "03.jpg"),
                ("BIN 5113004 2024 Ortho + OTI", REFERENCES_DIR / "BIN_5113004_rt_b01_bin5113004" / "current" / "aerial_ortho" / "BIN_5113004_nys_ortho_2024.png"),
                ("RT B01 8F Slab rage 3D (6-view)", rendered_files["5113004"]["3d"]),
                ("RT B01 rage plot MLO+Col", rendered_files["5113004"]["plot"]),
            ],
            [
                ("RT Overview Ref (01.jpg)", REF_ARCHIVE / "06 Richmond Terrace Houses" / "01.jpg"),
                ("BIN 5108499 2024 Ortho + OTI", REFERENCES_DIR / "BIN_5108499_rt_b04_bin5108499" / "current" / "aerial_ortho" / "BIN_5108499_nys_ortho_2024.png"),
                ("RT B04 Tower+71 Comm Ctr 3D", rendered_files["5108499"]["3d"]),
                ("RT B04 MLO+Community Plot", rendered_files["5108499"]["plot"]),
            ],
            [
                ("RT End Wall & Slope Ref (02.jpg)", REF_ARCHIVE / "06 Richmond Terrace Houses" / "02.jpg"),
                ("BIN 5113003 2024 Ortho + OTI", REFERENCES_DIR / "BIN_5113003_rt_b05_bin5113003" / "current" / "aerial_ortho" / "BIN_5113003_nys_ortho_2024.png"),
                ("RT B05 Walkout Slope 3D", rendered_files["5113003"]["3d"]),
                ("RT B05 2-Level Walkout Plot", rendered_files["5113003"]["plot"]),
            ],
        ],
        REPORTS_DIR / "visual_comparison_richmond_terrace.png",
    )

    cl_board = _build_visual_board(
        "PROJECT ATLAS | CASSIDY-LAFAYETTE HOUSES (BIN 5001763, Unified H-Complex 5001762+125 Sr Ctr, 5001761, Pavilion 5166134)",
        [
            [
                ("145 Cassidy Pl Ref (01.jpg)", REF_ARCHIVE / "03 Cassidy Lafayette Houses" / "01.jpg"),
                ("BIN 5001763 2024 Ortho + OTI", REFERENCES_DIR / "BIN_5001763_cl_b01_bin5001763" / "current" / "aerial_ortho" / "BIN_5001763_nys_ortho_2024.png"),
                ("CL B01 Serrated Slab rage 3D", rendered_files["5001763"]["3d"]),
                ("CL B01 rage plot MLO+Col", rendered_files["5001763"]["plot"]),
            ],
            [
                ("125 Senior Bridge Ref (02.jpg)", REF_ARCHIVE / "03 Cassidy Lafayette Houses" / "02.jpg"),
                ("BIN 5001762 2024 Ortho + OTI", REFERENCES_DIR / "BIN_5001762_cl_b02_b03_bin5001762" / "current" / "aerial_ortho" / "BIN_5001762_nys_ortho_2024.png"),
                ("CL H-Complex+Bridge rage 3D", rendered_files["5001762"]["3d"]),
                ("CL H-Complex 3-Door MLO Plot", rendered_files["5001762"]["plot"]),
            ],
            [
                ("Site Aerial Context 2024", REFERENCES_DIR / "site_aerials" / "cassidy_lafayette_ortho_2024_overlay.png"),
                ("BIN 5001761 2024 Ortho + OTI", REFERENCES_DIR / "BIN_5001761_cl_b04_bin5001761" / "current" / "aerial_ortho" / "BIN_5001761_nys_ortho_2024.png"),
                ("CL B04 rage 3D", rendered_files["5001761"]["3d"]),
                ("CL Pavilion BIN 5166134 3D", rendered_files["5166134"]["3d"]),
            ],
        ],
        REPORTS_DIR / "visual_comparison_cassidy_lafayette.png",
    )

    # 8. Write worktree fragment (`fragments/atlas-richmond/fragment.json`) & verify global `integrate_fragments`!
    all_arch_names = sorted({
        a.name.string_or_placeholder.lower() if hasattr(a.name, "string_or_placeholder") else str(a.name).lower()
        for b in all_buildings
        for a in b["archetypes"]
    } | {
        a.name.string_or_placeholder.lower() if hasattr(a.name, "string_or_placeholder") else str(a.name).lower()
        for ex in (rt_extras + cl_extras)
        for a in ex["archetypes"]
    })
    all_bins_listed = list(BUILDING_SPECS.keys()) + list(ANCILLARY_STRUCTURES.keys())
    frag_path = write_worktree_fragment(
        worktree_id=WORKTREE_ID,
        branch=BRANCH_NAME,
        asset_prefix=ASSET_PREFIX,
        resources=[{
            "resource_name": RESOURCE_NAME,
            "enabled": True,
            "placement_layers": ["atrm_richmond_terrace", "atrm_cassidy_lafayette"],
            "archetypes": all_arch_names,
            "bins": all_bins_listed,
        }],
        replaced_bins=all_bins_listed,
        out_dir=GLOBAL_FRAGMENTS_ROOT,
    )
    integ = integrate_fragments()

    # 9. Write concise human-readable Validation Report Markdown
    md = [
        "# Project Atlas `atlas-richmond` — 17-Check Production Validation & Budget Report",
        "",
        f"**Generated UTC:** `{datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}` | **Passed:** **`{val_report['passed_checks']} / {val_report['total_checks']}`** (`all_17_passed={val_report['all_17_passed']}`)",
        f"**RSC7 Binaries Validated (`rage.exe`):** `{val_report['rsc_validated_count']}` | **Integration Conflicts:** `{integ['conflict_count']}`",
        "",
        "## Independent Placement Layers",
        f"- **Richmond Terrace Houses (`atrm_richmond_terrace`):** `{layer_rt['ext_entity_count']}` ext entities (6 residential + garage + retaining walls), `{layer_rt['mlo_entity_count']}` MLO instances",
        f"- **Cassidy-Lafayette Houses (`atrm_cassidy_lafayette`):** `{layer_cl['ext_entity_count']}` ext entities (3 reconciled buildings incl. H-complex `5001762` + pavilion), `{layer_cl['mlo_entity_count']}` MLO instances",
        "",
        "## Performance Budget Summary",
        f"- Shared YTDs: `{val_report['budget']['shared_ytd_count']}` | YTYPs: `{val_report['budget']['ytyp_count']}` | YMAPs: `{val_report['budget']['ymap_count']}` (<= 20) | YDRs: `{val_report['budget']['ydr_count']}` | YBNs: `{val_report['budget']['ybn_count']}`",
        f"- Stream Total: `{val_report['budget']['stream_total_mb']} MB` | Max File Size: `{val_report['budget']['max_file_mb']} MB` (< 16 MB)",
        "",
        "## 17-Check Matrix",
        "",
        "| Check | Pass | Detail |",
        "|---|:---:|---|",
    ]
    for cname, cv in val_report["checks"].items():
        md.append(f"| `{cname}` | {'PASS' if cv['passed'] else 'FAIL'} | {cv['detail']} |")
    (REPORTS_DIR / "validation_report.md").write_text("\n".join(md), encoding="utf-8")

    # 10. Sync ten_record_audit status to OFFLINE_CHECKED when all 17 checks pass (runtime remains PENDING)
    audit_json = REPORTS_DIR / "ten_record_audit.json"
    audit_md = REPORTS_DIR / "ten_record_audit.md"
    if val_report["all_17_passed"] and audit_json.exists():
        adata = json.loads(audit_json.read_text(encoding="utf-8"))
        for r in adata.get("records", []):
            r["workflow_status"] = "OFFLINE_CHECKED"
            r["runtime_status"] = "PENDING"
        adata["offline_validation_passed"] = True
        adata["runtime_status"] = "PENDING"
        audit_json.write_text(json.dumps(adata, indent=2), encoding="utf-8")
    if val_report["all_17_passed"] and audit_md.exists():
        txt = audit_md.read_text(encoding="utf-8").replace("| `MEASURED` |", "| `OFFLINE_CHECKED` |")
        audit_md.write_text(txt, encoding="utf-8")

    return {
        "all_17_passed": val_report["all_17_passed"],
        "passed_checks": val_report["passed_checks"],
        "total_checks": val_report["total_checks"],
        "integration_conflicts": integ["conflict_count"],
        "budget": val_report["budget"],
        "retaining_walls": rw_stats,
        "visual_boards": [str(rt_board), str(cl_board)],
        "fragment_path": str(frag_path),
    }


if __name__ == "__main__":
    res = build_all_developments()
    print(json.dumps(res, indent=2))
