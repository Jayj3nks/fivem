-- Server-authoritative P0 interim 911/311 dispatch routing.
-- Never broadcasts alerts to civilians or off-duty staff.

local callCounter = 0

local function isSupersededByCad()
    if exports.srp_config:GetFeatureFlag('knbCadTrialEnabled') == true then
        return true, 'knbCadTrialEnabled_flag'
    end
    local list = SRPDispatchLiteConfig.supersedingResources or {}
    for i = 1, #list do
        if GetResourceState(list[i]) == 'started' then
            return true, list[i]
        end
    end
    return false, nil
end

local function isDispatchActive()
    if exports.srp_config:GetFeatureFlag('simple911Enabled') ~= true then
        return false, 'feature_disabled'
    end
    local superseded, reason = isSupersededByCad()
    if superseded then
        return false, reason
    end
    return true, nil
end

local function buildAllowedJobSet(channel)
    local set = {}
    local list = SRPDispatchLiteConfig.responderJobs[channel] or {}
    for i = 1, #list do
        set[list[i]] = true
    end
    return set
end

local function getCallerLabel(player, src)
    local pd = player and player.PlayerData
    local ci = pd and pd.charinfo
    if type(ci) == 'table' and (ci.firstname or ci.lastname) then
        local full = exports.srp_security:SanitizeText(
            ('%s %s'):format(tostring(ci.firstname or ''), tostring(ci.lastname or '')),
            64
        )
        local phone = ci.phone and exports.srp_security:SanitizeText(tostring(ci.phone), 24) or nil
        if phone and phone ~= '' then
            return ('%s (%s)'):format(full, phone)
        end
        return full
    end
    return ('Caller #%d'):format(src)
end

local function getOnDutyResponderSources(channel)
    local allowed = buildAllowedJobSet(channel)
    local targets = {}
    local players = exports.qbx_core:GetQBPlayers()
    if type(players) ~= 'table' then
        return targets
    end
    for srcKey, player in pairs(players) do
        local pd = type(player) == 'table' and player.PlayerData or nil
        local job = pd and pd.job or nil
        if job and allowed[job.name] == true and job.onduty == true then
            local targetSrc = tonumber(pd.source or srcKey)
            if targetSrc and targetSrc > 0 then
                targets[#targets + 1] = math.floor(targetSrc)
            end
        end
    end
    table.sort(targets)
    return targets
end

local function handleDispatchCall(source, rawArgs, channel)
    local src = tonumber(source)
    if not src or src <= 0 then
        print('[srp_dispatch_lite] Console cannot place in-world /' .. channel .. ' calls.')
        return { ok = false, reason = 'console_disallowed' }
    end
    src = math.floor(src)

    local active, inactiveReason = isDispatchActive()
    if not active then
        if inactiveReason == 'feature_disabled' then
            TriggerClientEvent('ox_lib:notify', src, {
                title = 'Dispatch',
                description = 'Emergency call line is currently disabled.',
                type = 'inform',
            })
        end
        return { ok = false, reason = inactiveReason }
    end

    -- Rate limit via srp_security (default preset: 2 calls per 30s)
    local allowed, retryMs = exports.srp_security:CheckRateLimit(src, 'dispatch:call_911')
    if not allowed then
        local waitSec = math.max(1, math.ceil((retryMs or 1000) / 1000))
        TriggerClientEvent('ox_lib:notify', src, {
            title = channel .. ' Cooldown',
            description = ('Please wait %ds before sending another call.'):format(waitSec),
            type = 'error',
        })
        return { ok = false, reason = 'rate_limited', retryAfterMs = retryMs }
    end

    local joined = type(rawArgs) == 'table' and table.concat(rawArgs, ' ') or tostring(rawArgs or '')
    local okStr, message, strErr = exports.srp_security:AssertString(
        joined,
        SRPDispatchLiteConfig.minMessageLength or 4,
        SRPDispatchLiteConfig.maxMessageLength or 240
    )
    if not okStr then
        TriggerClientEvent('ox_lib:notify', src, {
            title = 'Usage: /' .. channel .. ' [details]',
            description = strErr == 'string_too_long'
                and ('Keep call details under %d characters.'):format(SRPDispatchLiteConfig.maxMessageLength or 240)
                or ('Provide at least %d characters describing the location/situation.'):format(SRPDispatchLiteConfig.minMessageLength or 4),
            type = 'error',
        })
        return { ok = false, reason = strErr }
    end

    local player = exports.qbx_core:GetPlayer(src)
    if not player or not player.PlayerData then
        return { ok = false, reason = 'player_not_loaded' }
    end

    local ped = GetPlayerPed(src)
    if not ped or ped == 0 or not DoesEntityExist(ped) then
        return { ok = false, reason = 'missing_ped' }
    end

    local coords = GetEntityCoords(ped)
    callCounter = callCounter + 1
    local callId = callCounter
    local callerLabel = getCallerLabel(player, src)
    local responders = getOnDutyResponderSources(channel)

    local payload = {
        id = callId,
        channel = channel,
        caller = callerLabel,
        message = message,
        coords = { x = coords.x, y = coords.y, z = coords.z },
        durationSec = SRPDispatchLiteConfig.blipDurationSeconds or 120,
    }

    for i = 1, #responders do
        TriggerClientEvent('srp_dispatch_lite:client:alert', responders[i], payload)
    end

    exports.srp_security:LogAudit({
        severity = 'info',
        category = 'dispatch',
        rule = 'call_' .. channel,
        source = src,
        citizenid = player.PlayerData.citizenid,
        details = {
            callId = callId,
            channel = channel,
            respondersNotified = #responders,
            coords = {
                x = math.floor(coords.x * 10) / 10,
                y = math.floor(coords.y * 10) / 10,
                z = math.floor(coords.z * 10) / 10,
            },
            message = message,
        },
    })

    TriggerClientEvent('ox_lib:notify', src, {
        title = ('%s Call #%d Sent'):format(channel, callId),
        description = #responders > 0
            and ('Dispatched to %d on-duty unit(s).'):format(#responders)
            or 'Call logged. No emergency units are currently on duty.',
        type = #responders > 0 and 'success' or 'inform',
    })

    return { ok = true, callId = callId, respondersNotified = #responders }
end

-- Only register /911 and /311 commands when NOT superseded by knb_cad / bub-mdt / ps-dispatch
-- so we never collide with the active CAD resource's chat commands.
local commandsBound = false
local function ensureCommandsBoundIfActive()
    if commandsBound then return end
    local superseded = isSupersededByCad()
    if superseded then return end
    commandsBound = true
    RegisterCommand(SRPDispatchLiteConfig.emergencyCommand, function(source, args)
        handleDispatchCall(source, args, '911')
    end, false)
    RegisterCommand(SRPDispatchLiteConfig.nonEmergencyCommand, function(source, args)
        handleDispatchCall(source, args, '311')
    end, false)
end

ensureCommandsBoundIfActive()

AddEventHandler('onResourceStart', function(resourceName)
    if resourceName ~= GetCurrentResourceName() then
        return
    end
    local active, reason = isDispatchActive()
    if active then
        ensureCommandsBoundIfActive()
        print('[srp_dispatch_lite] Ready (interim /911 & /311 active; auto-yields to knb_cad).')
    else
        print(('[srp_dispatch_lite] Standby mode (superseded: %s; /911 & /311 commands not bound).'):format(tostring(reason)))
    end
end)

exports('IsActive', isDispatchActive)
exports('AreCommandsBound', function() return commandsBound end)
exports('SubmitCall', handleDispatchCall)
