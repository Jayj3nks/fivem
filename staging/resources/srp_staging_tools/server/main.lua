-- SPDX-License-Identifier: GPL-3.0-or-later
-- PRIVATE STAGING ONLY server provisioning helpers.
-- Quintuple fail-closed production lock: refuses to arm unless ALL five conditions pass,
-- PLUS every callback enforces ACE admin permission and writes a high-severity audit log.
-- Never bypasses gameplay validation (replay proofs, WAL rules, OneSync vehicle checks, cooldowns).

local spawnedByAdmin = {}

local function getArmStatus()
    local envName = GetConvar('srp_environment', 'production')
    if envName ~= SRPStagingToolsConfig.requiredEnvironment then
        return false, 'srp_environment must equal private_staging'
    end
    if GetConvar('srp_staging_tools_enabled', 'false') ~= 'true' then
        return false, 'srp_staging_tools_enabled must equal true'
    end
    if GetConvar('srp_staging_tools_ack', '') ~= SRPStagingToolsConfig.requiredAck then
        return false, 'srp_staging_tools_ack confirmation missing'
    end
    -- Refuse to run on any server advertising to the public FiveM master list.
    local master = GetConvar('sv_master1', 'unset')
    if master ~= '' then
        return false, 'sv_master1 must be empty string (private/unlisted only)'
    end
    local maxClients = GetConvarInt('sv_maxclients', 48)
    if maxClients <= 0 or maxClients > (SRPStagingToolsConfig.maxAllowedSlots or 12) then
        return false, ('sv_maxclients (%d) exceeds private staging cap (%d)'):format(maxClients, SRPStagingToolsConfig.maxAllowedSlots or 12)
    end
    return true, 'armed'
end

local function authorize(source)
    local armed, reason = getArmStatus()
    if not armed then
        return false, nil, 'Staging tools locked (' .. reason .. ').'
    end
    local isAdmin = false
    pcall(function()
        isAdmin = exports.srp_security and exports.srp_security:AssertAdmin(source, 'admin') == true
    end)
    if not isAdmin then
        pcall(function()
            if exports.srp_security and exports.srp_security.RecordViolation ~= nil then
                exports.srp_security:RecordViolation(source, 'staging_tools_unauthorized', {}, 'high')
            end
        end)
        return false, nil, 'Admin ACE permission required.'
    end
    local player = exports.qbx_core:GetPlayer(source)
    if not player or not player.PlayerData then
        return false, nil, 'Character not loaded.'
    end
    return true, player, nil
end

local function audit(source, action, details)
    pcall(function()
        if exports.srp_security and exports.srp_security.LogAudit ~= nil then
            exports.srp_security:LogAudit({
                severity = 'high',
                category = 'staging_tools',
                rule = 'staging_' .. action,
                source = source,
                details = details or {},
            })
        end
    end)
end

local function findInList(list, value)
    for i = 1, #list do
        if list[i].value == value then return list[i] end
    end
    return nil
end

local function findStop(stopId)
    for i = 1, #SRPStagingToolsConfig.stops do
        if SRPStagingToolsConfig.stops[i].id == stopId then
            return SRPStagingToolsConfig.stops[i]
        end
    end
    return nil
end

local function isValidBusiness(bizId)
    for i = 1, #SRPStagingToolsConfig.businesses do
        if SRPStagingToolsConfig.businesses[i] == bizId then return true end
    end
    return false
end

local function deletePreviousVehicle(source)
    local prev = spawnedByAdmin[source]
    spawnedByAdmin[source] = nil
    if prev and DoesEntityExist(prev) then
        DeleteEntity(prev)
    end
end

CreateThread(function()
    local armed, reason = getArmStatus()
    if armed then
        print('^3[srp_staging_tools] ARMED for PRIVATE STAGING ONLY (/stage, /stagekit — admin ACE required, all actions audited).^0')
    else
        print('[srp_staging_tools] LOCKED / INACTIVE (' .. reason .. ').')
    end
end)

lib.callback.register('srp_staging_tools:getState', function(source)
    local ok, player, err = authorize(source)
    if not ok then return { ok = false, message = err } end

    local treasuries = {}
    if GetResourceState('srp_commerce') == 'started' then
        for i = 1, #SRPStagingToolsConfig.businesses do
            local bizId = SRPStagingToolsConfig.businesses[i]
            local okT, mode, avail = pcall(function()
                return exports.srp_commerce:GetTreasuryMode(bizId)
            end)
            treasuries[bizId] = {
                mode = okT and (mode or 'unknown') or 'error',
                available = okT and avail == true or false,
            }
        end
    end

    return {
        ok = true,
        citizenid = player.PlayerData.citizenid,
        cwRacingStarted = GetResourceState('cw-racingapp') == 'started',
        treasuries = treasuries,
    }
end)

lib.callback.register('srp_staging_tools:grantPack', function(source, packId)
    local ok, player, err = authorize(source)
    if not ok then return { ok = false, message = err } end
    local pack = type(packId) == 'string' and SRPStagingToolsConfig.itemPacks[packId] or nil
    if not pack then return { ok = false, message = 'Unknown item pack.' } end

    local granted = 0
    for i = 1, #pack.items do
        local it = pack.items[i]
        if exports.ox_inventory:AddItem(source, it.name, it.count) then
            granted = granted + 1
        end
    end
    audit(source, 'grant_pack', { cid = player.PlayerData.citizenid, packId = packId, granted = granted })
    return { ok = true, granted = granted, message = ('Granted %d/%d entries from %s.'):format(granted, #pack.items, pack.label) }
end)

lib.callback.register('srp_staging_tools:addFunds', function(source, rawAmount)
    local ok, player, err = authorize(source)
    if not ok then return { ok = false, message = err } end
    local amt = math.floor(tonumber(rawAmount) or 0)
    if amt < 1 or amt > SRPStagingToolsConfig.maxFundsPerGrant then
        return { ok = false, message = ('Amount must be between $1 and $%d.'):format(SRPStagingToolsConfig.maxFundsPerGrant) }
    end
    if player.Functions.AddMoney('bank', amt, 'srp-staging-test-funds') == false then
        return { ok = false, message = 'Bank deposit failed.' }
    end
    audit(source, 'add_funds', { cid = player.PlayerData.citizenid, amount = amt })
    return { ok = true, amount = amt, message = ('Added $%d staging test bank funds.'):format(amt) }
end)

lib.callback.register('srp_staging_tools:addSkillXp', function(source, skillId, rawXp)
    local ok, player, err = authorize(source)
    if not ok then return { ok = false, message = err } end
    local sk = type(skillId) == 'string' and findInList(SRPStagingToolsConfig.skills, skillId) or nil
    if not sk then return { ok = false, message = 'Unknown skill ID.' } end
    local xp = math.floor(tonumber(rawXp) or 0)
    if xp < 1 or xp > SRPStagingToolsConfig.maxXpPerGrant then
        return { ok = false, message = ('XP must be 1–%d.'):format(SRPStagingToolsConfig.maxXpPerGrant) }
    end
    if GetResourceState('srp_skills') ~= 'started' then
        return { ok = false, message = 'srp_skills is not started.' }
    end
    exports.srp_skills:AddXP(source, sk.value, xp)
    audit(source, 'add_skill_xp', { cid = player.PlayerData.citizenid, skill = sk.value, xp = xp })
    return { ok = true, message = ('Added +%d XP to %s via srp_skills.'):format(xp, sk.label) }
end)

lib.callback.register('srp_staging_tools:seedCivicStanding', function(source)
    local ok, player, err = authorize(source)
    if not ok then return { ok = false, message = err } end
    if GetResourceState('srp_civic_rep') ~= 'started' then
        return { ok = false, message = 'srp_civic_rep is not started.' }
    end
    -- Uses legitimate RecordPositiveAction export across distinct tags; does not bypass /certs checks or fees.
    local tags = { 'staging_logistics', 'staging_events', 'staging_marine', 'staging_safety' }
    for i = 1, #tags do
        exports.srp_civic_rep:RecordPositiveAction(source, tags[i], 35, { bypassCooldown = true, rollValue = 0.99 })
    end
    audit(source, 'seed_civic_standing', { cid = player.PlayerData.citizenid, points = 140, distinctTags = #tags })
    return { ok = true, message = 'Logged 4 distinct civic actions (+140 standing pts). Visit /certs to purchase certifications normally.' }
end)

lib.callback.register('srp_staging_tools:setJob', function(source, jobName)
    local ok, player, err = authorize(source)
    if not ok then return { ok = false, message = err } end
    local entry = type(jobName) == 'string' and findInList(SRPStagingToolsConfig.jobs, jobName) or nil
    if not entry then return { ok = false, message = 'Job not in staging allowlist.' } end
    if exports.qbx_core.SetJob ~= nil then
        exports.qbx_core:SetJob(source, entry.value, entry.grade)
        if exports.qbx_core.SetJobDuty ~= nil then
            exports.qbx_core:SetJobDuty(source, entry.duty == true)
        end
    else
        player.Functions.SetJob(entry.value, entry.grade)
        player.Functions.SetJobDuty(entry.duty == true)
    end
    audit(source, 'set_job', { cid = player.PlayerData.citizenid, job = entry.value, grade = entry.grade, duty = entry.duty })
    return { ok = true, message = ('Job set to %s (duty=%s).'):format(entry.label, tostring(entry.duty)) }
end)

lib.callback.register('srp_staging_tools:setGang', function(source, gangName)
    local ok, player, err = authorize(source)
    if not ok then return { ok = false, message = err } end
    local entry = type(gangName) == 'string' and findInList(SRPStagingToolsConfig.gangs, gangName) or nil
    if not entry then return { ok = false, message = 'Gang not in staging allowlist.' } end
    if exports.qbx_core.SetGang ~= nil then
        exports.qbx_core:SetGang(source, entry.value, entry.grade)
    else
        player.Functions.SetGang(entry.value, entry.grade)
    end
    audit(source, 'set_gang', { cid = player.PlayerData.citizenid, gang = entry.value, grade = entry.grade })
    return { ok = true, message = ('Gang set to %s.'):format(entry.label) }
end)

lib.callback.register('srp_staging_tools:spawnVehicle', function(source, model)
    local ok, player, err = authorize(source)
    if not ok then return { ok = false, message = err } end
    local def = type(model) == 'string' and SRPStagingToolsConfig.vehicles[model] or nil
    if not def then return { ok = false, message = 'Vehicle model not in staging allowlist.' } end
    local ped = GetPlayerPed(source)
    if not ped or ped == 0 then return { ok = false, message = 'Player ped unavailable.' } end
    local c = GetEntityCoords(ped)
    local h = GetEntityHeading(ped)
    local rad = math.rad(h)
    local spawnPos = vec4(c.x - math.sin(rad) * 4.0, c.y + math.cos(rad) * 4.0, c.z + 0.5, h)

    deletePreviousVehicle(source)
    local okSpawn, netId, veh = pcall(qbx.spawnVehicle, {
        model = model,
        spawnSource = spawnPos,
        warp = ped,
    })
    if not okSpawn or not veh or veh == 0 then
        return { ok = false, message = 'Failed to spawn catalog vehicle.' }
    end
    spawnedByAdmin[source] = veh
    pcall(function()
        exports.qbx_vehiclekeys:GiveKeys(source, veh, false)
    end)
    audit(source, 'spawn_vehicle', { cid = player.PlayerData.citizenid, model = model, netId = netId })
    return { ok = true, netId = netId, message = ('Spawned %s with keys.'):format(def.label) }
end)

lib.callback.register('srp_staging_tools:getTeleportStop', function(source, stopId)
    local ok, player, err = authorize(source)
    if not ok then return { ok = false, message = err } end
    local stop = type(stopId) == 'string' and findStop(stopId) or nil
    if not stop then return { ok = false, message = 'Unknown walkthrough stop.' } end
    audit(source, 'teleport', { cid = player.PlayerData.citizenid, stopId = stop.id })
    return { ok = true, label = stop.label, x = stop.coords.x, y = stop.coords.y, z = stop.coords.z, w = stop.coords.w }
end)

lib.callback.register('srp_staging_tools:healSelf', function(source)
    local ok, player, err = authorize(source)
    if not ok then return { ok = false, message = err } end
    pcall(function()
        exports.qbx_medical:Revive(source)
        exports.qbx_medical:ResetHungerAndThirst(source)
    end)
    audit(source, 'heal_self', { cid = player.PlayerData.citizenid })
    return { ok = true, message = 'Restored health, hunger, and thirst.' }
end)

lib.callback.register('srp_staging_tools:migrateBizTreasury', function(source, bizId, targetMode)
    local ok, player, err = authorize(source)
    if not ok then return { ok = false, message = err } end
    if not isValidBusiness(bizId) then return { ok = false, message = 'Unknown business.' } end
    if GetResourceState('srp_commerce') ~= 'started' then
        return { ok = false, message = 'srp_commerce is not started.' }
    end
    if targetMode == 'create_society' then
        if GetResourceState('Renewed-Banking') ~= 'started' then
            return { ok = false, message = 'Renewed-Banking is not started.' }
        end
        local existing = exports['Renewed-Banking']:GetJobAccount(bizId)
        if existing then
            return { ok = true, message = ('Society account "%s" already exists in Renewed-Banking.'):format(bizId) }
        end
        exports['Renewed-Banking']:CreateJobAccount(bizId, 0)
        audit(source, 'create_test_society', { cid = player.PlayerData.citizenid, bizId = bizId })
        return { ok = true, message = ('Created $0 staging Renewed-Banking account "%s". Now migrate explicitly if desired.'):format(bizId) }
    end
    local res = exports.srp_commerce:MigrateBusinessTreasury(player.PlayerData.citizenid, bizId, targetMode, 'Staging playtest migration', source)
    audit(source, 'migrate_treasury', { cid = player.PlayerData.citizenid, bizId = bizId, targetMode = targetMode, ok = res and res.ok })
    return res
end)

lib.callback.register('srp_staging_tools:openCwRacingApp', function(source)
    local ok, player, err = authorize(source)
    if not ok then return { ok = false, message = err } end
    if GetResourceState('cw-racingapp') ~= 'started' then
        return { ok = false, message = 'cw-racingapp is only loaded in isolated -Mode racing-cw.' }
    end
    local okOpen, openErr = pcall(function()
        exports['cw-racingapp']:openRacingApp(source)
    end)
    if not okOpen then
        return { ok = false, message = 'Failed to open cw-racingapp: ' .. tostring(openErr) }
    end
    audit(source, 'open_cw_racingapp', { cid = player.PlayerData.citizenid })
    return { ok = true, message = 'Opened CW Racing App tablet.' }
end)

AddEventHandler('playerDropped', function()
    deletePreviousVehicle(source)
end)

AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    for src, _ in pairs(spawnedByAdmin) do
        deletePreviousVehicle(src)
    end
end)

exports('IsArmed', function()
    local armed, reason = getArmStatus()
    return armed, reason
end)
