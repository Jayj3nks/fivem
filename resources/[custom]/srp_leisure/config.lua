-- Shared config for srp_leisure (Arcade Cabinets + Car Meets & Community Events).

SRPLeisureConfig = {
    arcadeCommand = 'arcade',
    eventsCommand = 'events',
    seasonalCommand = 'seasonal',
    seasonAdminCommand = 'season',
    calendarCommand = 'calendar',
    scheduledEventsFlag = 'scheduledEventsEnabled',
    maxScheduledEvents = 25,
    arcadeCoinFee = 25,
    maxActiveEvents = 5,

    -- Optional Seasonal Event Pack (toggled via admin /season <none|winter|summer|halloween|holiday>)
    seasonalRewardPerSpot = 250,
    seasonalCompletionBonus = 750,
    seasons = {
        none      = { label = 'Standard (Dynamic)', weather = 'CLEAR',      hasSnow = false, wind = 0.1 },
        winter    = { label = 'Winter Wonderland',  weather = 'XMAS',       hasSnow = true,  wind = 0.4 },
        summer    = { label = 'Summer Heatwave',    weather = 'EXTRASUNNY', hasSnow = false, wind = 0.05 },
        halloween = { label = 'Spooky Fog Night',   weather = 'FOGGY',      hasSnow = false, wind = 0.3 },
        holiday   = { label = 'Holiday Snowfall',   weather = 'SNOWLIGHT',  hasSnow = true,  wind = 0.25 },
    },
    scavengerSpots = {
        { id = 'legion_fountain', label = 'Legion Square Plaza',     coords = vec3(198.4, -935.2, 30.7) },
        { id = 'pier_wheel',      label = 'Del Perro Pier Overlook', coords = vec3(-1664.2, -1126.5, 13.0) },
        { id = 'vinewood_sign',   label = 'Vinewood Sign Ridge',     coords = vec3(722.5, 1196.4, 326.0) },
        { id = 'observatory',     label = 'Galileo Observatory',     coords = vec3(-425.2, 1122.4, 325.9) },
        { id = 'paleto_church',   label = 'Paleto Bay Town Square',  coords = vec3(-244.6, 6235.4, 31.5) },
    },

    games = {
        snake = { label = 'Neon Snake', maxScore = 5000, minDurationMs = 3000, maxScorePerSec = 120 },
        reflex = { label = 'Reflex Target', maxScore = 400, minDurationMs = 2500, maxScorePerSec = 25 },
        memory = { label = 'Memory Flash', maxScore = 2500, minDurationMs = 3000, maxScorePerSec = 85 },
    },

    arcadeLocations = {
        { id = 'legion_arcade', label = 'Legion Square Arcade Lounge', coords = vec3(204.2, -918.5, 30.7), radius = 16.0 },
        { id = 'pier_arcade', label = 'Del Perro Pier Arcade', coords = vec3(-1655.6, -1066.3, 12.2), radius = 18.0 },
        { id = 'paleto_arcade', label = 'Pixel Pete\'s Arcade (Paleto)', coords = vec3(-106.5, 6416.2, 31.6), radius = 18.0 },
    },

    eventCategories = {
        { value = 'carmeet', label = 'Car Meet / Cruise', sprite = 523, color = 5 },
        { value = 'concert', label = 'Live Concert / DJ Night', sprite = 136, color = 27 },
        { value = 'race', label = 'Community Race', sprite = 315, color = 1 },
        { value = 'social', label = 'Social Hangout / Market', sprite = 304, color = 2 },
    },

    -- Unified scheduled calendar categories (Workstream K, gated by scheduledEventsEnabled)
    scheduledCategories = {
        { value = 'carmeet', label = 'Car Meet', sprite = 523, color = 5, adminOnly = false },
        { value = 'motorsport', label = 'Motorsport Championship', sprite = 315, color = 1, adminOnly = true },
        { value = 'city_cup', label = 'City Cup (3-Stage)', sprite = 315, color = 46, adminOnly = true },
        { value = 'concert', label = 'Music Showcase', sprite = 136, color = 27, adminOnly = false },
        { value = 'festival', label = 'Community Festival', sprite = 304, color = 2, adminOnly = true },
        { value = 'treasure', label = 'Treasure Hunt', sprite = 587, color = 46, adminOnly = true },
        { value = 'tournament', label = 'Sports Tournament', sprite = 106, color = 3, adminOnly = false },
        { value = 'business_expo', label = 'Business Exhibition', sprite = 478, color = 25, adminOnly = false },
        { value = 'disaster_drill', label = 'Rescue / Weather Drill (Safe)', sprite = 161, color = 47, adminOnly = true },
    },

    -- Reusable 3-stage City Cup championship schedule template
    cityCupTemplate = {
        title = 'Los Santos City Cup',
        description = '3-stage community showcase: Street Sprint, Pier Circuit, and Vinewood Hillclimb.',
        stages = {
            { stage = 1, label = 'Stage 1: Legion Street Sprint', coords = { x = 198.4, y = -935.2, z = 30.7 } },
            { stage = 2, label = 'Stage 2: Del Perro Pier Circuit', coords = { x = -1655.6, y = -1066.3, z = 12.2 } },
            { stage = 3, label = 'Stage 3: Galileo Hillclimb Finale', coords = { x = -425.2, y = 1122.4, z = 325.9 } },
        },
    },

    -- Temporary, reversible weather presets for optional rescue/disaster drills (no permanent RP disruption)
    drillWeatherPresets = {
        storm_rescue = { label = 'Coastal Storm Drill', weather = 'THUNDER', hasSnow = false, wind = 0.85, isRain = true },
        coastal_fog = { label = 'Harbor Dense Fog Drill', weather = 'FOGGY', hasSnow = false, wind = 0.35, isRain = false },
        heat_advisory = { label = 'Inland Heat Advisory Drill', weather = 'EXTRASUNNY', hasSnow = false, wind = 0.25, isRain = false },
    },
}
