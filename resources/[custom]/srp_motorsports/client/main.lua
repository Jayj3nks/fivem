-- SPDX-License-Identifier: GPL-3.0-or-later
-- Command-driven client UI for srp_motorsports (0.00 ms idle — zero tick loops).

local function setGps(coords, label)
    if not coords then return end
    SetNewWaypoint(coords.x + 0.0, coords.y + 0.0)
    lib.notify({ title = 'Motorsport GPS', description = label or 'Gate', type = 'inform' })
end

local function openLeagueMenu(vClass)
    local data = lib.callback.await('srp_motorsports:getOverview', false, vClass or 'A')
    if not data or not data.enabled then
        lib.notify({ title = 'Motorsport League', description = (data and data.message) or 'Currently disabled.', type = 'inform' })
        return
    end
    local options = {}
    if data.activeTrial then
        local a = data.activeTrial
        options[#options + 1] = {
            title = ('Check In: %s (CP %d/%d)'):format(a.label, a.nextCp, a.totalCp),
            description = 'Click once inside the marked checkpoint gate.',
            icon = 'flag-checkered',
            onSelect = function()
                local r = lib.callback.await('srp_motorsports:hitCheckpoint', false, a.nextCp)
                lib.notify({ title = a.label, description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error', duration = 7000 })
                if r and r.ok and r.coords then setGps(r.coords, ('Checkpoint %d/%d'):format(r.nextCp, r.totalCp))
                elseif a.coords then setGps(a.coords, ('Checkpoint %d/%d'):format(a.nextCp, a.totalCp)) end
            end,
        }
    else
        for tid, tr in pairs(SRPMotorsportsConfig.tracks) do
            options[#options + 1] = {
                title = ('Start Time Trial: %s (Class %s)'):format(tr.label, data.vehicleClass),
                description = ('~%dm | %d checkpoints | Server-timed'):format(tr.distanceMeters, #tr.checkpoints),
                icon = 'stopwatch',
                onSelect = function()
                    local r = lib.callback.await('srp_motorsports:startTrial', false, tid, data.vehicleClass)
                    lib.notify({ title = tr.label, description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'inform' })
                    if r and r.coords then setGps(r.coords, 'Checkpoint 2')
                    elseif r and r.startCoords then setGps(r.startCoords, tr.label .. ' Start') end
                end,
            }
        end
    end
    options[#options + 1] = {
        title = ('Charter a Car Club ($%d bank)'):format(SRPMotorsportsConfig.clubCreationFee or 4000),
        icon = 'car',
        onSelect = function()
            local inp = lib.inputDialog('Charter Car Club', {
                { type = 'input', label = 'Club Name', min = 3, max = 44, required = true },
                { type = 'input', label = 'Tag (2–6 alphanumeric)', min = 2, max = 6, required = true },
            })
            if not inp then return end
            local r = lib.callback.await('srp_motorsports:createClub', false, inp[1], inp[2])
            lib.notify({ title = 'Car Clubs', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
        end,
    }
    for i = 1, math.min(5, #(data.standings or {})) do
        local s = data.standings[i]
        options[#options + 1] = {
            title = ('#%d %s — %d pts'):format(i, s.driver_name, s.points or 0),
            description = ('Class %s | Verified trials: %d'):format(data.vehicleClass, s.trials_completed or 0),
            icon = 'ranking-star',
            readOnly = true,
        }
    end
    lib.registerContext({ id = 'srp_motorsports_main', title = ('LS Motorsport League (%s | Class %s)'):format(data.season, data.vehicleClass), options = options })
    lib.showContext('srp_motorsports_main')
end

RegisterCommand(SRPMotorsportsConfig.command, function(_, args)
    openLeagueMenu(args and args[1] and tostring(args[1]):upper() or 'A')
end, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPMotorsportsConfig.command, 'Open LS Motorsport League standings, car clubs & time trials', {
    { name = 'class', help = 'S | A | B | C | D (default A)' },
})

AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    if lib.getOpenContextMenu and lib.getOpenContextMenu() == 'srp_motorsports_main' then
        lib.hideContext(false)
    end
end)
