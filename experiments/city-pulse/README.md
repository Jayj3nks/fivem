# City Pulse experiment (v0.1.0)
Read-only activity discovery, not a new economy or mission system.
Source: December 10 playtest guide. Files are intentionally outside resources/[custom] so a wildcard ensure won't start the experiment. No installation or deployment is automatic.

## Staging only
1. Confirm the branch's docs/ultimate-city-experience.md and review all Lua.
2. In a separate dev server, copy the srp_citypulse folder into resources/[custom]/. Confirm /citypulse is not already registered. Start after ox_lib and the existing custom resources.
3. In the private dev configuration set srp_flag_cityPulse 1 (server-side convar), then ensure srp_citypulse. ConVar is read on resource start. Default is disabled; no DB migration or asset download.
4. In the game run /citypulse, select a recommendation, and confirm the existing command opens correctly and no input focus is stuck.
5. Test solo, two clients, missing resources, disabled flag, repeated rapid requests, disconnect, resource restart, and current menu cleanup. Check resmon and server console. Verify no money/items are changed by opening the board. Connection count is server connections, not verified available characters. Menus opened by the existing commands may have their own normal charges or requirements.
6. Roll back by stopping srp_citypulse and removing its dev ensure/copy; don't alter existing resources. Never copy this into production before acceptance.

Catalog unit test: from repo root run lua experiments/city-pulse/test_catalog.lua (Lua 5.3+). This verifies pure selection logic, not FiveM runtime APIs or actual player experience.
