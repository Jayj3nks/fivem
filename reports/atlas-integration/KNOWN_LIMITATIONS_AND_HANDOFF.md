# Project Atlas (`atlas-integration`) — Known Limitations, Reproduction & Handoff

- **Generated UTC:** `2026-12-13T17:48:37Z`
- **Tested `atlas-integration` SHA:** `98de0f6204daa7cc3f7749e454ebb197f71ab47f`
- **Foundation Base SHA:** `d8a28250f5b88a40953dd2c7f7f1841cee819b65` (`atlas-foundation-v1.0`, `ATLAS-SNAPSHOT-2026-12-13-V1`)

## 1. Delivered Outputs & Evidence Files
- **Core Integration & Reconciliation Modules:**
  - `atlas_foundation/reconciliation.py` — V3.2 baseline inventory, 68-target / 71-footprint reconciliation, aggregate island + North Shore parcel map rendering.
  - `atlas_foundation/staging_integrator.py` — Candidate SHA inspection (ownership, anchor gating, pilot mutual exclusion, owner issue emission), JOAAT/GUID/orphan/pool audit, non-destructive V3.2 proxy/collision masking, reversible staging server profile generator.
  - `atlas_foundation/benchmark_reports.py` — Zero-fabrication performance delta comparison, resumable task ledger, and handoff reports.
- **Staging Resource & Central Registration (Production Disabled):**
  - `fragments/atlas-integration/fragment.json` (`enabled: false`, `staging_only: true`) & `fragments/atlas-integration/resources.cfg`
  - `resources/[atlas]/atlas_integration/{fxmanifest.lua,config.lua,client/benchmark_harness.lua,server/staging_harness.lua}` (0.00 ms idle, strictly gated by `atlas_staging_enabled == "true"`)
- **CLI, Server Launcher & Automated Tests:**
  - `scripts/atlas_integrate.py` (`baseline`, `reconcile`, `map`, `scan`, `inspect-candidate`, `audit`, `stage`, `report`, `all`)
  - `scripts/atlas_staging_server.ps1` (mounts V3.2 junctions + masks into `build/atlas-integration/staging_server/`, runs headless `-SmokeTest` on `127.0.0.1:30132`)
  - `tests/test_atlas_integration.py`
- **Reports & Visual Comparisons (`reports/atlas-integration/`):**
  - `baseline_inventory.json` & `BASELINE_REPORT.md`
  - `aggregate_reconciliation.json`, `acceptance_matrix.json` & `ACCEPTANCE_MATRIX.md`
  - `aggregate_parcel_map.png`, `north_shore_parcel_map.png`, `aggregate_parcels.geojson`
  - `integration_log.json`, `aggregate_audit_report.json`, `ROLLBACK_PLAN.md`
  - `performance_comparison.json`, `PERFORMANCE_COMPARISON.md`, `TASK_LEDGER.md`, `KNOWN_LIMITATIONS_AND_HANDOFF.md`

## 2. Honest Coverage Gaps & Known Limitations
1. **Sibling Worktree Integration Status (Accepted=0, Rejected/Issues=2 (atlas-stgeorge@60defe3420, atlas-environment@2ddfd726fe), Pending@base=6 (atlas-curtis, atlas-stapleton, atlas-richmond, atlas-mariners, atlas-southbeach, atlas-todthill)):** Wave 1 candidates currently ahead of `atlas-foundation-v1.0` are inspected in isolation (`scripts/atlas_integrate.py scan`); any candidate lacking `fragment.json` or required `required_anchor_revisions` has local owner issue notices emitted under `reports/atlas-integration/issues/` and is NOT merged into staging until fixed.
2. **Live FiveM Client Walkthrough & Telemetry (`BLOCKED` / `PENDING_CLIENT_SESSION`):** Under the single-PC concurrent-client rule, `FiveM.exe` was not started concurrently. Live FPS, 1% lows, p50/p95/p99 frame times, `strlist` VRAM/RAM, rapid-approach/teleport streaming stalls, MLO portal cycles, multi-bucket concurrent player checks, and `profiler` flamegraphs remain `PENDING_CLIENT_SESSION` until executed in a solo client session.
3. **Commissioned Record Data Quirks Audited Across 71 Rows:**
   - Cassidy-Lafayette Houses Bldg 2 (`135 Cassidy Pl`) and Bldg 3 (`115 Cassidy Pl`) share `BIN 5001762` (duplicated row in `commissioned_targets.gpkg` -> 71 rows across 70 unique physical BINs); PLUTO `BBL 5000710011` also contains ancillary 16 ft `BIN 5166134` that `atlas-richmond` must verify.
   - `atlas-stgeorge` sites `26 Central Ave` (`BINs 5151735/5151736`) and `130 Stuyvesant Pl` (`BIN 5000085`) are flagged `LOW_PHOTO_COVERAGE_NEED_EXTERIOR_VIEWS`.
   - `41 / 71` footprints currently have generic V3.2 proxy entities/collisions on `si_clean_*`; staging overlay masking removes them cleanly without editing `staten-island-fivem`.

## 3. Exact Reproduction Commands
```powershell
# 1. Run full offline audit, reconciliation, maps, staging configs & reports
& 'C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe' scripts/atlas_integrate.py all

# 2. Run automated foundation + integration test suite & resource linter
& 'C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe' -m pytest tests/test_atlas_foundation.py tests/test_atlas_integration.py -v
& 'C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe' scripts/lint-resources.py

# 3. Validate an incoming district branch SHA before accepting into staging
& 'C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe' scripts/atlas_integrate.py inspect-candidate --worktree atlas-stgeorge --ref atlas-stgeorge

# 4. Headless FXServer staging boot smoke test (no FiveM client)
powershell -ExecutionPolicy Bypass -File scripts/atlas_staging_server.ps1 -Mode combined -Port 30132 -SmokeTest
powershell -ExecutionPolicy Bypass -File scripts/atlas_staging_server.ps1 -Mode pilot_isolated -Port 30132 -SmokeTest

# 5. Launch interactive staging server on 127.0.0.1:30132 (for solo FiveM client QA)
powershell -ExecutionPolicy Bypass -File scripts/atlas_staging_server.ps1 -Mode combined -Port 30132
```
