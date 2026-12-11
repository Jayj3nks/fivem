-- SPDX-License-Identifier: GPL-3.0-or-later
-- Server-authoritative exploration engine (Workstream E):
-- single-use sweep tokens, min-duration guard, cooldowns, anti-teleport velocity check,
-- 3-stage clue treasure trails, and atomic persistent collectible codex.

local activeTokens = {}   -- [src] = { token, kind, zoneId, issuedAtMs, expiresAtMs }
local activeTrails = {}   -- [src] = { trailId, stage }
local lastClaimMs = {}    -- [src] = ms
local lastClaimGeo = {}   -- [src] = { x, y, z, atMs }
local claimedSlots = {}   -- ['slot:kind:zoneId:cid'] = true (prevents repeated single-spot spam per slot)
local tokenSeq = 0

local salvageById = {}
for i = 1, #SRPExplorationConfig.salvageSites do
    salvageById[SRPExplorationConfig.salvageSites[i].id] = SRPExplorationConfig.salvageSites[i]
end

local detectById = {}
for i = 1, #SRPExplorationConfig.detectZones do
    detectById[SRPExplorationConfig.detectZones[i].id] = SRPExplorationConfig.detectZones[i]
end

local trailById = {}
for i = 1, #SRPExplorationConfig.trails do
    trailById[SRPExplorationConfig.trails[i].id] = SRPExplorationConfig.trails[i]
end

local function isEnabled()
    local ok, val = pcall(function()
        return exports.srp_config and exports.srp_config:GetFeatureFlag(SRPExplorationConfig.featureFlag or 'explorationEnabled')
    end)
    return ok and val == true
end

local function currentSlot()
    return math.floor(os.time() / math.max(60, SRPExplorationConfig.rotationSeconds or 1800))
end

local function hasDiveCert(src)
    if GetResourceState('srp_civic_rep') ~= 'started' then return false end
    local ok, res = pcall(function()
        return exports.srp_civic_rep and exports.srp_civic_rep:HasCertification(src, 'dive_salvage')
    end)
    return ok and res == true
end

local function getPlayerPos(src)
    local ped = GetPlayerPed(src)
    if not ped or ped == 0 or not DoesEntityExist(ped) then return nil end
    local c = GetEntityCoords(ped)
    return { x = c.x, y = c.y, z = c.z }
end

local function checkTeleportVelocity(src, pos, nowMs)
    local prev = lastClaimGeo[src]
    if not prev or not pos then return true end
    local dtSec = math.max(0.25, (nowMs - prev.atMs) / 1000.0)
    local dx = pos.x - prev.x
    local dy = pos.y - prev.y
    local dz = pos.z - prev.z
    local dist = math.sqrt(dx * dx + dy * dy + dz * dz)
    local speed = dist / dtSec
    local maxSpeed = SRPExplorationConfig.maxTravelSpeedMps or 120.0
    if speed > maxSpeed and dist > 150.0 then
        exports.srp_security:RecordViolation(src, 'exploration_teleport_speed', { dist = math.floor(dist), dtSec = dtSec, speed = math.floor(speed) }, 'high')
        return false
    end
    return true
end

local function rollLoot(tableDef)
    local total = 0
    for i = 1, #tableDef do total = total + tableDef[i].weight end
    local r = math.random() * total
    local acc = 0
    for i = 1, #tableDef do
        acc = acc + tableDef[i].weight
        if r <= acc then return tableDef[i] end
    end
    return tableDef[1]
end

local function mintToken(src, kind, zoneId)
    tokenSeq = tokenSeq + 1
    local now = GetGameTimer()
    local tok = ('exp_%s_%d_%d_%d'):format(kind, src, now, tokenSeq)
    activeTokens[src] = {
        token = tok,
        kind = kind,
        zoneId = zoneId,
        issuedAtMs = now,
        expiresAtMs = now + (SRPExplorationConfig.tokenTtlMs or 45000),
    }
    return tok
end

local function tryUnlockRelic(src, player, cid, relicId)
    local rdef = relicId and SRPExplorationConfig.relics[relicId] or nil
    if not rdef then return nil end
    local inserted = MySQL.update.await(
        'INSERT IGNORE INTO `srp_exploration_codex` (`citizenid`, `relic_id`) VALUES (?, ?)',
        { cid, relicId }
    )
    if (tonumber(inserted) or 0) ~= 1 then
        return nil
    end
    local bonus = rdef.bonusBank or 400
    if player.Functions.AddMoney('bank', bonus, 'srp-relic-' .. relicId) ~= false then
        if GetResourceState('srp_telemetry') == 'started' then
            pcall(function() exports.srp_telemetry:LogFaucet('exploration_relic', bonus, cid, false) end)
        end
    end
    return { id = relicId, label = rdef.label, bonusBank = bonus }
end

local function clearPlayerState(src)
    local s = tonumber(src)
    if not s then return end
    activeTokens[s] = nil
    activeTrails[s] = nil
    lastClaimMs[s] = nil
    lastClaimGeo[s] = nil
end

MySQL.ready(function()
    local ok, err = pcall(function()
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_exploration_codex` (
                `citizenid` VARCHAR(50) NOT NULL,
                `relic_id` VARCHAR(48) NOT NULL,
                `discovered_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (`citizenid`, `relic_id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
    end)
    if ok then
        print('[srp_exploration] Ready (feature-flagged OFF by default via explorationEnabled).')
    else
        print('[srp_exploration] WARNING: Schema init failed: ' .. tostring(err))
    end
end)

lib.callback.register('srp_exploration:getOverview', function(source)
    if not isEnabled() then return { enabled = false, message = 'Exploration & salvage is currently disabled.' } end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { enabled = false, message = 'Character not loaded.' } end

    local slot = currentSlot()
    local featuredIdx = (slot % #SRPExplorationConfig.salvageSites) + 1
    local sites = {}
    for i = 1, #SRPExplorationConfig.salvageSites do
        local s = SRPExplorationConfig.salvageSites[i]
        sites[#sites + 1] = {
            id = s.id,
            label = s.label,
            coords = { x = s.coords.x, y = s.coords.y, z = s.coords.z },
            deep = s.deep == true,
            featured = (i == featuredIdx),
            claimedThisSlot = claimedSlots[('%d:salvage:%s:%s'):format(slot, s.id, cid)] == true,
        }
    end
    local zones = {}
    for i = 1, #SRPExplorationConfig.detectZones do
        local z = SRPExplorationConfig.detectZones[i]
        zones[#zones + 1] = { id = z.id, label = z.label, coords = { x = z.coords.x, y = z.coords.y, z = z.coords.z } }
    end
    local codexRows = MySQL.query.await('SELECT `relic_id`, `discovered_at` FROM `srp_exploration_codex` WHERE `citizenid` = ?', { cid }) or {}
    local discovered = {}
    for i = 1, #codexRows do discovered[codexRows[i].relic_id] = true end
    local trailState = nil
    local at = activeTrails[source]
    if at and trailById[at.trailId] then
        local t = trailById[at.trailId]
        local st = t.stages[at.stage]
        trailState = { trailId = t.id, label = t.label, stage = at.stage, totalStages = #t.stages, clue = st and st.clue or '' }
    end
    return {
        enabled = true,
        slot = slot,
        hasDiveCert = hasDiveCert(source),
        salvageSites = sites,
        detectZones = zones,
        discoveredRelics = discovered,
        discoveredCount = #codexRows,
        activeTrail = trailState,
    }
end)

local function beginSweep(source, kind, rawZoneId)
    if not isEnabled() then return { ok = false, message = 'Exploration & salvage is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'exploration:action') then return { ok = false, message = 'Slow down a moment.' } end
    local okZ, zoneId = exports.srp_security:AssertString(rawZoneId, 2, 48)
    local lookup = kind == 'salvage' and salvageById or detectById
    local zone = okZ and lookup[zoneId] or nil
    if not zone then return { ok = false, message = 'Unknown site.' } end
    if not exports.srp_security:AssertNearCoords(source, zone.coords, zone.radius) then
        return { ok = false, message = ('Travel closer to %s first.'):format(zone.label) }
    end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    local now = GetGameTimer()
    local prev = lastClaimMs[source] or 0
    local cd = SRPExplorationConfig.actionCooldownMs or 8000
    if prev > 0 and (now - prev) < cd then
        return { ok = false, message = ('Wait %ds before sweeping again.'):format(math.ceil((cd - (now - prev)) / 1000)) }
    end
    if kind == 'salvage' then
        local slotKey = ('%d:salvage:%s:%s'):format(currentSlot(), zone.id, cid)
        if claimedSlots[slotKey] then
            return { ok = false, message = 'You already salvaged this wreck in the current rotation.' }
        end
    end
    local token = mintToken(source, kind, zone.id)
    return { ok = true, token = token, zoneId = zone.id, label = zone.label, minDurationMs = SRPExplorationConfig.minSweepDurationMs or 3000 }
end

local function claimSweep(source, kind, rawZoneId, rawToken)
    if not isEnabled() then return { ok = false, message = 'Exploration & salvage is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'exploration:action') then return { ok = false, message = 'Slow down a moment.' } end
    local sess = activeTokens[source]
    activeTokens[source] = nil -- Single-use: consume immediately
    if not sess or sess.kind ~= kind or sess.zoneId ~= rawZoneId or sess.token ~= rawToken then
        exports.srp_security:RecordViolation(source, 'exploration_invalid_token', { kind = kind, zoneId = tostring(rawZoneId) }, 'high')
        return { ok = false, message = 'Invalid or already used sweep token.' }
    end
    local now = GetGameTimer()
    if now > sess.expiresAtMs then
        return { ok = false, message = 'Sweep session expired.' }
    end
    if (now - sess.issuedAtMs) < (SRPExplorationConfig.minSweepDurationMs or 3000) then
        exports.srp_security:RecordViolation(source, 'exploration_instant_claim', { kind = kind, elapsedMs = now - sess.issuedAtMs }, 'high')
        return { ok = false, message = 'Sweep finished too quickly to verify.' }
    end
    local lookup = kind == 'salvage' and salvageById or detectById
    local zone = lookup[sess.zoneId]
    if not zone or not exports.srp_security:AssertNearCoords(source, zone.coords, zone.radius) then
        exports.srp_security:RecordViolation(source, 'exploration_out_of_zone', { kind = kind, zoneId = sess.zoneId }, 'high')
        return { ok = false, message = 'Moved outside exploration zone.' }
    end
    local pos = getPlayerPos(source)
    if not checkTeleportVelocity(source, pos, now) then
        return { ok = false, message = 'Movement velocity anomaly detected; claim rejected.' }
    end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    local slotKey = ('%d:salvage:%s:%s'):format(currentSlot(), zone.id, cid)
    if kind == 'salvage' and claimedSlots[slotKey] then
        return { ok = false, message = 'Wreck already claimed this rotation.' }
    end

    local pool = kind == 'salvage' and SRPExplorationConfig.salvageLoot or SRPExplorationConfig.detectLoot
    local picked = rollLoot(pool)
    local qty = math.random(picked.min or 1, picked.max or 1)
    if not exports.ox_inventory:CanCarryItem(source, picked.item, qty) then
        return { ok = false, message = 'Inventory is too full.' }
    end
    if not exports.ox_inventory:AddItem(source, picked.item, qty) then
        return { ok = false, message = 'Could not add loot item.' }
    end

    lastClaimMs[source] = now
    if pos then lastClaimGeo[source] = { x = pos.x, y = pos.y, z = pos.z, atMs = now } end
    if kind == 'salvage' then
        claimedSlots[slotKey] = true
    end

    local certBonus = (kind == 'salvage' and zone.deep and hasDiveCert(source)) and (SRPExplorationConfig.certBonusMult or 1.20) or 1.0
    local jobMult, isCoop = exports.srp_groups:GetEffectiveJobMultiplier(source)
    local stipend = math.floor(((kind == 'salvage' and 220 or 90) * jobMult * certBonus) + 0.5)
    if stipend > 0 and player.Functions.AddMoney('bank', stipend, 'srp-explore-' .. kind) ~= false then
        if GetResourceState('srp_telemetry') == 'started' then
            pcall(function() exports.srp_telemetry:LogFaucet('exploration_' .. kind, stipend, cid, isCoop) end)
        end
    end

    local relic = nil
    if picked.rare then
        relic = tryUnlockRelic(source, player, cid, kind == 'salvage' and 'relic_spanish_doubloon' or 'relic_silver_signet')
    end
    return {
        ok = true,
        item = picked.item,
        label = picked.label,
        qty = qty,
        stipend = stipend,
        relic = relic,
        message = ('Recovered %dx %s (+$%d survey payout)%s'):format(qty, picked.label, stipend, relic and (' | NEW RELIC: ' .. relic.label) or ''),
    }
end

lib.callback.register('srp_exploration:startSalvage', function(source, zoneId)
    return beginSweep(source, 'salvage', zoneId)
end)

lib.callback.register('srp_exploration:claimSalvage', function(source, zoneId, token)
    return claimSweep(source, 'salvage', zoneId, token)
end)

lib.callback.register('srp_exploration:startDetect', function(source, zoneId)
    return beginSweep(source, 'detect', zoneId)
end)

lib.callback.register('srp_exploration:claimDetect', function(source, zoneId, token)
    return claimSweep(source, 'detect', zoneId, token)
end)

lib.callback.register('srp_exploration:startTrail', function(source, rawTrailId)
    if not isEnabled() then return { ok = false, message = 'Exploration & salvage is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'exploration:action') then return { ok = false, message = 'Slow down a moment.' } end
    local trail = (type(rawTrailId) == 'string' and trailById[rawTrailId])
        or SRPExplorationConfig.trails[(currentSlot() % #SRPExplorationConfig.trails) + 1]
    activeTrails[source] = { trailId = trail.id, stage = 1 }
    local st = trail.stages[1]
    return {
        ok = true,
        trailId = trail.id,
        label = trail.label,
        stage = 1,
        totalStages = #trail.stages,
        clue = st.clue,
        message = ('Started "%s" — Clue 1/%d: %s'):format(trail.label, #trail.stages, st.clue),
    }
end)

lib.callback.register('srp_exploration:advanceTrail', function(source)
    if not isEnabled() then return { ok = false, message = 'Exploration & salvage is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'exploration:action') then return { ok = false, message = 'Slow down a moment.' } end
    local at = activeTrails[source]
    local trail = at and trailById[at.trailId] or nil
    if not trail then return { ok = false, message = 'No active treasure trail. Start one in /explore.' } end
    local st = trail.stages[at.stage]
    if not st or not exports.srp_security:AssertNearCoords(source, st.coords, st.radius or 28.0) then
        return { ok = false, message = 'You have not reached the landmark described by your clue yet.' }
    end
    local now = GetGameTimer()
    local pos = getPlayerPos(source)
    if not checkTeleportVelocity(source, pos, now) then
        return { ok = false, message = 'Movement velocity anomaly detected.' }
    end
    if pos then lastClaimGeo[source] = { x = pos.x, y = pos.y, z = pos.z, atMs = now } end

    if at.stage < #trail.stages then
        at.stage = at.stage + 1
        local nextSt = trail.stages[at.stage]
        return {
            ok = true,
            completed = false,
            stage = at.stage,
            totalStages = #trail.stages,
            clue = nextSt.clue,
            message = ('Clue %d/%d unlocked: %s'):format(at.stage, #trail.stages, nextSt.clue),
        }
    end

    activeTrails[source] = nil
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end
    local jobMult, isCoop = exports.srp_groups:GetEffectiveJobMultiplier(source)
    local reward = math.max(1, math.floor((trail.rewardBank * jobMult) + 0.5))
    if player.Functions.AddMoney('bank', reward, 'srp-trail-' .. trail.id) ~= false then
        if GetResourceState('srp_telemetry') == 'started' then
            pcall(function() exports.srp_telemetry:LogFaucet('exploration_trail', reward, cid, isCoop) end)
        end
    end
    local relic = tryUnlockRelic(source, player, cid, trail.relicId)
    return {
        ok = true,
        completed = true,
        reward = reward,
        isCoop = isCoop,
        relic = relic,
        message = ('Completed "%s"! Earned $%d bank%s.'):format(trail.label, reward, relic and (' + Relic: ' .. relic.label) or ''),
    }
end)

AddEventHandler('QBCore:Server:OnPlayerUnload', clearPlayerState)
AddEventHandler('playerDropped', function() clearPlayerState(source) end)
AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    activeTokens = {}
    activeTrails = {}
    lastClaimMs = {}
    lastClaimGeo = {}
    claimedSlots = {}
end)
