-- Shared configuration for srp_venues: Food/Nightlife Hubs, DJ Booths, and Recording Studios.

SRPVenuesConfig = {
    directoryCommand = 'venues',
    chartsCommand = 'charts',
    streamerCommand = 'streamer',
    invoiceCommand = 'invoice',
    labelCommand = 'label',
    concertCommand = 'concert',
    musicExpansionFlag = 'musicIndustryExpansionEnabled',
    labelCreationFee = 5000,
    maxTicketPrice = 1000,
    maxConcertCapacity = 100,
    promoterConcertCapacity = 200,
    maxCollaboratorSplits = 5,

    -- Mutual-consent player-to-player business billing (/invoice)
    invoiceMaxAmount = 25000,
    invoiceMaxDistance = 14.0,
    invoiceExpireMs = 60000,
    societyJobs = {
        mechanic = true,
        cardealer = true,
        realestate = true,
        taxi = true,
        vineyard = true,
        hotdog = true,
        ambulance = true,
        fire = true,
        police = true,
        bcso = true,
        sasp = true,
        lawyer = true,
        judge = true,
        reporter = true,
    },

    -- Music studio fee & fan tip royalties (feature-gated by srp_config 'musicIndustry')
    studioSessionFee = 250,
    fanTipOptions = { 25, 100, 250 },
    genres = {
        { value = 'Hip-Hop', label = 'Hip-Hop / Rap' },
        { value = 'R&B', label = 'R&B / Soul' },
        { value = 'Electronic', label = 'Electronic / House' },
        { value = 'Pop', label = 'Pop' },
        { value = 'Rock', label = 'Rock / Alt' },
        { value = 'Latin', label = 'Latin / Reggaeton' },
    },

    -- DJ audio safety limits (strict https-only URLs, volume cap, venue radius cap)
    djMaxVolume = 0.65,
    djDefaultVolume = 0.35,

    venues = {
        {
            id = 'burgershot',
            label = 'Burger Shot (Vespucci)',
            kind = 'restaurant',
            coords = vec3(-1193.2, -894.5, 14.0),
            radius = 18.0,
            blip = { sprite = 106, color = 1, scale = 0.72 },
            menu = {
                { item = 'srp_gourmet_burger', label = 'Heartstopper Burger', price = 45, xp = 8 },
                { item = 'burger', label = 'Classic Burger', price = 25, xp = 5 },
                { item = 'water', label = 'Cold Water', price = 12, xp = 3 },
                { item = 'coffee', label = 'Iced Coffee', price = 18, xp = 4 },
            },
        },
        {
            id = 'beanmachine',
            label = 'Bean Machine Cafe (Legion)',
            kind = 'cafe',
            coords = vec3(121.4, -1038.2, 29.3),
            radius = 16.0,
            blip = { sprite = 59, color = 31, scale = 0.70 },
            menu = {
                { item = 'srp_espresso', label = 'Double Espresso', price = 30, xp = 6 },
                { item = 'coffee', label = 'House Coffee', price = 18, xp = 4 },
                { item = 'sandwich', label = 'Cafe Sandwich', price = 28, xp = 5 },
                { item = 'water', label = 'Sparkling Water', price = 12, xp = 3 },
            },
        },
        {
            id = 'tequilala',
            label = 'Tequi-la-la Music Club',
            kind = 'nightclub',
            coords = vec3(-562.2, 286.6, 82.2),
            radius = 28.0,
            blip = { sprite = 93, color = 27, scale = 0.74 },
            djBooth = { coords = vec3(-556.0, 285.2, 82.2), soundRange = 32.0 },
            menu = {
                { item = 'srp_cocktail', label = 'Signature Cocktail', price = 55, xp = 8 },
                { item = 'beer', label = 'Draft Beer', price = 22, xp = 4 },
                { item = 'whiskey', label = 'Top-Shelf Whiskey', price = 45, xp = 6 },
                { item = 'water', label = 'Bottled Water', price = 10, xp = 2 },
            },
        },
        {
            id = 'bahama',
            label = 'Bahama Mamas Nightclub',
            kind = 'nightclub',
            coords = vec3(-1388.4, -588.2, 30.2),
            radius = 30.0,
            blip = { sprite = 93, color = 8, scale = 0.74 },
            djBooth = { coords = vec3(-1381.8, -616.2, 31.5), soundRange = 36.0 },
            menu = {
                { item = 'srp_cocktail', label = 'Bahama Sunset Cocktail', price = 60, xp = 8 },
                { item = 'wine', label = 'Glass of Wine', price = 40, xp = 5 },
                { item = 'beer', label = 'Cold Beer', price = 22, xp = 4 },
                { item = 'water', label = 'Club Water', price = 10, xp = 2 },
            },
        },
        {
            id = 'legion_stage',
            label = 'Legion Square Amphitheater (Open DJ)',
            kind = 'stage',
            coords = vec3(195.8, -934.0, 30.7),
            radius = 35.0,
            blip = { sprite = 136, color = 5, scale = 0.72 },
            djBooth = { coords = vec3(195.8, -934.0, 30.7), soundRange = 40.0 },
            menu = {},
        },
    },

    studios = {
        {
            id = 'record_a',
            label = 'Record A Studios (Rockford)',
            coords = vec3(-835.4, -231.5, 37.2),
            radius = 22.0,
            blip = { sprite = 614, color = 50, scale = 0.78 },
        },
    },
}
