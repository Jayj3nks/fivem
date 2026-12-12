local config = lib.load('qbx_disableservices.config')
local fallback = config.aiPoliceFallback

local function setWantedStarsVisible(visible)
    if visible then
        pcall(function()
            exports.qbx_smallresources:RemoveDisableHudComponents(1)
        end)
        return
    end

    pcall(function()
        local disabled = exports.qbx_smallresources:GetDisableHudComponents()
        for i = 1, #disabled do
            if disabled[i] == 1 then return end
        end
        exports.qbx_smallresources:AddDisableHudComponents(1)
    end)
end

local function applyPoliceState(aiEnabled)
    local active = fallback and fallback.enabled == true and aiEnabled == true
    local playerId = cache.playerId

    if not active then
        ClearPlayerWantedLevel(playerId)
        SetPlayerWantedLevelNow(playerId, false)
    end

    SetMaxWantedLevel(active and fallback.maxWantedLevel or config.maxWantedLevel)
    SetPoliceIgnorePlayer(playerId, not active)
    SetDispatchCopsForPlayer(playerId, active)
    SetCreateRandomCops(active)
    SetCreateRandomCopsNotOnScenarios(active)
    SetCreateRandomCopsOnScenarios(active)
    SetAudioFlag('PoliceScannerDisabled', not active)

    for key, baseValue in ipairs(config.enabledServices) do
        local override = active and fallback.enabledServices[key]
        EnableDispatchService(key, override ~= nil and override or baseValue)
    end

    if fallback and fallback.scenarioTypes then
        for i = 1, #fallback.scenarioTypes do
            SetScenarioTypeEnabled(fallback.scenarioTypes[i], active)
        end
    end

    setWantedStarsVisible(active)
end

AddStateBagChangeHandler('aiPoliceEnabled', 'global', function(_, _, value)
    applyPoliceState(value)
end)

AddEventHandler('QBCore:Client:OnPlayerLoaded', function()
    CreateThread(function()
        Wait(500)
        applyPoliceState(GlobalState.aiPoliceEnabled == true)
    end)
end)

local lastWantedLevel = 0
local lastWantedAt = 0
local arrestPending = false

local function hasNearbyAiCop(maxDist)
    local pCoords = GetEntityCoords(cache.ped)
    local peds = GetGamePool('CPed')
    for i = 1, #peds do
        local ped = peds[i]
        if ped ~= cache.ped and not IsPedAPlayer(ped) and not IsPedDeadOrDying(ped, true) then
            local pType = GetPedType(ped)
            if pType == 6 or pType == 27 or IsPedInAnyPoliceVehicle(ped) or Entity(ped).state.srpUndercoverCop == true then
                if #(GetEntityCoords(ped) - pCoords) <= maxDist then
                    return true
                end
            end
        end
    end
    return false
end

local function isLocalDowned()
    local state = LocalPlayer.state['qbx_medical:deathState']
    return state == 2 or state == 3
end

local function tryAiPoliceArrest()
    if arrestPending or GlobalState.aiPoliceEnabled ~= true then return end
    if (tonumber(LocalPlayer.state.jailTime) or 0) > 0 then return end

    local curStars = GetPlayerWantedLevel(cache.playerId) or 0
    local stars = curStars
    if stars < 1 and lastWantedLevel > 0 and (GetGameTimer() - lastWantedAt) <= 12000 then
        stars = lastWantedLevel
    end
    if stars < 1 then return end

    arrestPending = true
    CreateThread(function()
        local warned = false
        local deadline = GetGameTimer() + 15000
        local captured = false

        while GlobalState.aiPoliceEnabled == true and isLocalDowned() and GetGameTimer() < deadline do
            if hasNearbyAiCop(25.0) then
                if not warned then
                    warned = true
                    exports.qbx_core:Notify('LSPD has you pinned down — booking you into custody...', 'error', 4000)
                end
                Wait(3500)
                if GlobalState.aiPoliceEnabled == true and isLocalDowned() then
                    captured = true
                end
                break
            elseif not warned and hasNearbyAiCop(65.0) then
                warned = true
                exports.qbx_core:Notify('LSPD units are closing in to arrest you...', 'error', 4500)
            end
            Wait(600)
        end

        if captured then
            ClearPlayerWantedLevel(cache.playerId)
            SetPlayerWantedLevelNow(cache.playerId, false)
            lastWantedLevel = 0
            DoScreenFadeOut(700)
            Wait(800)
            lib.callback.await('qbx_disableservices:server:aiArrest', false, stars)
            Wait(600)
            if IsScreenFadedOut() or IsScreenFadingOut() then
                DoScreenFadeIn(800)
            end
        end

        arrestPending = false
    end)
end

RegisterNetEvent('qbx_disableservices:client:addWantedLevel', function(minStars, reason)
    local invoker = GetInvokingResource()
    if (invoker ~= nil and invoker ~= 'qbx_storerobbery') or GlobalState.aiPoliceEnabled ~= true then return end
    local target = math.min(5, math.max(1, math.floor(tonumber(minStars) or 1)))
    local playerId = cache.playerId
    local cur = GetPlayerWantedLevel(playerId) or 0
    if cur < target then
        SetPlayerWantedLevel(playerId, target, false)
        SetPlayerWantedLevelNow(playerId, false)
        lastWantedLevel = target
        lastWantedAt = GetGameTimer()
    end
    if type(reason) == 'string' and reason ~= '' then
        exports.qbx_core:Notify(reason, 'error', 6000)
    end
end)

AddEventHandler('qbx_medical:client:onPlayerLaststand', tryAiPoliceArrest)
AddEventHandler('qbx_medical:client:onPlayerDied', tryAiPoliceArrest)

CreateThread(function()
    while true do
        if GlobalState.aiPoliceEnabled == true and LocalPlayer.state.isLoggedIn and not isLocalDowned() then
            local w = GetPlayerWantedLevel(cache.playerId) or 0
            if w > 0 then
                lastWantedLevel = w
                lastWantedAt = GetGameTimer()
            elseif lastWantedLevel > 0 and (GetGameTimer() - lastWantedAt) > 12000 then
                lastWantedLevel = 0
            end
            Wait(1000)
        else
            Wait(2500)
        end
    end
end)

-- Unlock vanilla Mission Row PD interior/exterior doors whenever a player is inside the station footprint (0.00 ms idle away from MRPD).
local mrpdCenter = vec3(445.0, -990.0, 30.7)
local mrpdDoorModels = {
    [`v_ilev_ph_door01`] = true,
    [`v_ilev_ph_door001`] = true,
    [`v_ilev_ph_door002`] = true,
    [`v_ilev_ph_gendoor002`] = true,
    [`v_ilev_ph_gendoor004`] = true,
    [`v_ilev_ph_gendoor005`] = true,
    [`v_ilev_ph_gendoor006`] = true,
    [`v_ilev_ph_cellgate`] = true,
    [`v_ilev_arm_secdoor`] = true,
    [`v_ilev_rc_door2`] = true,
    [`v_ilev_gtdoor`] = true,
    [`v_ilev_gtdoor02`] = true,
}

local function unlockVanillaMrpdDoors()
    local objects = GetGamePool('CObject')
    for i = 1, #objects do
        local obj = objects[i]
        if DoesEntityExist(obj) then
            local model = GetEntityModel(obj)
            if mrpdDoorModels[model] then
                local c = GetEntityCoords(obj)
                if #(c - mrpdCenter) <= 55.0 then
                    FreezeEntityPosition(obj, false)
                    SetStateOfClosestDoorOfType(model, c.x, c.y, c.z, false, 0.0, false)
                end
            end
        end
    end
end

local mrpdPoint = lib.points.new({
    coords = mrpdCenter,
    distance = 55.0,
    onEnter = function()
        unlockVanillaMrpdDoors()
        CreateThread(function()
            while mrpdPoint and mrpdPoint.isClosest and mrpdPoint.currentDistance and mrpdPoint.currentDistance <= 55.0 do
                Wait(3000)
                unlockVanillaMrpdDoors()
            end
        end)
    end,
})

CreateThread(function()
    -- Wait briefly so sibling submodules (qbx_ignore, qbx_hudcomponents) finish startup initialization.
    Wait(250)
    applyPoliceState(GlobalState.aiPoliceEnabled == true)
end)