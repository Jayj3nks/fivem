-- SPDX-License-Identifier: GPL-3.0-or-later
-- Shared configuration for srp_exploration (Workstream E).
-- Complements qbx_diving & qbx_divegear; reuses verified ox_inventory items only.

SRPExplorationConfig = {
    featureFlag = 'explorationEnabled',
    command = 'explore',
    detectCommand = 'detect',
    rotationSeconds = 1800,
    actionCooldownMs = 8000,
    minSweepDurationMs = 3000,
    tokenTtlMs = 45000,
    maxTravelSpeedMps = 120.0, -- Anti-teleport velocity ceiling between consecutive reward claims
    certBonusMult = 1.20,      -- Applied when holding srp_civic_rep 'dive_salvage' cert

    salvageSites = {
        { id = 'wreck_paleto', label = 'Paleto Cove Cargo Wreck', coords = vec3(-2840.2, 2410.5, -18.0), radius = 45.0, deep = true },
        { id = 'wreck_chumash', label = 'Chumash Reef Trawler', coords = vec3(-3420.4, 965.2, -14.0), radius = 45.0, deep = false },
        { id = 'wreck_elysian', label = 'Elysian Breakwater Barge', coords = vec3(88.5, -2850.6, -9.5), radius = 45.0, deep = false },
        { id = 'wreck_humane', label = 'San Chianski Trench Hull', coords = vec3(3880.1, 3045.8, -22.0), radius = 48.0, deep = true },
    },

    detectZones = {
        { id = 'beach_vespucci', label = 'Vespucci South Shoreline', coords = vec3(-1355.4, -1580.2, 4.2), radius = 85.0 },
        { id = 'beach_delperro', label = 'Del Perro North Cove', coords = vec3(-1912.6, -860.4, 5.1), radius = 80.0 },
        { id = 'beach_alamo', label = 'Alamo Sea Mineral Flats', coords = vec3(1532.8, 3895.2, 31.8), radius = 90.0 },
        { id = 'beach_paleto', label = 'Procopio Promenade Beach', coords = vec3(-315.4, 6618.2, 4.0), radius = 85.0 },
    },

    salvageLoot = {
        { item = 'copper', label = 'Copper', weight = 32, min = 2, max = 4 },
        { item = 'steel', label = 'Steel', weight = 28, min = 2, max = 4 },
        { item = 'aluminum', label = 'Aluminum', weight = 20, min = 2, max = 3 },
        { item = 'goldchain', label = 'Salvaged Gold Chain', weight = 12, min = 1, max = 1 },
        { item = 'goldbar', label = 'Corroded Bullion Bar', weight = 8, min = 1, max = 1, rare = true },
    },

    detectLoot = {
        { item = 'metalscrap', label = 'Metal Scrap', weight = 36, min = 2, max = 4 },
        { item = 'iron', label = 'Iron', weight = 28, min = 2, max = 3 },
        { item = 'copper', label = 'Copper', weight = 18, min = 1, max = 3 },
        { item = 'diamond_ring', label = 'Lost Diamond Ring', weight = 10, min = 1, max = 1 },
        { item = 'rolex', label = 'Vintage Diver Watch', weight = 8, min = 1, max = 1, rare = true },
    },

    trails = {
        {
            id = 'smuggler_compass',
            label = 'The Smuggler\'s Compass',
            rewardBank = 1150,
            relicId = 'relic_brass_sextant',
            stages = {
                { clue = 'Seek the weathered lifeguard tower overlook at Del Perro Pier.', coords = vec3(-1664.2, -1126.5, 13.0), radius = 28.0 },
                { clue = 'Follow the ridge line beneath the Galileo Observatory dome.', coords = vec3(-425.2, 1122.4, 325.9), radius = 28.0 },
                { clue = 'Uncover the cache behind Paleto Bay Town Square church.', coords = vec3(-244.6, 6235.4, 31.5), radius = 28.0 },
            },
        },
        {
            id = 'railway_manifest',
            label = 'Lost Railway Manifest',
            rewardBank = 1050,
            relicId = 'relic_gold_pocketwatch',
            stages = {
                { clue = 'Inspect the shipping stairs near Alta Construction Plaza.', coords = vec3(-165.4, -1068.2, 30.1), radius = 28.0 },
                { clue = 'Survey the overlook at Davis Quartz Quarry north edge.', coords = vec3(2953.5, 2791.2, 40.8), radius = 32.0 },
                { clue = 'Check the dockside planks at Alamo Sea north landing.', coords = vec3(1306.8, 4227.6, 33.9), radius = 28.0 },
            },
        },
    },

    relics = {
        relic_brass_sextant = { label = '1898 Brass Sextant', category = 'maritime', bonusBank = 450 },
        relic_gold_pocketwatch = { label = 'Pacific Union Pocketwatch', category = 'frontier', bonusBank = 450 },
        relic_spanish_doubloon = { label = 'Tarnished Coast Doubloon', category = 'maritime', bonusBank = 500 },
        relic_obsidian_arrowhead = { label = 'Chiliad Obsidian Point', category = 'wilderness', bonusBank = 400 },
        relic_silver_signet = { label = 'Vinewood Silver Signet', category = 'shoreline', bonusBank = 425 },
    },
}
