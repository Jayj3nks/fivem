-- SPDX-License-Identifier: GPL-3.0-or-later
-- Server callback for srp_city_pulse (Workstream J).
-- Strictly read-only: NO money, items, identity, progression, or database writes.

local function isEnabled()
    local ok, val = pcall(function()
        return exports.srp_config and exports.srp_config:GetFeatureFlag(SRPCityPulseConfig.featureFlag)
    end)
    return ok and val == true
end

local function checkFlag(flagName)
    local ok, val = pcall(function()
        return exports.srp_config and exports.srp_config:GetFeatureFlag(flagName)
    end)
    return ok and val == true
end

local function isResourceRunning(name)
    return GetResourceState(name) == 'started'
end

local function countLoadedCharacters()
    if exports.qbx_core and exports.qbx_core.GetQBPlayers ~= nil then
        local ok, players = pcall(function()
            return exports.qbx_core:GetQBPlayers()
        end)
        if ok and type(players) == 'table' then
            local n = 0
            for _ in pairs(players) do
                n = n + 1
            end
            return n
        end
    end
    return 0
end

local function getActiveEventCount()
    if not isResourceRunning('srp_leisure') then
        return 0
    end
    if exports.srp_leisure and exports.srp_leisure.GetActiveEventCount ~= nil then
        local ok, count = pcall(function()
            return exports.srp_leisure:GetActiveEventCount()
        end)
        if ok and type(count) == 'number' and count >= 0 then
            return math.floor(count)
        end
    end
    return 0
end

local function getNextSkillGoal(src)
    if not isResourceRunning('srp_skills') then
        return nil
    end
    if not (exports.srp_skills and exports.srp_skills.GetAllSkills ~= nil) then
        return nil
    end
    local ok, skills = pcall(function()
        return exports.srp_skills:GetAllSkills(src)
    end)
    if not ok or type(skills) ~= 'table' then
        return nil
    end
    local best = nil
    for skillId, data in pairs(skills) do
        if type(data) == 'table' and type(data.level) == 'number' then
            local remaining = tonumber(data.xpToNext)
            if remaining and remaining > 0 then
                if not best or remaining < best.xpToNext or (remaining == best.xpToNext and tostring(skillId) < best.id) then
                    best = {
                        id = tostring(skillId),
                        label = tostring(data.label or skillId),
                        level = math.floor(data.level),
                        xpToNext = math.floor(remaining),
                    }
                end
            end
        end
    end
    return best
end

local function getScheduledEventCount()
    if not isResourceRunning('srp_leisure') or not checkFlag('scheduledEventsEnabled') then
        return 0
    end
    if exports.srp_leisure and exports.srp_leisure.GetScheduledEventCount ~= nil then
        local ok, count = pcall(function()
            return exports.srp_leisure:GetScheduledEventCount()
        end)
        if ok and type(count) == 'number' and count >= 0 then
            return math.floor(count)
        end
    end
    return 0
end

local function makeEquipmentChecker(src)
    if not isResourceRunning('ox_inventory') then return nil end
    local cache = {}
    return function(itemName)
        if cache[itemName] ~= nil then return cache[itemName] end
        local ok, cnt = pcall(function()
            return exports.ox_inventory:Search(src, 'count', itemName)
        end)
        local owned = ok and (tonumber(cnt) or 0) >= 1
        cache[itemName] = owned
        return owned
    end
end

lib.callback.register('srp_city_pulse:get', function(source, includeAll)
    if not source or source <= 0 then
        return { enabled = false }
    end
    if not isEnabled() then
        return { enabled = false, message = 'City Pulse is currently disabled.' }
    end

    if exports.srp_security and exports.srp_security.CheckRateLimit ~= nil then
        local allowed = exports.srp_security:CheckRateLimit(source, SRPCityPulseConfig.rateLimitPreset)
        if not allowed then
            return { enabled = true, throttled = true, message = 'Please wait a moment before refreshing City Pulse.' }
        end
    end

    local player = exports.qbx_core and exports.qbx_core:GetPlayer(source) or nil
    if not player then
        return { enabled = false, message = 'Load a character before opening City Pulse.' }
    end

    local activePlayers = countLoadedCharacters()
    local rotSec = math.max(60, tonumber(SRPCityPulseConfig.rotationSeconds) or 1800)
    local slot = math.floor(os.time() / rotSec)
    local hasItemFn = makeEquipmentChecker(source)
    local highlights = SRPCityPulseSelect(slot, activePlayers, isResourceRunning, checkFlag, hasItemFn)

    return {
        enabled = true,
        slot = slot,
        activePlayers = activePlayers,
        activeEvents = getActiveEventCount(),
        scheduledEvents = getScheduledEventCount(),
        nextSkillGoal = getNextSkillGoal(source),
        activities = highlights,
        allEligible = includeAll == true and SRPCityPulseListEligible(activePlayers, isResourceRunning, checkFlag, hasItemFn) or nil,
        note = 'Counts reflect live loaded characters and active events only.',
    }
end)

exports('GetHighlightsSnapshot', function(slotOverride)
    if not isEnabled() then
        return {}
    end
    local activePlayers = countLoadedCharacters()
    local rotSec = math.max(60, tonumber(SRPCityPulseConfig.rotationSeconds) or 1800)
    local slot = slotOverride ~= nil and math.floor(tonumber(slotOverride) or 0) or math.floor(os.time() / rotSec)
    return SRPCityPulseSelect(slot, activePlayers, isResourceRunning, checkFlag)
end)
