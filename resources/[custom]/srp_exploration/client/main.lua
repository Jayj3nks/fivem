-- SPDX-License-Identifier: GPL-3.0-or-later
-- Immersive lib.points-driven client for srp_exploration (0.00 ms idle outside active signal hunt).
-- Streams physical shipwreck crates with ox_target, runs an interactive hot/cold audio-ping
-- shoreline metal-detector sweep with digging prop/skillcheck, and displays golden search-radius
-- blips + physical clue satchels for 3-stage treasure trails.

local busy = false
local streamPoints = {}
local spawnedProps = {}
local detectPoint = nil
local detectBlip = nil
local scannerObj = nil
local textUiShown = false
local trailRadiusBlip = nil
local trailPoint = nil
local trailProp = nil

local function isFlagOn()
    local ok, val = pcall(function()
        return exports.srp_config and exports.srp_config:GetFeatureFlag(SRPExplorationConfig.featureFlag or 'explorationEnabled')
    end)
    return ok and val == true
end

local function playSfx(name, set)
    pcall(PlaySoundFrontend, -1, name, set, false)
end

local function setGps(coords, label)
    if not coords then return end
    SetNewWaypoint(coords.x + 0.0, coords.y + 0.0)
    lib.notify({ title = 'GPS Set', description = label or 'Site', type = 'inform' })
end

local function clearDetectHunt()
    if detectPoint then pcall(function() detectPoint:remove() end); detectPoint = nil end
    if detectBlip and DoesBlipExist(detectBlip) then RemoveBlip(detectBlip); detectBlip = nil end
    if scannerObj and DoesEntityExist(scannerObj) then DeleteEntity(scannerObj); scannerObj = nil end
    if textUiShown then pcall(lib.hideTextUI); textUiShown = false end
end

local function clearTrailMarker()
    if trailPoint then pcall(function() trailPoint:remove() end); trailPoint = nil end
    if trailProp and DoesEntityExist(trailProp) then
        pcall(function() exports.ox_target:removeLocalEntity(trailProp) end)
        DeleteEntity(trailProp)
        trailProp = nil
    end
    if trailRadiusBlip and DoesBlipExist(trailRadiusBlip) then RemoveBlip(trailRadiusBlip); trailRadiusBlip = nil end
end

local function attachScannerProp()
    local ped = cache and cache.ped or PlayerPedId()
    local hash = joaat('w_am_digiscanner')
    if not lib.requestModel(hash, 2500) then return end
    local obj = CreateObject(hash, 0.0, 0.0, 0.0, false, false, false)
    AttachEntityToEntity(obj, ped, GetPedBoneIndex(ped, 57005), 0.14, 0.05, -0.02, -45.0, 10.0, 20.0, true, true, false, true, 1, true)
    SetModelAsNoLongerNeeded(hash)
    scannerObj = obj
end

local function runSalvageSweep(zoneId)
    if busy then return end
    local init = lib.callback.await('srp_exploration:startSalvage', false, zoneId)
    if not init or not init.ok then
        lib.notify({ title = 'Salvage', description = (init and init.message) or 'Move closer to the shipwreck.', type = 'error' })
        return
    end
    busy = true
    local ped = cache and cache.ped or PlayerPedId()
    local passed = lib.skillCheck({ 'easy', 'medium' }, { 'w', 'a', 's', 'd' })
    local done = false
    if passed then
        done = lib.progressBar({
            duration = (init.minDurationMs or 3000) + 600,
            label = 'Prying open ' .. init.label .. ' crate...',
            useWhileDead = false,
            canCancel = true,
            disable = { car = true, combat = true, move = true },
        }) == true
    else
        playSfx('CHECKPOINT_MISSED', 'HUD_MINI_GAME_SOUNDSET')
        lib.notify({ title = 'Salvage', description = 'Latch slipped — steady your grip and retry.', type = 'error' })
    end
    ClearPedTasks(ped)
    busy = false
    if not done then return end
    local res = lib.callback.await('srp_exploration:claimSalvage', false, zoneId, init.token)
    if res and res.ok then
        playSfx(res.relic and 'FIRST_PLACE' or 'CHECKPOINT_NORMAL', 'HUD_MINI_GAME_SOUNDSET')
    end
    lib.notify({
        title = 'Shipwreck Salvage',
        description = (res and res.message) or 'Nothing recovered.',
        type = (res and res.ok) and 'success' or 'error',
        duration = 8000,
    })
end

-- Interactive hot/cold shoreline signal hunt culminating in excavation & skill check
local function runDetectHunt(zoneId)
    if busy or detectPoint then
        clearDetectHunt()
        lib.notify({ title = 'Metal Detector', description = 'Cleared active detector sweep.', type = 'inform' })
        return
    end
    local init = lib.callback.await('srp_exploration:startDetect', false, zoneId)
    if not init or not init.ok then
        lib.notify({ title = 'Metal Detector', description = (init and init.message) or 'Travel to a shoreline zone first.', type = 'error' })
        return
    end
    local ped = cache and cache.ped or PlayerPedId()
    local origin = GetEntityCoords(ped)
    local angle = math.random() * (math.pi * 2.0)
    local distOffset = 9.0 + math.random() * 14.0
    local tx = origin.x + math.cos(angle) * distOffset
    local ty = origin.y + math.sin(angle) * distOffset
    local foundG, gz = GetGroundZFor_3dCoord(tx, ty, origin.z + 10.0, false)
    local target = vec3(tx, ty, foundG and gz or origin.z)
    local startedMs = GetGameTimer()
    local nextPingMs = 0

    attachScannerProp()
    detectBlip = AddBlipForRadius(target.x, target.y, target.z, 10.0)
    SetBlipColour(detectBlip, 46)
    SetBlipAlpha(detectBlip, 95)

    lib.notify({
        title = 'Signal Picked Up!',
        description = 'Follow the accelerating detector pings inside the amber ring to dig the target.',
        type = 'inform',
        duration = 7000,
    })

    detectPoint = lib.points.new({
        coords = target,
        distance = 60.0,
        nearby = function(self)
            local now = GetGameTimer()
            if (now - startedMs) > 42000 then
                clearDetectHunt()
                lib.notify({ title = 'Metal Detector', description = 'Lost faint signal — start another sweep.', type = 'inform' })
                return
            end
            local d = self.currentDistance
            if now >= nextPingMs then
                local interval = math.max(180, math.min(1300, math.floor(d * 52)))
                nextPingMs = now + interval
                playSfx(d <= 3.5 and 'Beep_Green' or 'Beep_Red', 'DLC_HEIST_HACKING_SNAKE_SOUNDS')
            end
            if d <= 6.0 then
                DrawMarker(25, target.x, target.y, target.z + 0.06, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.3, 1.3, 0.5, 250, 204, 21, 165, false, false, 2, false, nil, nil, false)
            end
            if d <= 2.6 and not busy then
                if not textUiShown then
                    textUiShown = true
                    lib.showTextUI('[E] Excavate Strong Signal')
                end
                if IsControlJustReleased(0, 38) then
                    clearDetectHunt()
                    busy = true
                    local p = cache and cache.ped or PlayerPedId()
                    TaskStartScenarioInPlace(p, 'WORLD_HUMAN_GARDENER_PLANT', 0, true)
                    local waitRem = math.max(1800, ((init.minDurationMs or 3000) + 250) - (GetGameTimer() - startedMs))
                    local okCheck = lib.skillCheck({ 'easy' }, { 'w', 'a', 's', 'd' })
                    local dug = okCheck and (lib.progressBar({
                        duration = waitRem,
                        label = 'Excavating buried metallic object...',
                        useWhileDead = false,
                        canCancel = true,
                        disable = { move = true, car = true, combat = true },
                    }) == true) or false
                    ClearPedTasks(p)
                    busy = false
                    if not dug then return end
                    local res = lib.callback.await('srp_exploration:claimDetect', false, zoneId, init.token)
                    if res and res.ok then
                        playSfx(res.relic and 'FIRST_PLACE' or 'CHECKPOINT_NORMAL', 'HUD_MINI_GAME_SOUNDSET')
                    end
                    lib.notify({
                        title = 'Metal Detector',
                        description = (res and res.message) or 'Nothing recovered.',
                        type = (res and res.ok) and 'success' or 'error',
                        duration = 8000,
                    })
                end
            elseif textUiShown then
                textUiShown = false
                lib.hideTextUI()
            end
        end,
        onExit = clearDetectHunt,
    })
end

local function mountTrailStage(trailId, stageNum)
    clearTrailMarker()
    local trail = nil
    for i = 1, #SRPExplorationConfig.trails do
        if SRPExplorationConfig.trails[i].id == trailId then trail = SRPExplorationConfig.trails[i]; break end
    end
    local st = trail and trail.stages and trail.stages[stageNum] or nil
    if not st then return end
    local pos = vec3(st.coords.x, st.coords.y, st.coords.z)
    trailRadiusBlip = AddBlipForRadius(pos.x, pos.y, pos.z, 55.0)
    SetBlipColour(trailRadiusBlip, 5)
    SetBlipAlpha(trailRadiusBlip, 85)
    SetNewWaypoint(pos.x, pos.y)

    trailPoint = lib.points.new({
        coords = pos,
        distance = 60.0,
        onEnter = function()
            if trailProp and DoesEntityExist(trailProp) then return end
            local h = joaat('prop_ld_case_01')
            if lib.requestModel(h, 3000) then
                local obj = CreateObject(h, pos.x, pos.y, pos.z - 0.9, false, false, false)
                PlaceObjectOnGroundProperly(obj)
                FreezeEntityPosition(obj, true)
                SetModelAsNoLongerNeeded(h)
                exports.ox_target:addLocalEntity(obj, {
                    {
                        name = 'srp_exp_trail_clue',
                        icon = 'fa-solid fa-scroll',
                        label = 'Inspect Hidden Trail Cache',
                        onSelect = function()
                            local r = lib.callback.await('srp_exploration:advanceTrail', false)
                            if r and r.ok then
                                playSfx(r.completed and 'FIRST_PLACE' or 'CHECKPOINT_NORMAL', 'HUD_MINI_GAME_SOUNDSET')
                                if r.completed then clearTrailMarker()
                                else mountTrailStage(trailId, r.stage) end
                            end
                            lib.notify({ title = 'Treasure Trail', description = (r and r.message) or 'Keep searching.', type = (r and r.ok) and 'success' or 'inform', duration = 10000 })
                        end,
                    },
                })
                trailProp = obj
            end
        end,
        onExit = function()
            if trailProp and DoesEntityExist(trailProp) then
                pcall(function() exports.ox_target:removeLocalEntity(trailProp) end)
                DeleteEntity(trailProp)
                trailProp = nil
            end
        end,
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
            progress = totalRelics > 0 and math.floor(((data.discoveredCount or 0) / totalRelics) * 100) or 0,
            colorScheme = 'yellow',
            icon = 'book-atlas',
            readOnly = true,
        },
    }

    if not focusDetect then
        if data.activeTrail then
            options[#options + 1] = {
                title = ('Active Clue (%d/%d): %s'):format(data.activeTrail.stage, data.activeTrail.totalStages, data.activeTrail.label),
                description = data.activeTrail.clue .. ' (Click to mark golden search area or inspect)',
                icon = 'scroll',
                onSelect = function()
                    mountTrailStage(data.activeTrail.trailId, data.activeTrail.stage)
                    local r = lib.callback.await('srp_exploration:advanceTrail', false)
                    if r and r.ok then
                        playSfx(r.completed and 'FIRST_PLACE' or 'CHECKPOINT_NORMAL', 'HUD_MINI_GAME_SOUNDSET')
                        if r.completed then clearTrailMarker()
                        else mountTrailStage(data.activeTrail.trailId, r.stage) end
                    end
                    lib.notify({ title = 'Treasure Trail', description = (r and r.message) or 'Search inside the golden radius blip for the hidden satchel.', type = (r and r.ok) and 'success' or 'inform', duration = 10000 })
                end,
            }
        else
            options[#options + 1] = {
                title = 'Start Rotating 3-Stage Treasure Trail',
                description = 'Spawns golden search zones & hidden clue satchels solo or with a /crew.',
                icon = 'map',
                onSelect = function()
                    local r = lib.callback.await('srp_exploration:startTrail', false)
                    if r and r.ok then
                        playSfx('CHECKPOINT_NORMAL', 'HUD_MINI_GAME_SOUNDSET')
                        mountTrailStage(r.trailId, r.stage)
                    end
                    lib.notify({ title = 'Treasure Trail', description = (r and r.message) or 'Started.', type = (r and r.ok) and 'success' or 'error', duration = 10000 })
                end,
            }
        end

        for i = 1, #(data.salvageSites or {}) do
            local s = data.salvageSites[i]
            local tag = s.claimedThisSlot and '[CLEARED] ' or (s.featured and '[FEATURED] ' or '')
            options[#options + 1] = {
                title = ('%sWreck: %s%s'):format(tag, s.label, s.deep and ' (Deep)' or ''),
                description = 'Dive with qbx_divegear and target the sunken crate (or use button below).',
                icon = 'anchor',
                onSelect = function()
                    local sub = {
                        { title = 'Salvage Crate Here', icon = 'magnifying-glass', disabled = s.claimedThisSlot, onSelect = function() runSalvageSweep(s.id) end },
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
            description = 'Starts an audio hot/cold scanner sweep & excavation minigame.',
            icon = 'magnet',
            onSelect = function()
                local sub = {
                    { title = detectPoint and 'Cancel Active Sweep' or 'Start Audio Detector Sweep Here', icon = 'play', onSelect = function() runDetectHunt(z.id) end },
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

CreateThread(function()
    if not isFlagOn() then return end
    for i = 1, #SRPExplorationConfig.salvageSites do
        local site = SRPExplorationConfig.salvageSites[i]
        local pt = lib.points.new({
            coords = site.coords,
            distance = 75.0,
            onEnter = function()
                if spawnedProps[site.id] and DoesEntityExist(spawnedProps[site.id]) then return end
                local h = joaat('prop_box_wood02a_pu')
                if lib.requestModel(h, 3000) then
                    local obj = CreateObject(h, site.coords.x, site.coords.y, site.coords.z, false, false, false)
                    FreezeEntityPosition(obj, true)
                    SetModelAsNoLongerNeeded(h)
                    exports.ox_target:addLocalEntity(obj, {
                        {
                            name = 'srp_exp_crate_' .. site.id,
                            icon = 'fa-solid fa-anchor',
                            label = 'Pry Open Salvage Crate',
                            onSelect = function() runSalvageSweep(site.id) end,
                        },
                    })
                    spawnedProps[site.id] = obj
                end
            end,
            onExit = function()
                local obj = spawnedProps[site.id]
                if obj and DoesEntityExist(obj) then
                    pcall(function() exports.ox_target:removeLocalEntity(obj) end)
                    DeleteEntity(obj)
                end
                spawnedProps[site.id] = nil
            end,
        })
        streamPoints[#streamPoints + 1] = pt
    end
end)

RegisterCommand(SRPExplorationConfig.command, function() openExploreMenu(false) end, false)
RegisterCommand(SRPExplorationConfig.detectCommand, function() openExploreMenu(true) end, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPExplorationConfig.command, 'Browse shipwreck salvage nodes, treasure trails, and relic codex')
TriggerEvent('chat:addSuggestion', '/' .. SRPExplorationConfig.detectCommand, 'Start an interactive metal-detector sweep at shoreline zones')

RegisterNetEvent('QBCore:Client:OnPlayerUnload', function()
    clearDetectHunt()
    clearTrailMarker()
end)

AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    clearDetectHunt()
    clearTrailMarker()
    for id, obj in pairs(spawnedProps) do
        if obj and DoesEntityExist(obj) then
            pcall(function() exports.ox_target:removeLocalEntity(obj) end)
            DeleteEntity(obj)
        end
        spawnedProps[id] = nil
    end
    for i = 1, #streamPoints do pcall(function() streamPoints[i]:remove() end) end
    if lib.getOpenContextMenu and lib.getOpenContextMenu() == 'srp_explore_main' then
        lib.hideContext(false)
    end
end)
