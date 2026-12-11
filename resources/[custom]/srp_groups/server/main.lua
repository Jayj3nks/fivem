-- Server-authoritative co-op crew management & eligible 1.25x bonus verification.

local nextGroupId = 1
local groups = {}          -- [groupId] = { id, name, leader, members = { src1, src2, ... } }
local playerGroup = {}     -- [src] = groupId
local pendingInvites = {}  -- [targetSrc] = { groupId, fromSrc, fromName, expiresAt }

local function getDisplayName(src)
    local p = exports.qbx_core:GetPlayer(src)
    local ci = p and p.PlayerData and p.PlayerData.charinfo
    if type(ci) == 'table' and (ci.firstname or ci.lastname) then
        return exports.srp_security:SanitizeText(('%s %s'):format(tostring(ci.firstname or ''), tostring(ci.lastname or '')), 48)
    end
    return ('Player #%d'):format(src)
end

local function notifyMembers(group, title, desc, ntype, excludeSrc)
    for i = 1, #group.members do
        local m = group.members[i]
        if m ~= excludeSrc then
            TriggerClientEvent('ox_lib:notify', m, { title = title, description = desc, type = ntype or 'inform' })
        end
    end
end

local function serializeGroup(group, viewerSrc)
    if not group then
        local inv = pendingInvites[viewerSrc]
        local validInv = nil
        if inv and inv.expiresAt > GetGameTimer() and groups[inv.groupId] then
            validInv = {
                groupId = inv.groupId,
                groupName = groups[inv.groupId].name,
                fromName = inv.fromName,
            }
        end
        return {
            inGroup = false,
            soloMultiplier = exports.srp_config:GetJobMultiplier(false),
            coopMultiplier = exports.srp_config:GetJobMultiplier(true),
            coopTrialEnabled = exports.srp_config:GetFeatureFlag('coopTrialEnabled'),
            pendingInvite = validInv,
        }
    end
    local roster = {}
    for i = 1, #group.members do
        local m = group.members[i]
        roster[#roster + 1] = {
            source = m,
            name = getDisplayName(m),
            isLeader = (m == group.leader),
        }
    end
    return {
        inGroup = true,
        id = group.id,
        name = group.name,
        isLeader = (group.leader == viewerSrc),
        maxMembers = SRPGroupsConfig.maxMembers or 4,
        members = roster,
        coopEligibleCount = #group.members >= 2,
        soloMultiplier = exports.srp_config:GetJobMultiplier(false),
        coopMultiplier = exports.srp_config:GetJobMultiplier(true),
        coopTrialEnabled = exports.srp_config:GetFeatureFlag('coopTrialEnabled'),
    }
end

local function removeMember(src, reasonText)
    local gid = playerGroup[src]
    if not gid then return false end
    playerGroup[src] = nil
    local g = groups[gid]
    if not g then return true end

    local name = getDisplayName(src)
    for i = #g.members, 1, -1 do
        if g.members[i] == src then
            table.remove(g.members, i)
            break
        end
    end

    if #g.members == 0 then
        groups[gid] = nil
        return true
    end

    if g.leader == src then
        g.leader = g.members[1]
        notifyMembers(g, 'Crew Leader Changed', ('%s is now the leader of %s.'):format(getDisplayName(g.leader), g.name), 'inform')
    end
    notifyMembers(g, 'Crew Update', ('%s %s'):format(name, reasonText or 'left the crew.'), 'inform')
    return true
end

-- Check whether src is actively in a >=2-member crew with at least 1 crewmate within radius
local function isInCoopCrew(src, radius)
    local gid = playerGroup[src]
    if not gid then return false, 0 end
    local g = groups[gid]
    if not g or #g.members < 2 then return false, 0 end

    local myPed = GetPlayerPed(src)
    if not myPed or myPed == 0 or not DoesEntityExist(myPed) then return false, 0 end
    local myCoords = GetEntityCoords(myPed)
    local maxDist = tonumber(radius) or SRPGroupsConfig.defaultCoopRadius or 120.0
    local nearbyCount = 0

    for i = 1, #g.members do
        local mate = g.members[i]
        if mate ~= src then
            local ped = GetPlayerPed(mate)
            if ped and ped ~= 0 and DoesEntityExist(ped) then
                local dist = #(GetEntityCoords(ped) - myCoords)
                if dist <= maxDist then
                    nearbyCount = nearbyCount + 1
                end
            end
        end
    end
    return nearbyCount >= 1, nearbyCount
end

local function getEffectiveJobMultiplier(src, radius)
    local coop, nearby = isInCoopCrew(src, radius)
    return exports.srp_config:GetJobMultiplier(coop), coop, nearby
end

lib.callback.register('srp_groups:getState', function(source)
    if not exports.srp_security:CheckRateLimit(source, 'groups:action') then return nil end
    return serializeGroup(groups[playerGroup[source]], source)
end)

lib.callback.register('srp_groups:create', function(source, rawName)
    if not exports.srp_security:CheckRateLimit(source, 'groups:action') then
        return { ok = false, message = 'Slow down a moment.' }
    end
    if playerGroup[source] then
        return { ok = false, message = 'Leave your current crew first.' }
    end
    local okName, cleanName = exports.srp_security:AssertString(rawName, 2, 28)
    if not okName then
        cleanName = getDisplayName(source) .. "'s Crew"
    end
    local gid = nextGroupId
    nextGroupId = nextGroupId + 1
    groups[gid] = {
        id = gid,
        name = cleanName,
        leader = source,
        members = { source },
    }
    playerGroup[source] = gid
    pendingInvites[source] = nil
    return { ok = true, message = ('Created crew "%s".'):format(cleanName), state = serializeGroup(groups[gid], source) }
end)

lib.callback.register('srp_groups:invite', function(source, rawTargetId)
    if not exports.srp_security:CheckRateLimit(source, 'groups:action') then
        return { ok = false, message = 'Slow down a moment.' }
    end
    local gid = playerGroup[source]
    local g = gid and groups[gid]
    if not g or g.leader ~= source then
        return { ok = false, message = 'Only the crew leader can invite players.' }
    end
    if #g.members >= (SRPGroupsConfig.maxMembers or 4) then
        return { ok = false, message = 'Crew is full.' }
    end
    local okId, target = exports.srp_security:AssertPositiveInt(tonumber(rawTargetId))
    if not okId or target == source then
        return { ok = false, message = 'Invalid player server ID.' }
    end
    if not exports.qbx_core:GetPlayer(target) then
        return { ok = false, message = 'Player is not online.' }
    end
    if playerGroup[target] then
        return { ok = false, message = 'That player is already in a crew.' }
    end

    local fromName = getDisplayName(source)
    pendingInvites[target] = {
        groupId = gid,
        fromSrc = source,
        fromName = fromName,
        expiresAt = GetGameTimer() + (SRPGroupsConfig.inviteExpireMs or 60000),
    }
    TriggerClientEvent('ox_lib:notify', target, {
        title = 'Crew Invite',
        description = ('%s invited you to "%s". Use /%s to accept or decline!'):format(fromName, g.name, SRPGroupsConfig.command),
        type = 'inform',
        duration = 10000,
    })
    return { ok = true, message = ('Invited %s (ID %d).'):format(getDisplayName(target), target) }
end)

lib.callback.register('srp_groups:respondInvite', function(source, accept)
    if not exports.srp_security:CheckRateLimit(source, 'groups:action') then
        return { ok = false, message = 'Slow down a moment.' }
    end
    local inv = pendingInvites[source]
    pendingInvites[source] = nil
    if not inv or inv.expiresAt < GetGameTimer() then
        return { ok = false, message = 'Invite expired or not found.' }
    end
    if accept ~= true then
        return { ok = true, message = 'Declined crew invite.' }
    end
    if playerGroup[source] then
        return { ok = false, message = 'Already in a crew.' }
    end
    local g = groups[inv.groupId]
    if not g then
        return { ok = false, message = 'Crew no longer exists.' }
    end
    if #g.members >= (SRPGroupsConfig.maxMembers or 4) then
        return { ok = false, message = 'Crew is already full.' }
    end
    g.members[#g.members + 1] = source
    playerGroup[source] = g.id
    notifyMembers(g, 'Crew Joined', ('%s joined "%s" (%d/%d).'):format(getDisplayName(source), g.name, #g.members, SRPGroupsConfig.maxMembers), 'success', source)
    return { ok = true, message = ('Joined "%s"! Stay near crewmates for co-op bonuses.'):format(g.name), state = serializeGroup(g, source) }
end)

lib.callback.register('srp_groups:leave', function(source)
    if not playerGroup[source] then
        return { ok = false, message = 'You are not in a crew.' }
    end
    removeMember(source, 'left the crew.')
    return { ok = true, message = 'Left the crew.' }
end)

lib.callback.register('srp_groups:kick', function(source, rawTargetId)
    local gid = playerGroup[source]
    local g = gid and groups[gid]
    if not g or g.leader ~= source then
        return { ok = false, message = 'Only the leader can kick members.' }
    end
    local okId, target = exports.srp_security:AssertPositiveInt(tonumber(rawTargetId))
    if not okId or target == source or playerGroup[target] ~= gid then
        return { ok = false, message = 'Target is not in your crew.' }
    end
    removeMember(target, 'was removed from the crew.')
    TriggerClientEvent('ox_lib:notify', target, { title = 'Crew', description = 'You were removed from the crew.', type = 'warning' })
    return { ok = true, message = 'Member removed.' }
end)

local STARTER_JOB_RESOURCES = {
    { resource = 'qbx_busjob', label = 'bus' },
    { resource = 'qbx_truckerjob', label = 'trucker' },
    { resource = 'qbx_garbagejob', label = 'garbage' },
    { resource = 'qbx_taxijob', label = 'taxi' },
}

lib.callback.register('srp_groups:endShift', function(source, quitJob)
    if not exports.srp_security:CheckRateLimit(source, 'groups:action') then
        return { ok = false, message = 'Slow down a moment.' }
    end
    local player = exports.qbx_core:GetPlayer(source)
    if not player or not player.PlayerData then
        return { ok = false, message = 'Character not loaded.' }
    end

    local cleared = {}
    for i = 1, #STARTER_JOB_RESOURCES do
        local entry = STARTER_JOB_RESOURCES[i]
        if type(GetResourceState) == 'function' and GetResourceState(entry.resource) == 'started' then
            local ok, removed = pcall(function()
                return exports[entry.resource]:EndShift(source)
            end)
            if ok and removed then
                cleared[#cleared + 1] = entry.label
            end
        end
    end

    local switchedUnemployed = false
    if quitJob == true or quitJob == 1 then
        local curJob = player.PlayerData.job and player.PlayerData.job.name
        if curJob and curJob ~= 'unemployed' then
            local okSet = false
            if exports.qbx_core and exports.qbx_core.SetJob ~= nil then
                local okCall, resCall = pcall(function()
                    return exports.qbx_core:SetJob(source, 'unemployed', 0)
                end)
                okSet = okCall and (resCall ~= false)
            end
            if not okSet and player.Functions and player.Functions.SetJob ~= nil then
                local okCall = pcall(function()
                    player.Functions.SetJob('unemployed', 0)
                end)
                okSet = okCall
            end
            switchedUnemployed = okSet
        end
    end

    if #cleared > 0 and switchedUnemployed then
        return { ok = true, message = ('Ended %s shift, returned vehicle, and switched to Unemployed.'):format(table.concat(cleared, '/')) }
    elseif #cleared > 0 then
        return { ok = true, message = ('Ended %s shift and returned your work vehicle.'):format(table.concat(cleared, '/')) }
    elseif switchedUnemployed then
        return { ok = true, message = 'Switched your job to Unemployed.' }
    end
    return { ok = true, message = 'Cleared active starter-job waypoints (no spawned work vehicle found).' }
end)

AddEventHandler('QBCore:Server:OnPlayerUnload', function(src)
    local s = tonumber(src)
    if not s then return end
    pendingInvites[s] = nil
    removeMember(s, 'switched characters.')
end)

AddEventHandler('playerDropped', function()
    local src = source
    pendingInvites[src] = nil
    removeMember(src, 'disconnected.')
end)

AddEventHandler('onResourceStart', function(res)
    if res ~= GetCurrentResourceName() then return end
    print(('[srp_groups] Ready (/crew active, maxMembers=%d, coopRadius=%dm).'):format(
        SRPGroupsConfig.maxMembers,
        SRPGroupsConfig.defaultCoopRadius
    ))
end)

exports('GetGroup', function(src)
    local g = groups[playerGroup[src]]
    if not g then return nil end
    return serializeGroup(g, src)
end)
exports('IsInCoopCrew', isInCoopCrew)
exports('GetEffectiveJobMultiplier', getEffectiveJobMultiplier)
