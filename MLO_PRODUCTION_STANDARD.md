# Project Atlas — FiveM MLO Production Standard (`MLO_PRODUCTION_STANDARD.md`)

**Authoritative Framework Module:** [mlo_framework.py](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/atlas_foundation/mlo_framework.py)  
**Pilot Verified Output:** `resources/[atlas]/atlas_pilot_stapleton/stream/atf_pilot_bin5108861.ytyp` + `_milo_.ymap` + `_mlo_col.ybn` (`7` rooms incl. `limbo`, `6` portals, `6` interior entities, `17/17` validator checks passed)

---

## 1. Mandatory Physical-Fit & Clearance Engineering Rules

**Rule #1 — Never Stretch an Exterior Shell to Fit an Interior:** Every MLO room layout MUST be computed inside `largest_inscribed_local_rect(local_footprint_poly, inset_m = exterior_wall + 0.10 m)` so 100% of interior walls, rooms, and portals fit strictly inside the surveyed NYC OTI exterior footprint.

**Rule #2 — Never Place an Exterior Doorway into a Solid Wall:** Exterior shell mesh cutout, exterior collision `.ybn` cutout, interior lobby wall cutout, and MLO **Portal 0 (`room_from=0 <-> room_to=1`)** MUST derive from the single `exterior_doorway_local` struct and pass the `validator.py` horizontal chest-height walk-through raycast (`0` blocking hits).

### Mandatory Dimensional Clearances (Enforced in `MloClearanceReport`)

| Architectural / Gameplay Parameter | Minimum Standard | Pilot Measured Value (`BIN 5108861`) | Rationale |
|---|---:|---:|---|
| Exterior masonry wall thickness | `>= 0.30 m` | `0.35 m` | Prevents z-fighting & exterior camera bleed |
| Interior partition thickness | `>= 0.14 m` | `0.16 m` | Prevents portal/room edge flicker |
| Floor-to-floor slab thickness | `>= 0.22 m` | `0.25 m` | Prevents footstep/lighting bleed between stories |
| Floor-to-floor height | `>= 2.85 m` | `3.05 m` | Matches NYC mid-rise floor heights + headroom |
| Clear ceiling height | `>= 2.55 m` | `2.80 m` | Prevents 3rd-person GTA camera ceiling clipping |
| Main lobby exterior doorway (`W × H`) | `>= 2.00 × 2.20 m` | `2.20 × 2.35 m` | Smooth multi-player entry + unobstructed Portal 0 |
| Interior apartment/corridor doors (`W × H`) | `>= 1.25 × 2.20 m` | `1.35 × 2.25 m` | Prevents ped shoulder snagging on door frames |
| Main corridor clear width | `>= 1.80 m` | `2.42 m` | Player capsule (`0.90 m`) + `0.95 m` camera orbit clearance |
| Staircase width / headroom | `>= 1.35 m / >= 2.25 m` | `1.50 m / 2.65 m` | Bidirectional ped traffic without clipping |
| Staircase collision slope | `<= 32.0°` smooth wedge | `28.0°` inclined plane | Rockstar-standard smooth walk/run collision (NEVER jagged step collision!) |
| Furniture walkway clearance | `>= 0.90 m` | `1.05 m` | Unobstructed RP navigation |

---

## 2. FiveM / RAGE MLO Technical Requirements & Hardening

1. **Zero Interior Culling / Camera Pop-Out Hardening (`mlo_framework.py`):**
   - Attach the interior shell entity (`index 0`) to **EVERY room** (`Room 0 limbo` + `Rooms 1..N`) in `MloRoomDefinition.attached_objects`.
   - Set `lod_distance = 450.0–500.0 m` on the `ArchetypeDefinitionMlo`, interior shell entity, and `ArchetypeEntityMloInstance`.
   - Keep `scale_xy = 1.0` and `scale_z = 1.0` strictly on all MLO instances (non-unit MLO scaling corrupts portals & collision!).
   - Prune ALL exterior `RoomID=0` collision polygons out of interior room cavities so 3rd-person cameras never snap back to exterior Room 0.
2. **Portal Topology & Directionality:**
   - Every doorway/opening connecting rooms (or exterior Room `0` ↔ interior Room `1`) MUST have an explicit 4-corner planar `MloPortalDefinition` with `room_from != room_to`, `0 <= room < num_rooms`, `audio_occlusion` configured, and bidirectional sightline verification.
3. **Functional Doors & Props:**
   - Interior props reference verified local GTA V archetypes (`v_ilev_fh_frontdoor`, `prop_bench_01a`, `v_res_tre_sofa_s`, `v_res_fh_coftablea`, `v_res_tt_bed`) attached to their owning room index in `attached_objects`.
   - Functional lockable doors export directly to Fifth Boro's `ox_doorlock` schema via `mlo_framework.export_ox_doorlock_snippet()`.
4. **Lighting & Timecycles:**
   - Room 0 (`limbo`) keeps empty timecycle `""`; interior residential rooms use neutral `int_cleanapt` (or `V_int_24` / civic equivalent for courthouses & schools) with balanced vertex daylight AO (`RGBA 215,215,215,255`) so rooms remain legible day and night without black crushing.
5. **Elevators & Multi-Floor Tracking:**
   - For 6–14 story NYCHA buildings, track **every floor explicitly** as `playable`, `partial`, or `shell` (e.g., pilot `BIN 5108861`: Floor 1 = `playable`, Floors 2–8 = `shell`). Never claim upper shell floors are complete walkable interiors. Where elevators are represented in tall residential/civic towers, provide lobby elevator doors with clearly marked non-destructive shaft bays or script-ready elevator teleport anchors for future worktrees.

---

## 3. Architectural Provenance & Privacy/Security Boundaries

Every MLO metadata file (`build_metadata.json`) MUST separate three provenance classes:
- **`verified_measured`:** Surveyed NYC OTI exterior footprint, ground/roof elevations, floor count, setback clearances, facade proportions.
- **`inferred`:** Structural masonry wall thickness, slab thickness, typical window mullion rhythm.
- **`fictionalized_playable`:**
  - *Residential apartments (NYCHA & private):* Anonymized, realistic modular apartment layouts (lobby, corridor, stairwell, 1BR/studio units) fitted inside the measured exterior shell.
  - *Civic courthouses & Curtis High School:* Believable fictional playable public layouts (lobbies, public corridors, hearing/courtrooms, library, auditorium, gym) inspired by public architectural character — **strictly NEVER reproducing sensitive security zones, real restricted judicial/detention circulation, or private school security layouts**.
