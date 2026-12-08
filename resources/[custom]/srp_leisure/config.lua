-- Shared config for srp_leisure (Arcade Cabinets + Car Meets & Community Events).

SRPLeisureConfig = {
    arcadeCommand = 'arcade',
    eventsCommand = 'events',
    seasonalCommand = 'seasonal',
    seasonAdminCommand = 'season',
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
        snake = { label = 'Neon Snake', maxScore = 5000 },
        reflex = { label = 'Reflex Target', maxScore = 400 },
        memory = { label = 'Memory Flash', maxScore = 2500 },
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
}
