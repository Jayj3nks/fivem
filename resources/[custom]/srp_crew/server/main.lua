-- SPDX-License-Identifier: GPL-3.0-or-later
-- Server-authoritative slot & billing enforcement for San Andreas-style street NPC recruitment.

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

    local now = GetGameTimer()
    if lastHireAt[source] and (now - lastHireAt[source]) < SRPCrewConfig.recruitCooldownMs then
        return { ok = false, message = 'Wait a moment before recruiting another homie.' }
    end

    local lvl = getCriminalLevel(source)
    if lvl < (role.minLevel or 1) then
        return { ok = false, message = ('Requires Criminal level %d.'):format(role.minLevel) }
    end

    local maxSlots = getMaxSlots(lvl)
    if squadCount(source) >= maxSlots then
        return { ok = false, message = ('Squad full (%d/%d). Dismiss someone in /%s or raise criminal level.'):format(squadCount(source), maxSlots, SRPCrewConfig.command) }
    end

    local bankBal = tonumber(player.PlayerData.money and player.PlayerData.money.bank) or 0
    local paid = player.Functions.RemoveMoney('cash', role.cost, 'srp-crew-hire-' .. role.id)
        or (bankBal >= role.cost and player.Functions.RemoveMoney('bank', role.cost, 'srp-crew-hire-' .. role.id))
    if not paid then
        return { ok = false, message = ('Need $%d (cash or positive bank balance) to recruit %s.'):format(role.cost, role.label) }
    end

    lastHireAt[source] = now
    seq += 1
    local memberId = ('c_%d_%d'):format(source, seq)
    activeSquads[source] = activeSquads[source] or {}
    activeSquads[source][memberId] = { role = role.id, hiredAt = now }

    return {
        ok = true,
        maxSlots = maxSlots,
        member = {
            id = memberId,
            roleId = role.id,
            label = role.label,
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

lib.print.info(('srp_crew ready (San Andreas street recruitment active, /%s).'):format(SRPCrewConfig.command))
