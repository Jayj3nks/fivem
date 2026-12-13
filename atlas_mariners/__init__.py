"""Project Atlas Worktree 05 — Mariners Harbor Houses (`atlas-mariners`, prefix `atmh_`)."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKTREE_ID = "atlas-mariners"
BRANCH_NAME = "atlas-mariners"
ASSET_PREFIX = "atmh_"
RESOURCE_NAME = "atlas_mariners"

RESOURCE_DIR = REPO_ROOT / "resources" / "[atlas]" / RESOURCE_NAME
BUILD_DIR = REPO_ROOT / "build" / WORKTREE_ID
REPORTS_DIR = REPO_ROOT / "reports" / WORKTREE_ID
REFERENCES_DIR = REPO_ROOT / "references" / WORKTREE_ID
FRAGMENTS_DIR = REPO_ROOT / "fragments" / WORKTREE_ID

ARCHIVE_WORKTREE_DIR = Path(r"C:\Users\Shadow\atlas-gis-cache\Atlas-Worktrees\05-atlas-mariners")
ARCHIVE_REF_DIR = ARCHIVE_WORKTREE_DIR / "References" / "04 Mariners Harbor Houses"
ARCHIVE_BUILDINGS_CSV = ARCHIVE_WORKTREE_DIR / "Buildings.csv"
ARCHIVE_PHOTO_SOURCES_CSV = ARCHIVE_WORKTREE_DIR / "Photo sources.csv"
