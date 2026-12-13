# Project Atlas (`atlas-integration`) — Reversible Staging & Rollback Plan

- **Generated UTC:** `2026-12-13T19:22:43Z`
- **Validated Foundation Base:** `atlas-foundation-v1.0` (`d8a28250f5b88a40953dd2c7f7f1841cee819b65`)
- **Rule:** Never merge to `main`, push, or deploy to live OVH VPS (`40.160.39.174:30120`) without explicit owner authorization.

## 1. Per-Batch Reversible Removal / Regression Isolation
1. **Temporary Staging Toggle (0-edit rollback):**
   ```powershell
   & 'C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe' -m scripts.atlas_integrate stage --disable-worktree <worktree_id>
   ```
   This omits `<worktree_id>` from `staging_combined.cfg` AND strips its `replaced_bins` from `atlas_v32_mask`, immediately restoring the exact prior V3.2 proxy entities and collision bounds.
2. **Git Commit Rollback (on `atlas-integration`):**
   ```powershell
   git revert --no-edit <integration_commit_sha>
   & 'C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe' -m atlas_foundation.integrate
   ```
3. **Hard Return to Foundation Baseline (`d8a2825`):**
   Only `atlas-integration` files change; `staten-island-fivem`, `Desktop/fivem` (`main`), and all sibling worktrees remain isolated.

## 2. Candidate Acceptance & Dependency Order Matrix
| Order | Worktree | Candidate SHA | Merge Commit SHA | Status | Rollback Command |
|---:|---|---|---|---|---|
| 0 | `atlas-foundation` | `d8a28250f5` | `d8a28250f5` | `ACCEPTED_BASE_FOUNDATION` | `git checkout atlas-foundation-v1.0` |
| 1 | `atlas-stgeorge` | `43bfd809a6` | `524c12a242` | `ACCEPTED_OFFLINE` | `git revert -m 1 --no-edit 524c12a242  # or set enabled=false in fragments/atlas-stgeorge/fragment.json` |
| 2 | `atlas-curtis` | `8f9de93cb1` | `b274fc915a` | `ACCEPTED_OFFLINE` | `git revert -m 1 --no-edit b274fc915a  # or set enabled=false in fragments/atlas-curtis/fragment.json` |
| 3 | `atlas-stapleton` | `8ef80a04e9` | `d735f549de` | `ACCEPTED_OFFLINE` | `git revert -m 1 --no-edit d735f549de  # or set enabled=false in fragments/atlas-stapleton/fragment.json` |
| 4 | `atlas-environment` | `2ddfd726fe` | `a778807797` | `ACCEPTED_OFFLINE` | `git revert -m 1 --no-edit a778807797  # or set enabled=false in fragments/atlas-environment/fragment.json` |
| 5 | `atlas-richmond` | `cff1cc07a2` | `2aae72bab1` | `ACCEPTED_OFFLINE` | `git revert -m 1 --no-edit 2aae72bab1  # or set enabled=false in fragments/atlas-richmond/fragment.json` |
| 6 | `atlas-mariners` | `a9351561f8` | `c71f392300` | `ACCEPTED_OFFLINE` | `git revert -m 1 --no-edit c71f392300  # or set enabled=false in fragments/atlas-mariners/fragment.json` |
| 7 | `atlas-southbeach` | `a37991a431` | `89d0e6e5be` | `ACCEPTED_OFFLINE` | `git revert -m 1 --no-edit 89d0e6e5be  # or set enabled=false in fragments/atlas-southbeach/fragment.json` |
| 8 | `atlas-todthill` | `897026b2fe` | `3ce95de765` | `ACCEPTED_OFFLINE` | `git revert -m 1 --no-edit 3ce95de765  # or set enabled=false in fragments/atlas-todthill/fragment.json` |
