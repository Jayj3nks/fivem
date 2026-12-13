"""Update `fragments/atlas-southbeach/fragment.json` cleanly from built `resources/[atlas]/` developments."""

from __future__ import annotations

import json
from typing import Any

from atlas_foundation import REPO_ROOT
from atlas_foundation.integrate import integrate_fragments, write_worktree_fragment


def sync_southbeach_fragment() -> dict[str, Any]:
    res_root = REPO_ROOT / "resources/[atlas]"
    resources: list[dict[str, Any]] = []
    replaced_bins: list[str] = []

    for slug in ("atlas_southbeach_houses", "atlas_berry_houses", "atlas_new_lane"):
        rdir = res_root / slug
        meta_p = rdir / "build_metadata.json"
        if not meta_p.exists():
            continue
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
        arches: list[str] = []
        bins: list[str] = []
        for b in meta["buildings"]:
            bins.append(str(b["nyc_bin"]))
            a = b["assets"]
            arches.extend([a["ext_hd"], a["ext_lod1"], a["ext_lod2"], a["shell"], a["mlo_arch"]])
        replaced_bins.extend(bins)
        resources.append({
            "resource_name": meta["resource_name"],
            "enabled": meta["runtime_status"] == "OFFLINE_CHECKED",
            "runtime_status": meta["runtime_status"],
            "asset_prefix": "atsb_",
            "bins": bins,
            "archetypes": sorted(set(arches)),
            "ymap_count": 2,
            "ytyp_count": 1,
            "ytd_count": 1,
            "stream_path": f"resources/[atlas]/{meta['resource_name']}/stream",
            "v32_exclusions_file": f"resources/[atlas]/{meta['resource_name']}/v32_placeholder_exclusions.json",
            "v32_exclusion_count": len(meta.get("v32_exclusions", [])),
        })

    fpath = write_worktree_fragment(
        worktree_id="atlas-southbeach",
        branch="atlas-southbeach",
        asset_prefix="atsb_",
        resources=resources,
        replaced_bins=replaced_bins,
    )
    integ = integrate_fragments()
    return {"fragment_path": str(fpath), "integration": integ}


if __name__ == "__main__":
    res = sync_southbeach_fragment()
    integ = res["integration"]
    print(f"Fragment updated: {res['fragment_path']}")
    print(f"Integration: valid={integ['valid']} conflicts={integ['conflict_count']} active_bins={integ['active_bin_count']} resources={integ['enabled_resource_count']}")
    if integ["conflicts"]:
        for c in integ["conflicts"]:
            print("  CONFLICT:", c)
