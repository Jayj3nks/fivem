-- SPDX-License-Identifier: GPL-3.0-or-later
-- Shared configuration for srp_commerce (Workstreams B & D).
-- Preserves all existing ox_inventory shops, dealerships, qbx_management, Renewed-Banking, and qbx_truckerjob.
-- All item keys are verified present in resources/[ox]/ox_inventory/data/items.lua.

SRPCommerceConfig = {
    featureFlag = 'commerceSupplyChainEnabled',
    command = 'commerce',
    freightCommand = 'freight',
    distributorId = 'distributor',
    interactRadius = 18.0,
    maxOrderQty = 40,
    maxPurchaseQty = 10,
    maxBatchPrep = 10,
    maxWagePayout = 5000,

    -- Bounded NPC fallback replenishment strictly for low-population resilience
    lowPopMaxPlayers = 4,
    fallbackTargetQty = 15,
    fallbackCooldownSec = 300,
    fallbackSurchargeMult = 1.35,

    distributor = {
        label = 'Grapeseed Regional Food Distributor',
        coords = vec3(1708.5, 4786.2, 42.0),
        heading = 210.0,
        pedModel = 's_m_m_gardener_01',
        scenario = 'WORLD_HUMAN_CLIPBOARD',
        propModel = 'prop_boxpile_07d',
        blip = { sprite = 478, color = 2, scale = 0.72 },
    },

    freightDepot = {
        label = 'Port of LS Freight Exchange',
        coords = vec3(1208.6, -3115.2, 5.5),
        heading = 355.0,
        pedModel = 's_m_m_dockwork_01',
        scenario = 'WORLD_HUMAN_CLIPBOARD',
        propModel = 'prop_boxpile_07d',
        blip = { sprite = 477, color = 5, scale = 0.72 },
        baseDeliveryFee = 320,
        perUnitDeliveryFee = 22,
        certifiedBonusMult = 1.15, -- Awarded when player holds srp_civic_rep 'commercial_freight' cert
        certFeeTierThreshold = 20, -- Orders > 20 units require commercial_freight cert when civic cert export active
    },

    -- Driver fleet tiers derived from persistent completed freight runs
    driverTiers = {
        { minRuns = 0, label = 'Independent Hauler', repBonusMult = 1.00 },
        { minRuns = 5, label = 'Regional Contractor', repBonusMult = 1.08 },
        { minRuns = 15, label = 'Fleet Logistics Lead', repBonusMult = 1.15 },
    },

    -- Raw farmer-supplied commodities flowing into the regional distributor
    rawItems = {
        srp_wheat = { label = 'Wheat Bundle', farmBuyPrice = 44, wholesalePrice = 52 },
        srp_tomato = { label = 'Heirloom Tomatoes', farmBuyPrice = 62, wholesalePrice = 74 },
        srp_corn = { label = 'Sweet Corn', farmBuyPrice = 72, wholesalePrice = 86 },
    },

    -- Initial additive storefronts seeded non-destructively (INSERT IGNORE)
    businesses = {
        burgershot = {
            id = 'burgershot',
            label = 'BurgerShot Supply Co-op',
            defaultTagline = 'Farm-to-grill burgers sourced from Grapeseed.',
            job = 'burgershot',
            defaultTreasuryMode = 'internal', -- Persisted on first seed; migrate explicitly via srp_commerce:migrateTreasury
            claimPrice = 15000,
            startingBalance = 2500,
            coords = vec3(-1193.2, -891.5, 14.0),
            heading = 35.0,
            pedModel = 'u_m_y_burgerdrug_01',
            scenario = 'WORLD_HUMAN_STAND_IMPATIENT',
            blip = { sprite = 106, color = 1, scale = 0.70 },
            lowStockThreshold = 6,
        },
        beanmachine = {
            id = 'beanmachine',
            label = 'Bean Machine Roastery Co-op',
            defaultTagline = 'Locally roasted espresso & fresh harvest sandwiches.',
            job = 'beanmachine',
            defaultTreasuryMode = 'internal', -- Persisted on first seed; migrate explicitly via srp_commerce:migrateTreasury
            claimPrice = 12000,
            startingBalance = 2000,
            coords = vec3(120.8, -1038.4, 29.3),
            heading = 160.0,
            pedModel = 'a_f_y_business_01',
            scenario = 'WORLD_HUMAN_AA_COFFEE',
            blip = { sprite = 93, color = 25, scale = 0.70 },
            lowStockThreshold = 6,
        },
        upnatom = {
            id = 'upnatom',
            label = 'Vinewood Up-n-Atom Bottling Co-op',
            defaultTagline = 'Small-batch craft sodas & chilled beverages.',
            job = 'upnatom',
            defaultTreasuryMode = 'internal',
            claimPrice = 14000,
            startingBalance = 2000,
            coords = vec3(87.9, 286.6, 110.2),
            heading = 70.0,
            pedModel = 'u_m_y_burgerdrug_01',
            scenario = 'WORLD_HUMAN_STAND_IMPATIENT',
            blip = { sprite = 106, color = 5, scale = 0.70 },
            lowStockThreshold = 6,
        },
        vinewoodtap = {
            id = 'vinewoodtap',
            label = 'West Vinewood Tap & Roastery',
            defaultTagline = 'House-brewed ales & single-origin coffee.',
            job = 'vinewoodtap',
            defaultTreasuryMode = 'internal',
            claimPrice = 20000,
            startingBalance = 3000,
            coords = vec3(-561.9, 286.8, 82.2),
            heading = 265.0,
            pedModel = 'a_f_y_hipster_01',
            scenario = 'WORLD_HUMAN_AA_COFFEE',
            blip = { sprite = 93, color = 27, scale = 0.70 },
            lowStockThreshold = 6,
        },
    },

    -- Recipes converting business raw stock into finished retail stock
    recipes = {
        srp_gourmet_burger = {
            label = 'Gourmet Burger',
            business = 'burgershot',
            inputs = { { item = 'srp_wheat', qty = 1 }, { item = 'srp_tomato', qty = 1 } },
            outputQty = 2,
            defaultPrice = 115,
            minPrice = 60,
            maxPrice = 260,
        },
        burger = {
            label = 'Classic Burger',
            business = 'burgershot',
            inputs = { { item = 'srp_wheat', qty = 1 } },
            outputQty = 2,
            defaultPrice = 65,
            minPrice = 35,
            maxPrice = 160,
        },
        sandwich = {
            label = 'Harvest Sandwich',
            business = 'beanmachine',
            inputs = { { item = 'srp_wheat', qty = 1 }, { item = 'srp_corn', qty = 1 } },
            outputQty = 2,
            defaultPrice = 110,
            minPrice = 55,
            maxPrice = 240,
        },
        srp_espresso = {
            label = 'Artisan Roast Espresso',
            business = 'beanmachine',
            inputs = { { item = 'srp_corn', qty = 1 } },
            outputQty = 2,
            defaultPrice = 75,
            minPrice = 40,
            maxPrice = 180,
        },
        sprunk = {
            label = 'Craft Citrus Sprunk',
            business = 'upnatom',
            inputs = { { item = 'srp_corn', qty = 1 } },
            outputQty = 3,
            defaultPrice = 45,
            minPrice = 20,
            maxPrice = 110,
        },
        cola = {
            label = 'House Reserve Cola',
            business = 'upnatom',
            inputs = { { item = 'srp_wheat', qty = 1 } },
            outputQty = 3,
            defaultPrice = 45,
            minPrice = 20,
            maxPrice = 110,
        },
        coffee = {
            label = 'Single-Origin Coffee',
            business = 'vinewoodtap',
            inputs = { { item = 'srp_corn', qty = 1 } },
            outputQty = 3,
            defaultPrice = 50,
            minPrice = 25,
            maxPrice = 120,
        },
        beer = {
            label = 'Harvest House Ale',
            business = 'vinewoodtap',
            inputs = { { item = 'srp_wheat', qty = 1 }, { item = 'srp_tomato', qty = 1 } },
            outputQty = 3,
            defaultPrice = 85,
            minPrice = 45,
            maxPrice = 200,
        },
    },

    validRoles = {
        owner = 3,
        manager = 2,
        staff = 1,
    },
}
