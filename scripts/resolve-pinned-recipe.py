#!/usr/bin/env python3
"""
Resolves and pins all upstream repositories and release archives for the
approved Qbox P0 txAdmin recipe (`config/recipe.p0.yaml`).

Outputs:
  - config/resource-manifest.lock.json  (machine-readable pin + checksum lockfile)
  - docs/resource-manifest.md           (human-readable audit table w/ license flags)
  - config/recipe.p0.yaml               (version-pinned txAdmin v3 recipe)

Uses `gh api` (read-only) for GitHub metadata to avoid unauthenticated rate limits.
Never prints or writes any credentials/tokens.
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
LOCK_PATH = REPO_ROOT / "config" / "resource-manifest.lock.json"
MANIFEST_MD_PATH = REPO_ROOT / "docs" / "resource-manifest.md"
RECIPE_PATH = REPO_ROOT / "config" / "recipe.p0.yaml"

# Exact curated P0 base: qbox-lean.yaml + promoted P0 entries from qbox.yaml
# Format: (id, category, owner/repo, mode, asset_or_tag, dest, extra)
# mode:
#   "release_latest" -> resolve latest GitHub release tag, pin exact browser_download_url + SHA256
#   "release_tag"    -> resolve specific tag's release asset + SHA256
#   "commit"         -> resolve ref (branch) HEAD commit SHA + codeload tarball SHA256
P0_SPECS: list[dict[str, Any]] = [
    # Base recipe configs & SQL
    {"id": "txAdminRecipe", "group": "base", "repo": "Qbox-project/txAdminRecipe", "mode": "commit", "ref": "main", "dest": "./tmp/qbox", "origin": "qbox-lean"},
    {"id": "cfx-server-data", "group": "cfx-default", "repo": "citizenfx/cfx-server-data", "mode": "commit", "ref": "master", "dest": "./resources/[cfx-default]", "subpath": "resources", "origin": "qbox-lean"},

    # Standalone (NOTE: heist minigames safecracker, mhacking, ultra-voltlab deferred to P1)
    {"id": "bob74_ipl", "group": "standalone", "repo": "Bob74/bob74_ipl", "mode": "commit", "ref": "master", "dest": "./resources/[standalone]/bob74_ipl", "origin": "qbox-lean"},
    {"id": "screencapture", "group": "standalone", "repo": "itschip/screencapture", "mode": "release_latest", "asset": "screencapture.zip", "dest": "./resources/[standalone]", "origin": "qbox-lean"},
    {"id": "scully_emotemenu", "group": "standalone", "repo": "Scullyy/scully_emotemenu", "mode": "commit", "ref": "main", "dest": "./resources/[standalone]/scully_emotemenu", "origin": "qbox-lean"},
    {"id": "Renewed-Banking", "group": "standalone", "repo": "Renewed-Scripts/Renewed-Banking", "mode": "release_latest", "asset": "Renewed-Banking.zip", "dest": "./resources/[standalone]", "origin": "qbox-lean"},
    {"id": "illenium-appearance", "group": "standalone", "repo": "iLLeniumStudios/illenium-appearance", "mode": "release_latest", "asset": "illenium-appearance.zip", "dest": "./resources/[standalone]", "origin": "qbox-lean"},
    {"id": "MugShotBase64", "group": "standalone", "repo": "BaziForYou/MugShotBase64", "mode": "commit", "ref": "main", "dest": "./resources/[standalone]/MugShotBase64", "subpath": "MugShotBase64", "origin": "qbox-lean"},
    {"id": "Renewed-Weathersync", "group": "standalone", "repo": "Renewed-Scripts/Renewed-Weathersync", "mode": "release_latest", "asset": "Renewed-Weathersync.zip", "dest": "./resources/[standalone]", "origin": "qbox-lean"},
    {"id": "xt-prison", "group": "standalone", "repo": "xT-Development/xt-prison", "mode": "release_latest", "asset": "xt-prison.zip", "dest": "./resources/[standalone]", "origin": "qbox-lean"},
    {"id": "vehiclehandler", "group": "standalone", "repo": "QuantumMalice/vehiclehandler", "mode": "release_latest", "asset": "vehiclehandler.zip", "dest": "./resources/[standalone]", "origin": "qbox-lean"},
    {"id": "loadscreen", "group": "standalone", "repo": "D4isDAVID/loadscreen", "mode": "release_latest", "asset": "loadscreen.zip", "dest": "./resources/[standalone]", "origin": "qbox-lean"},
    {"id": "mana_audio", "group": "standalone", "repo": "Manason/mana_audio", "mode": "release_latest", "asset": "mana_audio.zip", "dest": "./resources/[standalone]", "origin": "qbox-lean"},

    # Voice
    {"id": "pma-voice", "group": "voice", "repo": "AvarianKnight/pma-voice", "mode": "commit", "ref": "main", "dest": "./resources/[voice]/pma-voice", "origin": "qbox-lean"},
    {"id": "mm_radio", "group": "voice", "repo": "Qbox-project/mm_radio", "mode": "release_latest", "asset": "mm_radio.zip", "dest": "./resources/[voice]", "origin": "promoted (qbox.yaml)"},

    # Overextended [ox]
    {"id": "ox_lib", "group": "ox", "repo": "overextended/ox_lib", "mode": "release_latest", "asset": "ox_lib.zip", "dest": "./resources/[ox]", "origin": "qbox-lean"},
    {"id": "ox_target", "group": "ox", "repo": "overextended/ox_target", "mode": "release_latest", "asset": "ox_target.zip", "dest": "./resources/[ox]", "origin": "qbox-lean"},
    {"id": "oxmysql", "group": "ox", "repo": "overextended/oxmysql", "mode": "release_latest", "asset": "oxmysql.zip", "dest": "./resources/[ox]", "origin": "qbox-lean"},
    {"id": "ox_doorlock", "group": "ox", "repo": "overextended/ox_doorlock", "mode": "release_latest", "asset": "ox_doorlock.zip", "dest": "./resources/[ox]", "origin": "qbox-lean"},
    {"id": "ox_inventory", "group": "ox", "repo": "overextended/ox_inventory", "mode": "release_latest", "asset": "ox_inventory.zip", "dest": "./resources/[ox]", "origin": "qbox-lean"},
    {"id": "qbx_invimages", "group": "ox", "repo": "Qbox-project/qbx_invimages", "mode": "commit", "ref": "main", "dest": "./tmp/qbx_invimages", "origin": "promoted (qbox.yaml)"},
    {"id": "ox_fuel", "group": "ox", "repo": "overextended/ox_fuel", "mode": "commit", "ref": "main", "dest": "./resources/[ox]/ox_fuel", "origin": "qbox-lean"},

    # Qbox Core & P0 Modules [qbx]
    {"id": "qbx_core", "group": "qbx", "repo": "Qbox-project/qbx_core", "mode": "release_latest", "asset": "qbx_core.zip", "dest": "./resources/[qbx]", "sql": "./resources/[qbx]/qbx_core/qbx_core.sql", "origin": "qbox-lean"},
    {"id": "qbx_vehicles", "group": "qbx", "repo": "Qbox-project/qbx_vehicles", "mode": "release_latest", "asset": "qbx_vehicles.zip", "dest": "./resources/[qbx]", "sql": "./resources/[qbx]/qbx_vehicles/vehicles.sql", "origin": "qbox-lean"},
    {"id": "qbx_scoreboard", "group": "qbx", "repo": "Qbox-project/qbx_scoreboard", "mode": "commit", "ref": "main", "dest": "./resources/[qbx]/qbx_scoreboard", "origin": "qbox-lean"},
    {"id": "qbx_adminmenu", "group": "qbx", "repo": "Qbox-project/qbx_adminmenu", "mode": "release_latest", "asset": "qbx_adminmenu.zip", "dest": "./resources/[qbx]", "origin": "qbox-lean"},
    {"id": "qbx_vehicleshop", "group": "qbx", "repo": "Qbox-project/qbx_vehicleshop", "mode": "commit", "ref": "main", "dest": "./resources/[qbx]/qbx_vehicleshop", "sql": "./resources/[qbx]/qbx_vehicleshop/vehshop.sql", "origin": "qbox-lean"},
    {"id": "qbx_hud", "group": "qbx", "repo": "Qbox-project/qbx_hud", "mode": "release_latest", "asset": "qbx_hud.zip", "dest": "./resources/[qbx]", "origin": "qbox-lean"},
    {"id": "qbx_seatbelt", "group": "qbx", "repo": "Qbox-project/qbx_seatbelt", "mode": "commit", "ref": "main", "dest": "./resources/[qbx]/qbx_seatbelt", "origin": "qbox-lean"},
    {"id": "qbx_management", "group": "qbx", "repo": "Qbox-project/qbx_management", "mode": "release_latest", "asset": "qbx_management.zip", "dest": "./resources/[qbx]", "origin": "qbox-lean"},
    {"id": "qbx_garages", "group": "qbx", "repo": "Qbox-project/qbx_garages", "mode": "release_latest", "asset": "qbx_garages.zip", "dest": "./resources/[qbx]", "origin": "qbox-lean"},
    {"id": "qbx_ambulancejob", "group": "qbx", "repo": "Qbox-project/qbx_ambulancejob", "mode": "commit", "ref": "main", "dest": "./resources/[qbx]/qbx_ambulancejob", "origin": "qbox-lean"},
    {"id": "qbx_medical", "group": "qbx", "repo": "Qbox-project/qbx_medical", "mode": "commit", "ref": "main", "dest": "./resources/[qbx]/qbx_medical", "origin": "qbox-lean"},
    {"id": "qbx_radialmenu", "group": "qbx", "repo": "Qbox-project/qbx_radialmenu", "mode": "commit", "ref": "main", "dest": "./resources/[qbx]/qbx_radialmenu", "origin": "qbox-lean"},
    {"id": "qbx_police", "group": "qbx", "repo": "Qbox-project/qbx_police", "mode": "commit", "ref": "main", "dest": "./resources/[qbx]/qbx_police", "origin": "qbox-lean"},
    {"id": "qbx_vehiclekeys", "group": "qbx", "repo": "Qbox-project/qbx_vehiclekeys", "mode": "commit", "ref": "main", "dest": "./resources/[qbx]/qbx_vehiclekeys", "origin": "qbox-lean"},
    {"id": "qbx_smallresources", "group": "qbx", "repo": "Qbox-project/qbx_smallresources", "mode": "release_latest", "asset": "qbx_smallresources.zip", "dest": "./resources/[qbx]", "origin": "qbox-lean"},
    {"id": "qbx_density", "group": "qbx", "repo": "Qbox-project/qbx_density", "mode": "release_latest", "asset": "qbx_density.zip", "dest": "./resources/[qbx]", "origin": "qbox-lean"},
    {"id": "qbx_cityhall", "group": "qbx", "repo": "Qbox-project/qbx_cityhall", "mode": "commit", "ref": "main", "dest": "./resources/[qbx]/qbx_cityhall", "origin": "qbox-lean"},
    {"id": "qbx_idcard", "group": "qbx", "repo": "Qbox-project/qbx_idcard", "mode": "commit", "ref": "main", "dest": "./resources/[qbx]/qbx_idcard", "origin": "qbox-lean"},
    {"id": "qbx_spawn", "group": "qbx", "repo": "Qbox-project/qbx_spawn", "mode": "release_latest", "asset": "qbx_spawn.zip", "dest": "./resources/[qbx]", "origin": "qbox-lean"},
    {"id": "qbx_customs", "group": "qbx", "repo": "Qbox-project/qbx_customs", "mode": "release_latest", "asset": "qbx_customs.zip", "dest": "./resources/[qbx]", "origin": "qbox-lean"},
    {"id": "qbx_chat_theme", "group": "qbx", "repo": "Qbox-project/qbx_chat_theme", "mode": "commit", "ref": "main", "dest": "./resources/[qbx]/qbx_chat_theme", "origin": "promoted (qbox.yaml)"},

    # Promoted P0 starter legal jobs (approved by ChatGPT 2026-12-06)
    {"id": "qbx_truckerjob", "group": "qbx-jobs", "repo": "Qbox-project/qbx_truckerjob", "mode": "commit", "ref": "main", "dest": "./resources/[qbx]/qbx_truckerjob", "origin": "promoted P0"},
    {"id": "qbx_garbagejob", "group": "qbx-jobs", "repo": "Qbox-project/qbx_garbagejob", "mode": "commit", "ref": "main", "dest": "./resources/[qbx]/qbx_garbagejob", "origin": "promoted P0"},
    {"id": "qbx_taxijob", "group": "qbx-jobs", "repo": "Qbox-project/qbx_taxijob", "mode": "commit", "ref": "main", "dest": "./resources/[qbx]/qbx_taxijob", "origin": "promoted P0"},

    # Phone [npwd] & [npwd-apps] (NPWD 3.16.0 pinned per ChatGPT approval)
    {"id": "npwd", "group": "npwd", "repo": "project-error/npwd", "mode": "release_tag", "tag": "3.16.0", "asset": "npwd.zip", "dest": "./resources/[npwd]/", "sql": "./resources/[npwd]/npwd/import.sql", "origin": "promoted P0 (3.16.0)"},
    {"id": "qbx_npwd", "group": "npwd", "repo": "Qbox-project/qbx_npwd", "mode": "commit", "ref": "main", "dest": "./resources/[npwd]/qbx_npwd", "origin": "qbox-lean"},
    {"id": "npwd_qbx_garages", "group": "npwd-apps", "repo": "Qbox-project/npwd_qbx_garages", "mode": "release_latest", "asset": "npwd_qbx_garages.zip", "dest": "./resources/[npwd-apps]", "origin": "qbox-lean"},
    {"id": "npwd_qbx_mail", "group": "npwd-apps", "repo": "Qbox-project/npwd_qbx_mail", "mode": "release_latest", "asset": "npwd_qbx_mail.zip", "dest": "./resources/[npwd-apps]", "origin": "qbox-lean"},

    # Curated Map Asset [assets]
    {"id": "pillbox", "group": "assets", "repo": "Lorenc95/pillbox", "mode": "commit", "ref": "main", "dest": "./resources/[assets]/pillbox", "origin": "promoted (qbox.yaml)"},
]

# P1 trial candidates & deferred items (tracked in manifest ONLY, NOT installed in P0 recipe)
P1_CANDIDATES: list[dict[str, Any]] = [
    {"id": "KNB_CAD", "repo": "KenobiAli/KNB_CAD", "pinned_sha": "d8421cf04728ffe6a3e91024e5966cabc6d32a28", "role": "Primary P1 MDT/dispatch trial (disposable DB only — setup SQL drops CAD tables!)"},
    {"id": "bub-mdt", "repo": "BubbleDK/bub-mdt", "pinned_sha": None, "role": "Fallback P1 MDT/dispatch (GPL-3.0)"},
    {"id": "qbx_radio_alt", "repo": "Qbox-project/qbx_radio", "pinned_sha": None, "role": "ARCHIVED voice radio from qbox-lean (replaced by active mm_radio v0.2.1)"},
    {"id": "safecracker", "repo": "Qbox-project/safecracker", "pinned_sha": "9252ee803fbc", "role": "Pruned from P0 (unused heist minigame; missing SPDX license; revisit in P1)"},
    {"id": "mhacking", "repo": "Qbox-project/mhacking", "pinned_sha": "3b7013a1063a", "role": "Pruned from P0 (unused heist minigame; missing SPDX license; revisit in P1)"},
    {"id": "ultra-voltlab", "repo": "ultrahacx/ultra-voltlab", "pinned_sha": "f673755f710f", "role": "Pruned from P0 (unused heist minigame; CC Attribution-NonCommercial license; revisit in P1)"},
]

# Manually verified upstream LICENSE / manifest notes preserved across regeneration
MANUAL_LICENSE_NOTES: dict[str, str] = {
    "Renewed-Banking": "manually verified `CC BY-NC-SA 4.0` (NonCommercial restriction — keep strictly for free noncommercial P0 dev; replace if ever monetizing)",
    "npwd": "manually verified **GNU GPL** (copyright header comment prevented GitHub SPDX auto-detection)",
    "pillbox": "manually verified **NoFreeRide License (NFRL)** (custom license w/ commercial conditions — keep for noncommercial P0 dev; review before monetization)",
    "txAdminRecipe": "verified no LICENSE file, no fxmanifest/package license field in upstream repo",
    "cfx-server-data": "verified no LICENSE file in upstream repo root",
    "xt-prison": "verified no LICENSE file, no fxmanifest/package license field in upstream repo",
    "qbx_invimages": "verified no LICENSE file in upstream repo (item icon image pack)",
    "qbx_hud": "verified no LICENSE file, no fxmanifest/package license field in upstream repo",
    "npwd_qbx_garages": "verified no LICENSE file, no fxmanifest/package license field in upstream repo",
    "npwd_qbx_mail": "verified no LICENSE file, no fxmanifest/package license field in upstream repo",
}


def gh_api(endpoint: str) -> Any:
    res = subprocess.run(
        ["gh", "api", endpoint],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"gh api {endpoint} failed ({res.returncode}): {res.stderr.strip()}")
    return json.loads(res.stdout)


def stream_sha256(url: str) -> tuple[str, int]:
    req = urllib.request.Request(url, headers={"User-Agent": "fivem-qbox-manifest-resolver/1.0"})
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


def resolve_spec(spec: dict[str, Any]) -> dict[str, Any]:
    repo_slug = spec["repo"]
    meta = gh_api(f"repos/{repo_slug}")
    canonical = meta["full_name"]
    default_branch = meta["default_branch"]
    lic = (meta.get("license") or {}).get("spdx_id") or "MISSING"
    archived = bool(meta.get("archived"))
    pushed_at = meta.get("pushed_at") or ""

    entry: dict[str, Any] = {
        "id": spec["id"],
        "group": spec["group"],
        "origin": spec["origin"],
        "repo": canonical,
        "repo_url": f"https://github.com/{canonical}",
        "mode": spec["mode"],
        "dest": spec["dest"],
        "license_spdx": lic,
        "archived": archived,
        "pushed_at": pushed_at,
    }
    if "subpath" in spec:
        entry["subpath"] = spec["subpath"]
    if "sql" in spec:
        entry["sql"] = spec["sql"]

    if spec["mode"] in ("release_latest", "release_tag"):
        if spec["mode"] == "release_latest":
            rel = gh_api(f"repos/{canonical}/releases/latest")
        else:
            rel = gh_api(f"repos/{canonical}/releases/tags/{spec['tag']}")
        tag = rel["tag_name"]
        target_name = spec["asset"]
        asset = next((a for a in rel.get("assets", []) if a["name"] == target_name), None)
        if not asset:
            avail = [a["name"] for a in rel.get("assets", [])]
            raise RuntimeError(f"Asset {target_name} not found in {canonical}@{tag}. Available: {avail}")
        dl_url = asset["browser_download_url"]
        # Use GitHub's native digest if provided, otherwise stream-hash (always stream-verify!)
        sha256, size = stream_sha256(dl_url)
        # Resolve tag's commit SHA too
        try:
            ref_info = gh_api(f"repos/{canonical}/commits/{tag}")
            commit_sha = ref_info["sha"]
        except Exception:
            commit_sha = ""
        entry.update({
            "pinned_ref": tag,
            "commit_sha": commit_sha,
            "asset_name": target_name,
            "download_url": dl_url,
            "sha256": sha256,
            "size_bytes": size,
            "published_at": rel.get("published_at") or "",
        })
    elif spec["mode"] == "commit":
        branch = spec.get("ref") or default_branch
        try:
            cinfo = gh_api(f"repos/{canonical}/commits/{branch}")
        except RuntimeError:
            branch = default_branch
            cinfo = gh_api(f"repos/{canonical}/commits/{branch}")
        sha = cinfo["sha"]
        archive_url = f"https://codeload.github.com/{canonical}/zip/{sha}"
        # Stream-hash source zip for deterministic audit trail
        sha256, size = stream_sha256(archive_url)
        entry.update({
            "pinned_ref": sha,
            "branch_source": branch,
            "commit_sha": sha,
            "download_url": archive_url,
            "sha256": sha256,
            "size_bytes": size,
            "commit_date": (cinfo.get("commit", {}).get("committer") or {}).get("date", ""),
        })
    else:
        raise ValueError(f"Unknown mode: {spec['mode']}")

    return entry


def resolve_candidate(cand: dict[str, Any]) -> dict[str, Any]:
    meta = gh_api(f"repos/{cand['repo']}")
    canonical = meta["full_name"]
    lic = (meta.get("license") or {}).get("spdx_id") or "MISSING"
    sha = cand.get("pinned_sha")
    if not sha:
        cinfo = gh_api(f"repos/{canonical}/commits/{meta['default_branch']}")
        sha = cinfo["sha"]
    return {
        "id": cand["id"],
        "repo": canonical,
        "repo_url": f"https://github.com/{canonical}",
        "pinned_sha": sha,
        "license_spdx": lic,
        "archived": bool(meta.get("archived")),
        "pushed_at": meta.get("pushed_at") or "",
        "role": cand["role"],
    }


def generate_recipe_yaml(entries: list[dict[str, Any]], generated_at: str) -> str:
    by_id = {e["id"]: e for e in entries}
    base = by_id["txAdminRecipe"]
    lines: list[str] = [
        "$engine: 3",
        "$onesync: on",
        "name: SRP Qbox P0 Foundation (Pinned)",
        "version: 0.1.0",
        "author: Jeremi / ChatGPT / Google Antigravity",
        f"description: Version-pinned Qbox Lean + promoted P0 resources (NPWD 3.16.0, trucker/garbage/taxi, pillbox, qbx_invimages). Generated {generated_at}.",
        "",
        "tasks:",
        "  # ---------------------------------------------------------------------------",
        f"  # Base Qbox recipe config files & seed SQL (pinned to {base['commit_sha'][:12]})",
        "  # ---------------------------------------------------------------------------",
        "  - action: download_github",
        f"    src: {base['repo_url']}",
        f"    ref: {base['commit_sha']}",
        "    dest: ./tmp/qbox",
        "",
        "  - action: move_path",
        "    src: ./tmp/qbox/server.cfg",
        "    dest: ./server.cfg",
        "  - action: move_path",
        "    src: ./tmp/qbox/permissions.cfg",
        "    dest: ./permissions.cfg",
        "  - action: move_path",
        "    src: ./tmp/qbox/ox.cfg",
        "    dest: ./ox.cfg",
        "  - action: move_path",
        "    src: ./tmp/qbox/voice.cfg",
        "    dest: ./voice.cfg",
        "  - action: move_path",
        "    src: ./tmp/qbox/misc.cfg",
        "    dest: ./misc.cfg",
        "  - action: move_path",
        "    src: ./tmp/qbox/myLogo.png",
        "    dest: ./myLogo.png",
        "",
        "  # Ensure custom srp_* modules load after npwd in generated server.cfg",
        "  - action: replace_string",
        "    file: ./server.cfg",
        '    search: "ensure npwd"',
        '    replace: "ensure npwd\\n\\n# Custom original modules (synced from repo resources/[custom])\\n# ensure srp_config\\n# ensure srp_security\\n# ensure srp_onboarding\\n# ensure srp_dispatch_lite"',
        "",
        "  # Prepare Database (MariaDB >= 10.9.0 / 12.3 LTS required)",
        "  - action: connect_database",
        "  - action: query_database",
        "    file: ./tmp/qbox/qbox.sql",
        "",
    ]

    def emit_entry(e: dict[str, Any]) -> None:
        lines.append(f"  # {e['id']} | {e['origin']} | license={e['license_spdx']} | sha256={e['sha256'][:16]}...")
        if e["mode"] in ("release_latest", "release_tag"):
            tmp_zip = f"./tmp/{e['id']}.zip"
            lines.append("  - action: download_file")
            lines.append(f"    path: {tmp_zip}")
            lines.append(f"    url: {e['download_url']}")
            lines.append("  - action: unzip")
            lines.append(f"    dest: {e['dest']}")
            lines.append(f"    src: {tmp_zip}")
        else:
            lines.append("  - action: download_github")
            lines.append(f"    src: {e['repo_url']}")
            lines.append(f"    ref: {e['commit_sha']}")
            if e.get("subpath"):
                lines.append(f"    subpath: {e['subpath']}")
            lines.append(f"    dest: {e['dest']}")

        if e["id"] == "cfx-server-data":
            lines.append("  - action: remove_path")
            lines.append("    path: ./resources/[cfx-default]/[gameplay]/chat")
        elif e["id"] == "MugShotBase64":
            for doc_file in ("README.md", "LICENSE.md"):
                lines.append("  - action: download_file")
                lines.append(f"    url: https://raw.githubusercontent.com/{e['repo']}/{e['commit_sha']}/{doc_file}")
                lines.append(f"    path: ./resources/[standalone]/MugShotBase64/{doc_file}")
        elif e["id"] == "loadscreen":
            lines.append("  - action: move_path")
            lines.append("    src: ./myLogo.png")
            lines.append("    dest: ./resources/[standalone]/loadscreen/html/assets/logo.png")
        elif e["id"] == "ox_inventory":
            lines.append("  - action: move_path")
            lines.append("    src: ./tmp/qbox/items.lua")
            lines.append("    dest: ./resources/[ox]/ox_inventory/data/items.lua")
        elif e["id"] == "qbx_invimages":
            lines.append("  - action: move_path")
            lines.append("    src: ./tmp/qbx_invimages/images")
            lines.append("    dest: ./resources/[ox]/ox_inventory/web/images")
        elif e["id"] == "qbx_npwd":
            lines.append("  - action: move_path")
            lines.append("    src: ./resources/[npwd]/qbx_npwd/config.json")
            lines.append("    dest: ./resources/[npwd]/npwd/config.json")

        if e.get("sql"):
            lines.append("  - action: query_database")
            lines.append(f"    file: {e['sql']}")
        lines.append("")

    for group_label, group_key in [
        ("CFX Default Resources", "cfx-default"),
        ("Standalone Utilities", "standalone"),
        ("Voice & Radio", "voice"),
        ("Overextended [ox] Ecosystem", "ox"),
        ("Qbox Core & P0 Modules [qbx]", "qbx"),
        ("Promoted P0 Starter Legal Jobs", "qbx-jobs"),
        ("Phone [npwd] (3.16.0 Pinned)", "npwd"),
        ("Phone Apps [npwd-apps]", "npwd-apps"),
        ("Curated Map Assets [assets]", "assets"),
    ]:
        lines.append("  # ---------------------------------------------------------------------------")
        lines.append(f"  # {group_label}")
        lines.append("  # ---------------------------------------------------------------------------")
        for e in entries:
            if e["group"] == group_key:
                emit_entry(e)

    lines.extend([
        "  # ---------------------------------------------------------------------------",
        "  # Cleanup temporary download artifacts",
        "  # ---------------------------------------------------------------------------",
        "  - action: remove_path",
        "    path: ./tmp",
        "",
    ])
    return "\n".join(lines)


def generate_manifest_md(entries: list[dict[str, Any]], candidates: list[dict[str, Any]], generated_at: str) -> str:
    flagged = [e for e in entries if e["license_spdx"] in ("MISSING", "NOASSERTION") or "NC" in e["license_spdx"] or e["archived"]]
    total_mb = sum(e["size_bytes"] for e in entries) / (1024 * 1024)

    out: list[str] = [
        "# Resource Manifest & License Audit (Pinned P0)",
        "",
        f"**Generated (UTC):** `{generated_at}`  ",
        f"**Pinned P0 Entries:** `{len(entries)}` ({total_mb:.1f} MB total verified archive bytes)  ",
        "**Machine-readable lockfile:** `config/resource-manifest.lock.json`  ",
        "**Pinned txAdmin recipe:** `config/recipe.p0.yaml`  ",
        "**Pinned FXServer artifact:** Build `38435` (bundles `txAdmin v8.1.2`)  ",
        "**Pinned Database:** MariaDB `12.3.4` LTS (SHA256 `178020ae8ff7d0caf77b5a3ad7e33e574e13001352d31b02503f97224e4b1f77` for `mariadb-12.3.4-winx64.zip`)",
        "",
        "---",
        "",
        "## License & Maintenance Flags",
    ]
    if flagged:
        out.append("")
        out.append("Review the following entries before public/commercial launch (missing GitHub SPDX detection, `NOASSERTION`, NC clause, or archived upstream repo):")
        out.append("")
        for e in flagged:
            reasons = []
            if e["license_spdx"] in ("MISSING", "NOASSERTION"):
                note = MANUAL_LICENSE_NOTES.get(e["id"], "inspect upstream repo LICENSE/README manually")
                reasons.append(f"license=`{e['license_spdx']}` → {note}")
            elif "NC" in e["license_spdx"]:
                reasons.append(f"noncommercial license=`{e['license_spdx']}`")
            if e["archived"]:
                reasons.append("ARCHIVED repo")
            out.append(f"- **`{e['id']}`** ({e['repo_url']}) — {'; '.join(reasons)}")
    else:
        out.append("")
        out.append("None — all P0 entries report standard non-NC SPDX licenses and active repos.")

    out.extend([
        "",
        "---",
        "",
        "## Pinned P0 Resources",
        "",
        "| ID | Group | Origin | Source Repo | Pin (Tag / Commit) | License (SPDX) | Archived | Size (KB) | SHA256 (prefix / full in lockfile) |",
        "| --- | --- | --- | --- | --- | --- | --- | ---: | --- |",
    ])
    for e in entries:
        pin = e["pinned_ref"] if e["mode"] != "commit" else e["pinned_ref"][:12]
        kb = e["size_bytes"] / 1024
        arch = "YES" if e["archived"] else "no"
        out.append(
            f"| `{e['id']}` | `{e['group']}` | {e['origin']} | [{e['repo']}]({e['repo_url']}) | `{pin}` | `{e['license_spdx']}` | {arch} | {kb:,.1f} | `{e['sha256'][:16]}` |"
        )

    out.extend([
        "",
        "---",
        "",
        "## P1 Trial Candidates & Comparisons (NOT installed in P0)",
        "",
        "| ID | Source Repo | Pinned Commit | License (SPDX) | Archived | Last Push | Notes |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ])
    for c in candidates:
        arch = "YES" if c["archived"] else "no"
        out.append(
            f"| `{c['id']}` | [{c['repo']}]({c['repo_url']}) | `{c['pinned_sha'][:12]}` | `{c['license_spdx']}` | {arch} | `{c['pushed_at'][:10]}` | {c['role']} |"
        )

    out.extend([
        "",
        "---",
        "",
        "## Notes on Reproducibility",
        "- Regenerate via `python scripts/resolve-pinned-recipe.py` (requires authenticated `gh` CLI for GitHub API quota).",
        "- Release-zip entries pin immutable GitHub release URLs (`/releases/download/<tag>/<asset>`) and verify full archive SHA256.",
        "- Git-source entries pin exact 40-character commit SHAs (`download_github` `ref:`) and verify `codeload.github.com` source zip SHA256.",
        "- Note: `npwd` load order in `server.cfg` must strictly remain: `ox_lib` -> `qbx_core` -> `ox_target` -> `[ox]` (incl. `ox_inventory`) -> `[qbx]` -> `[standalone]` -> `[voice]` -> `[assets]` -> `[npwd-apps]` -> `qbx_npwd` -> `npwd` -> `srp_config` -> `srp_security` -> `srp_onboarding` -> `srp_dispatch_lite`.",
        "",
    ])
    return "\n".join(out)


def main() -> int:
    from_lock = "--from-lock" in sys.argv[1:]
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    entries: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []

    if from_lock and LOCK_PATH.is_file():
        existing = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
        prev_p0 = {e["id"]: e for e in existing.get("p0_resources", [])}
        prev_p1 = {c["id"]: c for c in existing.get("p1_candidates", [])}
        wanted_ids = {s["id"] for s in P0_SPECS}
        for spec in P0_SPECS:
            sid = spec["id"]
            if sid in prev_p0:
                entries.append(prev_p0[sid])
            else:
                print(f"[NEW] Resolving {sid} ({spec['repo']})...", flush=True)
                entries.append(resolve_spec(spec))
        for cand in P1_CANDIDATES:
            cid = cand["id"]
            if cid in prev_p1:
                c = dict(prev_p1[cid])
                c["role"] = cand["role"]
                candidates.append(c)
            elif cid in prev_p0 and cid not in wanted_ids:
                old = prev_p0[cid]
                candidates.append({
                    "id": cid,
                    "repo": old["repo"],
                    "repo_url": old["repo_url"],
                    "pinned_sha": old["commit_sha"],
                    "license_spdx": old["license_spdx"],
                    "archived": old["archived"],
                    "pushed_at": old["pushed_at"],
                    "role": cand["role"],
                })
            else:
                candidates.append(resolve_candidate(cand))
        generated_at = existing.get("generated_at_utc", generated_at)
    else:
        errors: list[str] = []
        total = len(P0_SPECS)
        for idx, spec in enumerate(P0_SPECS, 1):
            try:
                print(f"[{idx:02d}/{total}] Resolving {spec['id']} ({spec['repo']})...", flush=True)
                entries.append(resolve_spec(spec))
            except Exception as exc:
                msg = f"FAILED {spec['id']} ({spec['repo']}): {exc}"
                print(f"  ERROR: {msg}", file=sys.stderr, flush=True)
                errors.append(msg)

        if errors:
            print("\nAborting due to resolution errors:", file=sys.stderr)
            for err in errors:
                print(f"  - {err}", file=sys.stderr)
            return 1

        for cand in P1_CANDIDATES:
            print(f"[P1] Inspecting candidate {cand['id']} ({cand['repo']})...", flush=True)
            candidates.append(resolve_candidate(cand))

    lock_data = {
        "schema_version": 1,
        "generated_at_utc": generated_at,
        "runtime": {
            "fxserver_build": "38435",
            "txadmin_version": "8.1.2",
            "fxserver_windows_url": "https://cfx-downloads.akamaized.net/prod/01a23105-88ad-70d8-a919-589b2ad13380/server.zip",
            "fxserver_linux_url": "https://cfx-downloads.akamaized.net/prod/01a23105-a67f-78e3-9b08-b9484342f464/fx.tar.xz",
            "mariadb_version": "12.3.4",
            "mariadb_eol": "2029-06-12",
            "mariadb_winx64_zip_sha256": "178020ae8ff7d0caf77b5a3ad7e33e574e13001352d31b02503f97224e4b1f77",
        },
        "p0_resources": entries,
        "p1_candidates": candidates,
    }
    LOCK_PATH.write_text(json.dumps(lock_data, indent=2) + "\n", encoding="utf-8")
    RECIPE_PATH.write_text(generate_recipe_yaml(entries, generated_at), encoding="utf-8")
    MANIFEST_MD_PATH.write_text(generate_manifest_md(entries, candidates, generated_at), encoding="utf-8")

    flagged_count = sum(
        1 for e in entries
        if e["license_spdx"] in ("MISSING", "NOASSERTION") or "NC" in e["license_spdx"] or e["archived"]
    )
    print(f"\nDONE: Pinned {len(entries)} P0 resources + {len(candidates)} P1 candidates ({flagged_count} license/archive flags).")
    print(f"  Lockfile : {LOCK_PATH}")
    print(f"  Recipe   : {RECIPE_PATH}")
    print(f"  Manifest : {MANIFEST_MD_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
