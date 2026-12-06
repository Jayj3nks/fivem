-- Shared configuration for srp_onboarding.
-- NOTE: Verify exact waypoint vectors against deployed Qbox resource configs
-- (qbx_cityhall, Renewed-Banking, qbx_garages, qbx_truckerjob, qbx_garbagejob, qbx_taxijob)
-- during the Phase 1 in-game smoke test.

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
            title = 'Pick up your ID at City Hall',
            description = 'Visit City Hall to request your citizen ID card and driver\'s license.',
            icon = 'id-card',
            required = true,
            verifyMode = 'coords_or_item',
            items = { 'id_card', 'driver_license' },
            locations = {
                { label = 'City Hall', coords = vec3(-544.9, -204.4, 38.2), radius = 35.0 },
            },
        },
        {
            id = 'open_phone',
            title = 'Set up your smartphone',
            description = 'Press your phone key (default F1) to check messages, mail, and garage apps.',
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
                { label = 'Fleeca Bank (Legion)', coords = vec3(149.9, -1040.5, 29.4), radius = 25.0 },
                { label = 'Pacific Standard Bank', coords = vec3(241.7, 225.2, 106.3), radius = 30.0 },
                { label = 'Maze Bank (Alta)', coords = vec3(-351.2, -49.7, 49.0), radius = 25.0 },
                { label = 'Fleeca (Paleto)', coords = vec3(-112.2, 6469.3, 31.6), radius = 25.0 },
            },
        },
        {
            id = 'visit_garage',
            title = 'Locate a public garage',
            description = 'Find a public garage to retrieve, store, and manage your vehicles.',
            icon = 'square-parking',
            required = true,
            verifyMode = 'coords',
            locations = {
                { label = 'Legion Square Garage', coords = vec3(215.9, -810.1, 30.7), radius = 35.0 },
                { label = 'Alta Street Garage', coords = vec3(273.7, -343.8, 44.9), radius = 35.0 },
                { label = 'Paleto Bay Garage', coords = vec3(105.4, 6613.6, 32.4), radius = 35.0 },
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
                { label = 'Trucking Depot', coords = vec3(153.2, -3211.7, 5.9), radius = 45.0 },
                { label = 'Sanitation / Garbage Depot', coords = vec3(-322.2, -1545.8, 31.0), radius = 45.0 },
                { label = 'Downtown Cab Co. (Taxi)', coords = vec3(903.4, -170.5, 74.1), radius = 40.0 },
            },
        },
    },

    -- Default keybind quick-reference displayed by /keys (matches standard Qbox/ox/NPWD defaults)
    keybinds = {
        { key = 'TAB', action = 'Open inventory (ox_inventory)' },
        { key = 'LEFT ALT', action = 'Interact / Third-Eye target (ox_target)' },
        { key = 'F1', action = 'Open smartphone (NPWD) / Radial menu (check Settings -> Key Bindings)' },
        { key = 'GRAVE (`)', action = 'Cycle voice range: Whisper / Normal / Shout (pma-voice)' },
        { key = 'N', action = 'Push-to-talk (check FiveM Voice Chat settings)' },
        { key = 'B', action = 'Toggle seatbelt / point (qbx_seatbelt)' },
        { key = 'L', action = 'Lock / unlock owned vehicle (qbx_vehiclekeys)' },
        { key = 'T', action = 'Open chat box (/guide, /keys)' },
    },
}
