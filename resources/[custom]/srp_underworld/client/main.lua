-- Event/zone-driven client for srp_underworld (0.00 ms idle — zero tick loops).

local createdZones = {}
local activeBlip = nil
local contactPoint = nil
local contactPed = nil
local opsPoint = nil
local opsProp = nil

local function clearOpsNode()
    if opsPoint then pcall(function() opsPoint:remove() end); opsPoint = nil end
    if opsProp and DoesEntityExist(opsProp) then
        pcall(function() exports.ox_target:removeLocalEntity(opsProp) end)
        DeleteEntity(opsProp)
        opsProp = nil
    end
end

local function executeOpsStage(stageNum, totalStages, stageLabel, coords)
    local approach = 'fast'
    local checks = { 'easy', 'medium' }
    if stageNum == 2 then
        local pick = lib.alertDialog({
            header = 'Choose Breach Approach',
            content = '**Quiet Spoof** (harder calibration hack — low-priority CAD anomaly) vs. **Fast Override** (quick hack — urgent priority-1 LEO alert).',
            centered = true,
            cancel = true,
            labels = { confirm = 'Quiet Spoof', cancel = 'Fast Override' },
        })
        if pick == 'confirm' then
            approach = 'quiet'
            checks = { 'medium', 'medium', 'easy' }
        else
            approach = 'fast'
            checks = { 'easy' }
        end
    end
    local ped = cache and cache.ped or PlayerPedId()
    TaskStartScenarioInPlace(ped, 'WORLD_HUMAN_STAND_MOBILE', 0, true)
    local okSkill = lib.skillCheck(checks, { 'w', 'a', 's', 'd' })
    local done = okSkill and (lib.progressBar({
        duration = approach == 'quiet' and 5200 or 3200,
        label = stageLabel or 'Working relay objective...',
        useWhileDead = false,
        canCancel = true,
        disable = { move = true, car = true, combat = true },
    }) == true) or false
    ClearPedTasks(ped)
    if not done then
        pcall(PlaySoundFrontend, -1, 'Hack_Failed', 'DLC_HEIST_BIOLAB_PREP_HACKING_SOUNDS', false)
        lib.notify({ title = 'Contract Stage', description = 'Calibration aborted — retry when clear.', type = 'error' })
        return
    end
    local r = lib.callback.await('srp_underworld:advanceContract', false, approach)
    if r and r.ok then
        pcall(PlaySoundFrontend, -1, 'Hack_Success', 'DLC_HEIST_BIOLAB_PREP_HACKING_SOUNDS', false)
        if r.completed then
            clearOpsNode()
            setContractBlip(nil)
        elseif r.coords then
            setContractBlip(r.coords, '[OPS] ' .. r.stageLabel, 1)
            local pos = vec3(r.coords.x + 0.0, r.coords.y + 0.0, r.coords.z + 0.0)
            clearOpsNode()
            opsPoint = lib.points.new({
                coords = pos,
                distance = 60.0,
                onEnter = function()
                    if opsProp and DoesEntityExist(opsProp) then return end
                    local h = joaat('prop_cs_heist_bag_02')
                    if lib.requestModel(h, 3000) then
                        local obj = CreateObject(h, pos.x, pos.y, pos.z - 0.9, false, false, false)
                        PlaceObjectOnGroundProperly(obj)
                        FreezeEntityPosition(obj, true)
                        SetModelAsNoLongerNeeded(h)
                        exports.ox_target:addLocalEntity(obj, {
                            { name = 'srp_uw_ops_node', icon = 'fa-solid fa-microchip', label = r.stageLabel, onSelect = function() executeOpsStage(r.stage, r.totalStages, r.stageLabel, r.coords) end },
                        })
                        opsProp = obj
                    end
                end,
                onExit = function()
                    if opsProp and DoesEntityExist(opsProp) then
                        pcall(function() exports.ox_target:removeLocalEntity(opsProp) end)
                        DeleteEntity(opsProp)
                        opsProp = nil
                    end
                end,
            })
        end
    elseif coords then
        setContractBlip(coords, '[OPS] ' .. tostring(stageLabel), 1)
    end
    lib.notify({ title = 'Syndicate Contract', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error', duration = 7500 })
end

local function setContractBlip(coords, label, color)
    if activeBlip and DoesBlipExist(activeBlip) then RemoveBlip(activeBlip) end
    activeBlip = nil
    if not coords then return end
    activeBlip = AddBlipForCoord(coords.x + 0.0, coords.y + 0.0, coords.z + 0.0)
    SetBlipSprite(activeBlip, 225)
    SetBlipColour(activeBlip, color or 1)
    SetBlipScale(activeBlip, 0.95)
    SetBlipRoute(activeBlip, true)
    BeginTextCommandSetBlipName('STRING')
    AddTextComponentSubstringPlayerName(label)
    EndTextCommandSetBlipName(activeBlip)
end

local function openBlackMarketMenu()
    local res = lib.callback.await('srp_underworld:getMarketCatalog', false)
    if not res or not res.ok then
        lib.notify({ title = 'Black Market', description = (res and res.message) or 'Unavailable.', type = 'error' })
        return
    end
    local options = {}
    for _, it in ipairs(res.items or {}) do
        options[#options + 1] = {
            title = ('%s — $%d cash (Stock: %d)'):format(it.label, it.price, it.stock),
            icon = it.icon or 'box',
            disabled = it.stock <= 0,
            onSelect = function()
                local buy = lib.callback.await('srp_underworld:buyMarketItem', false, it.item, 1)
                lib.notify({ title = 'Black Market', description = buy and buy.message or 'Done', type = buy and buy.ok and 'success' or 'error' })
                openBlackMarketMenu()
            end,
        }
    end
    lib.registerContext({ id = 'srp_bm_menu', title = ('Underground Contact [%s scarcity]'):format(tostring(res.scarcity)), options = options })
    lib.showContext('srp_bm_menu')
end

local function openCraftingMenu()
    local options = {}
    for _, rec in ipairs(SRPUnderworldConfig.recipes) do
        local parts = {}
        for _, inp in ipairs(rec.inputs) do
            parts[#parts + 1] = ('%dx %s'):format(inp.qty, inp.label)
        end
        options[#options + 1] = {
            title = rec.label,
            description = 'Requires: ' .. table.concat(parts, ' + '),
            icon = 'wrench',
            onSelect = function()
                local ok = lib.progressBar({
                    duration = 4000,
                    label = 'Fabricating ' .. rec.label .. '...',
                    canCancel = true,
                    disable = { move = true, car = true, combat = true },
                })
                if not ok then return end
                local res = lib.callback.await('srp_underworld:craft', false, rec.id)
                lib.notify({ title = 'Workbench', description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error' })
            end,
        }
    end
    lib.registerContext({ id = 'srp_uw_craft', title = 'Underground Crafting Bench', options = options })
    lib.showContext('srp_uw_craft')
end

local function openBoostMenu()
    local st = lib.callback.await('srp_underworld:getBoostStatus', false)
    if not st then return end
    local options = {}

    if st.active then
        local a = st.active
        options[#options + 1] = {
            title = ('ACTIVE: Class %s %s [%s]'):format(a.tier, a.model:upper(), a.plate),
            description = a.claimedKeys and ('Deliver to: ' .. a.dropoff.label) or ('Pickup at: ' .. a.pickup.label),
            icon = 'car-burst',
            iconColor = '#fa5252',
            readOnly = true,
        }
        if not a.claimedKeys then
            options[#options + 1] = {
                title = 'Bypass Ignition (stand next to target car)',
                icon = 'microchip',
                onSelect = function()
                    local passed = lib.skillCheck({ 'easy', 'medium' }, { 'w', 'a', 's', 'd' })
                    if not passed then
                        lib.notify({ title = 'Boost Hack', description = 'Bypass failed — try again!', type = 'error' })
                        return
                    end
                    local res = lib.callback.await('srp_underworld:hackBoostVehicle', false)
                    lib.notify({ title = 'Boost Contract', description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error' })
                    if res and res.ok and res.dropoff then
                        setContractBlip(res.dropoff, '[DROP] ' .. res.dropoff.label, 2)
                    end
                end,
            }
            options[#options + 1] = {
                title = 'Set GPS -> Pickup: ' .. a.pickup.label,
                icon = 'location-dot',
                onSelect = function() setContractBlip(a.pickup, '[BOOST] ' .. a.model:upper(), 1) end,
            }
        else
            options[#options + 1] = {
                title = 'Deliver Boosted Vehicle Here',
                icon = 'flag-checkered',
                iconColor = '#40c057',
                onSelect = function()
                    local res = lib.callback.await('srp_underworld:deliverBoost', false)
                    lib.notify({ title = 'Boost Delivery', description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error', duration = 7000 })
                    if res and res.ok then setContractBlip(nil) end
                end,
            }
            options[#options + 1] = {
                title = 'Set GPS -> Drop-off: ' .. a.dropoff.label,
                icon = 'location-dot',
                onSelect = function() setContractBlip(a.dropoff, '[DROP] ' .. a.dropoff.label, 2) end,
            }
        end
        options[#options + 1] = {
            title = 'Abandon Contract',
            icon = 'xmark',
            iconColor = '#fa5252',
            onSelect = function()
                local res = lib.callback.await('srp_underworld:cancelBoost', false)
                setContractBlip(nil)
                lib.notify({ title = 'Boost Contract', description = res and res.message or 'Done', type = 'inform' })
            end,
        }
    else
        for _, t in ipairs(st.tiers or {}) do
            local req = ('Lvl %d | Min LEO: %d (Online: %d) | Base ~$%d'):format(t.minLevel, t.minPolice, st.onlinePolice or 0, t.basePay)
            options[#options + 1] = {
                title = t.label,
                description = req,
                icon = 'key',
                disabled = (not t.unlocked) or (not t.policeMet),
                onSelect = function()
                    local res = lib.callback.await('srp_underworld:startBoost', false, t.tier)
                    lib.notify({ title = 'Boost Terminal', description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error', duration = 7000 })
                    if res and res.ok and res.contract and res.contract.pickup then
                        setContractBlip(res.contract.pickup, '[BOOST] ' .. res.contract.model:upper(), 1)
                    end
                end,
            }
        end
    end

    options[#options + 1] = {
        title = 'Street Rumor (Black Market Contact)',
        description = tostring(st.marketHint or 'Ask around the docks...'),
        icon = 'user-secret',
        readOnly = true,
    }
    lib.registerContext({ id = 'srp_boost_menu', title = ('Underground Terminal (Underworld Lvl %d)'):format(st.criminalLevel or 1), options = options })
    lib.showContext('srp_boost_menu')
end

local function openTurfsMenu()
    local data = lib.callback.await('srp_underworld:getTurfs', false)
    if not data then return end
    local options = {
        {
            title = data.playerGang and ('Your Gang: ' .. tostring(data.playerGangLabel)) or 'No Gang Affiliation',
            description = data.playerGang and 'Travel inside an unlocked zone to contest control.' or 'Join a gang to capture territories.',
            icon = 'skull',
            readOnly = true,
        },
    }
    for _, z in ipairs(data.zones or {}) do
        local cdText = z.cooldownRemainingSec > 0 and ('Locked %dm'):format(math.ceil(z.cooldownRemainingSec / 60)) or 'Open to Contest'
        options[#options + 1] = {
            title = ('%s — [%s]'):format(z.label, z.ownerLabel),
            description = ('Captures: %d | %s'):format(z.capturesCount, cdText),
            icon = 'flag',
            arrow = true,
            onSelect = function()
                local sub = {
                    {
                        title = 'Set GPS Waypoint',
                        icon = 'location-dot',
                        onSelect = function()
                            if z.coords then
                                SetNewWaypoint(z.coords.x + 0.0, z.coords.y + 0.0)
                                lib.notify({ title = 'GPS Set', description = z.label, type = 'inform' })
                            end
                        end,
                    },
                }
                if data.playerGang and z.ownerGang ~= data.playerGang and z.cooldownRemainingSec == 0 then
                    sub[#sub + 1] = {
                        title = 'Contest & Claim Territory',
                        icon = 'crosshairs',
                        iconColor = '#fa5252',
                        onSelect = function()
                            local st = lib.callback.await('srp_underworld:startTurfCapture', false, z.zoneId)
                            if not st or not st.ok then
                                lib.notify({ title = 'Turf War', description = (st and st.message) or 'Cannot capture.', type = 'error' })
                                return
                            end
                            local done = lib.progressBar({
                                duration = st.durationMs or 15000,
                                label = 'Claiming ' .. z.label .. '...',
                                canCancel = true,
                                disable = { car = true, combat = false },
                            })
                            if not done then return end
                            local fin = lib.callback.await('srp_underworld:finishTurfCapture', false, z.zoneId)
                            lib.notify({ title = 'Turf War', description = fin and fin.message or 'Done', type = fin and fin.ok and 'success' or 'error', duration = 7000 })
                        end,
                    }
                end
                lib.registerContext({ id = 'srp_turf_' .. z.zoneId, title = z.label, menu = 'srp_turfs_menu', options = sub })
                lib.showContext('srp_turf_' .. z.zoneId)
            end,
        }
    end
    lib.registerContext({ id = 'srp_turfs_menu', title = 'Gang Territories & Control', options = options })
    lib.showContext('srp_turfs_menu')
end

local benchPoints = {}
local activeUwPrompt = nil

local function hideUwPrompt(key)
    if key == nil or activeUwPrompt == key then
        if activeUwPrompt ~= nil then
            lib.hideTextUI()
            activeUwPrompt = nil
        end
    end
end

CreateThread(function()
    local spot = lib.callback.await('srp_underworld:getMarketSpot', false)
    if spot and spot.coords then
        local spPos = vec3(spot.coords.x, spot.coords.y, spot.coords.z)
        local mzid = exports.ox_target:addSphereZone({
            coords = spPos,
            radius = 2.6,
            options = {
                { name = 'srp_blackmarket_vendor', icon = 'fa-solid fa-user-secret', label = 'Speak to Underground Contact', onSelect = openBlackMarketMenu },
                {
                    name = 'srp_blackmarket_ops',
                    icon = 'fa-solid fa-file-contract',
                    label = 'Ask About Syndicate Contracts',
                    canInteract = function()
                        local ok, val = pcall(function() return exports.srp_config and exports.srp_config:GetFeatureFlag(SRPUnderworldConfig.expansionFlag or 'underworldExpansionEnabled') end)
                        return ok and val == true
                    end,
                    onSelect = function() ExecuteCommand(SRPUnderworldConfig.contractsCommand or 'contracts') end,
                },
            },
        })
        if mzid then createdZones[#createdZones + 1] = mzid end
        contactPoint = lib.points.new({
            coords = spPos,
            distance = 55.0,
            onEnter = function()
                if contactPed and DoesEntityExist(contactPed) then return end
                local h = joaat('g_m_y_lost_01')
                if lib.requestModel(h, 4000) then
                    local ped = CreatePed(4, h, spPos.x, spPos.y, spPos.z - 1.0, 0.0, false, true)
                    SetEntityAsMissionEntity(ped, true, false)
                    FreezeEntityPosition(ped, true)
                    SetEntityInvincible(ped, true)
                    SetBlockingOfNonTemporaryEvents(ped, true)
                    TaskStartScenarioInPlace(ped, 'WORLD_HUMAN_SMOKING', 0, true)
                    SetModelAsNoLongerNeeded(h)
                    contactPed = ped
                end
            end,
            onExit = function()
                hideUwPrompt('market')
                if contactPed and DoesEntityExist(contactPed) then DeleteEntity(contactPed) end
                contactPed = nil
            end,
            nearby = function(self)
                if self.currentDistance <= 2.5 and not IsNuiFocused() and not IsPauseMenuActive() then
                    if activeUwPrompt ~= 'market' then
                        activeUwPrompt = 'market'
                        lib.showTextUI('[E] - Speak to Underground Contact', { icon = 'user-secret' })
                    end
                    if IsControlJustReleased(0, 38) then
                        hideUwPrompt('market')
                        openBlackMarketMenu()
                    end
                else
                    hideUwPrompt('market')
                end
            end,
        })
    end

    for _, b in ipairs(SRPUnderworldConfig.craftingBenches) do
        local bzid = exports.ox_target:addSphereZone({
            coords = b.coords,
            radius = 2.6,
            options = {
                { name = 'srp_bench_' .. b.id, icon = 'fa-solid fa-wrench', label = 'Use ' .. b.label, onSelect = openCraftingMenu },
            },
        })
        if bzid then createdZones[#createdZones + 1] = bzid end
        local bKey = 'bench_' .. b.id
        benchPoints[#benchPoints + 1] = lib.points.new({
            coords = b.coords,
            distance = 12.0,
            nearby = function(self)
                DrawMarker(2, b.coords.x, b.coords.y, b.coords.z + 0.1, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.22, 0.22, 0.18, 250, 176, 5, 190, false, true, 2, false, nil, nil, false)
                if self.currentDistance <= 2.6 and not IsNuiFocused() and not IsPauseMenuActive() then
                    if activeUwPrompt ~= bKey then
                        activeUwPrompt = bKey
                        lib.showTextUI('[E] - Use ' .. b.label, { icon = 'wrench' })
                    end
                    if IsControlJustReleased(0, 38) then
                        hideUwPrompt(bKey)
                        openCraftingMenu()
                    end
                else
                    hideUwPrompt(bKey)
                end
            end,
            onExit = function() hideUwPrompt(bKey) end,
        })
    end
end)

local function openContractsMenu()
    local data = lib.callback.await('srp_underworld:getContracts', false)
    if not data or not data.enabled then
        lib.notify({ title = 'Syndicate Contracts', description = (data and data.message) or 'Currently disabled.', type = 'inform' })
        return
    end
    local options = {}
    if data.active then
        local a = data.active
        options[#options + 1] = {
            title = ('ACTIVE (%d/%d): %s'):format(a.stage, a.totalStages, a.label),
            description = a.stageLabel,
            icon = 'user-secret',
            onSelect = function()
                executeOpsStage(a.stage, a.totalStages, a.stageLabel, a.coords)
            end,
        }
        options[#options + 1] = {
            title = 'Cancel Active Contract',
            icon = 'xmark',
            iconColor = '#fa5252',
            onSelect = function()
                lib.callback.await('srp_underworld:cancelContract', false)
                clearOpsNode()
                setContractBlip(nil)
                lib.notify({ title = 'Syndicate Contracts', description = 'Cancelled.', type = 'inform' })
            end,
        }
    else
        for i = 1, #(data.contracts or {}) do
            local c = data.contracts[i]
            options[#options + 1] = {
                title = ('%s (~$%d base)'):format(c.label, c.basePay),
                description = ('3 stages | Lvl %d | Min LEO: %d (Online: %d)'):format(c.minLevel, c.minPolice, data.onlinePolice or 0),
                icon = 'file-contract',
                disabled = (not c.unlocked) or (not c.policeMet),
                onSelect = function()
                    local r = lib.callback.await('srp_underworld:startContract', false, c.id)
                    lib.notify({ title = c.label, description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error', duration = 7000 })
                    if r and r.ok and r.coords then setContractBlip(r.coords, '[OPS] ' .. r.stageLabel, 1) end
                end,
            }
        end
    end
    for i = 1, #(data.objectives or {}) do
        local obj = data.objectives[i]
        local ready = (obj.progress >= obj.target) and not obj.claimed
        options[#options + 1] = {
            title = ('[GANG] %s (%d/%d)'):format(obj.label, obj.progress, obj.target),
            description = obj.claimed and 'Already claimed this week.' or (obj.description .. (' | Reward: $%d cash'):format(obj.rewardCash)),
            icon = obj.claimed and 'circle-check' or (ready and 'gift' or 'flag'),
            readOnly = not ready,
            onSelect = ready and function()
                local r = lib.callback.await('srp_underworld:claimGangObjective', false, obj.id)
                lib.notify({ title = 'Gang Objective', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                openContractsMenu()
            end or nil,
        }
    end
    lib.registerContext({ id = 'srp_uw_contracts', title = 'Syndicate Contracts & Gang Goals', options = options })
    lib.showContext('srp_uw_contracts')
end

RegisterCommand(SRPUnderworldConfig.boostCommand, openBoostMenu, false)
RegisterCommand(SRPUnderworldConfig.turfsCommand, openTurfsMenu, false)
RegisterCommand(SRPUnderworldConfig.contractsCommand or 'contracts', openContractsMenu, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPUnderworldConfig.boostCommand, 'Open underground vehicle boosting contracts & black market rumors')
TriggerEvent('chat:addSuggestion', '/' .. SRPUnderworldConfig.turfsCommand, 'View gang territory ownership & contest open turfs')
TriggerEvent('chat:addSuggestion', '/' .. (SRPUnderworldConfig.contractsCommand or 'contracts'), 'View rotating 3-stage underworld contracts & weekly gang objectives')

AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    clearOpsNode()
    if contactPed and DoesEntityExist(contactPed) then DeleteEntity(contactPed); contactPed = nil end
    hideUwPrompt(nil)
    if contactPoint then pcall(function() contactPoint:remove() end); contactPoint = nil end
    for i = 1, #benchPoints do pcall(function() benchPoints[i]:remove() end) end
    setContractBlip(nil)
    for i = 1, #createdZones do
        pcall(function() exports.ox_target:removeZone(createdZones[i]) end)
    end
end)
