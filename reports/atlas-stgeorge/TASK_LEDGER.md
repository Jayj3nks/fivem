# Project Atlas | `atlas-stgeorge` Resumable Task Ledger

Allowed Statuses: `RESEARCHED` | `MEASURED` | `BUILT` | `OFFLINE_CHECKED` | `RUNTIME_PASSED` | `BLOCKED`
Hardware Rule: Single-PC rule prohibits concurrent live FiveM client launches; live FiveM runtime remains `PENDING` until user playtest, while all offline RAGE/Sollumz/17-check/screenshot gates execute autonomously.

| Order | Target ID | NYC BIN | Building | Status | Stage 17-Check | Asset Record | Facade Comp | Commit | Next Action |
|---|---|---|---|---|---|---|---|---|---|
| 1 | SG-01 | `5000064` | 18 RICHMOND TERRACE | `OFFLINE_CHECKED` | 15/17 (C4 slope / C6 GPKG sidewalk overlap) + 7/7 walk | asset_record_5000064_18_richmond_courthouse.md | facade_comp_5000064_18_richmond_courthouse.png | 340579c | Done (checkpoint-1) |
| 2 | SG-02 | `5000090` | 100 RICHMOND TERRACE | `OFFLINE_CHECKED` | 17/17 + 5/5 walk | asset_record_5000090_100_richmond_family_court.md | facade_comp_5000090_100_richmond_family_court.png | 60defe3 | Done (checkpoint-2) |
| 3 | SG-03A | `5151735` | 26 CENTRAL AVENUE (PLUTO 22 CENTRAL AVE) | `OFFLINE_CHECKED` | 16/17 (C4 slope) + 4/4 walk | asset_record_5151735_26_central_courthouse.md | facade_comp_5151735_26_central_courthouse.png | 2882df1 | Done (checkpoint-3) |
| 4 | SG-03B | `5151736` | 54 CENTRAL AVENUE (PLUTO 22 CENTRAL AVE LOT) | `OFFLINE_CHECKED` | 16/17 (C4 slope) + 2/2 walk | asset_record_5151736_54_central_municipal_garage.md | facade_comp_5151736_54_central_municipal_garage.png | 2882df1 | Done (checkpoint-3) |
| 5 | SG-04 | `5000085` | 130 STUYVESANT PLACE | `OFFLINE_CHECKED` | 15/17 (C4 slope / C6 GPKG sidewalk) + 4/4 walk | asset_record_5000085_130_stuyvesant_judicial.md | facade_comp_5000085_130_stuyvesant_judicial.png | 04526f1 | Done (checkpoint-4) |
| 6 | SG-05 | `5000063` | 10 RICHMOND TERRACE | `OFFLINE_CHECKED` | 15/17 (C4 slope / C6 GPKG) + 5/5 walk | asset_record_5000063_10_richmond_borough_hall.md | facade_comp_5000063_10_richmond_borough_hall.png | 32b9e29 | Done (unified district assembled & offline-verified; runtime live client playtest pending) |

## Action Log
- `2026-12-13T17:35:28Z`: Preflight verified worktree `atlas-stgeorge` at `d8a28250f5b88a40953dd2c7f7f1841cee819b65`; `tests/test_atlas_foundation.py` (`5 passed`).
- `2026-12-13T17:35:28Z`: Measured all 6 St. George BINs (`commissioned_targets.gpkg`, 1m DEM, V3.2 ground `.ybn`, NYC 3D LoD2), disambiguated historic `18` vs contemporary `26 Central` courthouse, dated Family Court `LP-2057` (`2001-01-30`) + post-2001 annex, acquired licensed Commons/NYC.gov views, and scaffolded `references/atlas-stgeorge/`.
- `2026-12-13T17:43:52Z`: Completed Vertical Slice #1 BIN 5000064 (18 Richmond Terrace): 14/17 validator checks + 7/7 multi-grade walkability raycasts.
- `2026-12-13T17:45:05Z`: Completed Vertical Slice #1 BIN 5000064 (18 Richmond Terrace): 15/17 validator checks + 7/7 multi-grade walkability raycasts.
- `2026-12-13T17:46:41Z`: Completed Building #2 BIN 5000090 (100 Richmond Terrace Family Court): 17/17 validator checks + 5/5 walkability raycasts.
- `2026-12-13T17:47:19Z`: Completed Building #2 BIN 5000090 (100 Richmond Terrace Family Court): 17/17 validator checks + 5/5 walkability raycasts.
- `2026-12-13T17:49:06Z`: Completed Building #3A BIN 5151735 (26 Central Ave Courthouse): 16/17 checks + 4/4 walkability raycasts.
- `2026-12-13T17:49:11Z`: Completed Building #3B BIN 5151736 (54 Central Ave Garage): 16/17 checks + 2/2 walkability raycasts.
- `2026-12-13T17:50:42Z`: Completed Building #4 BIN 5000085 (130 Stuyvesant Place): 15/17 checks + 4/4 walkability raycasts.
- `2026-12-13T17:51:31Z`: Completed Building #4 BIN 5000085 (130 Stuyvesant Place): 15/17 checks + 4/4 walkability raycasts.
- `2026-12-13T17:53:07Z`: Completed Building #5 BIN 5000063 (10 Richmond Terrace Borough Hall): 15/17 checks + 5/5 walkability raycasts.
- `2026-12-13T17:54:02Z`: Completed Building #5 BIN 5000063 (10 Richmond Terrace Borough Hall): 15/17 checks + 5/5 walkability raycasts.
- Unified FiveM resource assembled under `resources/[atlas]/atlas_stgeorge/` (`56` stream files, `0.943 MB`, `55/55` RSC7 `rage-cli` OK), reversible V3.2 exclusions written to `fragments/atlas-stgeorge/replaced_v32_placeholders.json`, fragment registered (`conflicts=0`, `valid=True`), Ferry Terminal (`BIN 5141706`) untouched (`206.05 m` min clearance), and day/night ferry skyline views + `HANDOFF.md` generated. Live FiveM client playtest remains pending under single-PC rule.
