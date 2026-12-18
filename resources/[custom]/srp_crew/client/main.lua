-- SPDX-License-Identifier: GPL-3.0-or-later
-- Unified Gang Crew Recruiter NPCs (blips + [E] + ox_target) + San Andreas walk-up street recruiting.
-- Preserves non-droppable gear, ignores script/job NPCs & cops, and integrates with /squad orders.

local members = {} -- { { id, label, ped, blip, spawned } }
local orderMode = 'follow' -- 'follow' | 'guard'
local defensiveMode = true
local streetPromptEnabled = true
local cachedMaxSlots = 2
local squadGroupHash = nil

local recruiterBlips = {}
local recruiterPoints = {}
local recruiterPeds = {}
local activeRecruiterPrompt = nil

local promptTargetPed = nil
local promptShowing = false

local blockedPedTypes = {
    [6]  = true, -- COP
    [20] = true, -- MEDIC
    [21] = true, -- FIREMAN
    [27] = true, -- SWAT
    [28] = true, -- ANIMAL
    [29] = true, -- ARMY
}

local function hideStreetPrompt()
    if promptShowing then
        lib.hideTextUI()
        promptShowing = false
    end
    promptTargetPed = nil
end

local function hideRecruiterPrompt(key)
    if key == nil or activeRecruiterPrompt == key then
        if activeRecruiterPrompt ~= nil then
            lib.hideTextUI()
            activeRecruiterPrompt = nil
        end
    end
end

local function ensureRelGroup()
    if squadGroupHash then return squadGroupHash end
    local _, hash = AddRelationshipGroup('SRP_CREW_SQUAD')
    squadGroupHash = hash
    local playerRel = GetPedRelationshipGroupHash(cache.ped)
    SetRelationshipBetweenGroups(0, squadGroupHash, playerRel)
    SetRelationshipBetweenGroups(0, playerRel, squadGroupHash)
    SetRelationshipBetweenGroups(0, squadGroupHash, squadGroupHash)
    return squadGroupHash
end

local function refreshMaxSlots()
    local st = lib.callback.await('srp_crew:getState', false)
    if st and st.maxSlots then
        cachedMaxSlots = st.maxSlots
    end
    return st
end

local function isRecruitableStreetPed(ped)
    if not ped or ped == 0 or ped == cache.ped or not DoesEntityExist(ped) then return false end
    if IsPedAPlayer(ped) or not IsPedHuman(ped) then return false end
    if IsPedDeadOrDying(ped, true) or IsPedInAnyVehicle(ped, false) then return false end
    if IsEntityAMissionEntity(ped) then return false end
    if Entity(ped).state.srpCrewMember or Entity(ped).state.srpUndercoverCop then return false end
    if blockedPedTypes[GetPedType(ped)] then return false end
    if IsPedFleeing(ped) or IsPedInCombat(ped, cache.ped) then return false end
    return true
end

local function applyStance(ped)
    if not DoesEntityExist(ped) then return end
    if defensiveMode then
        SetBlockingOfNonTemporaryEvents(ped, false)
        SetPedCombatAttributes(ped, 46, true)
        SetPedCombatAttributes(ped, 5, true)
        SetPedCombatAbility(ped, 2)
        SetPedCombatMovement(ped, 2)
        SetPedFleeAttributes(ped, 0, false)
    else
        ClearPedTasks(ped)
        SetBlockingOfNonTemporaryEvents(ped, true)
        SetPedCombatAttributes(ped, 17, true)
    end
end

local function applyOrder(ped, idx)
    if not DoesEntityExist(ped) then return end
    local playerGroup = GetPedGroupIndex(cache.ped)
    if orderMode == 'follow' then
        SetPedAsGroupMember(ped, playerGroup)
        SetPedNeverLeavesGroup(ped, true)
        local angle = idx * 1.4
        TaskFollowToOffsetOfEntity(ped, cache.ped, math.cos(angle) * 2.2, -1.8 - (idx * 0.6), 0.0, 2.5, -1, 2.5, true)
    else
        RemovePedFromGroup(ped)
        local pos = GetEntityCoords(ped)
        ClearPedTasks(ped)
        TaskGuardCurrentPosition(ped, 12.0, 10.0, true)
        TaskTurnPedToFaceEntity(ped, cache.ped, 800)
        SetEntityCoordsNoOffset(ped, pos.x, pos.y, pos.z, false, false, false)
    end
end

local function boardVehicle(veh)
    if not veh or veh == 0 or not DoesEntityExist(veh) then return end
    local maxSeats = GetVehicleMaxNumberOfPassengers(veh)
    local seatIdx = 0
    for i = 1, #members do
        local ped = members[i].ped
        if DoesEntityExist(ped) and not IsPedDeadOrDying(ped, true) then
            while seatIdx < maxSeats and not IsVehicleSeatFree(veh, seatIdx) do
                seatIdx = seatIdx + 1
            end
            if seatIdx < maxSeats then
                TaskEnterVehicle(ped, veh, 10000, seatIdx, 2.5, 1, 0)
                seatIdx = seatIdx + 1
            end
        end
    end
end

local function dismissMember(index, notifyServer)
    local m = members[index]
    if not m then return end
    if m.blip and DoesBlipExist(m.blip) then RemoveBlip(m.blip) end
    if m.ped and DoesEntityExist(m.ped) then
        RemovePedFromGroup(m.ped)
        Entity(m.ped).state:set('srpCrewMember', nil, false)
        RemoveAllPedWeapons(m.ped, true)
        if m.spawned then
            SetEntityAsMissionEntity(m.ped, true, true)
            DeleteEntity(m.ped)
        else
            SetEntityAsNoLongerNeeded(m.ped)
            TaskWanderStandard(m.ped, 10.0, 10)
        end
    end
    table.remove(members, index)
    if notifyServer then
        lib.callback('srp_crew:release', false, function() end, m.id)
    end
end

local function dismissAll(notifyServer)
    for i = #members, 1, -1 do
        dismissMember(i, false)
    end
    if notifyServer then
        lib.callback('srp_crew:release', false, function() end, 'all')
    end
end

local function requestPedControl(ped)
    if not NetworkGetEntityIsNetworked(ped) then return true end
    if NetworkHasControlOfEntity(ped) then return true end
    NetworkRequestControlOfEntity(ped)
    local deadline = GetGameTimer() + 500
    while not NetworkHasControlOfEntity(ped) and GetGameTimer() < deadline do
        Wait(25)
    end
    return NetworkHasControlOfEntity(ped)
end

local function configureCrewPed(ped, info, spawned)
    SetPedDropsWeaponsWhenDead(ped, false)
    SetPedCanSwitchWeapon(ped, true)
    SetPedMaxHealth(ped, info.health or 200)
    SetEntityHealth(ped, info.health or 200)
    SetPedArmour(ped, info.armor or 0)
    SetPedAccuracy(ped, 45)
    SetPedRelationshipGroupHash(ped, ensureRelGroup())
    Entity(ped).state:set('srpCrewMember', true, false)

    if info.weapon then
        GiveWeaponToPed(ped, joaat(info.weapon), 90, false, false)
    end

    local blip = AddBlipForEntity(ped)
    SetBlipSprite(blip, 1)
    SetBlipColour(blip, 2)
    SetBlipScale(blip, 0.65)
    SetBlipAsShortRange(blip, true)
    BeginTextCommandSetBlipName('STRING')
    AddTextComponentSubstringPlayerName('Squad: ' .. info.label)
    EndTextCommandSetBlipName(blip)

    local idx = #members + 1
    applyStance(ped)
    applyOrder(ped, idx)
    members[idx] = { id = info.id, label = info.label, ped = ped, blip = blip, spawned = spawned == true }
end

local function spawnGangMember(info)
    local hash = joaat(info.model or 'g_m_y_famfor_01')
    if not lib.requestModel(hash, 8000) then
        lib.callback('srp_crew:release', false, function() end, info.id)
        return
    end
    local pPos = GetEntityCoords(cache.ped)
    local idx = #members + 1
    local offset = GetOffsetFromEntityInWorldCoords(cache.ped, (idx % 2 == 0 and 1.8 or -1.8), 1.8, 0.0)
    local ped = CreatePed(4, hash, offset.x, offset.y, pPos.z, GetEntityHeading(cache.ped) + 180.0, false, true)
    SetModelAsNoLongerNeeded(hash)
    if not ped or ped == 0 or not DoesEntityExist(ped) then
        lib.callback('srp_crew:release', false, function() end, info.id)
        return
    end
    SetEntityAsMissionEntity(ped, true, true)
    configureCrewPed(ped, info, true)
end

local function recruitExistingPed(ped, info)
    if not ped or not DoesEntityExist(ped) or IsPedDeadOrDying(ped, true) then
        lib.callback('srp_crew:release', false, function() end, info.id)
        return
    end
    requestPedControl(ped)
    SetEntityAsMissionEntity(ped, true, true)
    ClearPedTasks(ped)
    TaskTurnPedToFaceEntity(ped, cache.ped, 650)

    if lib.requestAnimDict('gestures@m@standing@casual', 3000) then
        TaskPlayAnim(ped, 'gestures@m@standing@casual', 'gesture_hello', 3.0, -3.0, 1100, 48, 0, false, false, false)
        TaskPlayAnim(cache.ped, 'gestures@m@standing@casual', 'gesture_hello', 3.0, -3.0, 1100, 48, 0, false, false, false)
    end
    configureCrewPed(ped, info, false)
end

local function openGangRecruiterMenu(recruiter)
    hideRecruiterPrompt(nil)
    hideStreetPrompt()
    local st = refreshMaxSlots() or { criminalLevel = 1, maxSlots = cachedMaxSlots }
    local options = {
        {
            title = ('Squad Slots: %d / %d (Criminal Lvl %d)'):format(#members, st.maxSlots, st.criminalLevel),
            description = 'Hire loyal gang crew right here, or press [E] / Left Alt near any street NPC.',
            icon = 'users',
            readOnly = true,
        },
    }
    for i = 1, #SRPCrewConfig.roles do
        local r = SRPCrewConfig.roles[i]
        options[#options + 1] = {
            title = ('Recruit %s — $%d'):format(r.label, r.cost),
            description = r.description,
            icon = r.icon or 'user-plus',
            disabled = #members >= st.maxSlots or st.criminalLevel < (r.minLevel or 1),
            onSelect = function()
                local res = lib.callback.await('srp_crew:hire', false, r.id, recruiter.id)
                if res and res.ok and res.member then
                    if res.maxSlots then cachedMaxSlots = res.maxSlots end
                    spawnGangMember(res.member)
                end
                lib.notify({ title = recruiter.label, description = (res and res.message) or 'Done.', type = (res and res.ok) and 'success' or 'error' })
            end,
        }
    end
    lib.registerContext({ id = 'srp_crew_gang_recruit_' .. recruiter.id, title = recruiter.label, options = options })
    lib.showContext('srp_crew_gang_recruit_' .. recruiter.id)
end

local function openStreetRecruitMenu(targetPed)
    if not isRecruitableStreetPed(targetPed) then
        return lib.notify({ title = 'Street Squad', description = 'That person cannot be recruited.', type = 'error' })
    end
    hideStreetPrompt()
    local st = refreshMaxSlots() or { criminalLevel = 1, maxSlots = cachedMaxSlots }
    local options = {
        {
            title = ('Squad Slots: %d / %d (Criminal Lvl %d)'):format(#members, st.maxSlots, st.criminalLevel),
            description = 'Raise Criminal level to unlock up to 4 squad members.',
            icon = 'users',
            readOnly = true,
        },
    }
    for i = 1, #SRPCrewConfig.roles do
        local r = SRPCrewConfig.roles[i]
        options[#options + 1] = {
            title = ('Recruit as %s — $%d'):format(r.label, r.cost),
            description = r.description,
            icon = r.icon or 'user-plus',
            disabled = #members >= st.maxSlots or st.criminalLevel < (r.minLevel or 1),
            onSelect = function()
                if not isRecruitableStreetPed(targetPed) or #(GetEntityCoords(cache.ped) - GetEntityCoords(targetPed)) > 5.5 then
                    return lib.notify({ title = 'Street Squad', description = 'They walked off or are no longer available.', type = 'error' })
                end
                local res = lib.callback.await('srp_crew:hire', false, r.id)
                if res and res.ok and res.member then
                    if res.maxSlots then cachedMaxSlots = res.maxSlots end
                    recruitExistingPed(targetPed, res.member)
                end
                lib.notify({ title = 'Street Squad', description = (res and res.message) or 'Done.', type = (res and res.ok) and 'success' or 'error' })
            end,
        }
    end
    lib.registerContext({ id = 'srp_crew_street_recruit', title = 'Recruit Off the Street', options = options })
    lib.showContext('srp_crew_street_recruit')
end

local function openCrewMenu()
    local st = refreshMaxSlots() or { criminalLevel = 1, maxSlots = cachedMaxSlots }
    local options = {
        {
            title = ('Squad: %d / %d | Order: %s | Stance: %s'):format(#members, st.maxSlots, orderMode:upper(), defensiveMode and 'DEFENSIVE' or 'PASSIVE'),
            description = 'Recruit at any Gang Recruiter blip OR press [E] / Left Alt near street NPCs.',
            icon = 'users',
            readOnly = true,
        },
        {
            title = streetPromptEnabled and 'Sidewalk [E] Recruit Prompt: ON' or 'Sidewalk [E] Recruit Prompt: OFF',
            description = 'Toggle the automatic [E] popup when walking past street NPCs (Left Alt & Gang Recruiters always work).',
            icon = streetPromptEnabled and 'toggle-on' or 'toggle-off',
            onSelect = function()
                streetPromptEnabled = not streetPromptEnabled
                if not streetPromptEnabled then hideStreetPrompt() end
                lib.notify({ title = 'Street Squad', description = streetPromptEnabled and 'Sidewalk [E] prompt enabled.' or 'Sidewalk [E] prompt hidden (use Left Alt or Gang Recruiters).', type = 'inform' })
            end,
        },
    }

    -- GPS shortcuts to all 3 Gang Recruiters
    for i = 1, #(SRPCrewConfig.recruiters or {}) do
        local rec = SRPCrewConfig.recruiters[i]
        options[#options + 1] = {
            title = 'Set GPS -> ' .. rec.label,
            description = 'Visit to hire gang Lookouts, Corner Muscle, or Heavy Enforcers.',
            icon = 'location-dot',
            iconColor = '#40c057',
            onSelect = function()
                SetNewWaypoint(rec.coords.x + 0.0, rec.coords.y + 0.0)
                lib.notify({ title = 'GPS Set', description = rec.label, type = 'inform' })
            end,
        }
    end

    if #members > 0 then
        options[#options + 1] = {
            title = 'Order: Follow Me',
            icon = 'person-walking',
            onSelect = function()
                orderMode = 'follow'
                for i = 1, #members do applyOrder(members[i].ped, i) end
                lib.notify({ title = 'Squad Order', description = 'Following your lead.', type = 'inform' })
            end,
        }
        options[#options + 1] = {
            title = 'Order: Hold & Guard Corner',
            icon = 'shield',
            onSelect = function()
                orderMode = 'guard'
                for i = 1, #members do applyOrder(members[i].ped, i) end
                lib.notify({ title = 'Squad Order', description = 'Holding current position.', type = 'inform' })
            end,
        }
        options[#options + 1] = {
            title = 'Order: Load Into My Vehicle',
            icon = 'car',
            onSelect = function()
                if not cache.vehicle then
                    return lib.notify({ title = 'Squad Order', description = 'Get inside a vehicle first.', type = 'error' })
                end
                boardVehicle(cache.vehicle)
            end,
        }
        options[#options + 1] = {
            title = defensiveMode and 'Switch Stance -> Passive' or 'Switch Stance -> Defensive',
            description = defensiveMode and 'Currently backs you up if attacked.' or 'Currently holds fire.',
            icon = defensiveMode and 'hand' or 'crosshairs',
            onSelect = function()
                defensiveMode = not defensiveMode
                for i = 1, #members do applyStance(members[i].ped) end
                lib.notify({ title = 'Squad Stance', description = defensiveMode and 'Defensive (backs you up).' or 'Passive (hold fire).', type = 'inform' })
            end,
        }
        options[#options + 1] = {
            title = 'Dismiss Entire Squad',
            icon = 'user-xmark',
            iconColor = '#fa5252',
            onSelect = function()
                dismissAll(true)
                lib.notify({ title = 'Street Squad', description = 'Squad dismissed.', type = 'inform' })
            end,
        }
    end

    lib.registerContext({ id = 'srp_crew_main', title = 'Gang & Street Squad Manager', options = options })
    lib.showContext('srp_crew_main')
end

RegisterCommand(SRPCrewConfig.command, openCrewMenu, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPCrewConfig.command, 'Manage your gang & street squad or locate Gang Recruiters')

lib.onCache('vehicle', function(veh)
    if veh and orderMode == 'follow' and #members > 0 then
        boardVehicle(veh)
    end
end)

AddEventHandler('QBCore:Client:OnPlayerLoaded', function()
    SetTimeout(1200, refreshMaxSlots)
end)

local function cleanupRecruiter(id)
    local ped = recruiterPeds[id]
    if ped and DoesEntityExist(ped) then
        pcall(function() exports.ox_target:removeLocalEntity(ped) end)
        DeleteEntity(ped)
    end
    recruiterPeds[id] = nil
end

-- Register 3 Gang Crew Recruiters (blips + lib.points lazy ped streaming + [E] + ox_target)
CreateThread(function()
    for i = 1, #(SRPCrewConfig.recruiters or {}) do
        local rec = SRPCrewConfig.recruiters[i]
        local b = AddBlipForCoord(rec.coords.x, rec.coords.y, rec.coords.z)
        SetBlipSprite(b, (rec.blip and rec.blip.sprite) or 487)
        SetBlipColour(b, (rec.blip and rec.blip.color) or 2)
        SetBlipScale(b, (rec.blip and rec.blip.scale) or 0.78)
        SetBlipAsShortRange(b, true)
        BeginTextCommandSetBlipName('STRING')
        AddTextComponentSubstringPlayerName(rec.label)
        EndTextCommandSetBlipName(b)
        recruiterBlips[#recruiterBlips + 1] = b

        local pt = lib.points.new({
            coords = rec.coords,
            distance = 65.0,
            onEnter = function()
                if recruiterPeds[rec.id] and DoesEntityExist(recruiterPeds[rec.id]) then return end
                local hash = joaat(rec.model or 'g_m_y_famfor_01')
                if lib.requestModel(hash, 5000) then
                    local ped = CreatePed(4, hash, rec.coords.x, rec.coords.y, rec.coords.z - 1.0, rec.heading or 0.0, false, true)
                    SetEntityAsMissionEntity(ped, true, false)
                    FreezeEntityPosition(ped, true)
                    SetEntityInvincible(ped, true)
                    SetBlockingOfNonTemporaryEvents(ped, true)
                    if rec.scenario then TaskStartScenarioInPlace(ped, rec.scenario, 0, true) end
                    SetModelAsNoLongerNeeded(hash)
                    exports.ox_target:addLocalEntity(ped, {
                        {
                            name = 'srp_crew_recruiter_' .. rec.id,
                            icon = 'fa-solid fa-users',
                            label = 'Recruit Gang Crew (' .. rec.label .. ')',
                            distance = 3.0,
                            onSelect = function() openGangRecruiterMenu(rec) end,
                        },
                        {
                            name = 'srp_crew_recruiter_mgr_' .. rec.id,
                            icon = 'fa-solid fa-shield',
                            label = 'Manage Squad (/squad)',
                            distance = 3.0,
                            onSelect = openCrewMenu,
                        },
                    })
                    recruiterPeds[rec.id] = ped
                end
            end,
            nearby = function(self)
                if self.currentDistance > 12.0 then
                    hideRecruiterPrompt(rec.id)
                    return
                end
                DrawMarker(2, rec.coords.x, rec.coords.y, rec.coords.z + 0.15, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.25, 0.25, 0.2, 64, 192, 87, 200, false, true, 2, false, nil, nil, false)
                if self.currentDistance <= 2.6 and not IsNuiFocused() and not IsPauseMenuActive() and not IsPedInAnyVehicle(cache.ped, false) then
                    if activeRecruiterPrompt ~= rec.id then
                        hideStreetPrompt()
                        activeRecruiterPrompt = rec.id
                        lib.showTextUI(('[E] - %s'):format(rec.label), { icon = 'users' })
                    end
                    if IsControlJustReleased(0, 38) then
                        hideRecruiterPrompt(rec.id)
                        openGangRecruiterMenu(rec)
                    end
                else
                    hideRecruiterPrompt(rec.id)
                end
            end,
            onExit = function()
                hideRecruiterPrompt(rec.id)
                cleanupRecruiter(rec.id)
            end,
        })
        recruiterPoints[#recruiterPoints + 1] = pt
    end
end)

-- Register Left Alt (ox_target) global ped recruiting + lightweight sidewalk [E] prompt.
CreateThread(function()
    exports.ox_target:addGlobalPed({
        {
            name = 'srp_crew_street_recruit',
            icon = 'fa-solid fa-users',
            label = 'Recruit to Street Squad',
            distance = 2.6,
            canInteract = function(entity)
                return #members < cachedMaxSlots and isRecruitableStreetPed(entity)
            end,
            onSelect = function(data)
                openStreetRecruitMenu(data.entity)
            end,
        },
    })

    if LocalPlayer.state.isLoggedIn then
        refreshMaxSlots()
    end

    local maxDist = SRPCrewConfig.streetPromptDistance or 2.4
    while true do
        if activeRecruiterPrompt ~= nil
            or not streetPromptEnabled
            or not LocalPlayer.state.isLoggedIn
            or #members >= cachedMaxSlots
            or LocalPlayer.state.isDead
            or LocalPlayer.state.srpCornerSelling
            or IsNuiFocused()
            or IsPauseMenuActive()
            or IsPedInAnyVehicle(cache.ped, false) then
            hideStreetPrompt()
            Wait(400)
        else
            local pCoords = GetEntityCoords(cache.ped)
            local nearby = lib.getNearbyPeds(pCoords, maxDist)
            local closest, bestDist = nil, maxDist
            for i = 1, #nearby do
                local candidate = nearby[i].ped
                if isRecruitableStreetPed(candidate) then
                    local d = #(pCoords - nearby[i].coords)
                    if d < bestDist then
                        bestDist = d
                        closest = candidate
                    end
                end
            end
            if closest then
                if promptTargetPed ~= closest or not promptShowing then
                    promptTargetPed = closest
                    promptShowing = true
                    lib.showTextUI(('[E] - Recruit Street Homie (%d/%d)'):format(#members, cachedMaxSlots), { icon = 'users' })
                end
                if IsControlPressed(0, 38) then
                    openStreetRecruitMenu(closest)
                    Wait(300)
                else
                    Wait(40)
                end
            else
                hideStreetPrompt()
                Wait(350)
            end
        end
    end
end)

-- Sweep downed squad members cleanly.
CreateThread(function()
    while true do
        Wait(#members > 0 and 3000 or 5000)
        for i = #members, 1, -1 do
            local m = members[i]
            if not m.ped or not DoesEntityExist(m.ped) or IsPedDeadOrDying(m.ped, true) then
                if m.blip and DoesBlipExist(m.blip) then RemoveBlip(m.blip) end
                if m.ped and DoesEntityExist(m.ped) then
                    Entity(m.ped).state:set('srpCrewMember', nil, false)
                    SetEntityAsNoLongerNeeded(m.ped)
                end
                lib.callback('srp_crew:release', false, function() end, m.id)
                lib.notify({ title = 'Street Squad', description = m.label .. ' is down.', type = 'error' })
                table.remove(members, i)
            end
        end
    end
end)

RegisterNetEvent('QBCore:Client:OnPlayerUnload', function()
    hideRecruiterPrompt(nil)
    hideStreetPrompt()
    dismissAll(false)
end)

AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    hideRecruiterPrompt(nil)
    hideStreetPrompt()
    for id in pairs(recruiterPeds) do cleanupRecruiter(id) end
    for i = 1, #recruiterPoints do pcall(function() recruiterPoints[i]:remove() end) end
    for i = 1, #recruiterBlips do if DoesBlipExist(recruiterBlips[i]) then RemoveBlip(recruiterBlips[i]) end end
    pcall(function() exports.ox_target:removeGlobalPed('srp_crew_street_recruit') end)
    dismissAll(false)
end)
