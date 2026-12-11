-- Shared config for srp_activities: Fishing, Mining, Farming, Hunting, Construction.
-- All cooldowns, distances, loot rolls, and sale payouts execute authoritatively on the server.

SRPActivitiesConfig = {
    menuCommand = 'activities',
    minCooldownSeconds = 5, -- Server anti-macro guard between gathers
    expansionFlag = 'civilianExpansionEnabled',

    -- Skill-level equipment specialization tiers (active only when civilianExpansionEnabled = true)
    equipmentMilestones = {
        { minLevel = 3, tier = 'Apprentice Rig', rareMult = 1.10 },
        { minLevel = 6, tier = 'Journeyman Kit', rareMult = 1.22 },
        { minLevel = 9, tier = 'Master Specialist', rareMult = 1.35 },
    },

    -- Rotating daily/weekly civilian career challenges (active only when civilianExpansionEnabled = true)
    challenges = {
        { id = 'daily_harvest', period = 'daily', kind = 'gather', activity = 'farming', skill = 'farming', label = 'Daily Harvest Run', description = 'Complete 5 farming gathers.', target = 5, rewardBank = 450, rewardXp = 40 },
        { id = 'daily_fish', period = 'daily', kind = 'gather', activity = 'fishing', skill = 'fishing', label = 'Daily Angler Quota', description = 'Complete 5 fishing catches.', target = 5, rewardBank = 550, rewardXp = 45 },
        { id = 'daily_mine', period = 'daily', kind = 'gather', activity = 'mining', skill = 'mining', label = 'Daily Quarry Shift', description = 'Complete 5 quarry mining gathers.', target = 5, rewardBank = 600, rewardXp = 45 },
        { id = 'daily_build', period = 'daily', kind = 'gather', activity = 'construction', skill = 'construction', label = 'Daily Builder Quota', description = 'Complete 5 construction assemblies.', target = 5, rewardBank = 500, rewardXp = 40 },
        { id = 'daily_hunt', period = 'daily', kind = 'gather', activity = 'hunting', skill = 'hunting', label = 'Daily Tracker Contract', description = 'Complete 4 hunting gathers.', target = 4, rewardBank = 650, rewardXp = 50 },
        { id = 'weekly_market_haul', period = 'weekly', kind = 'sell', activity = 'any', skill = 'farming', label = 'Weekly Market Supplier', description = 'Sell 30 gathered items across any outdoor buyer.', target = 30, rewardBank = 2400, rewardXp = 120 },
        { id = 'weekly_coop_crew', period = 'weekly', kind = 'coop_sell', activity = 'any', skill = 'construction', label = 'Weekly Co-op Crew Haul', description = 'Sell 12 gathered items while working with an active /crew.', target = 12, rewardBank = 2800, rewardXp = 150, coopOnly = true },
    },

    tools = {
        srp_fishingrod = { label = 'Fishing Rod', price = 350, icon = 'fish' },
        srp_pickaxe = { label = 'Mining Pickaxe', price = 450, icon = 'hammer' },
        srp_huntingknife = { label = 'Skinning Knife', price = 400, icon = 'utensils' },
    },

    activities = {
        fishing = {
            label = 'Fishing',
            skill = 'fishing',
            command = 'fish',
            icon = 'fish',
            requiredTool = 'srp_fishingrod',
            actionLabel = 'Casting line...',
            durationMs = 4500,
            cooldownSec = 6,
            xpPerGather = 18,
            scenario = 'WORLD_HUMAN_STAND_FISHING',
            skillCheck = { 'easy', 'easy' },
            blip = { sprite = 68, color = 3, scale = 0.72 },
            zones = {
                { label = 'Del Perro Pier Fishing', coords = vec3(-1850.5, -1248.5, 8.6), radius = 38.0 },
                { label = 'Alamo Sea Dock Fishing', coords = vec3(1306.8, 4227.6, 33.9), radius = 40.0 },
                { label = 'Paleto Cove Fishing', coords = vec3(-1605.0, 5258.4, 2.0), radius = 42.0 },
            },
            buyer = {
                label = 'La Spada Fish Market',
                coords = vec3(-1038.4, -1397.1, 5.5),
                radius = 12.0,
                blip = { sprite = 356, color = 3, scale = 0.70 },
            },
            loot = {
                { item = 'srp_bass', label = 'Largemouth Bass', weight = 42, min = 1, max = 2, price = 65 },
                { item = 'srp_trout', label = 'Rainbow Trout', weight = 32, min = 1, max = 2, price = 80 },
                { item = 'srp_salmon', label = 'Pacific Salmon', weight = 20, min = 1, max = 1, price = 135 },
                { item = 'srp_golden_carp', label = 'Golden Carp', weight = 6, min = 1, max = 1, price = 360, rare = true },
            },
        },

        mining = {
            label = 'Mining',
            skill = 'mining',
            command = 'mine',
            icon = 'gem',
            requiredTool = 'srp_pickaxe',
            actionLabel = 'Breaking quarry rock...',
            durationMs = 5200,
            cooldownSec = 7,
            xpPerGather = 20,
            scenario = 'WORLD_HUMAN_CONST_DRILL',
            skillCheck = { 'easy', 'medium' },
            blip = { sprite = 618, color = 46, scale = 0.72 },
            zones = {
                { label = 'Davis Quartz Quarry (North)', coords = vec3(2953.5, 2791.2, 40.8), radius = 50.0 },
                { label = 'Davis Quartz Quarry (Pit)', coords = vec3(2925.4, 2655.8, 43.1), radius = 50.0 },
            },
            buyer = {
                label = 'Quarry Ore Buyer',
                coords = vec3(2669.2, 2761.5, 37.9),
                radius = 12.0,
                blip = { sprite = 478, color = 46, scale = 0.70 },
            },
            loot = {
                { item = 'srp_stone', label = 'Raw Stone', weight = 38, min = 1, max = 3, price = 40 },
                { item = 'srp_copper_ore', label = 'Copper Ore', weight = 28, min = 1, max = 2, price = 75 },
                { item = 'srp_iron_ore', label = 'Iron Ore', weight = 20, min = 1, max = 2, price = 95 },
                { item = 'srp_silver_ore', label = 'Silver Ore', weight = 10, min = 1, max = 1, price = 175 },
                { item = 'srp_uncut_diamond', label = 'Uncut Diamond', weight = 4, min = 1, max = 1, price = 480, rare = true },
            },
        },

        farming = {
            label = 'Farming',
            skill = 'farming',
            command = 'harvest',
            icon = 'wheat-awn',
            requiredTool = nil, -- Zero startup cost so brand-new players can start immediately!
            actionLabel = 'Harvesting crops...',
            durationMs = 4000,
            cooldownSec = 5,
            xpPerGather = 15,
            scenario = 'WORLD_HUMAN_GARDENER_PLANT',
            skillCheck = { 'easy' },
            blip = { sprite = 85, color = 2, scale = 0.72 },
            zones = {
                { label = 'Grapeseed Crop Field (West)', coords = vec3(2041.2, 4915.4, 41.0), radius = 55.0 },
                { label = 'Grapeseed Crop Field (East)', coords = vec3(2505.8, 4815.1, 34.7), radius = 55.0 },
            },
            buyer = {
                label = 'Grapeseed Farmers Market',
                coords = vec3(1792.2, 4594.0, 37.7),
                radius = 14.0,
                blip = { sprite = 52, color = 2, scale = 0.70 },
            },
            loot = {
                { item = 'srp_wheat', label = 'Wheat Bundle', weight = 40, min = 1, max = 3, price = 38 },
                { item = 'srp_tomato', label = 'Heirloom Tomatoes', weight = 30, min = 1, max = 2, price = 55 },
                { item = 'srp_corn', label = 'Sweet Corn', weight = 22, min = 1, max = 2, price = 65 },
                { item = 'srp_pumpkin', label = 'Prize Pumpkin', weight = 8, min = 1, max = 1, price = 155, rare = true },
            },
        },

        hunting = {
            label = 'Hunting',
            skill = 'hunting',
            command = 'hunt',
            icon = 'paw',
            requiredTool = 'srp_huntingknife',
            actionLabel = 'Tracking & field-dressing game...',
            durationMs = 5500,
            cooldownSec = 8,
            xpPerGather = 22,
            scenario = 'CODE_HUMAN_MEDIC_KNEEL',
            skillCheck = { 'easy', 'medium' },
            blip = { sprite = 141, color = 17, scale = 0.72 },
            zones = {
                { label = 'Paleto Forest Hunting Ground', coords = vec3(-769.2, 5595.6, 33.5), radius = 90.0 },
                { label = 'Mount Chiliad Trail Ground', coords = vec3(-1115.6, 4920.3, 218.6), radius = 85.0 },
            },
            buyer = {
                label = 'Paleto Bay Butcher',
                coords = vec3(-70.1, 6248.8, 31.1),
                radius = 14.0,
                blip = { sprite = 141, color = 1, scale = 0.70 },
            },
            loot = {
                { item = 'srp_venison', label = 'Raw Venison', weight = 45, min = 1, max = 2, price = 85 },
                { item = 'srp_pelt', label = 'Quality Pelt', weight = 35, min = 1, max = 1, price = 145 },
                { item = 'srp_prime_meat', label = 'Prime Cut Meat', weight = 20, min = 1, max = 1, price = 210, rare = true },
            },
        },

        construction = {
            label = 'Construction',
            skill = 'construction',
            command = 'build',
            icon = 'helmet-safety',
            requiredTool = nil, -- Zero startup cost — great starter shift solo or with a /crew!
            actionLabel = 'Assembling site materials...',
            durationMs = 4600,
            cooldownSec = 6,
            xpPerGather = 17,
            scenario = 'WORLD_HUMAN_HAMMERING',
            skillCheck = { 'easy', 'easy' },
            blip = { sprite = 566, color = 47, scale = 0.72 },
            zones = {
                { label = 'Alta Construction Site', coords = vec3(-165.4, -1068.2, 30.1), radius = 52.0 },
                { label = 'Little Seoul Build Site', coords = vec3(-506.2, -982.5, 23.6), radius = 48.0 },
            },
            buyer = {
                label = 'Alta Site Foreman Desk',
                coords = vec3(-148.5, -1028.1, 27.3),
                radius = 14.0,
                blip = { sprite = 478, color = 47, scale = 0.70 },
            },
            loot = {
                { item = 'srp_concrete_bag', label = 'Mixed Concrete Pack', weight = 38, min = 1, max = 2, price = 52 },
                { item = 'srp_rebar_bundle', label = 'Rebar Bundle', weight = 32, min = 1, max = 2, price = 72 },
                { item = 'srp_wiring_kit', label = 'Electrical Wiring Kit', weight = 22, min = 1, max = 1, price = 125 },
                { item = 'srp_steel_beam', label = 'Reinforced Steel Brace', weight = 8, min = 1, max = 1, price = 265, rare = true },
            },
        },
    },

    -- Hardware / Outfitter pickup stalls where players can purchase tools
    toolShops = {
        { label = 'City Outdoor Outfitter (Legion)', coords = vec3(170.6, -985.5, 30.1), radius = 15.0 },
        { label = 'Del Perro Tackle & Gear', coords = vec3(-1593.1, -1042.5, 13.0), radius = 15.0 },
        { label = 'Paleto Hunting & Hardware', coords = vec3(-104.2, 6328.4, 31.5), radius = 15.0 },
        { label = 'Quarry Supply Shed', coords = vec3(2669.2, 2761.5, 37.9), radius = 15.0 },
    },
}
