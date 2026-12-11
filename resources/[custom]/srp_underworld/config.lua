-- Shared config for srp_underworld (Black Market, Illegal Crafting, Boosting, Gang Turfs).
-- All vehicle models and item keys verified against live qbx_core & ox_inventory on VPS.

SRPUnderworldConfig = {
    boostCommand = 'boost',
    turfsCommand = 'turfs',
    contractsCommand = 'contracts',
    expansionFlag = 'underworldExpansionEnabled',
    contractCooldownSec = 600,
    turfCooldownSec = 1800,     -- 30-min anti-offline-wipe cooldown per zone
    turfCaptureDurationMs = 15000,
    turfCaptureRadius = 45.0,
    boostCooldownSec = 300,     -- 5-min cooldown between boost contracts per player
    boostDropRadius = 18.0,
    boostPickupRadius = 14.0,

    -- Hidden black market vendor rotates between one of these spots on each server restart
    blackMarketSpots = {
        { id = 'cypress_dock',  hint = 'Somewhere behind the freight containers in Cypress Flats.',   coords = vec3(846.4, -2362.1, 30.3) },
        { id = 'la_mesa_alley', hint = 'An unmarked drainage alley beneath the bridges in La Mesa.',  coords = vec3(712.8, -969.4, 30.4) },
        { id = 'del_perro_sub', hint = 'Tucked near the lower service stairs off Vespucci Canals.',   coords = vec3(-1154.2, -1521.6, 4.4) },
        { id = 'sandy_shack',   hint = 'Behind an abandoned hangar on the south edge of Alamo Sea.',  coords = vec3(1982.6, 3781.4, 32.2) },
    },

    -- Scarcity multipliers indexed by srp_config 'crime.weaponScarcity' ('low' | 'moderate' | 'high')
    scarcitySettings = {
        low      = { priceMult = 0.80, stockMult = 1.50, maxTier = 3 },
        moderate = { priceMult = 1.00, stockMult = 1.00, maxTier = 2 },
        high     = { priceMult = 1.45, stockMult = 0.60, maxTier = 1 },
    },

    -- tier 1 always available; tier 2 requires low/moderate scarcity; tier 3 only in low scarcity
    blackMarketCatalog = {
        { item = 'lockpick',         label = 'Lockpick',               basePrice = 350,  baseStock = 20, tier = 1, icon = 'key' },
        { item = 'screwdriverset',   label = 'Toolkit / Screwdrivers', basePrice = 420,  baseStock = 15, tier = 1, icon = 'screwdriver-wrench' },
        { item = 'radio',            label = 'Encrypted Radio',        basePrice = 550,  baseStock = 15, tier = 1, icon = 'walkie-talkie' },
        { item = 'srp_boost_dongle', label = 'Encrypted Boost Dongle', basePrice = 1200, baseStock = 10, tier = 1, icon = 'usb' },
        { item = 'advancedlockpick', label = 'Advanced Lockpick',      basePrice = 950,  baseStock = 10, tier = 2, icon = 'unlock-keyhole' },
        { item = 'electronickit',    label = 'Electronic Bypass Kit',  basePrice = 1400, baseStock = 8,  tier = 2, icon = 'microchip' },
        { item = 'armour',           label = 'Body Armor Vest',        basePrice = 1800, baseStock = 8,  tier = 2, icon = 'shield-halved' },
        { item = 'trojan_usb',       label = 'Trojan USB',             basePrice = 2400, baseStock = 6,  tier = 2, icon = 'bug' },
        { item = 'thermite',         label = 'Thermite Charge',        basePrice = 3200, baseStock = 4,  tier = 3, icon = 'fire' },
        { item = 'gatecrack',        label = 'Gate Cracker',           basePrice = 2800, baseStock = 4,  tier = 3, icon = 'bolt' },
    },

    -- Hidden crafting bench converting gathered mining/construction/salvage items into tools
    craftingBenches = {
        { id = 'foundry_bench', label = 'Underground Fabrication Bench', coords = vec3(1112.4, -2008.2, 31.0), radius = 10.0 },
        { id = 'stab_bench',    label = 'Desert Scrap Workbench',        coords = vec3(62.8, 3714.6, 39.8),    radius = 10.0 },
    },

    recipes = {
        {
            id = 'craft_lockpick',
            label = 'Lockpick (x2)',
            output = 'lockpick',
            outputQty = 2,
            xp = 12,
            inputs = {
                { item = 'srp_iron_ore', qty = 2, label = 'Iron Ore' },
                { item = 'srp_copper_ore', qty = 1, label = 'Copper Ore' },
            },
        },
        {
            id = 'craft_adv_lockpick',
            label = 'Advanced Lockpick (x1)',
            output = 'advancedlockpick',
            outputQty = 1,
            xp = 20,
            inputs = {
                { item = 'lockpick', qty = 1, label = 'Lockpick' },
                { item = 'srp_silver_ore', qty = 2, label = 'Silver Ore' },
                { item = 'srp_iron_ore', qty = 2, label = 'Iron Ore' },
            },
        },
        {
            id = 'craft_electronickit',
            label = 'Electronic Bypass Kit (x1)',
            output = 'electronickit',
            outputQty = 1,
            xp = 25,
            inputs = {
                { item = 'srp_copper_ore', qty = 3, label = 'Copper Ore' },
                { item = 'srp_wiring_kit', qty = 2, label = 'Electrical Wiring Kit' },
            },
        },
        {
            id = 'craft_thermite',
            label = 'Thermite Charge (x1)',
            output = 'thermite',
            outputQty = 1,
            xp = 35,
            inputs = {
                { item = 'srp_iron_ore', qty = 4, label = 'Iron Ore' },
                { item = 'srp_silver_ore', qty = 2, label = 'Silver Ore' },
                { item = 'srp_wiring_kit', qty = 1, label = 'Electrical Wiring Kit' },
            },
        },
        {
            id = 'craft_repairkit',
            label = 'Vehicle Repair Kit (x1)',
            output = 'repairkit',
            outputQty = 1,
            xp = 15,
            inputs = {
                { item = 'srp_car_parts', qty = 1, label = 'Stripped Auto Parts' },
                { item = 'srp_iron_ore', qty = 2, label = 'Iron Ore' },
            },
        },
        {
            id = 'pack_joints',
            label = 'Rolled Joints (x2)',
            output = 'joint',
            outputQty = 2,
            xp = 14,
            inputs = {
                { item = 'weed_white-widow', qty = 1, label = 'White Widow Bag' },
                { item = 'rolling_paper', qty = 2, label = 'Rolling Paper' },
            },
        },
        {
            id = 'pack_skunk_joints',
            label = 'Skunk Rolled Joints (x3)',
            output = 'joint',
            outputQty = 3,
            xp = 16,
            inputs = {
                { item = 'weed_skunk', qty = 1, label = 'Skunk Bag' },
                { item = 'rolling_paper', qty = 2, label = 'Rolling Paper' },
            },
        },
        {
            id = 'break_weed_brick',
            label = 'Bagged OG Kush (x10)',
            output = 'weed_og-kush',
            outputQty = 10,
            xp = 24,
            inputs = {
                { item = 'weed_brick', qty = 1, label = 'Weed Brick' },
                { item = 'empty_weed_bag', qty = 5, label = 'Empty Bag' },
            },
        },
        {
            id = 'break_coke_pack',
            label = 'Bagged Street Packs (x10)',
            output = 'cokebaggy',
            outputQty = 10,
            xp = 30,
            inputs = {
                { item = 'coke_small_brick', qty = 1, label = 'Small Brick' },
                { item = 'empty_weed_bag', qty = 5, label = 'Empty Bag' },
            },
        },
    },

    -- Tiered vehicle boosting contracts (/boost) unlocked via srp_skills 'criminal' level
    boostTiers = {
        D = { label = 'Class D — Street Beater', minLevel = 1, policeKey = 'boostLow',  basePay = 1200, xp = 30, partsQty = 1, models = { 'asea', 'premier', 'blista' } },
        C = { label = 'Class C — Tuner Coupe',   minLevel = 3, policeKey = 'boostLow',  basePay = 2100, xp = 45, partsQty = 1, models = { 'futo', 'penumbra', 'sentinel' } },
        B = { label = 'Class B — Muscle / AWD',  minLevel = 5, policeKey = 'boostHigh', basePay = 3400, xp = 65, partsQty = 2, models = { 'sultan', 'buffalo', 'dominator' } },
        A = { label = 'Class A — High-End Sport',minLevel = 7, policeKey = 'boostHigh', basePay = 5200, xp = 90, partsQty = 3, models = { 'comet2', 'jester', 'elegy', 'banshee' } },
    },

    boostSpawns = {
        { label = 'La Puerta Parking Lot',  coords = vec4(-812.4, -1211.6, 6.9, 320.0) },
        { label = 'Mirror Park Cul-de-sac', coords = vec4(1108.5, -456.2, 66.8, 165.0) },
        { label = 'Vinewood Side Street',   coords = vec4(372.4, 268.2, 103.0, 250.0) },
        { label = 'Del Perro Garage Deck',  coords = vec4(-1348.2, -745.8, 22.3, 35.0) },
        { label = 'Harmony Yard',           coords = vec4(572.4, 2728.6, 42.0, 184.0) },
    },

    boostDropoffs = {
        { label = 'Murrieta Chop Lockup',   coords = vec3(1174.8, -1382.4, 34.8) },
        { label = 'Elysian Freight Bay',    coords = vec3(-164.2, -2389.6, 6.0) },
        { label = 'Grapeseed Barn Drop',    coords = vec3(1988.2, 4642.5, 41.0) },
    },

    -- 6 DB-backed contestable gang territories (/turfs)
    turfZones = {
        { id = 'grove',     label = 'Grove Street',     coords = vec3(105.4, -1939.2, 20.8) },
        { id = 'rancho',    label = 'Rancho Projects',  coords = vec3(325.6, -2032.4, 21.0) },
        { id = 'mirror',    label = 'Mirror Park',      coords = vec3(1082.4, -692.2, 57.6) },
        { id = 'cypress',   label = 'Cypress Flats',    coords = vec3(814.2, -2146.8, 29.3) },
        { id = 'vespucci',  label = 'Vespucci Canals',  coords = vec3(-1108.5, -1258.4, 5.2) },
        { id = 'sandy',     label = 'Sandy Shores',     coords = vec3(1742.6, 3698.2, 34.4) },
    },

    -- Multi-stage cooperative underworld contracts (Workstream H, zero weapon/ammo creation)
    opsContracts = {
        {
            id = 'dock_ledger',
            label = 'Cypress Manifest Lift',
            minLevel = 1,
            policeKey = 'boostLow',
            basePay = 1900,
            xp = 45,
            stages = {
                { label = 'Stage 1: Recon shipping tower', coords = vec3(846.4, -2362.1, 30.3), radius = 26.0, alert = false },
                { label = 'Stage 2: Clone container relay', coords = vec3(1112.4, -2008.2, 31.0), radius = 26.0, alert = true },
                { label = 'Stage 3: Drop encrypted drive', coords = vec3(712.8, -969.4, 30.4), radius = 26.0, alert = false },
            },
        },
        {
            id = 'canal_signal',
            label = 'Vespucci Signal Intercept',
            minLevel = 3,
            policeKey = 'store',
            basePay = 2900,
            xp = 65,
            stages = {
                { label = 'Stage 1: Scout canal junction', coords = vec3(-1154.2, -1521.6, 4.4), radius = 26.0, alert = false },
                { label = 'Stage 2: Extract relay cartridge', coords = vec3(-1348.2, -745.8, 22.3), radius = 26.0, alert = true },
                { label = 'Stage 3: Fence data packet', coords = vec3(1174.8, -1382.4, 34.8), radius = 26.0, alert = false },
            },
        },
    },

    -- Weekly gang-level territory & operations objectives (Workstream H)
    gangObjectives = {
        { id = 'weekly_turf_capture', kind = 'turf', label = 'Claim a Territory Zone', description = 'Successfully capture any contested turf this week.', target = 1, rewardCash = 2000, xp = 45 },
        { id = 'weekly_ops_contract', kind = 'contract', label = 'Complete 2 Syndicate Contracts', description = 'Finish 2 multi-stage underworld contracts this week.', target = 2, rewardCash = 2800, xp = 60 },
    },
}
