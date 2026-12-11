local serverConfig = require 'config.server'
local sharedConfig = require 'config.shared'
local deathStateCfg = require('@qbx_medical.config.shared').deathState
local deathStateBag = DEATH_STATE_STATE_BAG or 'qbx_medical:deathState'
local aiCfg = sharedConfig.aiEms

---@type table<number, { token: string, readyAt: number, startedAt: number, origin: vector3, bucket: number }>
local activeDispatches = {}
---@type table<number, number>
local lastCompletedAt = {}
local tokenSeq = 0

local function isDowned(src)
    local state = Player(src).state[deathStateBag]
    if state == deathStateCfg.LAST_STAND or state == deathStateCfg.DEAD then
        return true
    end
    local player = exports.qbx_core:GetPlayer(src)
    local meta = player and player.PlayerData and player.PlayerData.metadata
    return meta ~= nil and (meta.inlaststand == true or meta.isdead == true)
end

local function cancelDispatch(src, notifyClient)
    if not activeDispatches[src] then return end
    activeDispatches[src] = nil
    if notifyClient then
        TriggerClientEvent('qbx_ambulancejob:client:cancelAiEms', src)
    end
end

local function billForAiEms(src)
    local cost = aiCfg.cost or 500
    if cost <= 0 then return true end
    local player = exports.qbx_core:GetPlayer(src)
    if not player then return false end

    local paid = player.Functions.RemoveMoney('bank', cost, 'ai-ems-revive')
        or player.Functions.RemoveMoney('cash', cost, 'ai-ems-revive')

    if paid then
        if serverConfig.depositSociety then
            pcall(serverConfig.depositSociety, 'ambulance', cost)
        end
        TriggerClientEvent('hospital:client:SendBillEmail', src, cost)
        return true
    end

    exports.qbx_core:Notify(src, 'AI EMS treated you on emergency credit.', 'inform')
    return true
end

---@param src number
---@param silentIfAlive? boolean
---@return { ok: boolean, mode?: 'ai'|'player', reason?: string }
function TryDispatchAiEms(src, silentIfAlive)
    if not aiCfg or not aiCfg.enabled then
        return { ok = false, reason = 'disabled' }
    end

    local player = exports.qbx_core:GetPlayer(src)
    if not player then
        return { ok = false, reason = 'no_player' }
    end

    if not isDowned(src) then
        if not silentIfAlive then
            exports.qbx_core:Notify(src, 'You are not downed.', 'error')
        end
        return { ok = false, reason = 'alive' }
    end

    local emsCount = exports.qbx_core:GetDutyCountType('ems') or 0
    if emsCount > 0 then
        return { ok = false, reason = 'ems_online' }
    end

    if activeDispatches[src] then
        exports.qbx_core:Notify(src, 'AI EMS is already on the way to your location.', 'inform')
        return { ok = true, mode = 'ai' }
    end

    local now = GetGameTimer()
    local prev = lastCompletedAt[src]
    if prev and (now - prev) < aiCfg.cooldownMs then
        local waitSec = math.ceil((aiCfg.cooldownMs - (now - prev)) / 1000)
        exports.qbx_core:Notify(src, ('AI EMS units are resetting. Try again in %ds.'):format(waitSec), 'error')
        return { ok = false, reason = 'cooldown' }
    end

    local ped = GetPlayerPed(src)
    if ped == 0 then
        return { ok = false, reason = 'no_ped' }
    end

    tokenSeq += 1
    local token = ('%d:%d:%d'):format(src, now, tokenSeq)
    activeDispatches[src] = {
        token = token,
        startedAt = now,
        readyAt = now + aiCfg.minResponseMs,
        origin = GetEntityCoords(ped),
        bucket = GetPlayerRoutingBucket(src),
    }

    TriggerClientEvent('qbx_ambulancejob:client:dispatchAiEms', src, token, aiCfg.cost)
    exports.qbx_core:Notify(src, ('911: AI EMS dispatched to your location ($%d).'):format(aiCfg.cost), 'inform')

    SetTimeout(aiCfg.expiryMs, function()
        local current = activeDispatches[src]
        if current and current.token == token then
            cancelDispatch(src, true)
            exports.qbx_core:Notify(src, 'AI EMS dispatch timed out. Press [G] to request again.', 'error')
        end
    end)

    return { ok = true, mode = 'ai' }
end

lib.callback.register('qbx_ambulancejob:server:requestAiEms', function(source)
    local res = TryDispatchAiEms(source, false)
    if not res.ok and res.reason == 'ems_online' then
        local ped = GetPlayerPed(source)
        if ped ~= 0 then
            local coords = GetEntityCoords(ped)
            local players = exports.qbx_core:GetQBPlayers()
            for _, v in pairs(players) do
                if v.PlayerData.job.type == 'ems' and v.PlayerData.job.onduty then
                    TriggerClientEvent('hospital:client:ambulanceAlert', v.PlayerData.source, coords, locale('info.civ_down'))
                end
            end
            exports.qbx_core:Notify(source, locale('info.help_requested'), 'inform')
            return { ok = true, mode = 'player' }
        end
    end
    return res
end)

lib.callback.register('qbx_ambulancejob:server:completeAiEms', function(source, token)
    local dispatch = activeDispatches[source]
    if not dispatch or type(token) ~= 'string' or dispatch.token ~= token then
        return false
    end

    if GetGameTimer() < dispatch.readyAt then
        return false
    end

    local ped = GetPlayerPed(source)
    if ped == 0 or not isDowned(source) then
        cancelDispatch(source, false)
        return false
    end

    if GetPlayerRoutingBucket(source) ~= dispatch.bucket then
        cancelDispatch(source, false)
        return false
    end

    if #(GetEntityCoords(ped) - dispatch.origin) > aiCfg.maxOriginDrift then
        cancelDispatch(source, false)
        exports.qbx_core:Notify(source, 'You moved too far from the dispatch location. Press [G] to recall AI EMS.', 'error')
        return false
    end

    activeDispatches[source] = nil
    lastCompletedAt[source] = GetGameTimer()
    billForAiEms(source)
    exports.qbx_medical:Revive(source)
    return true
end)

RegisterNetEvent('qbx_ambulancejob:server:cancelAiEms', function(token)
    if GetInvokingResource() then return end
    local dispatch = activeDispatches[source]
    if dispatch and (token == nil or dispatch.token == token) then
        activeDispatches[source] = nil
    end
end)

AddEventHandler('knb_cad:server:publicCall', function(src, kind)
    if kind ~= '911' then return end
    TryDispatchAiEms(src, true)
end)

AddStateBagChangeHandler(deathStateBag, nil, function(bagName, _, value)
    if value ~= deathStateCfg.ALIVE or type(bagName) ~= 'string' then return end
    local src = GetPlayerFromStateBagName(bagName)
    if src and src > 0 and activeDispatches[src] then
        cancelDispatch(src, true)
    end
end)

AddEventHandler('QBCore:Server:OnPlayerUnload', function(src)
    cancelDispatch(src, false)
    lastCompletedAt[src] = nil
end)

AddEventHandler('playerDropped', function()
    activeDispatches[source] = nil
    lastCompletedAt[source] = nil
end)

lib.print.info(('AI EMS fallback ready (enabled=%s, cost=$%d, bag=%s)'):format(tostring(aiCfg and aiCfg.enabled == true), aiCfg and aiCfg.cost or 0, deathStateBag))
