"""Bidirectional Sollumz/CodeWalker XML <-> Native GTA V Gen8 RSC7 Asset Bridge.

Uses official Cfx.re/Sollumz `szio` (v1.4.0) and `pymateria` (v0.2.1) + `rage-cli` (v0.30.0)
so that:
  1. Assets generated headlessly in Python (`asset_pipeline.py`) are automatically exported BOTH
     as production FiveM binaries (`.ydr`, `.ybn`, `.ytyp`, `.ymap`, `.ytd`) AND as editable
     CodeWalker / Sollumz XML (`.ydr.xml`, `.ybn.xml`, `.ytyp.xml`, `.ymap.xml`) for direct
     inspection & artist refinement in Blender + Sollumz or CodeWalker.
  2. Artists editing XML exports in Blender + Sollumz can compile them back into validated
     FiveM Gen8 RSC7 binaries + `_manifest.ymf` with one deterministic command.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import szio.gta5 as sg5
from szio.gta5.assets import AssetFormat, AssetTarget, AssetVersion

from atlas_foundation import RAGE_EXE

TARGET_NATIVE = AssetTarget(AssetFormat.NATIVE, AssetVersion.GEN8)
TARGET_CWXML = AssetTarget(AssetFormat.CWXML, AssetVersion.GEN8)


def export_asset_dual(
    asset: Any,
    native_dir: Path,
    cwxml_dir: Path | None,
    name: str,
    tool_version: str = "0.1.0",
) -> dict[str, str]:
    """Save a `szio` GTA V asset to BOTH native RSC7 binary AND optional CodeWalker/Sollumz XML."""
    providers = sg5.get_providers()
    native_dir.mkdir(parents=True, exist_ok=True)
    providers[TARGET_NATIVE].save_asset(asset, native_dir, name, tool_metadata=("ProjectAtlasFoundation", tool_version))
    out: dict[str, str] = {"native_dir": str(native_dir), "name": name}
    if cwxml_dir is not None:
        cwxml_dir.mkdir(parents=True, exist_ok=True)
        providers[TARGET_CWXML].save_asset(asset, cwxml_dir, name, tool_metadata=("ProjectAtlasFoundation", tool_version))
        out["cwxml_dir"] = str(cwxml_dir)
    return out


def convert_cwxml_dir_to_native(cwxml_dir: Path, native_out_dir: Path) -> list[dict[str, Any]]:
    """Compile all `.ydr.xml`, `.ybn.xml`, `.ytyp.xml`, `.ymap.xml`, `.ytd.xml` in a folder to RSC7."""
    providers = sg5.get_providers()
    p_xml = providers[TARGET_CWXML]
    p_nat = providers[TARGET_NATIVE]
    native_out_dir.mkdir(parents=True, exist_ok=True)
    converted: list[dict[str, Any]] = []

    for xml_file in sorted(cwxml_dir.glob("*.xml")):
        # Strip trailing `.xml` then base asset suffix (e.g., foo.ydr.xml -> stem foo)
        inner = xml_file.with_suffix("")
        stem = inner.stem
        try:
            asset = p_xml.load_file(xml_file)
            p_nat.save_asset(asset, native_out_dir, stem, tool_metadata=("ProjectAtlasBridge", "0.1.0"))
            converted.append({"src": str(xml_file), "stem": stem, "status": "ok"})
        except Exception as exc:
            converted.append({"src": str(xml_file), "stem": stem, "status": f"error: {exc}"})
    return converted


def validate_rsc7_with_rage(asset_path: Path, rage_exe: Path = RAGE_EXE) -> dict[str, Any]:
    """Run independent Rust `rage-cli` RSC7 header/structure validation on any compiled FiveM binary."""
    if not rage_exe.exists():
        return {"ok": False, "error": f"rage.exe not found at {rage_exe}"}
    res = subprocess.run(
        [str(rage_exe), "--no-update-check", "resource", "info", str(asset_path)],
        capture_output=True,
        text=True,
    )
    return {
        "file": str(asset_path),
        "returncode": res.returncode,
        "ok": res.returncode == 0,
        "stdout": res.stdout.strip()[:1200],
        "stderr": res.stderr.strip()[:600],
    }


def generate_manifest_ymf(
    stream_dir: Path,
    rage_exe: Path = RAGE_EXE,
    gta5_exe: Path | None = None,
) -> dict[str, Any]:
    """Generate `_manifest.ymf` inside a FiveM resource `stream/` directory via `rage-cli`.

    CRITICAL FIVEM INVARIANT: `gta5_exe` MUST default to `None`! Passing `--exe GTA5.exe` makes
    `rage manifest generate` inject GTA V `PERMANENT_ITYP_FILE`s (`building_xrefs` = `hash_BEEBC74E`,
    `v_trees`, `v_fences`, `v_utility`, etc.) into `<imapDependencies_2>`, which stalls `CMapDataStore`
    streaming in FiveM and causes ~77% of building YMAPs to become invisible! Only custom/streamed
    `.ytyp` files staged inside `stream_dir` belong in `<imapDependencies_2>`.
    """
    if not rage_exe.exists():
        return {"ok": False, "error": f"rage.exe not found at {rage_exe}"}
    out_ymf = stream_dir / "_manifest.ymf"
    cmd = [str(rage_exe), "--no-update-check", "manifest", "generate", str(stream_dir), "-o", str(out_ymf)]
    if gta5_exe is not None and gta5_exe.exists():
        cmd.extend(["--exe", str(gta5_exe)])
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 and "--exe" in cmd:
        res = subprocess.run(
            [str(rage_exe), "--no-update-check", "manifest", "generate", str(stream_dir), "-o", str(out_ymf)],
            capture_output=True,
            text=True,
        )
    # Fallback syntax check if subcommand differs in rage 0.30.0
    if res.returncode != 0:
        res2 = subprocess.run(
            [str(rage_exe), "--no-update-check", "ymf", "generate", str(stream_dir), str(out_ymf)],
            capture_output=True,
            text=True,
        )
        if res2.returncode == 0:
            res = res2
    return {
        "manifest_path": str(out_ymf),
        "exists": out_ymf.exists(),
        "returncode": res.returncode,
        "ok": res.returncode == 0 and out_ymf.exists(),
        "stdout": res.stdout.strip()[:600],
        "stderr": res.stderr.strip()[:600],
    }


def render_3d_preview_with_rage(
    ydr_path: Path,
    out_png: Path,
    ytd_path: Path | None = None,
    width: int = 800,
    height: int = 600,
    rage_exe: Path = RAGE_EXE,
) -> dict[str, Any]:
    """Render automated 6-view + labelled grid 3D previews of a compiled `.ydr` using `rage create` + `rage screenshot`."""
    import json
    import shutil
    import tempfile

    if not rage_exe.exists():
        return {"ok": False, "error": f"rage.exe not found at {rage_exe}"}
    out_dir = out_png.parent / f"_rage_{ydr_path.stem}"
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        tmp_rpf = Path(td) / "preview.rpf"
        cr = subprocess.run(
            [str(rage_exe), "--no-update-check", "create", str(ydr_path.parent), "-o", str(tmp_rpf)],
            capture_output=True,
            text=True,
        )
        if cr.returncode != 0 or not tmp_rpf.exists():
            return {"ok": False, "error": f"rage create failed: {cr.stderr[:300]}"}
        cmd = [
            str(rage_exe),
            "--no-update-check",
            "screenshot",
            "--no-index",
            str(tmp_rpf),
            ydr_path.name,
            "-o",
            str(out_dir),
            "--views",
            "front,back,left,right,top,iso",
            "--grid",
            "--size",
            f"{width}x{height}",
            "--json",
        ]
        if ytd_path and ytd_path.exists():
            cmd.extend(["--ytd", ytd_path.name])
        res = subprocess.run(cmd, capture_output=True, text=True)
    parsed = {}
    missing_textures = []
    if res.returncode == 0 and res.stdout.strip():
        try:
            parsed = json.loads(res.stdout)
            missing_textures = parsed.get("missing_textures", [])
        except Exception:
            pass
    grid_candidates = sorted(out_dir.glob("*grid*.png")) + sorted(out_dir.glob("*iso*.png")) + sorted(out_dir.glob("*.png"))
    if grid_candidates:
        shutil.copy2(grid_candidates[0], out_png)
    return {
        "output_png": str(out_png),
        "views_dir": str(out_dir),
        "exists": out_png.exists() and out_png.stat().st_size > 1000,
        "returncode": res.returncode,
        "missing_textures": missing_textures,
        "ok": res.returncode == 0 and out_png.exists() and out_png.stat().st_size > 1000 and len(missing_textures) == 0,
        "stderr": res.stderr.strip()[:400],
    }
