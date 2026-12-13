"""Project Atlas Worktree 08 (`atlas-environment`) tooling package.

Owns shared streets, terrain seams, public sidewalks, curbs, vegetation,
street furniture, utility poles & wires, shore-side ferry plaza continuity,
defect auditing, deterministic environment builds, and 190-tile backlog/index.
"""

from __future__ import annotations

from pathlib import Path

WORKTREE_ROOT = Path(__file__).resolve().parent.parent
ASSET_PREFIX = "atenv_"
WORKTREE_ID = "atlas-environment"
BRANCH_NAME = "atlas-environment"
