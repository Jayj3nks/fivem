#!/usr/bin/env python3
"""
Resolves and SHA256-pins the Phase 2 (P1) content pack (27 official Qbox modules
+ KNB_CAD 0.9.2 pinned at d8421cf04728ffe6a3e91024e5966cabc6d32a28).

Outputs:
  - config/p1-manifest.lock.json
  - docs/p1-manifest.md
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
LOCK_PATH = REPO_ROOT / "config" / "p1-manifest.lock.json"
MD_PATH = REPO_ROOT / "docs" / "p1-manifest.md"

P1_SPECS: list[dict[str, Any]] = [
    # Required heist minigames [standalone]
    {"id": "safecracker", "group": "minigames", "repo": "Qbox-project/safecracker", "ref": "main", "dest": "./resources/[standalone]/safecracker"},
    {"id": "mhacking", "group": "minigames", "repo": "Qbox-project/mhacking", "ref": "main", "dest": "./resources/[standalone]/mhacking"},
    {"id": "ultra-voltlab", "group": "minigames", "repo": "ultrahacx/ultra-voltlab", "ref": "main", "dest": "./resources/[standalone]/ultra-voltlab", "note": "CC Attribution-NonCommercial (review before commercial monetization)"},

    # Full Police/EMS MDT + Live Dispatch [standalone] (replaces srp_dispatch_lite automatically!)
    {"id": "knb_cad", "group": "mdt", "repo": "KenobiAli/KNB_CAD", "pin_sha": "d8421cf04728ffe6a3e91024e5966cabc6d32a28", "dest": "./resources/[standalone]/knb_cad", "sql": "./resources/[standalone]/knb_cad/sql/knb_cad.sql", "strip_drops": True, "note": "v0.9.2 pinned; DROP TABLE stripped during import for non-destructive install"},

    # Housing [qbx]
    {"id": "qbx_properties", "group": "housing", "repo": "Qbox-project/qbx_properties", "ref": "main", "dest": "./resources/[qbx]/qbx_properties"},

    # Expanded legal jobs & world utilities [qbx]
    {"id": "qbx_mechanicjob", "group": "jobs", "repo": "Qbox-project/qbx_mechanicjob", "ref": "main", "dest": "./resources/[qbx]/qbx_mechanicjob"},
    {"id": "qbx_towjob", "group": "jobs", "repo": "Qbox-project/qbx_towjob", "ref": "main", "dest": "./resources/[qbx]/qbx_towjob"},
    {"id": "qbx_newsjob", "group": "jobs", "repo": "Qbox-project/qbx_newsjob", "ref": "main", "dest": "./resources/[qbx]/qbx_newsjob"},
    {"id": "qbx_busjob", "group": "jobs", "repo": "Qbox-project/qbx_busjob", "ref": "main", "dest": "./resources/[qbx]/qbx_busjob"},
    {"id": "qbx_recyclejob", "group": "jobs", "repo": "Qbox-project/qbx_recyclejob", "ref": "main", "dest": "./resources/[qbx]/qbx_recyclejob"},
    {"id": "qbx_diving", "group": "jobs", "repo": "Qbox-project/qbx_diving", "ref": "main", "dest": "./resources/[qbx]/qbx_diving"},
    {"id": "qbx_divegear", "group": "jobs", "repo": "Qbox-project/qbx_divegear", "ref": "main", "dest": "./resources/[qbx]/qbx_divegear"},
    {"id": "qbx_vineyard", "group": "jobs", "repo": "Qbox-project/qbx_vineyard", "ref": "main", "dest": "./resources/[qbx]/qbx_vineyard"},
    {"id": "qbx_scrapyard", "group": "jobs", "repo": "Qbox-project/qbx_scrapyard", "ref": "main", "dest": "./resources/[qbx]/qbx_scrapyard"},
    {"id": "qbx_carwash", "group": "utility", "repo": "Qbox-project/qbx_carwash", "ref": "main", "dest": "./resources/[qbx]/qbx_carwash"},
    {"id": "qbx_binoculars", "group": "utility", "repo": "Qbox-project/qbx_binoculars", "ref": "main", "dest": "./resources/[qbx]/qbx_binoculars"},
    {"id": "qbx_fireworks", "group": "utility", "repo": "Qbox-project/qbx_fireworks", "ref": "main", "dest": "./resources/[qbx]/qbx_fireworks"},

    # Used car sales & racing [qbx]
    {"id": "qbx_vehiclesales", "group": "vehicles", "repo": "Qbox-project/qbx_vehiclesales", "ref": "main", "dest": "./resources/[qbx]/qbx_vehiclesales", "sql": "./resources/[qbx]/qbx_vehiclesales/qbx_vehiclesales.sql"},
    {"id": "qbx_lapraces", "group": "racing", "repo": "Qbox-project/qbx_lapraces", "ref": "main", "dest": "./resources/[qbx]/qbx_lapraces", "sql": "./resources/[qbx]/qbx_lapraces/qbx_lapraces.sql"},
    {"id": "qbx_streetraces", "group": "racing", "repo": "Qbox-project/qbx_streetraces", "ref": "main", "dest": "./resources/[qbx]/qbx_streetraces"},

    # Criminal progression, robberies, heists & drugs [qbx]
    {"id": "qbx_storerobbery", "group": "crime", "repo": "Qbox-project/qbx_storerobbery", "ref": "main", "dest": "./resources/[qbx]/qbx_storerobbery"},
    {"id": "qbx_houserobbery", "group": "crime", "repo": "Qbox-project/qbx_houserobbery", "ref": "main", "dest": "./resources/[qbx]/qbx_houserobbery"},
    {"id": "qbx_truckrobbery", "group": "crime", "repo": "Qbox-project/qbx_truckrobbery", "ref": "main", "dest": "./resources/[qbx]/qbx_truckrobbery"},
    {"id": "qbx_jewelery", "group": "crime", "repo": "Qbox-project/qbx_jewelery", "ref": "main", "dest": "./resources/[qbx]/qbx_jewelery"},
    {"id": "qbx_bankrobbery", "group": "crime", "repo": "Qbox-project/qbx_bankrobbery", "ref": "main", "dest": "./resources/[qbx]/qbx_bankrobbery"},
    {"id": "qbx_pawnshop", "group": "crime", "repo": "Qbox-project/qbx_pawnshop", "ref": "main", "dest": "./resources/[qbx]/qbx_pawnshop"},
    {"id": "qbx_weed", "group": "crime", "repo": "Qbox-project/qbx_weed", "ref": "main", "dest": "./resources/[qbx]/qbx_weed", "sql": "./resources/[qbx]/qbx_weed/sql/qbx_weed.sql"},
    {"id": "qbx_drugs", "group": "crime", "repo": "Qbox-project/qbx_drugs", "ref": "main", "dest": "./resources/[qbx]/qbx_drugs", "sql": "./resources/[qbx]/qbx_drugs/qbx_drugs.sql"},
]


def gh_api(endpoint: str) -> Any:
    r = subprocess.run(["gh", "api", endpoint], capture_output=True, text=True, encoding="utf-8", check=False)
    if r.returncode != 0:
        raise RuntimeError(f"gh api {endpoint} failed: {r.stderr.strip()}")
    return json.loads(r.stdout)


def stream_sha256(url: str) -> tuple[str, int]:
    req = urllib.request.Request(url, headers={"User-Agent": "fivem-qbox-p1-resolver/1.0"})
    h = hashlib.sha256()
    total = 0
    with urllib.request.urlopen(req, timeout=120) as resp:
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            h.update(chunk)
            total += len(chunk)
    return h.hexdigest(), total


def main() -> int:
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    entries: list[dict[str, Any]] = []
    for idx, spec in enumerate(P1_SPECS, 1):
        print(f"[{idx:02d}/{len(P1_SPECS)}] Resolving {spec['id']} ({spec['repo']})...", flush=True)
        meta = gh_api(f"repos/{spec['repo']}")
        canonical = meta["full_name"]
        lic = (meta.get("license") or {}).get("spdx_id") or "MISSING"
        if spec.get("pin_sha"):
            sha = spec["pin_sha"]
        else:
            branch = spec.get("ref") or meta["default_branch"]
            try:
                sha = gh_api(f"repos/{canonical}/commits/{branch}")["sha"]
            except RuntimeError:
                sha = gh_api(f"repos/{canonical}/commits/{meta['default_branch']}")["sha"]
        dl_url = f"https://codeload.github.com/{canonical}/zip/{sha}"
        sha256, size = stream_sha256(dl_url)
        entry: dict[str, Any] = {
            "id": spec["id"],
            "group": spec["group"],
            "repo": canonical,
            "repo_url": f"https://github.com/{canonical}",
            "commit_sha": sha,
            "download_url": dl_url,
            "sha256": sha256,
            "size_bytes": size,
            "dest": spec["dest"],
            "license_spdx": lic,
            "archived": bool(meta.get("archived")),
            "pushed_at": meta.get("pushed_at") or "",
        }
        if spec.get("sql"):
            entry["sql"] = spec["sql"]
        if spec.get("strip_drops"):
            entry["strip_drops"] = True
        if spec.get("note"):
            entry["note"] = spec["note"]
        entries.append(entry)

    LOCK_PATH.write_text(json.dumps({
        "schema_version": 1,
        "pack": "p1-wave1",
        "generated_at_utc": generated_at,
        "resources": entries,
    }, indent=2) + "\n", encoding="utf-8")

    total_mb = sum(e["size_bytes"] for e in entries) / (1024 * 1024)
    lines = [
        "# Phase 2 (P1 Wave 1) Resource Manifest & License Audit",
        "",
        f"**Generated (UTC):** `{generated_at}`  ",
        f"**Pinned P1 Entries:** `{len(entries)}` ({total_mb:.1f} MB total verified archive bytes)  ",
        "**Lockfile:** `config/p1-manifest.lock.json`",
        "",
        "| ID | Group | Repo | Commit | License (SPDX) | Archived | Size (KB) | SHA256 (prefix) | Notes |",
        "| --- | --- | --- | --- | --- | --- | ---: | --- | --- |",
    ]
    for e in entries:
        lines.append(
            f"| `{e['id']}` | `{e['group']}` | [{e['repo']}]({e['repo_url']}) | `{e['commit_sha'][:12]}` | `{e['license_spdx']}` | {'YES' if e['archived'] else 'no'} | {e['size_bytes']/1024:,.1f} | `{e['sha256'][:16]}` | {e.get('note','')} |"
        )
    MD_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nDONE: Pinned {len(entries)} P1 resources ({total_mb:.1f} MB).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
