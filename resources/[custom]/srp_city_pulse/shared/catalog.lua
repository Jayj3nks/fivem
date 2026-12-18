-- SPDX-License-Identifier: GPL-3.0-or-later
-- Pure, deterministic, population-, flag-, and equipment-aware activity selector for srp_city_pulse.
-- Reconciled from draft PR #1 (experiments/city-pulse/srp_citypulse/catalog.lua).
-- Zero participant counts are fabricated; descriptions never imply live crowds where none exist.

SRPCityPulseCatalog = {
    earn = {
        { resource = 'srp_activities', title = 'Harvest and sell', description = 'Free starter farming activity; sell crops at the market.', command = 'harvest', coords = { x = 2041.2, y = 4915.4, z = 41.0 } },
        { resource = 'srp_activities', title = 'Construction shift', description = 'Free starter construction shift with skill XP.', command = 'build', coords = { x = -165.4, y = -1068.2, z = 30.1 } },
        { resource = 'srp_activities', title = 'Fishing trip', description = 'Requires a fishing rod (srp_fishingrod).', command = 'fish', requiredItem = 'srp_fishingrod', coords = { x = -1850.5, y = -1248.5, z = 8.6 } },
        { resource = 'srp_activities', title = 'Quarry run', description = 'Requires a mining pickaxe (srp_pickaxe).', command = 'mine', requiredItem = 'srp_pickaxe', coords = { x = 2953.5, y = 2791.2, z = 40.8 } },
        { resource = 'srp_activities', title = 'Hunting trip', description = 'Requires a hunting knife (srp_huntingknife).', command = 'hunt', requiredItem = 'srp_huntingknife', coords = { x = -769.2, y = 5595.6, z = 33.5 } },
        { resource = 'srp_commerce', flag = 'commerceSupplyChainEnabled', title = 'Haul freight contract', description = 'Browse live supply-chain delivery contracts; convoy bonus applies with a crew.', command = 'freight', coords = { x = 1208.6, y = -3115.2, z = 5.5 } },
        { resource = 'srp_commerce', flag = 'commerceSupplyChainEnabled', title = 'Manage or supply a business', description = 'Check wholesale stock, storefronts, and business operations.', command = 'commerce', coords = { x = 1708.5, y = 4786.2, z = 42.0 } },
        { resource = 'srp_crafting', flag = 'craftingEnabled', title = 'Craft & refine trade goods', description = 'Smelt ore, build tools, auto parts, meals, and Business Expansion Crates.', command = 'craft', coords = { x = 1110.2, y = -2006.5, z = 31.0 } },
        { resource = 'srp_civic_rep', flag = 'civicOpportunitiesEnabled', title = 'Civic certifications & offers', description = 'Review verified civic certifications and career opportunities at City Hall.', command = 'certs', coords = { x = -265.0, y = -963.6, z = 31.2 } },
    },
    explore = {
        { resource = 'srp_leisure', title = 'Arcade challenge', description = 'Try a cabinet and beat your personal best. Existing entry fees apply.', command = 'arcade', coords = { x = 204.2, y = -918.5, z = 30.7 } },
        { resource = 'srp_sports', title = 'Sports challenge', description = 'Try bowling, pool, golf, basketball, or tennis. Existing fees apply.', command = 'sports', coords = { x = -1642.5, y = -1085.2, z = 13.0 } },
        { resource = 'srp_rentals', title = 'Explore the city', description = 'Visit a rental kiosk and tour Los Santos; existing rental fees apply.', command = 'rentals', coords = { x = 215.2, y = -809.8, z = 30.7 } },
        { resource = 'srp_skills', title = 'Plan your next unlock', description = 'Review your persistent skills and choose a career milestone.', command = 'skills' },
        { resource = 'srp_exploration', flag = 'explorationEnabled', title = 'Salvage & treasure trails', description = 'Check shipwreck crates, clue trails, and rare collectible codex.', command = 'explore', coords = { x = -1664.2, y = -1126.5, z = 13.0 } },
        { resource = 'srp_exploration', flag = 'explorationEnabled', title = 'Shoreline metal detecting', description = 'Sweep shoreline zones with hot/cold detector pings for buried finds.', command = 'detect', coords = { x = -1355.4, y = -1580.2, z = 4.2 } },
        { resource = 'srp_motorsports', flag = 'motorsportLeaguesEnabled', title = 'Motorsport league & time trials', description = 'Meet the Del Perro Race Marshal for car clubs and drive-through trials.', command = 'league', coords = { x = -1655.6, y = -1066.3, z = 12.2 } },
        { resource = 'srp_crafting', flag = 'craftingEnabled', title = 'Home Workshop Benches', description = 'Install and upgrade a private crafting bench inside your owned property.', command = 'workbench', coords = { x = -151.2, y = -1031.5, z = 27.3 } },
    },
    social = {
        { resource = 'srp_leisure', title = 'Community event board', description = 'Browse player-hosted community events; attendance is shown truthfully.', command = 'events', coords = { x = 198.4, y = -935.2, z = 30.7 } },
        { resource = 'srp_venues', title = 'Visit a social hub', description = 'Find cafes, clubs, and the stage; no active show is assumed.', command = 'venues', coords = { x = 195.8, y = -934.0, z = 30.7 } },
        { resource = 'srp_venues', title = 'Discover local music', description = 'Browse the music charts and optionally tip local artists.', command = 'charts', coords = { x = -835.4, y = -231.5, z = 37.2 } },
        { resource = 'srp_groups', title = 'Form a crew', description = 'Invite nearby players for cooperative activities.', command = 'crew', minimum = 2 },
        { resource = 'srp_leisure', flag = 'scheduledEventsEnabled', title = 'Scheduled city calendar', description = 'Check scheduled meets, City Cup stages, showcases, and drills.', command = 'calendar', coords = { x = 198.4, y = -935.2, z = 30.7 } },
        { resource = 'srp_venues', flag = 'musicIndustryExpansionEnabled', title = 'Concerts & ticketing', description = 'View scheduled venue concerts and tickets when shows are posted.', command = 'concert', coords = { x = -562.2, y = 286.6, z = 82.2 } },
        { resource = 'srp_venues', flag = 'musicIndustryExpansionEnabled', title = 'Music profiles & labels', description = 'Manage artist profile, record labels, fame tier, and royalty splits.', command = 'label', coords = { x = -835.4, y = -231.5, z = 37.2 } },
        { resource = 'srp_sports', flag = 'competitiveTournamentsEnabled', title = 'Sports tournaments', description = 'Browse or host bound-session sports brackets.', command = 'tourney', minimum = 2 },
        { resource = 'srp_underworld', flag = 'underworldExpansionEnabled', title = 'Underworld contracts', description = 'Review eligible multi-stage contracts and gang objectives.', command = 'contracts' },
    },
}

local CATEGORIES = { 'earn', 'explore', 'social' }

local function buildEntry(category, item, hasItemFn)
    local readyNow = true
    if item.requiredItem and type(hasItemFn) == 'function' then
        readyNow = hasItemFn(item.requiredItem) == true
    end
    return {
        category = category,
        resource = item.resource,
        title = item.title,
        description = item.description,
        command = item.command,
        minimum = item.minimum or 1,
        requiredItem = item.requiredItem,
        readyNow = readyNow,
        coords = item.coords,
    }
end

--- Selects up to one deterministic rotating highlight per category.
---@param slot number Integer time slot >= 0
---@param activePlayers number Number of loaded players (>= 0)
---@param isResourceRunning fun(resource: string): boolean
---@param isFlagEnabled? fun(flag: string): boolean Defaults to false for optional flagged entries
---@param hasItemFn? fun(itemName: string): boolean When provided, prefers entries the player already has gear for
---@return table[]
function SRPCityPulseSelect(slot, activePlayers, isResourceRunning, isFlagEnabled, hasItemFn)
    local safeSlot = math.max(0, math.floor(tonumber(slot) or 0))
    local count = math.max(0, math.floor(tonumber(activePlayers) or 0))
    local checkRes = type(isResourceRunning) == 'function' and isResourceRunning or function() return false end
    local checkFlag = type(isFlagEnabled) == 'function' and isFlagEnabled or function() return false end

    local result = {}
    for index = 1, #CATEGORIES do
        local category = CATEGORIES[index]
        local entries = SRPCityPulseCatalog[category]
        local eligible = {}
        local equipped = {}
        for i = 1, #entries do
            local item = entries[i]
            local minPlayers = item.minimum or 1
            local flagOk = (item.flag == nil) or (checkFlag(item.flag) == true)
            if flagOk and count >= minPlayers and checkRes(item.resource) == true then
                local built = buildEntry(category, item, hasItemFn)
                eligible[#eligible + 1] = built
                if built.readyNow then
                    equipped[#equipped + 1] = built
                end
            end
        end
        local pool = (type(hasItemFn) == 'function' and #equipped > 0) and equipped or eligible
        if #pool > 0 then
            result[#result + 1] = pool[((safeSlot + index - 1) % #pool) + 1]
        end
    end
    return result
end

--- Lists every currently eligible entry tagged with whether the player carries required equipment.
function SRPCityPulseListEligible(activePlayers, isResourceRunning, isFlagEnabled, hasItemFn)
    local count = math.max(0, math.floor(tonumber(activePlayers) or 0))
    local checkRes = type(isResourceRunning) == 'function' and isResourceRunning or function() return false end
    local checkFlag = type(isFlagEnabled) == 'function' and isFlagEnabled or function() return false end

    local out = {}
    for index = 1, #CATEGORIES do
        local category = CATEGORIES[index]
        local entries = SRPCityPulseCatalog[category]
        for i = 1, #entries do
            local item = entries[i]
            local flagOk = (item.flag == nil) or (checkFlag(item.flag) == true)
            if flagOk and count >= (item.minimum or 1) and checkRes(item.resource) == true then
                out[#out + 1] = buildEntry(category, item, hasItemFn)
            end
        end
    end
    return out
end
