-- Event-driven client handler for srp_dispatch_lite (0.00 ms idle — zero tick loops).

local activeBlips = {}

local function removeBlipHandle(entry)
    if entry and entry.blip and DoesBlipExist(entry.blip) then
        RemoveBlip(entry.blip)
    end
end

local function clearAllBlips()
    for i = #activeBlips, 1, -1 do
        removeBlipHandle(activeBlips[i])
        activeBlips[i] = nil
    end
end

local function trimOldBlips()
    local maxCount = SRPDispatchLiteConfig.maxActiveBlipsPerClient or 6
    while #activeBlips >= maxCount do
        local oldest = table.remove(activeBlips, 1)
        removeBlipHandle(oldest)
    end
end

RegisterNetEvent('srp_dispatch_lite:client:alert', function(payload)
    if type(payload) ~= 'table' or type(payload.coords) ~= 'table' then
        return
    end

    local channel = payload.channel == '311' and '311' or '911'
    local style = SRPDispatchLiteConfig.blips[channel] or SRPDispatchLiteConfig.blips['911']
    local x = tonumber(payload.coords.x) or 0.0
    local y = tonumber(payload.coords.y) or 0.0
    local z = tonumber(payload.coords.z) or 0.0
    local callId = tonumber(payload.id) or 0
    local durationMs = math.max(15, math.min(600, tonumber(payload.durationSec) or 120)) * 1000

    local streetHash, crossHash = GetStreetNameAtCoord(x, y, z)
    local street = GetStreetNameFromHashKey(streetHash)
    local cross = (crossHash and crossHash ~= 0) and GetStreetNameFromHashKey(crossHash) or ''
    local locationText = (cross ~= '' and (street .. ' / ' .. cross)) or street

    trimOldBlips()
    local blip = AddBlipForCoord(x, y, z)
    SetBlipSprite(blip, style.sprite)
    SetBlipColour(blip, style.color)
    SetBlipScale(blip, style.scale)
    SetBlipAsShortRange(blip, false)
    BeginTextCommandSetBlipName('STRING')
    AddTextComponentSubstringPlayerName(('%s #%d'):format(style.labelPrefix, callId))
    EndTextCommandSetBlipName(blip)

    local entry = { id = callId, blip = blip }
    activeBlips[#activeBlips + 1] = entry

    SetTimeout(durationMs, function()
        for i = #activeBlips, 1, -1 do
            if activeBlips[i] == entry then
                removeBlipHandle(entry)
                table.remove(activeBlips, i)
                break
            end
        end
    end)

    lib.notify({
        title = ('%s Call #%d — %s'):format(style.labelPrefix, callId, locationText ~= '' and locationText or 'Marked on GPS'),
        description = ('%s: %s'):format(tostring(payload.caller or 'Caller'), tostring(payload.message or '')),
        type = channel == '911' and 'error' or 'inform',
        duration = 10000,
    })

    if channel == '911' then
        PlaySoundFrontend(-1, 'Beep_Red', 'DLC_HEIST_HACKING_SNAKE_SOUNDS', true)
    end
end)

RegisterCommand(SRPDispatchLiteConfig.clearBlipCommand, function()
    clearAllBlips()
    lib.notify({
        title = 'Dispatch',
        description = 'Cleared active dispatch blips.',
        type = 'inform',
    })
end, false)

RegisterNetEvent('QBCore:Client:OnPlayerUnload', clearAllBlips)
AddEventHandler('onResourceStop', function(resourceName)
    if resourceName == GetCurrentResourceName() then
        clearAllBlips()
    end
end)

local function isSupersededClient()
    if GetResourceState('srp_config') == 'started' then
        local ok, flag = pcall(function() return exports.srp_config:GetFeatureFlag('knbCadTrialEnabled') end)
        if ok and flag == true then return true end
    end
    local list = SRPDispatchLiteConfig.supersedingResources or {}
    for i = 1, #list do
        if GetResourceState(list[i]) == 'started' then
            return true
        end
    end
    return false
end

if not isSupersededClient() then
    TriggerEvent('chat:addSuggestion', '/' .. SRPDispatchLiteConfig.emergencyCommand, 'Send an emergency call to on-duty police, EMS & fire', {
        { name = 'message', help = 'Describe the emergency and details' },
    })
    TriggerEvent('chat:addSuggestion', '/' .. SRPDispatchLiteConfig.nonEmergencyCommand, 'Send a non-emergency call to on-duty police, EMS & fire', {
        { name = 'message', help = 'Describe the non-emergency request' },
    })
end
TriggerEvent('chat:addSuggestion', '/' .. SRPDispatchLiteConfig.clearBlipCommand, 'Clear active srp_dispatch_lite map blips')
