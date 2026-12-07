#!/usr/bin/env python3
"""
Idempotently merges config/srp-items-addon.lua into ox_inventory/data/items.lua
right before the final closing brace `}`. Safe to re-run without duplicates.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

BEGIN_MARKER = "-- BEGIN SRP WAVE2 ITEMS"
END_MARKER = "-- END SRP WAVE2 ITEMS"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--items-lua", type=Path, required=True)
    parser.add_argument("--addon", type=Path, required=True)
    args = parser.parse_args()

    items_text = args.items_lua.read_text(encoding="utf-8")
    addon_text = args.addon.read_text(encoding="utf-8").strip("\r\n")

    # Strip previous block if present
    pattern = re.compile(
        r"\n?[ \t]*-- BEGIN SRP WAVE2 ITEMS.*?-- END SRP WAVE2 ITEMS[ \t]*\n?",
        re.S,
    )
    cleaned = pattern.sub("\n", items_text)

    idx = cleaned.rfind("}")
    if idx == -1:
        raise RuntimeError(f"Could not locate closing '}}' in {args.items_lua}")

    before = cleaned[:idx].rstrip()
    if not before.endswith(",") and not before.endswith("{"):
        before += ","
    after = cleaned[idx:]

    updated = f"{before}\n\n{addon_text}\n{after}"
    args.items_lua.write_text(updated, encoding="utf-8")
    count = len(re.findall(r"\['srp_[a-z0-9_]+'\]\s*=", addon_text))
    print(f"OK: Merged {count} SRP Wave 2 items into {args.items_lua}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
