# Project Atlas `atlas-richmond` — Isolated Pilot Comparison (`RT B01` vs `CL B01`)

**Generated UTC:** `2026-12-13T18:25:27Z` | **All Offline Gates Passed:** `True`
**Visual Comparison Board:** [pilot_comparison_rt_cl.png](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-richmond/reports/atlas-richmond/pilot_comparison_rt_cl.png)

## Side-by-Side Architectural Feature Verification (Measured Before Scaling)

| Feature | Richmond Terrace Pilot (`BIN 5113004` / 456 Richmond Terr) | Cassidy-Lafayette Pilot (`BIN 5001763` / 145 Cassidy Pl) |
|---|---|---|
| Era & Architect | 1963–1964, LaPierre Litchfield & Partners (`rt_tower`) | 1971-09-30, Federal Turnkey Elderly Housing (`cl_slab`) |
| Massing / Footprint | Z-stepped central-projection 8-story rectangular slab (`21`-pt OTI) | 69-pt serrated recessed-loggia 6-story slab (`cl_slab`) |
| Brick Color & Returns | Two-tone: dark red-brown plinth (`0..2.95m`), pale buff broad walls, warm medium brown short end walls + `1.85m` corner returns | Uniform warm russet-brown brick across walls & raised vertical party-wall brick fins (`+0.72m` above parapet) |
| Floor Bands / Balconies | **No** inter-floor concrete belt courses; crisp horizontal window sills | Exposed concrete slab noses + recessed screened balcony panels (`atrm_cl_screen`) inside serrated notches |
| Window Spacing & Type | Paired double-hung NYCHA windows (`atrm_win_paired`, `~3.25m` bay) on broad wings + downhill basement windows | Single elderly apartment sashes (`atrm_win_single`, `~2.95m` bay) + stone sills |
| Roof Equipment | Gravel roof (`atrm_roof_rt`), aluminum parapet coping + safety rail, `1` centered LoD2 bulkhead (`+4.82m`) | White EPDM roof (`atrm_roof_cl`), raised party-wall fins, `3` LoD2 rooftop penthouses (`+2.9..+4.8m`) |
| Fire Escapes & Entries | Cantilevered aluminum lobby canopy (`456` marquee) + glazed vestibule | Interior corridors/stairs + exterior black steel fire escape stacks (`atrm_fire_escape`) |
| Terrain Slope & Plinth | Corner Z `8.63..11.25m`, datum `9.40m`, ent `9.23m` (`-0.17m`), plinth `-2.02m` | Corner Z `17.06..18.41m`, datum `18.00m`, ent `18.10m` (`+0.10m`), plinth `-2.19m` |
| Verified MLO Layout | `rt_standard`: Lobby + Corridor + Stairwell + Apt 1A (Living/Bed) + Apt 1B Studio (`240px` corridors, `28°` stair) | `cl_slab`: Wide Accessible Senior Lobby/Corridor (`2.25m`) + Stairwell + Senior Apt 1A/1B |

## Isolated Pilot Test Results (`OFFLINE_CHECKED`, `RUNTIME_PASSED: PENDING`)

- **`5113004` (456 RICHMOND TERRACE)**: RSC7 OK=`True` (`11` files), Ext Tris=`1807/251/195`, Int Tris=`312`, Doorways Clear=`True`, Rooms Solid Floor=`True`, Missing Textures=`0`, Rage 3D Render=`True`, Plot=`True`
- **`5001763` (145 CASSIDY PLACE)**: RSC7 OK=`True` (`11` files), Ext Tris=`1881/465/361`, Int Tris=`312`, Doorways Clear=`True`, Rooms Solid Floor=`True`, Missing Textures=`0`, Rage 3D Render=`True`, Plot=`True`