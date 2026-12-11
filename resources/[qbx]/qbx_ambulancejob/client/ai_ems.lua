local sharedConfig = require 'config.shared'
local aiCfg = sharedConfig.aiEms

local activeToken = nil
local activeVeh = nil
local activePed = nil
local activeBlip = nil
local departingEntities = {}

local function safeDeleteEntity(ent)
    if ent and ent ~= 0 and DoesEntityExist(ent) then
        SetEntityAsMissionEntity(ent, true, true)
        DeleteEntity(ent)
    end
end

local function clearActive(deleteEntities)
    if activeBlip and DoesBlipExist(activeBlip) then
        RemoveBlip(activeBlip)
    end
    activeBlip = nil

    if deleteEntities then
        safeDeleteEntity(activePed)
        safeDeleteEntity(activeVeh)
    end

    activePed = nil
    activeVeh = nil
    activeToken = nil
    EmsNotified = false
end

local function clearAllEntities()
    clearActive(true)
    for i = #departingEntities, 1, -1 do
        safeDeleteEntity(departingEntities[i])
        departingEntities[i] = nil
    end
end

local function sendUnitAway(ped, veh)
    if ped and ped ~= 0 and DoesEntityExist(ped) then
        departingEntities[#departingEntities + 1] = ped
    end
    if veh and veh ~= 0 and DoesEntityExist(veh) then
        departingEntities[#departingEntities + 1] = veh
    end

    CreateThread(function()
        if ped and DoesEntityExist(ped) and veh and DoesEntityExist(veh) then
            SetVehicleSiren(veh, false)
            ClearPedTasks(ped)
            TaskEnterVehicle(ped, veh, 10000, -1, 1.6, 1, 0)
            local enterDeadline = GetGameTimer() + 8000
            while DoesEntityExist(ped) and DoesEntityExist(veh) and not IsPedInVehicle(ped, veh, false) and GetGameTimer() < enterDeadline do
                Wait(250)
            end
            if DoesEntityExist(ped) and DoesEntityExist(veh) and IsPedInVehicle(ped, veh, false) then
                TaskVehicleDriveWander(ped, veh, 18.0, 786603)
            end
        end
        Wait(12000)
        safeDeleteEntity(ped)
        safeDeleteEntity(veh)
    end)
end

local function findRoadSpawn(origin, distance)
    for attempt = 1, 8 do
        local angle = (attempt - 1) * (math.pi / 4) + (math.random() * 0.4)
        local probeX = origin.x + math.cos(angle) * distance
        local probeY = origin.y + math.sin(angle) * distance
        local found, nodePos, heading = GetClosestVehicleNodeWithHeading(probeX, probeY, origin.z, 1, 3.0, 0)
        if found then
            local dist = #(nodePos - origin)
            if dist >= 25.0 and dist <= 145.0 then
                return nodePos, heading
            end
        end
    end
    return nil, nil
end

local function findFootSpawn(origin, radius)
    for attempt = 1, 6 do
        local angle = (attempt - 1) * (math.pi / 3)
        local x = origin.x + math.cos(angle) * radius
        local y = origin.y + math.sin(angle) * radius
        local ok, groundZ = GetGroundZFor_3dCoord(x, y, origin.z + 2.0, false)
        if ok and math.abs(groundZ - origin.z) <= 6.0 then
            return vec3(x, y, groundZ)
        end
    end
    return vec3(origin.x + 2.0, origin.y, origin.z)
end

local function getTreatTargetCoords()
    if cache.vehicle and cache.vehicle ~= 0 and DoesEntityExist(cache.vehicle) then
        return GetOffsetFromEntityInWorldCoords(cache.vehicle, -1.8, 0.0, 0.0)
    end
    return GetEntityCoords(cache.ped)
end

local function stillValid(token)
    return activeToken == token
        and not IsInHospitalBed
        and (exports.qbx_medical:IsLaststand() or exports.qbx_medical:IsDead())
end

local function configureMedic(ped)
    SetEntityInvincible(ped, true)
    SetBlockingOfNonTemporaryEvents(ped, true)
    SetPedFleeAttributes(ped, 0, false)
    SetPedCombatAttributes(ped, 17, true)
    SetPedCanRagdoll(ped, false)
end

RegisterNetEvent('qbx_ambulancejob:client:dispatchAiEms', function(token)
    if GetInvokingResource() or type(token) ~= 'string' then return end
    clearActive(true)
    activeToken = token
    EmsNotified = true

    -- Extend last-stand slightly if nearly expired so player does not flip to dead mid-CPR.
    if exports.qbx_medical:IsLaststand() and exports.qbx_medical:GetLaststandTime() < 45 then
        exports.qbx_medical:IncrementLaststandTime(45)
    end

    local startedAt = GetGameTimer()
    local playerOrigin = GetEntityCoords(cache.ped)
    local vehHash = joaat(aiCfg.vehicleModel)
    local pedHash = joaat(aiCfg.pedModel)

    if not lib.requestModel(pedHash, 10000) then
        clearActive(true)
        TriggerServerEvent('qbx_ambulancejob:server:cancelAiEms', token)
        return
    end

    local spawnPos, spawnHeading = findRoadSpawn(playerOrigin, aiCfg.spawnDistance)
    local hasVehicle = false
    if spawnPos and lib.requestModel(vehHash, 10000) then
        activeVeh = CreateVehicle(vehHash, spawnPos.x, spawnPos.y, spawnPos.z + 0.25, spawnHeading or 0.0, false, true)
        SetModelAsNoLongerNeeded(vehHash)
        if activeVeh and activeVeh ~= 0 and DoesEntityExist(activeVeh) then
            SetVehicleOnGroundProperly(activeVeh)
            SetEntityInvincible(activeVeh, true)
            SetVehicleDoorsLocked(activeVeh, 2)
            SetVehicleEngineOn(activeVeh, true, true, false)
            SetVehicleSiren(activeVeh, true)

            activePed = CreatePedInsideVehicle(activeVeh, 4, pedHash, -1, false, true)
            if activePed and activePed ~= 0 and DoesEntityExist(activePed) then
                configureMedic(activePed)
                hasVehicle = true
                activeBlip = AddBlipForEntity(activeVeh)
            else
                safeDeleteEntity(activeVeh)
                activeVeh = nil
            end
        end
    end

    if not hasVehicle then
        local footPos = findFootSpawn(playerOrigin, 12.0)
        activePed = CreatePed(4, pedHash, footPos.x, footPos.y, footPos.z, 0.0, false, true)
        if not activePed or activePed == 0 or not DoesEntityExist(activePed) then
            SetModelAsNoLongerNeeded(pedHash)
            clearActive(true)
            TriggerServerEvent('qbx_ambulancejob:server:cancelAiEms', token)
            return
        end
        configureMedic(activePed)
        activeBlip = AddBlipForEntity(activePed)
    end

    SetModelAsNoLongerNeeded(pedHash)

    if activeBlip and DoesBlipExist(activeBlip) then
        SetBlipSprite(activeBlip, 56)
        SetBlipColour(activeBlip, 1)
        SetBlipScale(activeBlip, 0.9)
        SetBlipAsShortRange(activeBlip, false)
        BeginTextCommandSetBlipName('STRING')
        AddTextComponentString('AI EMS')
        EndTextCommandSetBlipName(activeBlip)
    end

    CreateThread(function()
        if hasVehicle and stillValid(token) then
            local target = getTreatTargetCoords()
            TaskVehicleDriveToCoordLongrange(activePed, activeVeh, target.x, target.y, target.z, 26.0, 786468, 12.0)
            local driveDeadline = GetGameTimer() + aiCfg.maxDriveWaitMs
            local lastCheckAt = GetGameTimer()
            local lastVehPos = GetEntityCoords(activeVeh)

            while stillValid(token) and DoesEntityExist(activeVeh) and DoesEntityExist(activePed) do
                local vehPos = GetEntityCoords(activeVeh)
                target = getTreatTargetCoords()
                if #(vehPos - target) <= 16.0 or GetGameTimer() >= driveDeadline then
                    break
                end
                if (GetGameTimer() - lastCheckAt) >= 5000 then
                    if #(vehPos - lastVehPos) < 2.5 then
                        break
                    end
                    lastVehPos = vehPos
                    lastCheckAt = GetGameTimer()
                    TaskVehicleDriveToCoordLongrange(activePed, activeVeh, target.x, target.y, target.z, 26.0, 786468, 12.0)
                end
                Wait(400)
            end

            if not stillValid(token) then
                clearActive(true)
                TriggerServerEvent('qbx_ambulancejob:server:cancelAiEms', token)
                return
            end

            if DoesEntityExist(activeVeh) and DoesEntityExist(activePed) then
                TaskVehicleTempAction(activePed, activeVeh, 27, 1500)
                Wait(600)
                local vehDist = #(GetEntityCoords(activeVeh) - getTreatTargetCoords())
                if vehDist > 30.0 then
                    -- Road access blocked (interior, hill, water edge): move medic closer on foot.
                    local footPos = findFootSpawn(getTreatTargetCoords(), 8.0)
                    ClearPedTasksImmediately(activePed)
                    SetEntityCoords(activePed, footPos.x, footPos.y, footPos.z, false, false, false, false)
                else
                    TaskLeaveVehicle(activePed, activeVeh, 0)
                    local exitDeadline = GetGameTimer() + 4000
                    while stillValid(token) and IsPedInAnyVehicle(activePed, false) and GetGameTimer() < exitDeadline do
                        Wait(200)
                    end
                end
            end
        end

        if not stillValid(token) or not DoesEntityExist(activePed) then
            clearActive(true)
            TriggerServerEvent('qbx_ambulancejob:server:cancelAiEms', token)
            return
        end

        local target = getTreatTargetCoords()
        TaskGoToCoordAnyMeans(activePed, target.x, target.y, target.z, 2.5, 0, false, 786603, 0.0)
        local walkDeadline = GetGameTimer() + aiCfg.maxWalkWaitMs
        while stillValid(token) and DoesEntityExist(activePed) do
            target = getTreatTargetCoords()
            if #(GetEntityCoords(activePed) - target) <= 2.2 then
                break
            end
            if GetGameTimer() >= walkDeadline then
                local closePos = findFootSpawn(target, 1.4)
                SetEntityCoords(activePed, closePos.x, closePos.y, closePos.z, false, false, false, false)
                break
            end
            Wait(300)
        end

        if not stillValid(token) or not DoesEntityExist(activePed) then
            clearActive(true)
            TriggerServerEvent('qbx_ambulancejob:server:cancelAiEms', token)
            return
        end

        ClearPedTasks(activePed)
        TaskTurnPedToFaceEntity(activePed, cache.ped, 800)
        Wait(500)

        exports.qbx_core:Notify('Paramedic is treating your wounds...', 'inform')
        local animDict = HealAnimDict or 'mini@cpr@char_a@cpr_str'
        local animClip = HealAnim or 'cpr_pumpchest'
        if lib.requestAnimDict(animDict, 5000) then
            TaskPlayAnim(activePed, animDict, animClip, 8.0, -8.0, -1, 1, 0, false, false, false)
        end

        local treatEnd = GetGameTimer() + aiCfg.treatDurationMs
        local minReadyAt = startedAt + aiCfg.minResponseMs + 250
        local finishAt = math.max(treatEnd, minReadyAt)
        while stillValid(token) and GetGameTimer() < finishAt do
            Wait(250)
        end

        if not stillValid(token) then
            clearActive(true)
            TriggerServerEvent('qbx_ambulancejob:server:cancelAiEms', token)
            return
        end

        local revived = lib.callback.await('qbx_ambulancejob:server:completeAiEms', false, token)
        local pedRef, vehRef = activePed, activeVeh
        if revived then
            clearActive(false)
            sendUnitAway(pedRef, vehRef)
        else
            clearActive(true)
        end
    end)
end)

RegisterNetEvent('qbx_ambulancejob:client:cancelAiEms', function()
    if GetInvokingResource() then return end
    clearActive(true)
end)

RegisterNetEvent('QBCore:Client:OnPlayerUnload', clearAllEntities)

AddEventHandler('onResourceStop', function(resourceName)
    if cache.resource ~= resourceName then return end
    clearAllEntities()
end)
