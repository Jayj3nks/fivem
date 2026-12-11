# Staging Playtest Bug & Polish Report Template

Copy and fill out one block per bug, UX annoyance, or balance/fun note while testing [staging-playtest-walkthrough.md](file:///c:/Users/Shadow/Desktop/fivem/docs/staging-playtest-walkthrough.md). Paste filled entries straight into chat and I'll fix them in priority order (broken interactions → confusing objectives → pacing/travel/animations → polish).

---

## Single-Issue Report (Copy & Paste)

```markdown
### [B-01] Short title (e.g., "Metal detector beep stayed stuck after pressing X")
- **Staging Mode:** `enabled` | `disabled` | `racing-cw`
- **Severity:** `Blocker` (crash / stuck / duped or lost money) | `Major` (feature broken or unreadable) | `Minor` (glitch / typo / cooldown) | `Polish / Fun` (works, feels clunky or repetitive)
- **Category:** `Interaction` | `Objective Clarity` | `Travel / Pacing` | `Animation / Prop / SFX` | `Menu / UI` | `Controls / Keybind` | `Money / Inventory / DB` | `Performance (resmon)` | `Racing A/B`
- **Walkthrough Stop ID & Coords:** e.g., `L2-03` (`-1355.4, -1580.2, 4.2`)
- **Players Present:** `1P solo` | `2P+ co-op` (note roles/jobs/gangs)
- **What I Did (Steps to Reproduce):**
  1. 
  2. 
  3. 
- **What I Expected:**
- **What Actually Happened:**
- **Reproducible?** `Always` | `Sometimes` | `Once`
- **Client `F8` / Server Console Error (if any):** (check `.local/staging/logs/fxserver.log` — remove any personal identifiers)
- **`resmon 1` Reading (if lag/stutter):** resource name + `ms` idle / active
- **Screenshot / Video (optional):** attach or describe
```

---

## Quick Session Scorecard (End of Playtest)

```markdown
## Staging Session Summary — YYYY-MM-DD
- **Branch / Commit:** `expansion/ultimate-city-v1`
- **Modes Tested:** [ ] `enabled`  [ ] `disabled`  [ ] `racing-cw`
- **Players:** 1P / 2P+
- **Baseline Regressions (`T01–T30` spot-check):** None | List IDs:
- **Loop Scores (1 = frustrating/boring, 5 = genuinely fun, would replay):**
  - Loop 1 — Downtown / City Pulse / Calendar / Civic / Gov: `_ / 5`
  - Loop 2 — West Coast / Fishing / Detecting / Sports / Pier Sprint: `_ / 5`
  - Loop 3 — Vinewood / Customs / Studio / Labels / Concerts / Pool: `_ / 5`
  - Loop 4 — Grapeseed → City Supply Chain / Freight / Co-op: `_ / 5`
  - Loop 5 — Docks / Salvage / Boosting / Underworld Contracts / Turfs: `_ / 5`
- **Top 3 Things That Felt Great:**
  1. 
  2. 
  3. 
- **Top 3 Things That Felt Clunky, Confusing, or Repetitive:**
  1. 
  2. 
  3. 
- **Racing A/B Verdict (Owner Decision G1):**
  - [ ] Keep current `qbx_lapraces` + `qbx_streetraces` + `srp_motorsports`
  - [ ] Replace `qbx_lapraces` + `qbx_streetraces` with `cw-racingapp` (`v6.2.11`) + `cw-performance` (`v3.0`) (crypto OFF, bank payouts)
  - [ ] Needs more testing (notes):
- **Ready for Next Step?** `Fix bugs listed above` | `Re-test 2P on staging` | `Discuss production promotion waves`
```
