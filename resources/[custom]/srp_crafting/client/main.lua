-- SPDX-License-Identifier: GPL-3.0-or-later
-- Event- and lib.points-driven client UI for srp_crafting (0.00 ms idle — zero tick loops).
-- Lazily streams crafting station stewards & workbenches within 65m, provides ox_target + [E],
-- skillCheck + progressBar crafting polish, and home property workbench management (/craft, /workbench).

local createdBlips = {}
local streamPoints = {}
local spawnedEntities = {}
local activePromptKey = nil
local busy = false

local function isFlagOn()
    local ok, val = pcall(function()
        return exports.srp_config and exports.srp_config:GetFeatureFlag(SRPCraftingConfig.featureFlag or 'craftingEnabled')
    end)
    if not ok or val == nil then return true end
    return val == true
end

local function playSfx(name, set)
    pcall(PlaySoundFrontend, -1, name, set, false)
end

local function setGps(coords, label)
    if not coords then return end
    SetNewWaypoint(coords.x + 0.0, coords.y + 0.0)
    lib.notify({ title = 'GPS Set', description = label or 'Crafting Station', type = 'inform' })
end

local function hidePrompt(key)
    if key == nil or activePromptKey == key then
        if activePromptKey ~= nil then
            lib.hideTextUI()
            activePromptKey = nil
        end
    end
end

local function formatInputs(inputs)
    local parts = {}
    for i = 1, #(inputs or {}) do
        local inp = inputs[i]
        parts[#parts + 1] = ('%s %d/%d'):format(inp.label, inp.have or 0, inp.qty)
    end
    return table.concat(parts, ' | ')
end

local function runCraft(recipe, stationLabel, refreshFn)
    if busy then return end
    local inp = lib.inputDialog('Craft ' .. recipe.label, {
        { type = 'number', label = 'Batches (1–' .. tostring(SRPCraftingConfig.maxBatch or 5) .. ')', default = 1, min = 1, max = SRPCraftingConfig.maxBatch or 5, required = true },
    })
    if not inp then return end
    local batches = math.floor(tonumber(inp[1]) or 1)

    busy = true
    local ped = cache and cache.ped or PlayerPedId()
    local scen = recipe.discipline == 'culinary' and 'PROP_HUMAN_BBQ' or 'WORLD_HUMAN_HAMMERING'
    TaskStartScenarioInPlace(ped, scen, 0, true)

    local check = (recipe.minLevel or 1) >= 4 and { 'easy', 'medium', 'medium' } or { 'easy', 'medium' }
    local passed = lib.skillCheck(check, { 'w', 'a', 's', 'd' })
    local done = false
    if passed then
        done = lib.progressBar({
            duration = math.min(9500, (recipe.durationMs or 3500) + ((batches - 1) * 900)),
            label = ('Crafting %dx %s at %s...'):format(batches * recipe.outputQty, recipe.label, stationLabel or 'Workbench'),
            useWhileDead = false,
            canCancel = true,
            disable = { move = true, car = true, combat = true },
        }) == true
    else
        playSfx('CHECKPOINT_MISSED', 'HUD_MINI_GAME_SOUNDSET')
        lib.notify({ title = 'Crafting', description = 'Missed the station rhythm — ingredients untouched.', type = 'error' })
    end
    ClearPedTasks(ped)
    busy = false
    if not done then return end

    local res = lib.callback.await('srp_crafting:craft', false, recipe.id, batches)
    if res and res.ok then
        playSfx('CHECKPOINT_NORMAL', 'HUD_MINI_GAME_SOUNDSET')
    end
    lib.notify({
        title = 'Crafting',
        description = (res and res.message) or 'Done.',
        type = (res and res.ok) and 'success' or 'error',
        duration = 7000,
    })
    if refreshFn then refreshFn() end
end

local openCraftingMenu

local function openDisciplineMenu(data, disciplineId)
    local station = nil
    for i = 1, #(data.stations or {}) do
        if data.stations[i].id == disciplineId then station = data.stations[i]; break end
    end
    if not station then return end

    local options = {
        {
            title = ('Station: %s (%s)'):format(station.label, station.accessibleNow and ('READY via ' .. tostring(station.accessMode)) or 'Set GPS'),
            description = ('Skill: %s Lv %d | Completed: %d | Masterworks: %d'):format(
                station.skill,
                station.skillLevel or 1,
                station.stats and station.stats.completed or 0,
                station.stats and station.stats.bonusYields or 0
            ),
            icon = 'location-dot',
            iconColor = station.accessibleNow and '#40c057' or '#fab005',
            onSelect = function() setGps(station.coords, station.label) end,
        },
    }

    for i = 1, #(data.recipes or {}) do
        local r = data.recipes[i]
        if r.discipline == disciplineId then
            local canCraft = station.accessibleNow and r.unlocked and r.hasInputs
            local statusTag = not r.unlocked and (' [Requires ' .. r.skill .. ' Lv ' .. r.minLevel .. ']')
                or (not r.hasInputs and ' [Missing Mats]')
                or (not station.accessibleNow and ' [Walk to Station/Home Bench]')
                or ' [READY]'
            local stockTag = r.stockedAt and (' | Stocks /biz: ' .. r.stockedAt) or ''
            options[#options + 1] = {
                title = ('%s (x%d)%s'):format(r.label, r.outputQty, statusTag),
                description = formatInputs(r.inputs) .. stockTag,
                icon = station.icon or 'hammer',
                iconColor = canCraft and '#40c057' or (r.unlocked and '#fab005' or '#fa5252'),
                disabled = not canCraft,
                onSelect = function()
                    runCraft(r, station.label, function() openCraftingMenu(disciplineId) end)
                end,
            }
        end
    end

    lib.registerContext({
        id = 'srp_craft_disc_' .. disciplineId,
        title = station.disciplineLabel,
        menu = 'srp_craft_main',
        options = options,
    })
    lib.showContext('srp_craft_disc_' .. disciplineId)
end

local function openWorkbenchMenu(data)
    local options = {
        {
            title = 'How Home Workbenches Work',
            description = 'Own any property via real estate, craft/buy a Home Workshop Bench Kit, and install it for private crafting. Upgrade to Tier 2 with a Business Expansion Crate for Industrial + +8% masterwork yield!',
            icon = 'house-chimney',
            readOnly = true,
        },
    }

    local props = data.properties or {}
    if #props == 0 then
        options[#options + 1] = {
            title = 'No Owned Properties Yet',
            description = 'Purchase a home or garage through Real Estate to install your own private crafting bench.',
            icon = 'key',
            readOnly = true,
        }
    else
        for i = 1, #props do
            local p = props[i]
            if not p.hasBench then
                options[#options + 1] = {
                    title = ('Install Home Bench — %s'):format(p.name),
                    description = p.isOwner and (data.hasBenchKit and 'Click while at/inside your property to install (consumes 1x Home Workshop Bench Kit).' or 'Requires 1x Home Workshop Bench Kit (Alta Fabrication Yard / Cypress Foundry).') or 'Only the property owner may install a bench.',
                    icon = 'screwdriver-wrench',
                    iconColor = (p.isOwner and data.hasBenchKit) and '#40c057' or '#fab005',
                    disabled = not p.isOwner,
                    onSelect = function()
                        local r = lib.callback.await('srp_crafting:installHomeBench', false, p.id)
                        if r and r.ok then playSfx('CHECKPOINT_NORMAL', 'HUD_MINI_GAME_SOUNDSET') end
                        lib.notify({ title = 'Home Workbench', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error', duration = 7000 })
                        openCraftingMenu(nil, true)
                    end,
                }
            else
                options[#options + 1] = {
                    title = ('%s — Tier %d Home Bench Active'):format(p.name, p.benchTier),
                    description = p.benchTier >= 2 and 'ALL 5 disciplines unlocked + +8% masterwork yield bonus!' or 'Tier 1 active (Smelting, Mechanical, Outfitter, Culinary). Click to upgrade to Tier 2 (1x Business Expansion Crate).',
                    icon = 'bench',
                    iconColor = '#40c057',
                    onSelect = function()
                        if p.benchTier >= 2 then
                            openCraftingMenu()
                            return
                        end
                        if not p.isOwner then
                            lib.notify({ title = 'Home Workbench', description = 'Only the property owner can upgrade this bench.', type = 'inform' })
                            return
                        end
                        local r = lib.callback.await('srp_crafting:upgradeHomeBench', false, p.id)
                        if r and r.ok then playSfx('CHECKPOINT_NORMAL', 'HUD_MINI_GAME_SOUNDSET') end
                        lib.notify({ title = 'Home Workbench', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error', duration = 7000 })
                        openCraftingMenu(nil, true)
                    end,
                }
            end
        end
    end

    lib.registerContext({
        id = 'srp_craft_benches',
        title = 'Owned Property Home Workbenches',
        menu = 'srp_craft_main',
        options = options,
    })
    lib.showContext('srp_craft_benches')
end

openCraftingMenu = function(focusDiscipline, focusBench)
    local data = lib.callback.await('srp_crafting:getOverview', false)
    if not data or not data.enabled then
        lib.notify({ title = 'Crafting', description = (data and data.message) or 'Crafting is currently disabled.', type = 'inform' })
        return
    end
    if focusBench then
        openWorkbenchMenu(data)
        return
    end
    if focusDiscipline then
        openDisciplineMenu(data, focusDiscipline)
        return
    end

    local options = {
        {
            title = ('Owned Home Workbenches (%d installed)'):format(#(data.benches or {})),
            description = data.hasArtisanCert and 'Master Artisan Certified (+10% masterwork yield) | Manage private property benches.' or 'Install/upgrade a permanent crafting bench inside any owned home (/certs for Master Artisan +10%).',
            icon = 'house-chimney',
            iconColor = #(data.benches or {}) > 0 and '#40c057' or '#339af0',
            arrow = true,
            onSelect = function() openWorkbenchMenu(data) end,
        },
    }

    for i = 1, #(data.stations or {}) do
        local s = data.stations[i]
        options[#options + 1] = {
            title = ('%s%s'):format(s.disciplineLabel, s.accessibleNow and ' [NEARBY]' or ''),
            description = ('%s | %s Lv %d'):format(s.description, s.skill, s.skillLevel or 1),
            icon = s.icon or 'hammer',
            iconColor = s.accessibleNow and '#40c057' or nil,
            arrow = true,
            onSelect = function() openDisciplineMenu(data, s.id) end,
        }
    end

    lib.registerContext({ id = 'srp_craft_main', title = 'City Crafting & Trade Stations', options = options })
    lib.showContext('srp_craft_main')
end

local function cleanupStation(key)
    local g = spawnedEntities[key]
    if not g then return end
    if g.ped and DoesEntityExist(g.ped) then
        pcall(function() exports.ox_target:removeLocalEntity(g.ped) end)
        DeleteEntity(g.ped)
    end
    if g.prop and DoesEntityExist(g.prop) then
        DeleteEntity(g.prop)
    end
    spawnedEntities[key] = nil
end

local function registerStationPoint(st)
    local b = AddBlipForCoord(st.coords.x, st.coords.y, st.coords.z)
    SetBlipSprite(b, st.blip.sprite)
    SetBlipColour(b, st.blip.color)
    SetBlipScale(b, st.blip.scale or 0.72)
    SetBlipAsShortRange(b, true)
    BeginTextCommandSetBlipName('STRING')
    AddTextComponentSubstringPlayerName(st.label)
    EndTextCommandSetBlipName(b)
    createdBlips[#createdBlips + 1] = b

    local key = 'craft_' .. st.id
    local pt = lib.points.new({
        coords = vec3(st.coords.x, st.coords.y, st.coords.z),
        distance = 65.0,
        onEnter = function()
            if spawnedEntities[key] then return end
            local group = {}
            local phash = joaat(st.pedModel or 's_m_y_construct_01')
            if lib.requestModel(phash, 5000) then
                local ped = CreatePed(4, phash, st.coords.x, st.coords.y, st.coords.z - 1.0, st.heading or 0.0, false, true)
                SetEntityAsMissionEntity(ped, true, false)
                FreezeEntityPosition(ped, true)
                SetEntityInvincible(ped, true)
                SetBlockingOfNonTemporaryEvents(ped, true)
                if st.scenario then TaskStartScenarioInPlace(ped, st.scenario, 0, true) end
                SetModelAsNoLongerNeeded(phash)
                exports.ox_target:addLocalEntity(ped, {
                    { name = 'srp_craft_' .. st.id, icon = 'fa-solid fa-hammer', label = 'Craft: ' .. st.disciplineLabel, onSelect = function() openCraftingMenu(st.id) end },
                })
                group.ped = ped
            end
            if st.propModel then
                local ohash = joaat(st.propModel)
                if lib.requestModel(ohash, 3000) then
                    local rad = math.rad((st.heading or 0.0) + 90.0)
                    local obj = CreateObject(ohash, st.coords.x + math.cos(rad) * 1.6, st.coords.y + math.sin(rad) * 1.6, st.coords.z - 1.0, false, false, false)
                    FreezeEntityPosition(obj, true)
                    SetModelAsNoLongerNeeded(ohash)
                    group.prop = obj
                end
            end
            spawnedEntities[key] = group
        end,
        nearby = function(self)
            if self.currentDistance > 12.0 then
                hidePrompt(key)
                return
            end
            DrawMarker(2, st.coords.x, st.coords.y, st.coords.z + 0.15, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.25, 0.25, 0.2, 250, 176, 5, 200, false, true, 2, false, nil, nil, false)
            if self.currentDistance <= 2.6 and not busy and not IsNuiFocused() and not IsPauseMenuActive() and not IsPedInAnyVehicle(PlayerPedId(), false) then
                if activePromptKey ~= key then
                    activePromptKey = key
                    lib.showTextUI(('[E] - %s'):format(st.label), { icon = st.icon or 'hammer' })
                end
                if IsControlJustReleased(0, 38) then
                    hidePrompt(key)
                    openCraftingMenu(st.id)
                end
            else
                hidePrompt(key)
            end
        end,
        onExit = function()
            hidePrompt(key)
            cleanupStation(key)
        end,
    })
    streamPoints[#streamPoints + 1] = pt
end

CreateThread(function()
    if not isFlagOn() then return end
    for i = 1, #SRPCraftingConfig.stationOrder do
        local st = SRPCraftingConfig.stations[SRPCraftingConfig.stationOrder[i]]
        if st then registerStationPoint(st) end
    end
end)

RegisterCommand(SRPCraftingConfig.command, function() openCraftingMenu() end, false)
RegisterCommand(SRPCraftingConfig.workbenchCommand, function() openCraftingMenu(nil, true) end, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPCraftingConfig.command, 'Open City Crafting & Trade Stations (Smelting, Mechanical, Outfitter, Culinary, Industrial)')
TriggerEvent('chat:addSuggestion', '/' .. SRPCraftingConfig.workbenchCommand, 'Manage owned property Home Workshop Benches')

RegisterNetEvent('QBCore:Client:OnPlayerUnload', function() hidePrompt(nil) end)
AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    hidePrompt(nil)
    for key in pairs(spawnedEntities) do cleanupStation(key) end
    for i = 1, #streamPoints do pcall(function() streamPoints[i]:remove() end) end
    for i = 1, #createdBlips do if DoesBlipExist(createdBlips[i]) then RemoveBlip(createdBlips[i]) end end
end)
