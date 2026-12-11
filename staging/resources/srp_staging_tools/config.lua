-- SPDX-License-Identifier: GPL-3.0-or-later
-- Shared catalog for PRIVATE STAGING playtest helpers (staging/resources/srp_staging_tools/).
-- All item keys, job/gang names, skill IDs, vehicles, and coordinates are verified against this repository.

SRPStagingToolsConfig = {
    command = 'stage',
    aliasCommand = 'stagekit',
    requiredEnvironment = 'private_staging',
    requiredAck = 'I_UNDERSTAND_DO_NOT_ENABLE_IN_PRODUCTION',
    maxAllowedSlots = 12,
    maxFundsPerGrant = 50000,
    maxXpPerGrant = 2500,

    -- No firearms or ammunition are included in any test pack.
    itemPacks = {
        starter_gear = {
            label = 'Civilian & Exploration Gear Pack',
            description = 'Phone, radio, water/burgers, fishing rod, pickaxe, skinning knife & diving gear.',
            items = {
                { name = 'phone', count = 1 },
                { name = 'radio', count = 1 },
                { name = 'water', count = 3 },
                { name = 'burger', count = 3 },
                { name = 'srp_fishingrod', count = 1 },
                { name = 'srp_pickaxe', count = 1 },
                { name = 'srp_huntingknife', count = 1 },
                { name = 'diving_gear', count = 1 },
                { name = 'diving_fill', count = 2 },
            },
        },
        farm_crops = {
            label = 'Supply-Chain Crop Bundle',
            description = '10x Wheat, 10x Tomatoes, 10x Sweet Corn for testing /commerce distributor flow.',
            items = {
                { name = 'srp_wheat', count = 10 },
                { name = 'srp_tomato', count = 10 },
                { name = 'srp_corn', count = 10 },
            },
        },
        underworld_tools = {
            label = 'Underworld Non-Weapon Test Kit',
            description = 'Lockpicks, toolkit, electronic bypass kit & encrypted boost dongle (0 firearms).',
            items = {
                { name = 'lockpick', count = 2 },
                { name = 'screwdriverset', count = 1 },
                { name = 'electronickit', count = 1 },
                { name = 'srp_boost_dongle', count = 1 },
            },
        },
        crafting_ores = {
            label = 'Crafting Bench Material Bundle',
            description = 'Iron, copper, silver ore & wiring kits for testing the Cypress Foundry bench.',
            items = {
                { name = 'srp_iron_ore', count = 6 },
                { name = 'srp_copper_ore', count = 6 },
                { name = 'srp_silver_ore', count = 4 },
                { name = 'srp_wiring_kit', count = 4 },
            },
        },
    },

    skills = {
        { value = 'fishing', label = 'Fishing' },
        { value = 'mining', label = 'Mining' },
        { value = 'farming', label = 'Farming' },
        { value = 'hunting', label = 'Hunting' },
        { value = 'crafting', label = 'Crafting' },
        { value = 'music', label = 'Music' },
        { value = 'construction', label = 'Construction' },
        { value = 'criminal', label = 'Criminal' },
    },

    jobs = {
        { value = 'unemployed', label = 'Unemployed (Civilian)', grade = 0, duty = false },
        { value = 'police', label = 'LSPD Police Officer (Grade 2)', grade = 2, duty = true },
        { value = 'sasp', label = 'SASP State Trooper (Grade 1)', grade = 1, duty = true },
        { value = 'ambulance', label = 'EMS Paramedic (Grade 1)', grade = 1, duty = true },
        { value = 'fire', label = 'SAFR Firefighter (Grade 1)', grade = 1, duty = true },
        { value = 'mechanic', label = 'Mechanic (Grade 2 — can sponsor clubs)', grade = 2, duty = true },
        { value = 'cardealer', label = 'Car Dealer (Grade 2 — can sponsor clubs)', grade = 2, duty = true },
        { value = 'judge', label = 'DOJ Judge (Grade 0)', grade = 0, duty = true },
        { value = 'lawyer', label = 'DOJ Lawyer (Grade 0)', grade = 0, duty = true },
        { value = 'trucker', label = 'Trucker (qbx_truckerjob)', grade = 0, duty = true },
        { value = 'taxi', label = 'Taxi Driver (qbx_taxijob)', grade = 0, duty = true },
        { value = 'garbage', label = 'Sanitation (qbx_garbagejob)', grade = 0, duty = true },
        { value = 'bus', label = 'Bus Driver (qbx_busjob)', grade = 0, duty = true },
        { value = 'tow', label = 'Tow Operator (qbx_towjob)', grade = 0, duty = true },
    },

    gangs = {
        { value = 'none', label = 'None (Leave Gang)', grade = 0 },
        { value = 'ballas', label = 'Ballas (Grade 2)', grade = 2 },
        { value = 'families', label = 'Families (Grade 2)', grade = 2 },
        { value = 'vagos', label = 'Vagos (Grade 2)', grade = 2 },
        { value = 'lostmc', label = 'Lost MC (Grade 2)', grade = 2 },
    },

    vehicles = {
        sultan = { label = 'Karin Sultan (Sports — Class A trial)', vehType = 'automobile' },
        adder = { label = 'Truffade Adder (Super — Class S trial)', vehType = 'automobile' },
        futo = { label = 'Karin Futo (Sports — drift / street)', vehType = 'automobile' },
        bifta = { label = 'BF Bifta (Off-road — beach / trail)', vehType = 'automobile' },
        bati = { label = 'Pegassi Bati 801 (Motorcycle)', vehType = 'bike' },
        benson = { label = 'Vapid Benson (Commercial freight truck)', vehType = 'automobile' },
        dinghy = { label = 'Nagasaki Dinghy (Boat — salvage)', vehType = 'boat' },
    },

    businesses = { 'burgershot', 'beanmachine' },

    -- Verified coordinates matching docs/staging-playtest-walkthrough.md
    stops = {
        { id = 'legion_plaza', group = 'Loop 1: Downtown', label = 'Legion Square Plaza & Event Kiosk', coords = vec4(198.4, -935.2, 30.7, 160.0) },
        { id = 'legion_arcade', group = 'Loop 1: Downtown', label = 'Legion Square Arcade Lounge', coords = vec4(204.2, -918.5, 30.7, 160.0) },
        { id = 'legion_rentals', group = 'Loop 1: Downtown', label = 'Legion Square Rentals', coords = vec4(215.2, -809.8, 30.7, 249.0) },
        { id = 'legion_outfitter', group = 'Loop 1: Downtown', label = 'Outdoor Outfitter (Legion)', coords = vec4(170.6, -985.5, 30.1, 160.0) },
        { id = 'beanmachine', group = 'Loop 1: Downtown', label = 'Bean Machine Roastery Co-op', coords = vec4(120.8, -1038.4, 29.3, 160.0) },
        { id = 'alta_build', group = 'Loop 1: Downtown', label = 'Alta Construction Site', coords = vec4(-165.4, -1068.2, 30.1, 70.0) },
        { id = 'cityhall_certs', group = 'Loop 1: Downtown', label = 'City Hall & Certifications Desk', coords = vec4(-265.0, -963.6, 31.2, 205.0) },
        { id = 'courthouse', group = 'Loop 1: Downtown', label = 'San Andreas Courthouse (/docket)', coords = vec4(-544.9, -204.4, 38.2, 210.0) },
        { id = 'delperro_pier', group = 'Loop 2: West Coast', label = 'Del Perro Pier Fishing', coords = vec4(-1850.5, -1248.5, 8.6, 140.0) },
        { id = 'race_marshal', group = 'Loop 2: West Coast', label = 'Motorsport Race Marshal / Pier Sprint', coords = vec4(-1655.6, -1066.3, 12.2, 52.0) },
        { id = 'bowling_pier', group = 'Loop 2: West Coast', label = 'Del Perro Lanes Bowling', coords = vec4(-1642.5, -1085.2, 13.0, 50.0) },
        { id = 'vespucci_beach', group = 'Loop 2: West Coast', label = 'Vespucci Metal-Detecting Beach', coords = vec4(-1355.4, -1580.2, 4.2, 120.0) },
        { id = 'vespucci_bball', group = 'Loop 2: West Coast', label = 'Vespucci Basketball Courts', coords = vec4(-1275.4, -1529.2, 4.3, 120.0) },
        { id = 'golf_club', group = 'Loop 2: West Coast', label = 'Los Santos Golf Club Tee', coords = vec4(-1367.8, 56.4, 54.1, 90.0) },
        { id = 'burgershot', group = 'Loop 2: West Coast', label = 'BurgerShot Supply Co-op', coords = vec4(-1193.2, -891.5, 14.0, 35.0) },
        { id = 'lsc_vinewood', group = 'Loop 3: Vinewood', label = 'LS Customs (Vinewood)', coords = vec4(-355.0, -135.0, 38.6, 250.0) },
        { id = 'record_a', group = 'Loop 3: Vinewood', label = 'Record A Studios (Rockford)', coords = vec4(-835.4, -231.5, 37.2, 200.0) },
        { id = 'tequilala', group = 'Loop 3: Vinewood', label = 'Tequi-la-la Club & Pool', coords = vec4(-562.2, 286.6, 82.2, 180.0) },
        { id = 'hillclimb_start', group = 'Loop 3: Vinewood', label = 'Vinewood Hillclimb Start', coords = vec4(372.4, 268.2, 103.0, 340.0) },
        { id = 'grapeseed_farm', group = 'Loop 4: Supply Chain', label = 'Grapeseed Crop Field (West)', coords = vec4(2041.2, 4915.4, 41.0, 45.0) },
        { id = 'distributor', group = 'Loop 4: Supply Chain', label = 'Grapeseed Regional Distributor', coords = vec4(1708.5, 4786.2, 42.0, 210.0) },
        { id = 'quarry_north', group = 'Loop 4: Supply Chain', label = 'Davis Quartz Quarry (Mining)', coords = vec4(2953.5, 2791.2, 40.8, 180.0) },
        { id = 'paleto_hunt', group = 'Loop 4: Supply Chain', label = 'Paleto Forest Hunting Ground', coords = vec4(-769.2, 5595.6, 33.5, 0.0) },
        { id = 'freight_depot', group = 'Loop 5: Docks & Crime', label = 'Port Freight Exchange / Elysian Run', coords = vec4(1208.6, -3115.2, 5.5, 355.0) },
        { id = 'wreck_elysian', group = 'Loop 5: Docks & Crime', label = 'Elysian Breakwater Salvage (Surface)', coords = vec4(88.5, -2850.6, 2.0, 0.0) },
        { id = 'trucker_depot', group = 'Loop 5: Docks & Crime', label = 'Truck Shed (qbx_truckerjob)', coords = vec4(153.0, -3211.68, 5.91, 0.0) },
        { id = 'foundry_bench', group = 'Loop 5: Docks & Crime', label = 'Cypress Foundry Crafting Bench', coords = vec4(1112.4, -2008.2, 31.0, 90.0) },
        { id = 'cypress_dock', group = 'Loop 5: Docks & Crime', label = 'Cypress Dock Underworld Spot', coords = vec4(846.4, -2362.1, 30.3, 90.0) },
        { id = 'grove_turf', group = 'Loop 5: Docks & Crime', label = 'Grove Street Turf Zone', coords = vec4(105.4, -1939.2, 20.8, 140.0) },
    },
}
