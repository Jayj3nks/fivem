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

CreateThread(function()
    -- Wait briefly so sibling submodules (qbx_ignore, qbx_hudcomponents) finish startup initialization.
    Wait(250)
    applyPoliceState(GlobalState.aiPoliceEnabled == true)
end)