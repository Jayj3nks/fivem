"""Project Atlas Worktree 02 — Curtis High School Connected Campus Builder & Validator."""

from pathlib import Path

WORKTREE_ROOT = Path(__file__).resolve().parent.parent.parent
RESOURCE_NAME = "atlas_curtis"
RESOURCE_DIR = WORKTREE_ROOT / "resources" / "[atlas]" / RESOURCE_NAME
BUILD_DIR = WORKTREE_ROOT / "build" / "atlas-curtis"
REPORTS_DIR = WORKTREE_ROOT / "reports" / "atlas-curtis"
REFERENCES_DIR = WORKTREE_ROOT / "references" / "atlas-curtis" / "BIN_5106483_curtis_high_school_campus"
ASSET_PREFIX = "atcu_"
PY_INTERP = Path(r"C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe")
