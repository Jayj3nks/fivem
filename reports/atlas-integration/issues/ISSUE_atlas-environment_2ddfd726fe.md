# Integration Rejection Notice — `atlas-environment` (`2ddfd726fe`)

- **Generated UTC:** `2026-12-13T17:48:36Z`
- **Candidate SHA:** `2ddfd726fe49a1fdf361d78d5eb3a8d8a516cd49`
- **Status:** `REJECTED_RETURN_TO_OWNER` (`1` blocking defect(s))

## Blocking Findings
1. **[MISSING_ENVIRONMENT_ANCHOR_DECL]** atlas-environment fragment must declare 'required_anchor_revisions' matching released building/seam anchors.

## Required Action for Worktree Owner
Fix the listed defects inside `atlas-environment`, re-run `pytest` + `validator.py` + `rage-cli`, commit locally on `atlas-environment`, and notify `atlas-integration` with the new candidate SHA.
