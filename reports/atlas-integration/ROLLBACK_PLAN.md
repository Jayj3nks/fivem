# Project Atlas (`atlas-integration`) — Reversible Staging & Rollback Plan

- **Generated UTC:** `2026-12-13T17:48:37Z`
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
| Order | Worktree | Candidate SHA | Status | Rollback Command |
|---:|---|---|---|---|
| 0 | `atlas-foundation` | `d8a28250f5` | `ACCEPTED_BASE_FOUNDATION` | `git checkout atlas-foundation-v1.0` |
| 1 | `atlas-stgeorge` | `60defe3420` | `REJECTED_ISSUE_EMITTED` | `git revert --no-edit <integration_commit_sha>  # or set enabled=false in fragments/atlas-stgeorge/fragment.json` |
| 2 | `atlas-curtis` | `d8a28250f5` | `PENDING_CANDIDATE_COMMIT` | `N/A` |
| 3 | `atlas-stapleton` | `d8a28250f5` | `PENDING_CANDIDATE_COMMIT` | `N/A` |
| 4 | `atlas-environment` | `2ddfd726fe` | `REJECTED_ISSUE_EMITTED` | `git revert --no-edit <integration_commit_sha>  # or set enabled=false in fragments/atlas-environment/fragment.json` |
| 5 | `atlas-richmond` | `d8a28250f5` | `PENDING_CANDIDATE_COMMIT` | `N/A` |
| 6 | `atlas-mariners` | `d8a28250f5` | `PENDING_CANDIDATE_COMMIT` | `N/A` |
| 7 | `atlas-southbeach` | `d8a28250f5` | `PENDING_CANDIDATE_COMMIT` | `N/A` |
| 8 | `atlas-todthill` | `d8a28250f5` | `PENDING_CANDIDATE_COMMIT` | `N/A` |
