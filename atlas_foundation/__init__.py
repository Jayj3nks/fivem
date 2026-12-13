"""Project Atlas — Staten Island FiveM Phase 0 Geospatial & Architectural Foundation."""

from __future__ import annotations

from pathlib import Path

__version__ = "0.1.0"

REPO_ROOT = Path(__file__).resolve().parent.parent
ATLAS_CONFIG_DIR = REPO_ROOT / "config" / "atlas"
REPORTS_DIR = REPO_ROOT / "reports" / "atlas_foundation"
ATLAS_REPORTS_DIR = REPORTS_DIR
REFERENCES_DIR = REPO_ROOT / "references"
FRAGMENTS_DIR = REPO_ROOT / "fragments"
ATLAS_RESOURCES_DIR = REPO_ROOT / "resources" / "[atlas]"

# Shared read-only GIS cache outside individual Git worktrees
CACHE_ROOT = Path(r"C:\Users\Shadow\atlas-gis-cache")
DEFAULT_GIS_CACHE_DIR = CACHE_ROOT

# Authoritative read-only external source archives & existing Project Atlas V3.2 map
EXISTING_STATEN_ISLAND_REPO = Path(r"C:\Users\Shadow\Desktop\Staten_Island")
EXISTING_RAW_GIS_DIR = EXISTING_STATEN_ISLAND_REPO / "datasets" / "raw"
EXISTING_GENERATED_TILES_DIR = EXISTING_STATEN_ISLAND_REPO / "generated" / "tiles"
CC0_TEXTURES_DIR = EXISTING_STATEN_ISLAND_REPO / "assets" / "cc0" / "textures"

EXISTING_ATLAS_FIVEM_DIR = Path(r"C:\Users\Shadow\staten-island-fivem")
RAGE_EXE = EXISTING_ATLAS_FIVEM_DIR / "tools" / "rage.exe"
TEXCONV_EXE = EXISTING_ATLAS_FIVEM_DIR / "tools" / "texconv.exe"
