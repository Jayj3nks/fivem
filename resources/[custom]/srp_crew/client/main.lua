-- SPDX-License-Identifier: GPL-3.0-or-later
-- Client-local NPC crew squad manager (zero OneSync entity spam, non-droppable gear, [E] + ox_target recruiters).

local members = {} -- { { id, label, ped, blip } }
local orderMode = 'follow' -- 'follow' | 'guard'
local defensiveMode = true
local squadGroupHash = nil

local recruiterBlips = {}
local recruiterPoints = {}
local recruiterPeds = {}
local activePrompt = nil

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

local function hidePrompt(key)
    if key == nil or activePrompt == key then
        if activePrompt ~= nil then
            lib.hideTextUI()
            activePrompt = nil
        end
    end
end

local function applyStance(ped)
    if not DoesEntityExist(ped) then return end
    if defensiveMode then
        SetBlockingOfNonTemporaryEvents(ped, false)
        SetPedCombatAttributes(ped, 46, true) -- fight when attacked
        SetPedCombatAttributes(ped, 5, true)
        SetPedCombatAbility(ped, 2)
        SetPedCombatMovement(ped, 2)
        SetPedFleeAttributes(ped, 0, false)
    else
        ClearPedTasks(ped)
        SetBlockingOfNonTemporaryEvents(ped, true)
        SetPedCombatAttributes(ped, 17, true) -- stay passive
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
                seatIdx += 1
            end
            if seatIdx < maxSeats then
                TaskEnterVehicle(ped, veh, 10000, seatIdx, 2.5, 1, 0)
                seatIdx += 1
            end
        end
    end
end

local function dismissMember(index, notifyServer)
    local m = members[index]
    if not m then return end
    if m.blip and DoesBlipExist(m.blip) then RemoveBlip(m.blip) end
    if m.ped and DoesEntityExist(m.ped) then
        SetEntityAsMissionEntity(m.ped, true, true)
        DeleteEntity(m.ped)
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

local function spawnCrewMember(info)
    local hash = joaat(info.model)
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
    AddTextComponentSubstringPlayerName('Crew: ' .. info.label)
    EndTextCommandSetBlipName(blip)

    applyStance(ped)
    applyOrder(ped, idx)
    members[idx] = { id = info.id, label = info.label, ped = ped, blip = blip }
end

local function openRecruitMenu()
    local st = lib.callback.await('srp_crew:getState', false) or { criminalLevel = 1, maxSlots = 2, activeCount = #members }
    local options = {
        {
            title = ('Active Squad: %d / %d (Criminal Lvl %d)'):format(#members, st.maxSlots, st.criminalLevel),
            description = 'Raise Criminal level to unlock up to 4 crew members.',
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
                local res = lib.callback.await('srp_crew:hire', false, r.id)
                if res and res.ok and res.member then
                    spawnCrewMember(res.member)
                end
                lib.notify({ title = 'Street Crew', description = (res and res.message) or 'Done.', type = (res and res.ok) and 'success' or 'error' })
            end,
        }
    end
    lib.registerContext({ id = 'srp_crew_recruit', title = 'Recruit Street Crew', options = options })
    lib.showContext('srp_crew_recruit')
end

local function openCrewMenu()
    local st = lib.callback.await('srp_crew:getState', false) or { criminalLevel = 1, maxSlots = 2, activeCount = #members }
    local options = {
        {
            title = ('Squad: %d / %d | Order: %s | Stance: %s'):format(#members, st.maxSlots, orderMode:upper(), defensiveMode and 'DEFENSIVE' or 'PASSIVE'),
            description = 'Crew members ignore corner-selling prompts and never drop weapons on death.',
            icon = 'users',
            readOnly = true,
        },
    }

    if #members > 0 then
        options[#options + 1] = {
            title = 'Order: Follow Me',
            icon = 'person-walking',
            onSelect = function()
                orderMode = 'follow'
                for i = 1, #members do applyOrder(members[i].ped, i) end
                lib.notify({ title = 'Crew Order', description = 'Following your lead.', type = 'inform' })
            end,
        }
        options[#options + 1] = {
            title = 'Order: Hold & Guard Corner',
            icon = 'shield',
            onSelect = function()
                orderMode = 'guard'
                for i = 1, #members do applyOrder(members[i].ped, i) end
                lib.notify({ title = 'Crew Order', description = 'Holding current position.', type = 'inform' })
            end,
        }
        options[#options + 1] = {
            title = 'Order: Load Into My Vehicle',
            icon = 'car',
            onSelect = function()
                if not cache.vehicle then
                    return lib.notify({ title = 'Crew Order', description = 'Get inside a vehicle first.', type = 'error' })
                end
                boardVehicle(cache.vehicle)
            end,
        }
        options[#options + 1] = {
            title = defensiveMode and 'Switch Stance -> Passive' or 'Switch Stance -> Defensive',
            description = defensiveMode and 'Currently defends you if attacked.' or 'Currently ignores combat.',
            icon = defensiveMode and 'hand' or 'crosshairs',
            onSelect = function()
                defensiveMode = not defensiveMode
                for i = 1, #members do applyStance(members[i].ped) end
                lib.notify({ title = 'Crew Stance', description = defensiveMode and 'Defensive (back you up if attacked).' or 'Passive (hold fire).', type = 'inform' })
            end,
        }
        options[#options + 1] = {
            title = 'Dismiss Entire Crew',
            icon = 'user-xmark',
            iconColor = '#fa5252',
            onSelect = function()
                dismissAll(true)
                lib.notify({ title = 'Street Crew', description = 'Crew dismissed.', type = 'inform' })
            end,
        }
    end

    for i = 1, #SRPCrewConfig.recruiters do
        local rec = SRPCrewConfig.recruiters[i]
        options[#options + 1] = {
            title = 'Set GPS -> ' .. rec.label,
            description = 'Walk up and press [E] to hire crew members.',
            icon = 'location-dot',
            onSelect = function()
                SetNewWaypoint(rec.coords.x, rec.coords.y)
                lib.notify({ title = 'GPS Set', description = rec.label, type = 'inform' })
            end,
        }
    end

    lib.registerContext({ id = 'srp_crew_main', title = 'Street Crew Manager', options = options })
    lib.showContext('srp_crew_main')
end

RegisterCommand(SRPCrewConfig.command, openCrewMenu, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPCrewConfig.command, 'Manage your NPC street crew or locate a recruiter')

lib.onCache('vehicle', function(veh)
    if veh and orderMode == 'follow' and #members > 0 then
        boardVehicle(veh)
    end
end)

-- Sweep downed NPC members cleanly only while a squad exists.
CreateThread(function()
    while true do
        Wait(#members > 0 and 3000 or 5000)
        for i = #members, 1, -1 do
            local m = members[i]
            if not m.ped or not DoesEntityExist(m.ped) or IsPedDeadOrDying(m.ped, true) then
                if m.blip and DoesBlipExist(m.blip) then RemoveBlip(m.blip) end
                if m.ped and DoesEntityExist(m.ped) then
                    local deadPed = m.ped
                    SetTimeout(15000, function()
                        if DoesEntityExist(deadPed) then DeleteEntity(deadPed) end
                    end)
                end
                lib.callback('srp_crew:release', false, function() end, m.id)
                lib.notify({ title = 'Street Crew', description = m.label .. ' is down.', type = 'error' })
                table.remove(members, i)
            end
        end
    end
end)

-- Stream recruiter NPCs with [E] + ox_target prompts.
CreateThread(function()
    for i = 1, #SRPCrewConfig.recruiters do
        local rec = SRPCrewConfig.recruiters[i]
        local b = AddBlipForCoord(rec.coords.x, rec.coords.y, rec.coords.z)
        SetBlipSprite(b, 84)
        SetBlipColour(b, 2)
        SetBlipScale(b, 0.72)
        SetBlipAsShortRange(b, true)
        BeginTextCommandSetBlipName('STRING')
        AddTextComponentSubstringPlayerName('Crew Contact')
        EndTextCommandSetBlipName(b)
        recruiterBlips[#recruiterBlips + 1] = b

        recruiterPoints[#recruiterPoints + 1] = lib.points.new({
            coords = rec.coords,
            distance = 60.0,
            onEnter = function()
                if recruiterPeds[rec.id] then return end
                local h = joaat(rec.model)
                if not lib.requestModel(h, 5000) then return end
                local ped = CreatePed(4, h, rec.coords.x, rec.coords.y, rec.coords.z - 1.0, rec.heading, false, true)
                SetModelAsNoLongerNeeded(h)
                FreezeEntityPosition(ped, true)
                SetEntityInvincible(ped, true)
                SetBlockingOfNonTemporaryEvents(ped, true)
                TaskStartScenarioInPlace(ped, 'WORLD_HUMAN_LEANING', 0, true)
                exports.ox_target:addLocalEntity(ped, {
                    { name = 'srp_crew_rec_' .. rec.id, icon = 'fa-solid fa-users', label = 'Recruit Crew Members', distance = 2.6, onSelect = openRecruitMenu },
                })
                recruiterPeds[rec.id] = ped
            end,
            nearby = function(self)
                if self.currentDistance > 12.0 then
                    hidePrompt(rec.id)
                    return
                end
                DrawMarker(2, rec.coords.x, rec.coords.y, rec.coords.z + 0.15, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.22, 0.22, 0.18, 64, 192, 87, 200, false, true, 2, false, nil, nil, false)
                if self.currentDistance <= 2.6 and not IsNuiFocused() and not IsPauseMenuActive() and not IsPedInAnyVehicle(cache.ped, false) then
                    if activePrompt ~= rec.id then
                        activePrompt = rec.id
                        lib.showTextUI('[E] - ' .. rec.label, { icon = 'users' })
                    end
                    if IsControlJustReleased(0, 38) then
                        hidePrompt(rec.id)
                        openRecruitMenu()
                    end
                else
                    hidePrompt(rec.id)
                end
            end,
            onExit = function()
                hidePrompt(rec.id)
                local ped = recruiterPeds[rec.id]
                if ped and DoesEntityExist(ped) then
                    pcall(function() exports.ox_target:removeLocalEntity(ped) end)
                    DeleteEntity(ped)
                end
                recruiterPeds[rec.id] = nil
            end,
        })
    end
end)

RegisterNetEvent('QBCore:Client:OnPlayerUnload', function()
    hidePrompt(nil)
    dismissAll(false)
end)

AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    hidePrompt(nil)
    dismissAll(false)
    for id, ped in pairs(recruiterPeds) do
        if ped and DoesEntityExist(ped) then
            pcall(function() exports.ox_target:removeLocalEntity(ped) end)
            DeleteEntity(ped)
        end
        recruiterPeds[id] = nil
    end
    for i = 1, #recruiterPoints do pcall(function() recruiterPoints[i]:remove() end) end
    for i = 1, #recruiterBlips do if DoesBlipExist(recruiterBlips[i]) then RemoveBlip(recruiterBlips[i]) end end
end)
