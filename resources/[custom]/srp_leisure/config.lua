-- Shared config for srp_leisure (Arcade Cabinets + Car Meets & Community Events).

SRPLeisureConfig = {
    arcadeCommand = 'arcade',
    eventsCommand = 'events',
    arcadeCoinFee = 25,
    maxActiveEvents = 5,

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
