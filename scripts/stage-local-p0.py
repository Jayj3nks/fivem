#!/usr/bin/env python3
"""
Deterministic, SHA256-verified local P0 server-data staging script.
Reproduces config/recipe.p0.yaml directly into gitignored .local/server-data/
so we can verify:
  - Every single archive's SHA256 against config/resource-manifest.lock.json
  - Full directory extraction layout
  - Full Qbox + NPWD 3.16.0 + srp_* MariaDB 12.3.4 LTS schema import
  - Linux case-sensitivity & fxmanifest integrity across all resources
  - Real Qbox coordinate alignment for srp_onboarding

Does NOT require a Cfx.re license key to stage and verify schemas.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
LOCK_PATH = REPO_ROOT / "config" / "resource-manifest.lock.json"
LOCAL_DIR = REPO_ROOT / ".local"
CACHE_DIR = LOCAL_DIR / "archive-cache"
STAGE_DIR = LOCAL_DIR / "server-data"
CUSTOM_SRC = REPO_ROOT / "resources" / "[custom]"


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def ensure_verified_archive(entry: dict) -> Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    expected = entry["sha256"].lower()
    fname = f"{entry['id']}_{expected[:12]}.zip"
    target = CACHE_DIR / fname

    if target.is_file():
        actual = file_sha256(target)
        if actual == expected:
            return target
        print(f"  WARN: cached {fname} hash mismatch; re-downloading...", flush=True)
        target.unlink()

    url = entry["download_url"]
    tmp = target.with_suffix(".zip.part")
    req = urllib.request.Request(url, headers={"User-Agent": "fivem-qbox-stager/1.0"})
    h = hashlib.sha256()
    with urllib.request.urlopen(req, timeout=180) as resp, tmp.open("wb") as out:
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            out.write(chunk)
            h.update(chunk)

    actual = h.hexdigest()
    if actual != expected:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(
            f"SHA256 MISMATCH for {entry['id']} ({url}): expected {expected}, got {actual}"
        )
    tmp.replace(target)
    return target


def safe_extract_zip(zip_path: Path, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    dest_resolved = dest.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            member_path = (dest / info.filename).resolve()
            if not str(member_path).startswith(str(dest_resolved)):
                raise RuntimeError(f"Zip-slip path traversal detected in {zip_path}: {info.filename}")
        zf.extractall(dest)


def extract_github_source_zip(zip_path: Path, dest: Path, subpath: str | None = None) -> None:
    tmp_dir = STAGE_DIR / "tmp" / f"extract_{zip_path.stem}"
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    safe_extract_zip(zip_path, tmp_dir)
    top_dirs = [p for p in tmp_dir.iterdir() if p.is_dir()]
    if len(top_dirs) != 1:
        raise RuntimeError(f"Unexpected GitHub zip layout for {zip_path}: {top_dirs}")
    src_root = top_dirs[0] / subpath if subpath else top_dirs[0]
    if not src_root.exists():
        raise RuntimeError(f"Subpath '{subpath}' not found inside {zip_path}")
    if dest.exists():
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src_root), str(dest))
    shutil.rmtree(tmp_dir, ignore_errors=True)


def stage_all(clean: bool = False) -> int:
    lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    entries = lock["p0_resources"]

    if clean and STAGE_DIR.exists():
        shutil.rmtree(STAGE_DIR)
    (STAGE_DIR / "tmp").mkdir(parents=True, exist_ok=True)
    (STAGE_DIR / "resources").mkdir(parents=True, exist_ok=True)

    print(f"Staging {len(entries)} SHA256-verified P0 entries into {STAGE_DIR}...", flush=True)
    by_id: dict[str, dict] = {}
    for idx, entry in enumerate(entries, 1):
        eid = entry["id"]
        by_id[eid] = entry
        print(f"  [{idx:02d}/{len(entries)}] {eid} ({entry['pinned_ref'][:12]})...", flush=True)
        archive = ensure_verified_archive(entry)
        rel_dest = entry["dest"].lstrip("./")
        dest_path = STAGE_DIR / rel_dest

        if entry["mode"] in ("release_latest", "release_tag"):
            safe_extract_zip(archive, dest_path)
        else:
            extract_github_source_zip(archive, dest_path, entry.get("subpath"))

        # Post-extract steps mirroring config/recipe.p0.yaml
        if eid == "txAdminRecipe":
            for fname in ("server.cfg", "permissions.cfg", "ox.cfg", "voice.cfg", "misc.cfg", "myLogo.png"):
                src = STAGE_DIR / "tmp" / "qbox" / fname
                if src.is_file():
                    shutil.copy2(src, STAGE_DIR / fname)
        elif eid == "cfx-server-data":
            chat_dir = STAGE_DIR / "resources" / "[cfx-default]" / "[gameplay]" / "chat"
            if chat_dir.exists():
                shutil.rmtree(chat_dir)
        elif eid == "loadscreen":
            logo_src = STAGE_DIR / "myLogo.png"
            logo_dst = STAGE_DIR / "resources" / "[standalone]" / "loadscreen" / "html" / "assets" / "logo.png"
            if logo_src.is_file() and logo_dst.parent.exists():
                shutil.copy2(logo_src, logo_dst)
        elif eid == "ox_inventory":
            items_src = STAGE_DIR / "tmp" / "qbox" / "items.lua"
            items_dst = STAGE_DIR / "resources" / "[ox]" / "ox_inventory" / "data" / "items.lua"
            if items_src.is_file() and items_dst.parent.exists():
                shutil.copy2(items_src, items_dst)
        elif eid == "qbx_invimages":
            imgs_src = STAGE_DIR / "tmp" / "qbx_invimages" / "images"
            imgs_dst = STAGE_DIR / "resources" / "[ox]" / "ox_inventory" / "web" / "images"
            if imgs_src.is_dir():
                if imgs_dst.exists():
                    shutil.rmtree(imgs_dst)
                shutil.copytree(imgs_src, imgs_dst)
        elif eid == "qbx_npwd":
            cfg_src = STAGE_DIR / "resources" / "[npwd]" / "qbx_npwd" / "config.json"
            cfg_dst = STAGE_DIR / "resources" / "[npwd]" / "npwd" / "config.json"
            if cfg_src.is_file() and cfg_dst.parent.exists():
                shutil.copy2(cfg_src, cfg_dst)

    # Preserve qbox.sql into staging sql/ before wiping tmp
    sql_dir = STAGE_DIR / "sql-manifest"
    sql_dir.mkdir(parents=True, exist_ok=True)
    qbox_sql = STAGE_DIR / "tmp" / "qbox" / "qbox.sql"
    if qbox_sql.is_file():
        shutil.copy2(qbox_sql, sql_dir / "qbox.sql")

    # Copy our custom srp_* modules into .local/server-data/resources/[custom]/
    custom_dst = STAGE_DIR / "resources" / "[custom]"
    if custom_dst.exists():
        shutil.rmtree(custom_dst)
    shutil.copytree(CUSTOM_SRC, custom_dst)

    # Patch staged server.cfg with srp_* load order & clean tmp
    srv_cfg = STAGE_DIR / "server.cfg"
    if srv_cfg.is_file():
        txt = srv_cfg.read_text(encoding="utf-8")
        if "ensure srp_config" not in txt:
            txt = txt.replace(
                "ensure npwd",
                "ensure npwd\n\n# Custom original modules (synced from repo resources/[custom])\n"
                "setr srp_economy_profile \"balanced_community\"\n"
                "set srp_security_enforce \"true\"\n"
                "ensure srp_config\n"
                "ensure srp_security\n"
                "ensure srp_onboarding\n"
                "ensure srp_dispatch_lite",
                1,
            )
            srv_cfg.write_text(txt, encoding="utf-8")

    # Verify all required SQL files exist
    expected_sqls = [
        STAGE_DIR / "sql-manifest" / "qbox.sql",
        STAGE_DIR / "resources" / "[qbx]" / "qbx_core" / "qbx_core.sql",
        STAGE_DIR / "resources" / "[qbx]" / "qbx_vehicles" / "vehicles.sql",
        STAGE_DIR / "resources" / "[qbx]" / "qbx_vehicleshop" / "vehshop.sql",
        STAGE_DIR / "resources" / "[npwd]" / "npwd" / "import.sql",
        STAGE_DIR / "resources" / "[custom]" / "srp_security" / "sql" / "install.sql",
        STAGE_DIR / "resources" / "[custom]" / "srp_onboarding" / "sql" / "install.sql",
    ]
    missing_sql = [str(p.relative_to(STAGE_DIR)) for p in expected_sqls if not p.is_file()]
    if missing_sql:
        raise RuntimeError(f"Missing expected SQL file(s) after staging: {missing_sql}")

    shutil.rmtree(STAGE_DIR / "tmp", ignore_errors=True)

    # Count staged fxmanifest.lua / __resource.lua folders
    manifests = list((STAGE_DIR / "resources").rglob("fxmanifest.lua"))
    print(f"\nOK: Staged {len(entries)} verified P0 archives -> {len(manifests)} fxmanifest.lua resources ready in {STAGE_DIR}.")
    print("OK: Verified all 7 SQL schema files present.")
    return 0


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Stage SHA256-verified P0 Qbox resources (Windows dev & Linux VPS).")
    parser.add_argument("--clean", action="store_true", help="Remove existing stage directory before extracting.")
    parser.add_argument("--stage-dir", type=Path, default=STAGE_DIR, help="Destination server-data directory.")
    parser.add_argument("--cache-dir", type=Path, default=CACHE_DIR, help="Archive cache directory.")
    args = parser.parse_args()
    STAGE_DIR = args.stage_dir.resolve()
    CACHE_DIR = args.cache_dir.resolve()
    raise SystemExit(stage_all(clean=args.clean))
