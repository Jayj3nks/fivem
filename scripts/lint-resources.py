#!/usr/bin/env python3
"""
Static linter for custom FiveM resources under resources/[custom]/ and repo hygiene.
Checks:
  1. Strict lowercase paths (prevents Windows->Linux case-sensitivity bugs)
  2. fxmanifest.lua references exist with exact matching case
  3. Basic dangerous pattern scan (loadstring, os.execute, io.popen, hardcoded secrets)
  4. Idle client Wait(0) loop detection (enforces 0.00 ms idle budget)
  5. Recipe floating-ref check (ensures config/recipe.p0.yaml has no unpinned refs/latest URLs)
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CUSTOM_DIR = REPO_ROOT / "resources" / "[custom]"
RECIPE_PATH = REPO_ROOT / "config" / "recipe.p0.yaml"

DANGEROUS_LUA = [
    (re.compile(r"\bloadstring\s*\("), "Use of loadstring()"),
    (re.compile(r"\bos\.execute\s*\("), "Use of os.execute()"),
    (re.compile(r"\bio\.popen\s*\("), "Use of io.popen()"),
    (re.compile(r"\bPerformHttpRequest\s*\("), "Outbound PerformHttpRequest() requires explicit review"),
]

SECRET_PATTERNS = [
    (re.compile(r"cfxk_[A-Za-z0-9_]{16,}"), "Possible Cfx.re license key"),
    (re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"), "Possible GitHub token"),
    (re.compile(r"https://discord(?:app)?\.com/api/webhooks/\d+/[A-Za-z0-9_-]+"), "Possible Discord webhook URL"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "Private key header"),
]

errors: list[str] = []
warnings: list[str] = []


def check_exact_case_exists(base: Path, rel_str: str) -> bool:
    cur = base
    for part in Path(rel_str).parts:
        if not cur.is_dir():
            return False
        entries = {p.name: p for p in cur.iterdir()}
        if part not in entries:
            return False
        cur = entries[part]
    return cur.exists()


def lint_custom_resources() -> int:
    if not CUSTOM_DIR.exists():
        errors.append(f"Missing custom resource directory: {CUSTOM_DIR}")
        return 0

    count = 0
    for res_dir in sorted(p for p in CUSTOM_DIR.iterdir() if p.is_dir()):
        count += 1
        if res_dir.name != res_dir.name.lower():
            errors.append(f"Resource directory not lowercase: {res_dir.name}")
        if not res_dir.name.startswith("srp_"):
            warnings.append(f"Resource directory does not use approved srp_ prefix: {res_dir.name}")

        manifest = res_dir / "fxmanifest.lua"
        if not manifest.is_file():
            errors.append(f"Missing fxmanifest.lua in {res_dir.name}")
            continue

        # Check every file path inside resource is strictly lowercase
        for f in res_dir.rglob("*"):
            rel = f.relative_to(res_dir)
            for part in rel.parts:
                if part != part.lower():
                    errors.append(f"Non-lowercase path (Linux risk): {res_dir.name}/{rel.as_posix()}")

        m_text = manifest.read_text(encoding="utf-8")
        if "lua54 'yes'" not in m_text and 'lua54 "yes"' not in m_text:
            warnings.append(f"{res_dir.name}/fxmanifest.lua missing lua54 'yes'")

        # Extract quoted local script entries inside *_scripts { ... } blocks
        for block_match in re.finditer(r"(?:shared|client|server)_scripts\s*\{([^}]*)\}", m_text, re.S):
            block = block_match.group(1)
            for q in re.findall(r"['\"]([^'\"]+)['\"]", block):
                if q.startswith("@") or "*" in q:
                    continue
                if not check_exact_case_exists(res_dir, q):
                    errors.append(f"{res_dir.name}/fxmanifest.lua references missing/case-mismatched file: {q}")

        # Scan Lua files
        for lua_file in res_dir.rglob("*.lua"):
            text = lua_file.read_text(encoding="utf-8")
            rel = lua_file.relative_to(REPO_ROOT).as_posix()
            for pat, msg in DANGEROUS_LUA:
                if pat.search(text):
                    errors.append(f"{rel}: {msg}")
            if "client" in lua_file.parts:
                if re.search(r"Wait\s*\(\s*0\s*\)", text):
                    warnings.append(f"{rel}: contains Wait(0) — audit idle client resmon budget (<= 0.02 ms)")
            if "server" in lua_file.parts:
                for ev in re.findall(r"RegisterNetEvent\s*\(\s*['\"]([^'\"]+)['\"]", text):
                    warnings.append(f"{rel}: RegisterNetEvent('{ev}') — confirm server-side rate-limit & validation")
    return count


def lint_recipe() -> None:
    if not RECIPE_PATH.is_file():
        warnings.append("config/recipe.p0.yaml not present yet (skipping recipe pin check)")
        return
    txt = RECIPE_PATH.read_text(encoding="utf-8")
    if "/releases/latest/download/" in txt:
        errors.append("config/recipe.p0.yaml contains floating /releases/latest/download/ URL!")
    for m in re.finditer(r"^\s*ref:\s*([^\s#]+)", txt, re.M):
        ref = m.group(1).strip("'\"")
        if not re.fullmatch(r"[0-9a-f]{40}", ref):
            errors.append(f"config/recipe.p0.yaml has non-SHA ref: {ref}")


def scan_secrets() -> None:
    for path in REPO_ROOT.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(REPO_ROOT)
        if rel.parts[0] in (".git", ".local", "node_modules"):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for pat, desc in SECRET_PATTERNS:
            if pat.search(text):
                errors.append(f"SECRET SCAN HIT in {rel.as_posix()}: {desc}")


def main() -> int:
    res_count = lint_custom_resources()
    lint_recipe()
    scan_secrets()

    print(f"Linted {res_count} custom resource(s) under resources/[custom]/")
    for w in warnings:
        print(f"  WARN : {w}")
    for e in errors:
        print(f"  ERROR: {e}")

    if errors:
        print(f"FAILED: {len(errors)} error(s), {len(warnings)} warning(s).")
        return 1
    print(f"PASSED: 0 errors, {len(warnings)} warning(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
