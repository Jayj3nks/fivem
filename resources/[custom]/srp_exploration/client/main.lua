-- SPDX-License-Identifier: GPL-3.0-or-later
-- Command-driven client for srp_exploration (0.00 ms idle — zero tick loops).

local busy = false

local function setGps(coords, label)
    if not coords then return end
    SetNewWaypoint(coords.x + 0.0, coords.y + 0.0)
    lib.notify({ title = 'GPS Set', description = label or 'Site', type = 'inform' })
end

local function runSweep(kind, zoneId)
    if busy then return end
    local startCb = kind == 'salvage' and 'srp_exploration:startSalvage' or 'srp_exploration:startDetect'
    local claimCb = kind == 'salvage' and 'srp_exploration:claimSalvage' or 'srp_exploration:claimDetect'
    local init = lib.callback.await(startCb, false, zoneId)
    if not init or not init.ok then
        lib.notify({ title = 'Exploration', description = (init and init.message) or 'Cannot sweep here.', type = 'error' })
        return
    end
    busy = true
    local done = lib.progressBar({
        duration = (init.minDurationMs or 3000) + 400,
        label = kind == 'salvage' and ('Salvaging ' .. init.label .. '...') or ('Sweeping detector at ' .. init.label .. '...'),
        useWhileDead = false,
        canCancel = true,
        disable = { car = true, combat = true },
    })
    busy = false
    if not done then
        lib.notify({ title = 'Exploration', description = 'Sweep cancelled.', type = 'inform' })
        return
    end
    local res = lib.callback.await(claimCb, false, zoneId, init.token)
    lib.notify({
        title = 'Exploration',
        description = (res and res.message) or 'Nothing recovered.',
        type = (res and res.ok) and 'success' or 'error',
        duration = 7000,
    })
end

local function openExploreMenu(focusDetect)
    local data = lib.callback.await('srp_exploration:getOverview', false)
    if not data or not data.enabled then
        lib.notify({ title = 'Exploration', description = (data and data.message) or 'Exploration & salvage is currently disabled.', type = 'inform' })
        return
    end
    local totalRelics = 0
    for _ in pairs(SRPExplorationConfig.relics) do totalRelics = totalRelics + 1 end
    local options = {
        {
            title = ('Relic Codex: %d / %d Discovered'):format(data.discoveredCount or 0, totalRelics),
            description = data.hasDiveCert and 'Deep Salvage Certification active (+20% deep-wreck payout).' or 'Earn dive_salvage cert (/certs) for deep-wreck bonus.',
            icon = 'book-atlas',
            readOnly = true,
        },
    }

    if not focusDetect then
        if data.activeTrail then
            options[#options + 1] = {
                title = ('Inspect Active Clue (%d/%d): %s'):format(data.activeTrail.stage, data.activeTrail.totalStages, data.activeTrail.label),
                description = data.activeTrail.clue,
                icon = 'scroll',
                onSelect = function()
                    local r = lib.callback.await('srp_exploration:advanceTrail', false)
                    lib.notify({ title = 'Treasure Trail', description = (r and r.message) or 'Keep searching.', type = (r and r.ok) and 'success' or 'inform', duration = 9000 })
                end,
            }
        else
            options[#options + 1] = {
                title = 'Start Rotating 3-Stage Treasure Trail',
                description = 'Follow 3 riddle landmarks solo or in a /crew for a bounty & relic unlock.',
                icon = 'map',
                onSelect = function()
                    local r = lib.callback.await('srp_exploration:startTrail', false)
                    lib.notify({ title = 'Treasure Trail', description = (r and r.message) or 'Started.', type = (r and r.ok) and 'success' or 'error', duration = 10000 })
                end,
            }
        end

        for i = 1, #(data.salvageSites or {}) do
            local s = data.salvageSites[i]
            local tag = s.claimedThisSlot and '[CLEARED] ' or (s.featured and '[FEATURED] ' or '')
            options[#options + 1] = {
                title = ('%sWreck: %s%s'):format(tag, s.label, s.deep and ' (Deep)' or ''),
                description = 'Pair with qbx_divegear. Click to salvage if nearby, or set GPS.',
                icon = 'anchor',
                onSelect = function()
                    local sub = {
                        { title = 'Salvage Site Here', icon = 'magnifying-glass', disabled = s.claimedThisSlot, onSelect = function() runSweep('salvage', s.id) end },
                        { title = 'Set GPS Waypoint', icon = 'location-dot', onSelect = function() setGps(s.coords, s.label) end },
                    }
                    lib.registerContext({ id = 'srp_exp_s_' .. s.id, title = s.label, menu = 'srp_explore_main', options = sub })
                    lib.showContext('srp_exp_s_' .. s.id)
                end,
            }
        end
    end

    for i = 1, #(data.detectZones or {}) do
        local z = data.detectZones[i]
        options[#options + 1] = {
            title = ('Detect Zone: %s'):format(z.label),
            description = 'Sweep shoreline/mineral ground for scrap and rare lost valuables.',
            icon = 'magnet',
            onSelect = function()
                local sub = {
                    { title = 'Sweep Detector Here', icon = 'play', onSelect = function() runSweep('detect', z.id) end },
                    { title = 'Set GPS Waypoint', icon = 'location-dot', onSelect = function() setGps(z.coords, z.label) end },
                }
                lib.registerContext({ id = 'srp_exp_d_' .. z.id, title = z.label, menu = 'srp_explore_main', options = sub })
                lib.showContext('srp_exp_d_' .. z.id)
            end,
        }
    end

    lib.registerContext({
        id = 'srp_explore_main',
        title = focusDetect and 'Metal Detecting Zones' or 'Exploration, Salvage & Codex',
        options = options,
    })
    lib.showContext('srp_explore_main')
end

RegisterCommand(SRPExplorationConfig.command, function() openExploreMenu(false) end, false)
RegisterCommand(SRPExplorationConfig.detectCommand, function() openExploreMenu(true) end, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPExplorationConfig.command, 'Browse shipwreck salvage nodes, treasure trails, and relic codex')
TriggerEvent('chat:addSuggestion', '/' .. SRPExplorationConfig.detectCommand, 'Sweep shoreline and wilderness metal-detecting zones')

AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    if lib.getOpenContextMenu and lib.getOpenContextMenu() == 'srp_explore_main' then
        lib.hideContext(false)
    end
end)
