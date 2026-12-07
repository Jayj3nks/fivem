#!/usr/bin/env python3
"""
Deterministic, SHA256-verified Phase 2 (P1) additive resource stager.
Installs all entries from config/p1-manifest.lock.json into an existing server-data directory
without wiping P0 resources or server.cfg. Also emits a non-destructive SQL copy for knb_cad
(stripping DROP TABLE IF EXISTS lines so reports/warrants/BOLOs are never wiped).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import urllib.request
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LOCK = REPO_ROOT / "config" / "p1-manifest.lock.json"


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def ensure_verified_zip(entry: dict, cache_dir: Path) -> Path:
    cache_dir.mkdir(parents=True, exist_ok=True)
    expected = entry["sha256"].lower()
    target = cache_dir / f"p1_{entry['id']}_{expected[:12]}.zip"
    if target.is_file() and file_sha256(target) == expected:
        return target
    tmp = target.with_suffix(".zip.part")
    req = urllib.request.Request(entry["download_url"], headers={"User-Agent": "fivem-qbox-p1-stager/1.0"})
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
        raise RuntimeError(f"SHA256 mismatch for {entry['id']}: expected {expected}, got {actual}")
    tmp.replace(target)
    return target


def extract_github_zip(zip_path: Path, dest: Path, tmp_root: Path) -> None:
    tmp_dir = tmp_root / f"extract_{zip_path.stem}"
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    tmp_resolved = tmp_dir.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            member = (tmp_dir / info.filename).resolve()
            if not str(member).startswith(str(tmp_resolved)):
                raise RuntimeError(f"Zip-slip detected in {zip_path}: {info.filename}")
        zf.extractall(tmp_dir)
    tops = [p for p in tmp_dir.iterdir() if p.is_dir()]
    if len(tops) != 1:
        raise RuntimeError(f"Unexpected archive layout in {zip_path}: {tops}")
    if dest.exists():
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(tops[0]), str(dest))
    shutil.rmtree(tmp_dir, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Stage SHA256-verified P1 resources additively.")
    parser.add_argument("--stage-dir", type=Path, required=True)
    parser.add_argument("--cache-dir", type=Path, required=True)
    parser.add_argument("--lock", type=Path, default=DEFAULT_LOCK)
    args = parser.parse_args()

    stage_dir = args.stage_dir.resolve()
    cache_dir = args.cache_dir.resolve()
    tmp_root = stage_dir / "tmp_p1"
    tmp_root.mkdir(parents=True, exist_ok=True)

    lock = json.loads(args.lock.read_text(encoding="utf-8"))
    entries = lock["resources"]
    sql_plan: list[str] = []

    print(f"Staging {len(entries)} SHA256-verified P1 resources into {stage_dir}...", flush=True)
    for idx, entry in enumerate(entries, 1):
        print(f"  [{idx:02d}/{len(entries)}] {entry['id']} ({entry['commit_sha'][:12]})...", flush=True)
        zpath = ensure_verified_zip(entry, cache_dir)
        dest = stage_dir / entry["dest"].lstrip("./")
        extract_github_zip(zpath, dest, tmp_root)

        if entry.get("sql"):
            raw_sql = stage_dir / entry["sql"].lstrip("./")
            if not raw_sql.is_file():
                raise RuntimeError(f"Expected SQL not found: {raw_sql}")
            if entry.get("strip_drops"):
                txt = raw_sql.read_text(encoding="utf-8")
                safe_lines = []
                stripped_count = 0
                for line in txt.splitlines():
                    if re.match(r"^\s*DROP\s+TABLE\b", line, re.I):
                        safe_lines.append(f"-- [STRIPPED FOR NON-DESTRUCTIVE INSTALL] {line}")
                        stripped_count += 1
                    else:
                        safe_lines.append(line)
                safe_dir = stage_dir / "sql-manifest"
                safe_dir.mkdir(parents=True, exist_ok=True)
                safe_path = safe_dir / f"{entry['id']}_safe.sql"
                safe_path.write_text("\n".join(safe_lines) + "\n", encoding="utf-8")
                print(f"    -> Wrote non-destructive SQL {safe_path.name} (stripped {stripped_count} DROP TABLE line(s))", flush=True)
                sql_plan.append(str(safe_path))
            else:
                sql_plan.append(str(raw_sql))

    # qbx_properties has foreign keys referencing `properties` (`property.sql` MUST run first!)
    prop_dir = stage_dir / "resources" / "[qbx]" / "qbx_properties"
    for fname in ("property.sql", "decorations.sql", "property_garages.sql"):
        ps = prop_dir / fname
        if ps.is_file() and str(ps) not in sql_plan:
            print(f"    -> Queued ordered SQL: {ps.relative_to(stage_dir)}", flush=True)
            sql_plan.append(str(ps))

    shutil.rmtree(tmp_root, ignore_errors=True)

    plan_file = stage_dir / "sql-manifest" / "p1_sql_plan.txt"
    plan_file.parent.mkdir(parents=True, exist_ok=True)
    plan_file.write_text("\n".join(sql_plan) + "\n", encoding="utf-8")
    print(f"\nOK: Staged {len(entries)} P1 resources. SQL files to apply ({len(sql_plan)}):")
    for s in sql_plan:
        print(f"  - {s}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
