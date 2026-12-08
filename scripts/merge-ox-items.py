#!/usr/bin/env python3
"""
Idempotently merges config/srp-items-addon.lua into ox_inventory/data/items.lua
right before the final closing brace `}`. Safe to re-run without duplicates;
skips any non-srp_ key already defined elsewhere in items.lua.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--items-lua", type=Path, required=True)
    parser.add_argument("--addon", type=Path, required=True)
    args = parser.parse_args()

    items_text = args.items_lua.read_text(encoding="utf-8")
    addon_text = args.addon.read_text(encoding="utf-8").strip("\r\n")

    # Strip any previous SRP block (supports both legacy WAVE2 and current CUSTOM markers)
    for tag in ("SRP WAVE2 ITEMS", "SRP CUSTOM ITEMS"):
        pattern = re.compile(
            rf"\n?[ \t]*-- BEGIN {tag}.*?-- END {tag}[ \t]*\n?",
            re.S,
        )
        items_text = pattern.sub("\n", items_text)

    # Check if any addon key is ALREADY defined upstream in cleaned items.lua
    existing_keys = set(
        k.lower()
        for k in re.findall(r"\['([a-zA-Z0-9_\-]+)'\]\s*=\s*\{", items_text)
    )
    addon_keys = re.findall(r"\['([a-zA-Z0-9_\-]+)'\]\s*=\s*\{", addon_text)
    dupes = [k for k in addon_keys if k.lower() in existing_keys]
    if dupes:
        raise RuntimeError(
            f"Duplicate item key(s) already defined upstream in {args.items_lua}: {', '.join(dupes)}"
        )

    idx = items_text.rfind("}")
    if idx == -1:
        raise RuntimeError(f"Could not locate closing '}}' in {args.items_lua}")

    before = items_text[:idx].rstrip()
    if not before.endswith(",") and not before.endswith("{"):
        before += ","
    after = items_text[idx:]

    updated = f"{before}\n\n{addon_text}\n{after}"
    args.items_lua.write_text(updated, encoding="utf-8")
    srp_count = sum(1 for k in addon_keys if k.startswith("srp_"))
    compat_count = len(addon_keys) - srp_count
    print(
        f"OK: Merged {len(addon_keys)} item(s) ({srp_count} srp_*, {compat_count} upstream compat) into {args.items_lua}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
