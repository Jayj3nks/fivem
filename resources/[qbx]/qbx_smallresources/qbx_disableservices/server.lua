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

local jailSchedule = {
    [1] = { months = 2, fine = 250 },
    [2] = { months = 4, fine = 500 },
    [3] = { months = 6, fine = 900 },
    [4] = { months = 8, fine = 1400 },
    [5] = { months = 10, fine = 2000 },
}
local lastArrestAt = {}
local arresting = {}

local function isPlayerDowned(src, player)
    local state = Player(src).state['qbx_medical:deathState']
    if state == 2 or state == 3 then return true end
    local meta = player.PlayerData and player.PlayerData.metadata
    return meta ~= nil and (meta.inlaststand == true or meta.isdead == true)
end

lib.callback.register('qbx_disableservices:server:aiArrest', function(source, reportedStars)
    if not (fallback and fallback.enabled == true and GlobalState.aiPoliceEnabled == true) then
        return { ok = false, reason = 'disabled' }
    end
    if (exports.qbx_core:GetDutyCountType('leo') or 0) > 0 then
        return { ok = false, reason = 'leo_online' }
    end
    if arresting[source] then
        return { ok = false, reason = 'busy' }
    end

    local now = GetGameTimer()
    if lastArrestAt[source] and (now - lastArrestAt[source]) < 30000 then
        return { ok = false, reason = 'cooldown' }
    end

    local player = exports.qbx_core:GetPlayer(source)
    if not player or not isPlayerDowned(source, player) then
        return { ok = false, reason = 'not_downed' }
    end
    if (tonumber(player.PlayerData.metadata.injail) or 0) > 0 then
        return { ok = false, reason = 'already_jailed' }
    end

    local serverStars = GetPlayerWantedLevel(source) or 0
    local stars = math.floor(tonumber(reportedStars) or 0)
    if serverStars > stars then stars = serverStars end
    if stars < 1 then return { ok = false, reason = 'not_wanted' } end
    if stars > 5 then stars = 5 end

    local penalty = jailSchedule[stars] or jailSchedule[1]
    arresting[source] = true
    lastArrestAt[source] = now

    local finePaid = player.Functions.RemoveMoney('cash', penalty.fine, 'ai-police-arrest-fine')
        or player.Functions.RemoveMoney('bank', penalty.fine, 'ai-police-arrest-fine')

    exports.qbx_medical:Revive(source)
    Wait(1200)

    local fineNote = finePaid and ('$%d fine'):format(penalty.fine) or 'fine waived (insufficient funds)'
    exports.qbx_core:Notify(source, ('Arrested by LSPD (%d-star): %d months in Bolingbroke (%s).'):format(stars, penalty.months, fineNote), 'error', 8000)

    local jailed = false
    if GetResourceState('xt-prison') == 'started' then
        local ok, res = pcall(function()
            return lib.callback.await('xt-prison:client:enterJail', source, penalty.months)
        end)
        jailed = ok and res == true
    end

    arresting[source] = nil
    return { ok = jailed, months = penalty.months, fine = finePaid and penalty.fine or 0 }
end)

AddEventHandler('playerDropped', function()
    lastArrestAt[source] = nil
    arresting[source] = nil
end)

CreateThread(syncAiPolice)
