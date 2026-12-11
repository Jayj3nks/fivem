-- SPDX-License-Identifier: GPL-3.0-or-later
-- Pure, deterministic, population- and flag-aware activity selector for srp_city_pulse.
-- Reconciled from draft PR #1 (experiments/city-pulse/srp_citypulse/catalog.lua).
-- Zero participant counts are fabricated; descriptions never imply live crowds where none exist.

SRPCityPulseCatalog = {
    earn = {
        { resource = 'srp_activities', title = 'Harvest and sell', description = 'Free starter farming activity; sell crops at the market.', command = 'harvest' },
        { resource = 'srp_activities', title = 'Construction shift', description = 'Free starter construction shift with skill XP.', command = 'build' },
        { resource = 'srp_activities', title = 'Fishing trip', description = 'Requires a fishing rod (srp_fishingrod).', command = 'fish' },
        { resource = 'srp_activities', title = 'Quarry run', description = 'Requires a mining pickaxe (srp_pickaxe).', command = 'mine' },
        { resource = 'srp_activities', title = 'Hunting trip', description = 'Requires a hunting knife (srp_huntingknife).', command = 'hunt' },
        { resource = 'srp_commerce', flag = 'commerceSupplyChainEnabled', title = 'Haul freight contract', description = 'Browse live supply-chain delivery contracts; convoy bonus applies with a crew.', command = 'freight' },
        { resource = 'srp_commerce', flag = 'commerceSupplyChainEnabled', title = 'Manage or supply a business', description = 'Check wholesale stock, storefronts, and business operations.', command = 'commerce' },
        { resource = 'srp_civic_rep', flag = 'civicOpportunitiesEnabled', title = 'Civic certifications & offers', description = 'Review verified civic certifications and career opportunities.', command = 'certs' },
    },
    explore = {
        { resource = 'srp_leisure', title = 'Arcade challenge', description = 'Try a cabinet and beat your personal best. Existing entry fees apply.', command = 'arcade' },
        { resource = 'srp_sports', title = 'Sports challenge', description = 'Try bowling, pool, golf, basketball, or tennis. Existing fees apply.', command = 'sports' },
        { resource = 'srp_rentals', title = 'Explore the city', description = 'Find a rental kiosk and tour Los Santos; existing rental fees apply.', command = 'rentals' },
        { resource = 'srp_skills', title = 'Plan your next unlock', description = 'Review your persistent skills and choose a career milestone.', command = 'skills' },
        { resource = 'srp_exploration', flag = 'explorationEnabled', title = 'Salvage & treasure trails', description = 'Check active shipwreck nodes, clue trails, and rare collectible codex.', command = 'explore' },
        { resource = 'srp_exploration', flag = 'explorationEnabled', title = 'Shoreline metal detecting', description = 'Sweep shoreline and wilderness zones for scrap and rare finds.', command = 'detect' },
        { resource = 'srp_motorsports', flag = 'motorsportLeaguesEnabled', title = 'Motorsport league & time trials', description = 'View class standings, car clubs, sponsorships, and checkpoint trials.', command = 'league' },
    },
    social = {
        { resource = 'srp_leisure', title = 'Community event board', description = 'Browse player-hosted community events; attendance is shown truthfully.', command = 'events' },
        { resource = 'srp_venues', title = 'Visit a social hub', description = 'Find cafes, clubs, and the stage; no active show is assumed.', command = 'venues' },
        { resource = 'srp_venues', title = 'Discover local music', description = 'Browse the music charts and optionally tip local artists.', command = 'charts' },
        { resource = 'srp_groups', title = 'Form a crew', description = 'Invite nearby players for cooperative activities.', command = 'crew', minimum = 2 },
        { resource = 'srp_leisure', flag = 'scheduledEventsEnabled', title = 'Scheduled city calendar', description = 'Check scheduled meets, championships, showcases, and drills.', command = 'calendar' },
        { resource = 'srp_venues', flag = 'musicIndustryExpansionEnabled', title = 'Concerts & ticketing', description = 'View scheduled venue concerts and tickets when shows are posted.', command = 'concert' },
        { resource = 'srp_venues', flag = 'musicIndustryExpansionEnabled', title = 'Music profiles & labels', description = 'Manage artist profile, label membership, and royalty splits.', command = 'label' },
        { resource = 'srp_sports', flag = 'competitiveTournamentsEnabled', title = 'Sports tournaments', description = 'Browse or host escrowed sports challenges and brackets.', command = 'tourney', minimum = 2 },
        { resource = 'srp_underworld', flag = 'underworldExpansionEnabled', title = 'Underworld contracts', description = 'Review eligible multi-stage contracts and gang objectives.', command = 'contracts' },
        { resource = 'srp_arenas', flag = 'arenasEnabled', title = 'Optional competitive arena', description = 'Opt-in isolated practice or match lobby (separate from RP inventory).', command = 'arena', minimum = 2 },
    },
}

local CATEGORIES = { 'earn', 'explore', 'social' }

--- Selects up to one deterministic rotating highlight per category.
---@param slot number Integer time slot >= 0
---@param activePlayers number Number of loaded players (>= 0)
---@param isResourceRunning fun(resource: string): boolean
---@param isFlagEnabled? fun(flag: string): boolean Defaults to false for optional flagged entries
---@return table[]
function SRPCityPulseSelect(slot, activePlayers, isResourceRunning, isFlagEnabled)
    local safeSlot = math.max(0, math.floor(tonumber(slot) or 0))
    local count = math.max(0, math.floor(tonumber(activePlayers) or 0))
    local checkRes = type(isResourceRunning) == 'function' and isResourceRunning or function() return false end
    local checkFlag = type(isFlagEnabled) == 'function' and isFlagEnabled or function() return false end

    local result = {}
    for index = 1, #CATEGORIES do
        local category = CATEGORIES[index]
        local entries = SRPCityPulseCatalog[category]
        local eligible = {}
        for i = 1, #entries do
            local item = entries[i]
            local minPlayers = item.minimum or 1
            local flagOk = (item.flag == nil) or (checkFlag(item.flag) == true)
            if flagOk and count >= minPlayers and checkRes(item.resource) == true then
                eligible[#eligible + 1] = item
            end
        end
        if #eligible > 0 then
            local pick = eligible[((safeSlot + index - 1) % #eligible) + 1]
            result[#result + 1] = {
                category = category,
                resource = pick.resource,
                title = pick.title,
                description = pick.description,
                command = pick.command,
                minimum = pick.minimum or 1,
            }
        end
    end
    return result
end

--- Lists every currently eligible entry grouped cleanly for browsing.
function SRPCityPulseListEligible(activePlayers, isResourceRunning, isFlagEnabled)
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
                out[#out + 1] = {
                    category = category,
                    resource = item.resource,
                    title = item.title,
                    description = item.description,
                    command = item.command,
                }
            end
        end
    end
    return out
end
