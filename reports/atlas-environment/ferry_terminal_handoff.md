# St. George Ferry Terminal, Floating Gangway & Upper-Deck Attachment Audit

- **Worktree Scope:** `atlas-environment` (shore-side pier, bulkhead apron, fender pilings, plaza continuity ONLY)
- **Unmodified Non-Owned Resources:** `si_mlo_st_george_terminal`, `si_ferry_gangways`, `si_ollis_ferry` (inspected read-only from compiled FiveM RSC7 binaries)

## Verified Binary Measurements
1. **Terminal Rotation Mismatch (`_milo_.ymap` vs `_exterior.ymap`):** `+53.00 deg` vs `-53.00 deg` (**`106.0 deg` opposition** under FiveM GTA entity quaternion convention).
2. **Floating Gangway Support Gap (`si_ferry_gangways`):** Gangway spans `20.0 m` at `Z = 5.55 m` (`col` `5.25..6.90 m`) from shore `(6911.95, 7827.66)` to vessel `(6929.84, 7841.14)` above DEM `-1.362991495156871`/`0.0 m` with zero shore abutment/bent beneath it. Build script `build_ferry_and_gangways_polymorph.py` also retains stale `z=3.50` (`5.80 m`, `+0.25 m` step mismatch).
3. **Upper-Deck & Vessel Attachment Mismatch (`si_ollis_ferry`):** Gangway ends `17.62 m` from `si_ollis_ferry_ext` bow saloon deck (`X >= 6938.26`, `3.15 m` from `si_ollis_ferry_ext_col` hull) at `Z = 5.55 m`, while Ollis Ferry upper passenger deck sits at `Z = 9.25 m` (`+3.70 m` above Terminal Boarding Hall `Z = 5.55 m` with no upper bridge/apron).

## Assigned Shore-Side Build (`atlas-environment` `atenv_`)
- Added non-overlapping shore-side bulkhead apron, reinforced concrete support bents under `X <= 6921.5`, timber/steel fender dolphins along the slip entrance (`1.75 m+` clear of `si_ollis_ferry`), and ADA shore bollards.
- Rendered diagnostic plan & elevation diagram: `renders/ferry_terminal_mismatch_overlay.png`.
