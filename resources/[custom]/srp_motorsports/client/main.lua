-- SPDX-License-Identifier: GPL-3.0-or-later
-- Event- and point-driven client for srp_motorsports (0.00 ms idle outside active trials).
-- Spawns a lazy Race Marshal NPC via lib.points and physical drive-through checkpoint beacons during active runs.

local activePoint = nil
local activeBlip = nil
local activeNextCp = nil
local activeTotalCp = nil
local hittingCp = false
local marshalPoint = nil
local marshalPed = nil
local marshalBlip = nil

local function isFlagOn()
    local ok, val = pcall(function()
        return exports.srp_config and exports.srp_config:GetFeatureFlag(SRPMotorsportsConfig.featureFlag or 'motorsportLeaguesEnabled')
    end)
    return ok and val == true
end

local function clearTrialBeacon()
    if activePoint then
        pcall(function() activePoint:remove() end)
        activePoint = nil
    end
    if activeBlip and DoesBlipExist(activeBlip) then
        RemoveBlip(activeBlip)
    end
    activeBlip = nil
    activeNextCp = nil
    activeTotalCp = nil
    hittingCp = false
end

local function setGps(coords, label)
    if not coords then return end
    SetNewWaypoint(coords.x + 0.0, coords.y + 0.0)
    lib.notify({ title = 'Motorsport GPS', description = label or 'Gate', type = 'inform' })
end

local function mountCheckpointBeacon(coords, cpIdx, totalCp, trackLabel)
    clearTrialBeacon()
    if not coords then return end
    activeNextCp = cpIdx
    activeTotalCp = totalCp
    local pos = vec3(coords.x + 0.0, coords.y + 0.0, coords.z + 0.0)
    local isFinal = (cpIdx == totalCp)

    activeBlip = AddBlipForCoord(pos.x, pos.y, pos.z)
    SetBlipSprite(activeBlip, isFinal and 38 or 1)
    SetBlipColour(activeBlip, isFinal and 5 or 46)
    SetBlipScale(activeBlip, 1.0)
    SetBlipRoute(activeBlip, true)
    BeginTextCommandSetBlipName('STRING')
    AddTextComponentSubstringPlayerName(isFinal and ('[FINISH] ' .. trackLabel) or ('[CP %d/%d] %s'):format(cpIdx, totalCp, trackLabel))
    EndTextCommandSetBlipName(activeBlip)

    activePoint = lib.points.new({
        coords = pos,
        distance = 130.0,
        nearby = function(self)
            local r, g, b = isFinal and 250 or 255, isFinal and 204 or 146, isFinal and 21 or 43
            DrawMarker(1, self.coords.x, self.coords.y, self.coords.z - 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 12.0, 12.0, 3.2, r, g, b, 155, false, false, 2, false, nil, nil, false)
            DrawMarker(isFinal and 4 or 20, self.coords.x, self.coords.y, self.coords.z + 3.4, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 2.4, 2.4, 2.4, 255, 255, 255, 210, false, true, 2, false, nil, nil, false)
            if not hittingCp and self.currentDistance <= 14.5 then
                hittingCp = true
                local res = lib.callback.await('srp_motorsports:hitCheckpoint', false, cpIdx)
                if res and res.ok then
                    if res.finished then
                        clearTrialBeacon()
                        PlaySoundFrontend(-1, 'FIRST_PLACE', 'HUD_MINI_GAME_SOUNDSET', false)
                        lib.notify({ title = 'Time Trial Finish!', description = res.message, type = 'success', duration = 9000 })
                    else
                        PlaySoundFrontend(-1, 'CHECKPOINT_NORMAL', 'HUD_MINI_GAME_SOUNDSET', false)
                        lib.notify({ title = trackLabel, description = res.message, type = 'inform', duration = 3500 })
                        mountCheckpointBeacon(res.coords, res.nextCp, res.totalCp, trackLabel)
                    end
                elseif res and res.aborted then
                    clearTrialBeacon()
                    PlaySoundFrontend(-1, 'CHECKPOINT_MISSED', 'HUD_MINI_GAME_SOUNDSET', false)
                    lib.notify({ title = 'Trial Disqualified', description = res.message, type = 'error', duration = 8000 })
                else
                    hittingCp = false
                end
            end
        end,
    })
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
            title = ('ACTIVE: %s [%s / Class %s] — CP %d/%d'):format(a.label, tostring(a.modelName or ''):upper(), a.vehicleClass, a.nextCp, a.totalCp),
            description = 'Drive straight through the lit glowing checkpoint beacon (auto-detects on pass).',
            icon = 'flag-checkered',
            onSelect = function()
                if a.coords then
                    mountCheckpointBeacon(a.coords, a.nextCp, a.totalCp, a.label)
                    setGps(a.coords, ('Checkpoint %d/%d'):format(a.nextCp, a.totalCp))
                end
            end,
        }
        options[#options + 1] = {
            title = 'Cancel Active Time Trial',
            icon = 'xmark',
            iconColor = '#fa5252',
            onSelect = function()
                lib.callback.await('srp_motorsports:cancelTrial', false)
                clearTrialBeacon()
                lib.notify({ title = 'Motorsport League', description = 'Time trial cancelled.', type = 'inform' })
            end,
        }
    else
        for tid, tr in pairs(SRPMotorsportsConfig.tracks) do
            options[#options + 1] = {
                title = ('Start Time Trial: %s'):format(tr.label),
                description = ('%d drive-through gates | Class auto-detected server-side from your vehicle'):format(#tr.checkpoints),
                icon = 'stopwatch',
                onSelect = function()
                    local r = lib.callback.await('srp_motorsports:startTrial', false, tid)
                    lib.notify({ title = tr.label, description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'inform', duration = 7000 })
                    if r and r.ok and r.coords then
                        PlaySoundFrontend(-1, 'GO', 'HUD_MINI_GAME_SOUNDSET', false)
                        mountCheckpointBeacon(r.coords, r.nextCp, r.totalCp, tr.label)
                    elseif r and r.startCoords then
                        setGps(r.startCoords, tr.label .. ' Start Gate')
                    end
                end,
            }
        end
    end

    options[#options + 1] = {
        title = ('Charter a Car Club ($%d bank)'):format(SRPMotorsportsConfig.clubCreationFee or 4000),
        description = 'Uses standard bank funds (no alternative racing currency).',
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

    if #(data.clubs or {}) > 0 then
        options[#options + 1] = {
            title = ('Car Clubs & Sponsorships (%d)'):format(#data.clubs),
            description = 'View active clubs; mechanic & cardealer staff can pledge official sponsorships.',
            icon = 'handshake',
            arrow = true,
            onSelect = function()
                local cOpts = {}
                for i = 1, #data.clubs do
                    local c = data.clubs[i]
                    local spText = c.sponsor_job and ('Sponsor: ' .. c.sponsor_job .. ' ($' .. tostring(c.sponsor_pledge or 0) .. ')') or 'Seeking sponsor'
                    cOpts[#cOpts + 1] = {
                        title = ('[%s] %s'):format(c.tag, c.name),
                        description = ('Lead: %s | %s'):format(c.owner_name, spText),
                        icon = 'flag',
                        onSelect = function()
                            local inp = lib.inputDialog('Sponsor ' .. c.name, {
                                { type = 'number', label = 'Amount ($ bank — mechanic/cardealer)', default = 1000, min = SRPMotorsportsConfig.minSponsorship, max = SRPMotorsportsConfig.maxSponsorship, required = true },
                            })
                            if not inp then return end
                            local r = lib.callback.await('srp_motorsports:sponsorClub', false, c.id, inp[1])
                            lib.notify({ title = 'Sponsorship', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                        end,
                    }
                end
                lib.registerContext({ id = 'srp_motorsports_clubs', title = 'Registered Car Clubs', menu = 'srp_motorsports_main', options = cOpts })
                lib.showContext('srp_motorsports_clubs')
            end,
        }
    end

    for i = 1, math.min(5, #(data.standings or {})) do
        local s = data.standings[i]
        options[#options + 1] = {
            title = ('#%d %s — %d pts'):format(i, s.driver_name, s.points or 0),
            description = ('Class %s | Scored trials: %d (cap %d/day/track)'):format(data.vehicleClass, s.trials_completed or 0, SRPMotorsportsConfig.maxScoredTrialsPerDay or 3),
            icon = 'ranking-star',
            readOnly = true,
        }
    end
    lib.registerContext({ id = 'srp_motorsports_main', title = ('LS Motorsport League (%s | Class %s)'):format(data.season, data.vehicleClass), options = options })
    lib.showContext('srp_motorsports_main')
end

local function cleanupMarshal()
    if marshalPed and DoesEntityExist(marshalPed) then
        pcall(function() exports.ox_target:removeLocalEntity(marshalPed, 'srp_ms_marshal') end)
        DeleteEntity(marshalPed)
    end
    marshalPed = nil
end

CreateThread(function()
    if not isFlagOn() or not SRPMotorsportsConfig.marshal then return end
    local m = SRPMotorsportsConfig.marshal
    marshalBlip = AddBlipForCoord(m.coords.x, m.coords.y, m.coords.z)
    SetBlipSprite(marshalBlip, 315)
    SetBlipColour(marshalBlip, 46)
    SetBlipScale(marshalBlip, 0.78)
    SetBlipAsShortRange(marshalBlip, true)
    BeginTextCommandSetBlipName('STRING')
    AddTextComponentSubstringPlayerName(m.label)
    EndTextCommandSetBlipName(marshalBlip)

    marshalPoint = lib.points.new({
        coords = vec3(m.coords.x, m.coords.y, m.coords.z),
        distance = 65.0,
        onEnter = function()
            if marshalPed and DoesEntityExist(marshalPed) then return end
            local hash = joaat(m.model)
            if lib.requestModel(hash, 5000) then
                marshalPed = CreatePed(4, hash, m.coords.x, m.coords.y, m.coords.z - 1.0, m.coords.w or 0.0, false, true)
                SetEntityAsMissionEntity(marshalPed, true, false)
                FreezeEntityPosition(marshalPed, true)
                SetEntityInvincible(marshalPed, true)
                SetBlockingOfNonTemporaryEvents(marshalPed, true)
                TaskStartScenarioInPlace(marshalPed, 'WORLD_HUMAN_CLIPBOARD', 0, true)
                SetModelAsNoLongerNeeded(hash)
                exports.ox_target:addLocalEntity(marshalPed, {
                    {
                        name = 'srp_ms_marshal',
                        icon = 'fa-solid fa-flag-checkered',
                        label = 'Speak to Race Marshal (Time Trials & Clubs)',
                        onSelect = function() openLeagueMenu('A') end,
                    },
                })
            end
        end,
        onExit = cleanupMarshal,
    })
end)

RegisterCommand(SRPMotorsportsConfig.command, function(_, args)
    openLeagueMenu(args and args[1] and tostring(args[1]):upper() or 'A')
end, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPMotorsportsConfig.command, 'Open LS Motorsport League standings, car clubs & time trials', {
    { name = 'class', help = 'S | A | B | C | D (default A)' },
})

RegisterNetEvent('QBCore:Client:OnPlayerUnload', clearTrialBeacon)
AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    clearTrialBeacon()
    cleanupMarshal()
    if marshalPoint then pcall(function() marshalPoint:remove() end); marshalPoint = nil end
    if marshalBlip and DoesBlipExist(marshalBlip) then RemoveBlip(marshalBlip); marshalBlip = nil end
    if lib.getOpenContextMenu and lib.getOpenContextMenu() == 'srp_motorsports_main' then
        lib.hideContext(false)
    end
end)
