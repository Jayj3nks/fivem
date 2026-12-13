# Project Atlas — Non-Conflicting Worktree Integration Guide (`INTEGRATION_GUIDE.md`)

**Fragment Integrator:** [integrate.py](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/atlas_foundation/integrate.py)  
**Worktree Provisioner:** [atlas_provision_worktrees.ps1](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/scripts/atlas_provision_worktrees.ps1)  
**Shared Read-Only Cache:** `C:\Users\Shadow\atlas-gis-cache` (outside Git)  
**Git LFS:** Installed (`git-lfs`), ready for large binary `.blend`/`.glb` artifacts if ever promoted; raw GIS caches and multi-MB reference archives stay OUTSIDE Git in `C:\Users\Shadow\atlas-gis-cache`.

---

## 1. Zero-Conflict Fragment Integration Pattern

Because concurrent edits to `server.cfg`, shared `.ymap`s, shared `.ytyp`s, and shared `.ytd`s cause merge conflicts and silent asset overrides, Project Atlas uses **strictly isolated worktree fragments**:

1. Each worktree `W` owns ONLY:
   - `resources/[atlas]/<resource_name>/` (with its own `fxmanifest.lua`, `stream/*.ydr/.ybn/.ytd/.ytyp/.ymap/_manifest.ymf`, and `cwxml/`)
   - `fragments/<W>/fragment.json` & `fragments/<W>/resources.cfg`
   - `build/<W>/` (ignored or staging-only intermediates)
   - `reports/<W>/` (validation reports, task ledger, before/after overlays, renders)
   - `references/<W>/BIN_<bin>_<slug>/` (manifests + lightweight aerial overlays; heavy archive photos remain linked in `C:\Users\Shadow\atlas-gis-cache\Atlas-Worktrees\`)
2. When a worktree reaches `OFFLINE_CHECKED` on a building/batch, it commits locally on its branch (`atlas-stgeorge`, `atlas-stapleton`, etc.) and updates `fragments/<W>/fragment.json` with:
   - `worktree_id`, `branch`, `asset_prefix`, `foundation_snapshot_id`
   - `resources[]`: `{resource_name, resource_path, enabled, bins[], archetypes[]}`
   - `replaced_bins[]`: reversible list of V3.2 placeholder BINs to mask/disable ONLY after staging acceptance passes!
3. **`atlas-integration` runs the deterministic integrator:**
   ```powershell
   & "C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe" -m atlas_foundation.integrate
   ```
   This automatically verifies:
   - Zero duplicate resource names across all 10 worktrees
   - Zero duplicate active archetype names / hashes
   - Zero duplicate active BIN placements (guarantees `atlas_pilot_stapleton` can NEVER be active simultaneously with `atlas_stapleton`!)
   - Strict prefix compliance (`atsg_`, `atcu_`, `atst_`, `atrm_`, `atmh_`, `atsb_`, `atth_`, `atenv_`, `atint_`, `atf_`)
   - Outputs `build/integration/atlas_resources.generated.cfg` + `build/integration/integration_manifest.json` in canonical load order (`foundation → environment → districts → integration`).

---

## 2. Step-by-Step Candidate Acceptance & Rollback Procedure (`atlas-integration`)

1. **Isolate & Audit Candidate SHA:**
   - Never merge into `main` or deploy to live OVH VPS (`40.160.39.174:30120`) without explicit owner authorization.
   - Checkout candidate worktree SHA into `atlas-integration` staging branch one commit/batch at a time (`git cherry-pick --no-commit <SHA>` or scoped path checkout of `resources/[atlas]/<res>` + `fragments/<W>/` + `reports/<W>/`).
2. **Run Offline Gate:**
   - Run `pytest tests/test_atlas_foundation.py`
   - Run `python -m atlas_foundation.validator` on every newly introduced resource (`17/17` required)
   - Run `python -m atlas_foundation.integrate` (`conflict_count == 0` required)
   - Verify `MapDataStore` delta stays within `≤ 250` total new YMAP slots.
3. **Run Isolated Local Staging Runtime Gate (Port `30132`):**
   - Stop Polymorph/Blender before launching FXServer (`+set sv_enforceGameBuild 3258`).
   - Run the locked benchmark route (cold + warm runs): check spawn, walk, enter/exit MLO, stairs, daylight/sunset/night, distant LOD swap, reconnect, and `profiler record 500` + `resmon 1`.
4. **Instant Reversible Rollback:**
   - Because each worktree lives in its own fragment and resource folder, disabling any failing batch is a 1-line toggle (`"enabled": false` in staging or `git revert <integration_commit>`) that immediately restores the previous passing baseline and re-enables the original V3.2 placeholder.

---

## 3. Recommended Launch Order (`FIFTH BORO | ANTIGRAVITY LAUNCH ORDER`)

- **Wave 0 (Done):** `00-atlas-foundation` committed & validated; shared cache `C:\Users\Shadow\atlas-gis-cache` locked read-only.
- **Wave 1 (Active Immediate Launch):** `09-atlas-integration` (staging harness), `01-atlas-stgeorge`, `02-atlas-curtis`, `03-atlas-stapleton`, `08-atlas-environment`.
- **Wave 2 (Queued as Compute Capacity Opens):** `04-atlas-richmond`, `05-atlas-mariners`, `06-atlas-southbeach`, `07-atlas-todthill`.
- **Single-PC Compute Rule:** Queue heavy Blender/MeshLab exports sequentially and run only **one** FiveM test client at a time (`12.08 GB` free on `C:`, `28 GB` RAM).
