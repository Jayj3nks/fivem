"""Project Atlas St. George Civic District (`atlas-stgeorge`) production package."""

from pathlib import Path

WORKTREE_ROOT = Path(__file__).resolve().parents[2]
RESOURCE_DIR = WORKTREE_ROOT / "resources" / "[atlas]" / "atlas_stgeorge"
BUILD_DIR = WORKTREE_ROOT / "build" / "atlas-stgeorge"
REPORTS_DIR = WORKTREE_ROOT / "reports" / "atlas-stgeorge"
REFERENCES_OUT_DIR = WORKTREE_ROOT / "references" / "atlas-stgeorge"
FRAGMENT_DIR = WORKTREE_ROOT / "fragments" / "atlas-stgeorge"
RESOURCE_PREFIX = "atsg_"
SHARED_YTD_NAME = "atsg_shared_arch"
