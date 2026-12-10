#!/usr/bin/env python3
"""
Static linter for custom FiveM resources under resources/[custom]/ and repo hygiene.
Checks:
  1. Strict lowercase paths (prevents Windows->Linux case-sensitivity bugs)
  2. fxmanifest.lua references (*_scripts, ui_page, files) exist with exact matching case
  3. Basic dangerous pattern scan (loadstring, os.execute, io.popen, hardcoded secrets)
  4. Idle client Wait(0) loop detection (enforces 0.00 ms idle budget)
  5. Recipe floating-ref check (ensures config/recipe.p0.yaml has no unpinned refs/latest URLs)
  6. Custom command collision detection (across srp_* modules & known upstream Qbox/CAD commands)
  7. config/srp-items-addon.lua duplicate key & explicit client.image icon check
  8. config/server.dev.cfg.example lists every srp_* custom resource
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CUSTOM_DIR = REPO_ROOT / "resources" / "[custom]"
RECIPE_PATH = REPO_ROOT / "config" / "recipe.p0.yaml"
ITEMS_ADDON_PATH = REPO_ROOT / "config" / "srp-items-addon.lua"
DEV_CFG_PATH = REPO_ROOT / "config" / "server.dev.cfg.example"

# Known upstream commands that srp_* must NEVER collide with unconditionally
UPSTREAM_RESERVED_COMMANDS = {
    "report": "qbx_adminmenu/commands.lua",
    "cad": "knb_cad/config.lua",
    "phone": "npwd/config.json",
    "setjob": "qbx_core",
    "setgang": "qbx_core",
    "car": "qbx_core",
    "dv": "qbx_core",
}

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


def lint_custom_resources() -> list[str]:
    if not CUSTOM_DIR.exists():
        errors.append(f"Missing custom resource directory: {CUSTOM_DIR}")
        return []

    found_resources: list[str] = []
    server_only_resources: set[str] = set()
    declared_deps: dict[str, list[str]] = {}
    cmd_owners: dict[str, list[str]] = {}

    for res_dir in sorted(p for p in CUSTOM_DIR.iterdir() if p.is_dir()):
        found_resources.append(res_dir.name)
        if res_dir.name != res_dir.name.lower():
            errors.append(f"Resource directory not lowercase: {res_dir.name}")
        if not res_dir.name.startswith("srp_"):
            warnings.append(f"Resource directory does not use approved srp_ prefix: {res_dir.name}")

        manifest = res_dir / "fxmanifest.lua"
        if not manifest.is_file():
            errors.append(f"Missing fxmanifest.lua in {res_dir.name}")
            continue

        m_text_raw = manifest.read_text(encoding="utf-8")
        if re.search(r"^\s*server_only\s+['\"]yes['\"]", m_text_raw, re.M):
            server_only_resources.add(res_dir.name)
        for dep_match in re.finditer(r"\bdependencies\s*\{([^}]*)\}", m_text_raw, re.S):
            declared_deps.setdefault(res_dir.name, []).extend(re.findall(r"['\"]([^'\"]+)['\"]", dep_match.group(1)))

        # Check every file path inside resource is strictly lowercase
        for f in res_dir.rglob("*"):
            rel = f.relative_to(res_dir)
            for part in rel.parts:
                if part != part.lower():
                    errors.append(f"Non-lowercase path (Linux risk): {res_dir.name}/{rel.as_posix()}")

        m_text = manifest.read_text(encoding="utf-8")
        if "lua54 'yes'" not in m_text and 'lua54 "yes"' not in m_text:
            warnings.append(f"{res_dir.name}/fxmanifest.lua missing lua54 'yes'")

        # Extract quoted local entries inside *_scripts { ... } and files { ... } blocks
        for block_match in re.finditer(r"(?:shared|client|server)_scripts\s*\{([^}]*)\}|files\s*\{([^}]*)\}", m_text, re.S):
            block = block_match.group(1) if block_match.group(1) is not None else block_match.group(2)
            for q in re.findall(r"['\"]([^'\"]+)['\"]", block):
                if q.startswith("@") or "*" in q:
                    continue
                if not check_exact_case_exists(res_dir, q):
                    errors.append(f"{res_dir.name}/fxmanifest.lua references missing/case-mismatched file: {q}")

        # Single-line ui_page 'path' check
        for ui_match in re.finditer(r"^\s*ui_page\s+['\"]([^'\"]+)['\"]", m_text, re.M):
            ui_path = ui_match.group(1)
            if not ui_path.startswith("http") and not check_exact_case_exists(res_dir, ui_path):
                errors.append(f"{res_dir.name}/fxmanifest.lua ui_page missing/case-mismatched: {ui_path}")

        # Scan Lua files
        res_cmds: set[str] = set()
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

            # Strip Lua single-line comments so doc comments never trigger false command hits
            code_no_comments = re.sub(r"--[^\n]*", "", text)

            # Collect literal RegisterCommand / lib.addCommand names
            for cm in re.finditer(r"(?:RegisterCommand|lib\.addCommand)\s*\(\s*['\"]([a-zA-Z0-9_]+)['\"]", code_no_comments):
                res_cmds.add(cm.group(1).lower())
            # Collect config command declarations (*Command = 'foo' or command = 'foo')
            if lua_file.name == "config.lua":
                for cm in re.finditer(r"\b(?:[a-zA-Z0-9_]*Command|command)\s*=\s*['\"]([a-zA-Z0-9_]+)['\"]", code_no_comments):
                    res_cmds.add(cm.group(1).lower())

        for cmd in sorted(res_cmds):
            cmd_owners.setdefault(cmd, []).append(res_dir.name)
            if cmd in UPSTREAM_RESERVED_COMMANDS:
                errors.append(
                    f"Command collision: /{cmd} in {res_dir.name} collides with upstream {UPSTREAM_RESERVED_COMMANDS[cmd]}"
                )

    for cmd, owners in sorted(cmd_owners.items()):
        if len(owners) > 1:
            errors.append(f"Duplicate custom command /{cmd} declared across: {', '.join(owners)}")

    # Client-bearing resources must never declare a server_only 'yes' resource in dependencies {},
    # otherwise FiveM clients abort connection with "Could not find dependency <name>".
    for res_name, deps in sorted(declared_deps.items()):
        if res_name in server_only_resources:
            continue
        for dep in deps:
            if dep in server_only_resources:
                errors.append(
                    f"{res_name}/fxmanifest.lua declares server_only dependency '{dep}' (breaks FiveM client connect)"
                )

    return found_resources


def lint_items_addon() -> None:
    if not ITEMS_ADDON_PATH.is_file():
        warnings.append("config/srp-items-addon.lua not found")
        return
    txt = ITEMS_ADDON_PATH.read_text(encoding="utf-8")
    seen: set[str] = set()
    # Find each top-level ['item_key'] = { ... } entry
    starts = list(re.finditer(r"^\s*\['([a-zA-Z0-9_\-]+)'\]\s*=\s*\{", txt, re.M))
    for i, m in enumerate(starts):
        key = m.group(1)
        if key.lower() in seen:
            errors.append(f"config/srp-items-addon.lua duplicate item key: {key}")
        seen.add(key.lower())
        end_pos = starts[i + 1].start() if i + 1 < len(starts) else len(txt)
        chunk = txt[m.start():end_pos]
        if not re.search(r"image\s*=\s*['\"][^'\"]+\.png['\"]", chunk):
            errors.append(f"config/srp-items-addon.lua item '{key}' missing explicit client.image *.png icon")


def lint_dev_cfg(found_resources: list[str]) -> None:
    if not DEV_CFG_PATH.is_file():
        return
    txt = DEV_CFG_PATH.read_text(encoding="utf-8")
    for res in found_resources:
        if not re.search(rf"ensure\s+{re.escape(res)}\b", txt):
            errors.append(f"config/server.dev.cfg.example missing ensure entry for custom resource: {res}")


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
    found = lint_custom_resources()
    lint_items_addon()
    lint_dev_cfg(found)
    lint_recipe()
    scan_secrets()

    print(f"Linted {len(found)} custom resource(s) under resources/[custom]/")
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
