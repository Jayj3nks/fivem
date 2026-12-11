-- SPDX-License-Identifier: GPL-3.0-or-later
-- Server-authoritative slot & billing enforcement for srp_crew.

local rolesById = {}
for i = 1, #SRPCrewConfig.roles do
    rolesById[SRPCrewConfig.roles[i].id] = SRPCrewConfig.roles[i]
end

---@type table<number, table<string, { role: string, hiredAt: number }>>
local activeSquads = {}
local lastHireAt = {}
local seq = 0

local function getCriminalLevel(src)
    local ok, skill = pcall(function()
        return exports.srp_skills and exports.srp_skills:GetSkill(src, 'criminal')
    end)
    if ok and type(skill) == 'table' then
        return tonumber(skill.level) or 1
    end
    return 1
end

local function getMaxSlots(level)
    for i = 1, #SRPCrewConfig.maxSlotsByLevel do
        local tier = SRPCrewConfig.maxSlotsByLevel[i]
        if level >= tier.minLevel then
            return tier.slots
        end
    end
    return 2
end

local function squadCount(src)
    local s = activeSquads[src]
    if not s then return 0 end
    local n = 0
    for _ in pairs(s) do n += 1 end
    return n
end

local function isNearRecruiter(src)
    local ped = GetPlayerPed(src)
    if ped == 0 then return false end
    local coords = GetEntityCoords(ped)
    for i = 1, #SRPCrewConfig.recruiters do
        if #(coords - SRPCrewConfig.recruiters[i].coords) <= SRPCrewConfig.recruitRadius then
            return true
        end
    end
    return false
end

lib.callback.register('srp_crew:getState', function(source)
    local lvl = getCriminalLevel(source)
    return {
        criminalLevel = lvl,
        maxSlots = getMaxSlots(lvl),
        activeCount = squadCount(source),
    }
end)

lib.callback.register('srp_crew:hire', function(source, roleId)
    if type(roleId) ~= 'string' then return { ok = false, message = 'Invalid role.' } end
    local role = rolesById[roleId]
    if not role then return { ok = false, message = 'Unknown crew role.' } end

    local player = exports.qbx_core:GetPlayer(source)
    if not player then return { ok = false, message = 'Player unavailable.' } end

    if not isNearRecruiter(source) then
        return { ok = false, message = 'Head to a Crew Contact blip to recruit.' }
    end

    local now = GetGameTimer()
    if lastHireAt[source] and (now - lastHireAt[source]) < SRPCrewConfig.recruitCooldownMs then
        return { ok = false, message = 'Hold on a second before recruiting another member.' }
    end

    local lvl = getCriminalLevel(source)
    if lvl < (role.minLevel or 1) then
        return { ok = false, message = ('Requires Criminal level %d.'):format(role.minLevel) }
    end

    local maxSlots = getMaxSlots(lvl)
    if squadCount(source) >= maxSlots then
        return { ok = false, message = ('Crew full (%d/%d). Dismiss a member or raise criminal level.'):format(squadCount(source), maxSlots) }
    end

    local paid = player.Functions.RemoveMoney('cash', role.cost, 'srp-crew-hire-' .. role.id)
        or player.Functions.RemoveMoney('bank', role.cost, 'srp-crew-hire-' .. role.id)
    if not paid then
        return { ok = false, message = ('Need $%d (cash or bank) to recruit %s.'):format(role.cost, role.label) }
    end

    lastHireAt[source] = now
    seq += 1
    local memberId = ('c_%d_%d'):format(source, seq)
    activeSquads[source] = activeSquads[source] or {}
    activeSquads[source][memberId] = { role = role.id, hiredAt = now }

    local model = role.models[math.random(1, #role.models)]
    return {
        ok = true,
        member = {
            id = memberId,
            roleId = role.id,
            label = role.label,
            model = model,
            health = role.health,
            armor = role.armor,
            weapon = role.weapon,
        },
        message = ('Recruited %s for $%d.'):format(role.label, role.cost),
    }
end)

lib.callback.register('srp_crew:release', function(source, memberId)
    local s = activeSquads[source]
    if not s then return true end
    if memberId == 'all' then
        activeSquads[source] = nil
    elseif type(memberId) == 'string' then
        s[memberId] = nil
    end
    return true
end)

AddEventHandler('QBCore:Server:OnPlayerUnload', function(src)
    activeSquads[src] = nil
    lastHireAt[src] = nil
end)

AddEventHandler('playerDropped', function()
    activeSquads[source] = nil
    lastHireAt[source] = nil
end)

lib.print.info(('srp_crew ready (%d recruiters, /%s).'):format(#SRPCrewConfig.recruiters, SRPCrewConfig.command))
