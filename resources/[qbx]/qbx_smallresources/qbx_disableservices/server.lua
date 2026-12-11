local config = lib.load('qbx_disableservices.config')
local fallback = config.aiPoliceFallback
local lastState = nil
local pending = false

local function syncAiPolice()
    pending = false
    local leoCount = exports.qbx_core:GetDutyCountType('leo') or 0
    local shouldEnable = fallback and fallback.enabled == true and leoCount == 0
    if shouldEnable == lastState then return end

    lastState = shouldEnable
    GlobalState:set('aiPoliceEnabled', shouldEnable, true)
    lib.print.info(('AI police fallback %s (on-duty LEO: %d)'):format(shouldEnable and 'ENABLED' or 'DISABLED', leoCount))
end

local function scheduleSync()
    if pending then return end
    pending = true
    SetTimeout(0, syncAiPolice)
end

AddEventHandler('QBCore:Server:PlayerLoaded', scheduleSync)
AddEventHandler('QBCore:Server:OnPlayerUnload', scheduleSync)
AddEventHandler('QBCore:Server:PlayerDropped', scheduleSync)
AddEventHandler('QBCore:Server:SetDuty', scheduleSync)
AddEventHandler('QBCore:Server:OnJobUpdate', scheduleSync)

CreateThread(syncAiPolice)
