-- Shared configuration for srp_onboarding.
-- All waypoint coordinates, item keys, and keybinds below were verified against the
-- SHA256-pinned staged Qbox P0 resources (.local/server-data/resources/) on 2026-12-06:
--   - qbx_cityhall/config/shared.lua
--   - qbx_npwd/config.json (toggleKey = "m", toggleCommand = "phone", PhoneAsItem = true)
--   - Renewed-Banking/config.lua
--   - qbx_garages/config/server.lua
--   - qbx_truckerjob/config/shared.lua
--   - qbx_garbagejob/config/shared.lua
--   - qbx_taxijob/config/client.lua

SRPOnboardingConfig = {
    -- Auto-ensure table on startup (non-destructive CREATE TABLE IF NOT EXISTS)
    autoEnsureSchema = true,

    -- Commands exposed to players
    guideCommand = 'guide',
    keysCommand = 'keys',

    -- Delay (ms) after character load before showing first-spawn welcome dialog
    firstSpawnDelayMs = 2500,

    -- Five guided beginner steps (ordered). Reward unlocks once all required steps are complete.
    steps = {
        {
            id = 'get_id',
            title = 'Visit City Services (City Hall)',
            description = 'You spawn with starter ID & driver\'s license — visit City Hall to explore city jobs and replacement licenses.',
            icon = 'id-card',
            required = true,
            verifyMode = 'coords',
            locations = {
                { label = 'City Services (City Hall)', coords = vec3(-265.0, -963.6, 31.2), radius = 35.0 },
            },
        },
        {
            id = 'open_phone',
            title = 'Set up your smartphone',
            description = 'Press M (or type /phone) with a phone in your inventory to view messages, mail, and garage apps.',
            icon = 'mobile-screen',
            required = true,
            verifyMode = 'acknowledge',
            locations = {},
        },
        {
            id = 'check_bank',
            title = 'Visit a Bank branch',
            description = 'Check your starting bank balance and learn how deposits and transfers work.',
            icon = 'building-columns',
            required = true,
            verifyMode = 'coords',
            locations = {
                { label = 'Fleeca Bank (Legion Square)', coords = vec3(149.46, -1042.09, 29.37), radius = 25.0 },
                { label = 'Fleeca Bank (Hawick)', coords = vec3(313.84, -280.58, 54.16), radius = 25.0 },
                { label = 'Pacific Standard Bank', coords = vec3(241.44, 227.19, 106.29), radius = 30.0 },
                { label = 'Fleeca Bank (Alta / Burton)', coords = vec3(-351.23, -51.28, 49.04), radius = 25.0 },
                { label = 'Blaine County Savings (Paleto)', coords = vec3(-112.22, 6471.01, 31.63), radius = 25.0 },
            },
        },
        {
            id = 'visit_garage',
            title = 'Locate a public garage',
            description = 'Find a public parking garage to retrieve, store, and manage your vehicles.',
            icon = 'square-parking',
            required = true,
            verifyMode = 'coords',
            locations = {
                { label = 'San Andreas Parking (Central)', coords = vec3(-330.67, -781.12, 33.96), radius = 35.0 },
                { label = 'Motel Parking (Alta)', coords = vec3(275.58, -344.74, 45.17), radius = 35.0 },
                { label = 'Spanish Ave Parking', coords = vec3(-1160.46, -741.04, 19.95), radius = 35.0 },
            },
        },
        {
            id = 'try_starter_job',
            title = 'Check out a starter job hub',
            description = 'Visit Trucking, Garbage Collection, or Taxi — solo friendly, or team up for co-op!',
            icon = 'briefcase',
            required = true,
            verifyMode = 'coords_or_job',
            jobs = { 'trucker', 'garbage', 'taxi' },
            locations = {
                { label = 'Truck Shed (Trucking)', coords = vec3(153.0, -3211.68, 5.91), radius = 45.0 },
                { label = 'Garbage Depot (Sanitation)', coords = vec3(-313.84, -1522.82, 27.56), radius = 45.0 },
                { label = 'Downtown Cab Co. (Taxi)', coords = vec3(909.5, -177.35, 74.22), radius = 40.0 },
            },
        },
    },

    -- Verified default keybind quick-reference displayed by /keys (matches live Qbox/ox/NPWD/Scully config)
    keybinds = {
        { key = 'TAB', action = 'Open personal inventory (ox_inventory)' },
        { key = 'K', action = 'Open trunk / glovebox / nearby secondary inventory (ox_inventory)' },
        { key = 'F6', action = 'Peek inventory hotbar (keys 1-5 equip slots directly)' },
        { key = 'LEFT ALT', action = 'Interact / Third-Eye target (ox_target)' },
        { key = 'M  (or /phone)', action = 'Open smartphone (NPWD — requires phone item)' },
        { key = 'F1 / Z', action = 'Open radial menu (qbx_radialmenu / ox_lib)' },
        { key = 'I', action = 'Open HUD customization menu (qbx_hud)' },
        { key = 'LEFT CTRL', action = 'Crouch / stance (scully_emotemenu)' },
        { key = 'F5  (or /em)', action = 'Open emote menu (X cancels emote)' },
        { key = 'GRAVE (`)', action = 'Cycle voice range: Whisper / Normal / Shout (pma-voice)' },
        { key = 'CAPS LOCK', action = 'Radio push-to-talk (mm_radio)' },
        { key = 'N', action = 'Proximity voice push-to-talk (FiveM Voice Chat settings)' },
        { key = 'G', action = 'Toggle vehicle engine (qbx_vehiclekeys, driver seat)' },
        { key = 'H', action = 'Search for keys (driver seat) / Hands up (on foot)' },
        { key = 'B', action = 'Toggle seatbelt (in vehicle) / Point finger (on foot)' },
        { key = 'L', action = 'Lock / unlock owned vehicle (qbx_vehiclekeys)' },
        { key = 'T', action = 'Chat: /guide /keys /pulse /craft /workbench /biz /freight /activities /explore /rentals /crew /skills /certs /venues /charts /league /arcade /sports /events /family /docket /boost /turfs /civic /endshift /ticket' },
    },
}
