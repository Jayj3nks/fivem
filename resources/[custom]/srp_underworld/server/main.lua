-- Server-authoritative underground black market, illegal crafting bench,
-- tiered vehicle boosting contracts, and gang turf contestation.

local activeMarketSpot = SRPUnderworldConfig.blackMarketSpots[math.random(1, #SRPUnderworldConfig.blackMarketSpots)]
local marketStock = {}    -- [item] = remainingQty
local activeBoosts = {}   -- [src] = { tier, model, entity, netId, plate, pickup, dropoff, claimedKeys, citizenid, startedAt }
local boostCooldowns = {} -- [cid] = os.time()
local activeCaptures = {} -- [src] = { zoneId, gang, gangLabel, startedMs }

local recipeById = {}
for i = 1, #SRPUnderworldConfig.recipes do
    recipeById[SRPUnderworldConfig.recipes[i].id] = SRPUnderworldConfig.recipes[i]
end

local turfById = {}
for i = 1, #SRPUnderworldConfig.turfZones do
    turfById[SRPUnderworldConfig.turfZones[i].id] = SRPUnderworldConfig.turfZones[i]
end

local function getScarcity()
    local key = tostring(exports.srp_config:Get('crime.weaponScarcity', 'moderate'))
    return key, SRPUnderworldConfig.scarcitySettings[key] or SRPUnderworldConfig.scarcitySettings.moderate
end

local function initMarketStock()
    local _, sc = getScarcity()
    marketStock = {}
    for i = 1, #SRPUnderworldConfig.blackMarketCatalog do
        local it = SRPUnderworldConfig.blackMarketCatalog[i]
        if it.tier <= sc.maxTier then
            marketStock[it.item] = math.max(1, math.floor((it.baseStock * sc.stockMult) + 0.5))
        end
    end
end
initMarketStock()

local function getCatalogForClient()
    local key, sc = getScarcity()
    local out = {}
    for i = 1, #SRPUnderworldConfig.blackMarketCatalog do
        local it = SRPUnderworldConfig.blackMarketCatalog[i]
        if it.tier <= sc.maxTier then
            local price = math.max(1, math.floor((it.basePrice * sc.priceMult) + 0.5))
            out[#out + 1] = {
                item = it.item,
                label = it.label,
                price = price,
                stock = marketStock[it.item] or 0,
                icon = it.icon,
                tier = it.tier,
            }
        end
    end
    return key, out
end

local function countOnlinePolice()
    local ok, cnt = pcall(function()
        if exports.qbx_core and type(exports.qbx_core.GetDutyCountType) == 'function' then
            return exports.qbx_core:GetDutyCountType('leo')
        end
        return nil
    end)
    if ok and type(cnt) == 'number' then return cnt end

    local total = 0
    local players = exports.qbx_core:GetQBPlayers()
    if type(players) == 'table' then
        for _, p in pairs(players) do
            local job = type(p) == 'table' and p.PlayerData and p.PlayerData.job
            if job and job.onduty == true and (job.name == 'police' or job.name == 'bcso' or job.name == 'sasp' or job.type == 'leo') then
                total = total + 1
            end
        end
    end
    return total
end

local function safeDeleteBoostVehicle(entity)
    if not entity or entity == 0 then return end
    if type(DoesEntityExist) == 'function' and DoesEntityExist(entity) then
        if type(Entity) == 'function' then
            pcall(function()
                local st = Entity(entity).state
                st:set('srp:boost', nil, true)
                st:set('srp:boostTier', nil, true)
            end)
        end
        pcall(DeleteEntity, entity)
    end
end

local function clearBoost(src)
    local b = activeBoosts[src]
    activeBoosts[src] = nil
    if b and b.entity then
        safeDeleteBoostVehicle(b.entity)
    end
end

local function spawnBoostVehicle(model, spawnVec4, plate)
    if type(qbx) == 'table' and type(qbx.spawnVehicle) == 'function' then
        local ok, netId, veh = pcall(qbx.spawnVehicle, {
            model = model,
            spawnSource = spawnVec4,
            props = { plate = plate },
        })
        if ok and veh and veh ~= 0 then return netId, veh end
    end
    if type(CreateVehicleServerSetter) == 'function' then
        local veh = CreateVehicleServerSetter(model, 'automobile', spawnVec4.x, spawnVec4.y, spawnVec4.z, spawnVec4.w or 0.0)
        if veh and veh ~= 0 then
            if type(SetVehicleNumberPlateText) == 'function' then
                pcall(SetVehicleNumberPlateText, veh, plate)
            end
            local netId = type(NetworkGetNetworkIdFromEntity) == 'function' and NetworkGetNetworkIdFromEntity(veh) or veh
            return netId, veh
        end
    end
    return nil, nil
end

local function logTel(kind, key, amt, cid)
    if GetResourceState('srp_telemetry') == 'started' then
        pcall(function()
            if kind == 'faucet' then exports.srp_telemetry:LogFaucet(key, amt, cid, false)
            else exports.srp_telemetry:LogSink(key, amt, cid) end
        end)
    end
end

-- ============================================================================
-- 1. Rotating Scarcity-Aware Black Market
-- ============================================================================
lib.callback.register('srp_underworld:getMarketSpot', function()
    return {
        id = activeMarketSpot.id,
        coords = { x = activeMarketSpot.coords.x, y = activeMarketSpot.coords.y, z = activeMarketSpot.coords.z },
        hint = activeMarketSpot.hint,
    }
end)

lib.callback.register('srp_underworld:getMarketCatalog', function(source)
    if not exports.srp_security:AssertNearCoords(source, activeMarketSpot.coords, 14.0) then
        return { ok = false, message = 'Find the hidden vendor first. Rumor: ' .. activeMarketSpot.hint }
    end
    local key, items = getCatalogForClient()
    return { ok = true, scarcity = key, items = items }
end)

lib.callback.register('srp_underworld:buyMarketItem', function(source, rawItem, rawQty)
    if not exports.srp_security:CheckRateLimit(source, 'underworld:buy') then
        return { ok = false, message = 'Slow down — you are drawing heat.' }
    end
    if not exports.srp_security:AssertNearCoords(source, activeMarketSpot.coords, 14.0) then
        exports.srp_security:RecordViolation(source, 'underworld_market_distance', {}, 'high')
        return { ok = false, message = 'Too far from the black market contact.' }
    end
    local okI, itemName = exports.srp_security:AssertString(rawItem, 1, 48)
    local okQ, qty = exports.srp_security:AssertPositiveInt(tonumber(rawQty) or 1, 5)
    if not okI or not okQ then return { ok = false, message = 'Invalid item or quantity (1–5).' } end

    local _, sc = getScarcity()
    local def = nil
    for i = 1, #SRPUnderworldConfig.blackMarketCatalog do
        local entry = SRPUnderworldConfig.blackMarketCatalog[i]
        if entry.item == itemName and entry.tier <= sc.maxTier then
            def = entry
            break
        end
    end
    if not def then return { ok = false, message = 'Not available under current city scarcity.' } end

    local avail = marketStock[itemName] or 0
    if avail < qty then
        return { ok = false, message = ('Only %d left in stock until next rotation.'):format(avail) }
    end

    local player = exports.qbx_core:GetPlayer(source)
    if not player or not player.PlayerData then return { ok = false, message = 'Character not loaded.' } end
    if not exports.ox_inventory:CanCarryItem(source, itemName, qty) then
        return { ok = false, message = 'Inventory too full.' }
    end

    local total = math.max(1, math.floor((def.basePrice * sc.priceMult) + 0.5)) * qty
    local paid = player.Functions.RemoveMoney('cash', total, 'srp-blackmarket-' .. itemName)
    if not paid then
        return { ok = false, message = ('Cash only — need $%d in hand.'):format(total) }
    end

    local added = exports.ox_inventory:AddItem(source, itemName, qty)
    if not added then
        player.Functions.AddMoney('cash', total, 'srp-blackmarket-refund')
        return { ok = false, message = 'Inventory error — cash refunded.' }
    end

    marketStock[itemName] = avail - qty
    logTel('sink', 'blackmarket_' .. itemName, total, player.PlayerData.citizenid)
    exports.srp_security:LogAudit({
        severity = 'info',
        category = 'underworld',
        rule = 'blackmarket_purchase',
        source = source,
        citizenid = player.PlayerData.citizenid,
        details = { item = itemName, qty = qty, total = total },
    })
    return { ok = true, remaining = marketStock[itemName], message = ('Bought %dx %s for $%d cash.'):format(qty, def.label, total) }
end)

-- ============================================================================
-- 2. Illegal Crafting Bench (atomic input consumption + rollback)
-- ============================================================================
local function nearAnyBench(src)
    for i = 1, #SRPUnderworldConfig.craftingBenches do
        local b = SRPUnderworldConfig.craftingBenches[i]
        if exports.srp_security:AssertNearCoords(src, b.coords, (b.radius or 10.0) + 2.0) then
            return b
        end
    end
    return nil
end

lib.callback.register('srp_underworld:craft', function(source, rawRecipeId)
    if not exports.srp_security:CheckRateLimit(source, 'underworld:craft') then
        return { ok = false, message = 'Slow down a moment.' }
    end
    if not nearAnyBench(source) then
        exports.srp_security:RecordViolation(source, 'underworld_craft_distance', {}, 'high')
        return { ok = false, message = 'Stand next to an underground workbench.' }
    end
    local okR, rid = exports.srp_security:AssertString(rawRecipeId, 1, 48)
    local rec = okR and recipeById[rid] or nil
    if not rec then return { ok = false, message = 'Unknown recipe.' } end

    -- Verify every required input first
    for i = 1, #rec.inputs do
        local inp = rec.inputs[i]
        local have = exports.ox_inventory:Search(source, 'count', inp.item) or 0
        if have < inp.qty then
            return { ok = false, message = ('Missing %dx %s (have %d).'):format(inp.qty, inp.label, have) }
        end
    end

    if not exports.ox_inventory:CanCarryItem(source, rec.output, rec.outputQty) then
        return { ok = false, message = 'Inventory too full for crafted item.' }
    end

    -- Remove inputs atomically, rolling back any already-removed inputs on failure
    local removedList = {}
    for i = 1, #rec.inputs do
        local inp = rec.inputs[i]
        local okRem = exports.ox_inventory:RemoveItem(source, inp.item, inp.qty)
        if not okRem then
            for j = 1, #removedList do
                exports.ox_inventory:AddItem(source, removedList[j].item, removedList[j].qty)
            end
            return { ok = false, message = 'Failed consuming crafting materials — rolled back.' }
        end
        removedList[#removedList + 1] = inp
    end

    local okAdd = exports.ox_inventory:AddItem(source, rec.output, rec.outputQty)
    if not okAdd then
        for j = 1, #removedList do
            exports.ox_inventory:AddItem(source, removedList[j].item, removedList[j].qty)
        end
        return { ok = false, message = 'Could not grant crafted item — materials returned.' }
    end

    exports.srp_skills:AddXP(source, 'criminal', rec.xp or 15)
    return { ok = true, message = ('Crafted %s (+%d Underworld XP).'):format(rec.label, rec.xp or 15) }
end)

-- ============================================================================
-- 3. Tiered Vehicle Boosting Contracts (/boost)
-- ============================================================================
lib.callback.register('srp_underworld:getBoostStatus', function(source)
    local skill = exports.srp_skills:GetSkill(source, 'criminal')
    local lvl = skill and skill.level or 1
    local leo = countOnlinePolice()
    local active = activeBoosts[source]
    if active and active.entity and not DoesEntityExist(active.entity) then
        activeBoosts[source] = nil
        active = nil
    end
    local tiers = {}
    for _, key in ipairs({ 'D', 'C', 'B', 'A' }) do
        local t = SRPUnderworldConfig.boostTiers[key]
        local minPol = tonumber(exports.srp_config:Get('crime.minPolice.' .. t.policeKey, 0)) or 0
        tiers[#tiers + 1] = {
            tier = key,
            label = t.label,
            minLevel = t.minLevel,
            minPolice = minPol,
            basePay = t.basePay,
            unlocked = lvl >= t.minLevel,
            policeMet = leo >= minPol,
        }
    end
    return {
        criminalLevel = lvl,
        onlinePolice = leo,
        marketHint = activeMarketSpot.hint,
        tiers = tiers,
        active = active and {
            tier = active.tier,
            model = active.model,
            plate = active.plate,
            pickup = active.pickup,
            dropoff = active.dropoff,
            claimedKeys = active.claimedKeys == true,
        } or nil,
    }
end)

lib.callback.register('srp_underworld:startBoost', function(source, rawTier)
    if not exports.srp_security:CheckRateLimit(source, 'underworld:boost') then
        return { ok = false, message = 'Slow down a moment.' }
    end
    local tdef = type(rawTier) == 'string' and SRPUnderworldConfig.boostTiers[rawTier] or nil
    if not tdef then return { ok = false, message = 'Invalid contract tier.' } end

    if activeBoosts[source] and activeBoosts[source].entity and DoesEntityExist(activeBoosts[source].entity) then
        return { ok = false, message = 'Finish or cancel your active boost contract first.' }
    end

    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    local now = os.time()
    local cdSec = SRPUnderworldConfig.boostCooldownSec or 300
    if boostCooldowns[cid] and (now - boostCooldowns[cid]) < cdSec then
        return { ok = false, message = ('Wait %ds before taking another contract.'):format(cdSec - (now - boostCooldowns[cid])) }
    end

    local skill = exports.srp_skills:GetSkill(source, 'criminal')
    local lvl = skill and skill.level or 1
    if lvl < tdef.minLevel then
        return { ok = false, message = ('Requires Underworld Level %d (you are Level %d).'):format(tdef.minLevel, lvl) }
    end

    local minPol = tonumber(exports.srp_config:Get('crime.minPolice.' .. tdef.policeKey, 0)) or 0
    if countOnlinePolice() < minPol then
        return { ok = false, message = ('Requires at least %d on-duty officer(s) for Class %s.'):format(minPol, rawTier) }
    end

    -- Class B & A require an encrypted boost dongle in inventory (not consumed)
    if rawTier == 'B' or rawTier == 'A' then
        local hasDongle = (exports.ox_inventory:Search(source, 'count', 'srp_boost_dongle') or 0) >= 1
        if not hasDongle then
            return { ok = false, message = 'Class B/A contracts require an Encrypted Boost Dongle from the Black Market.' }
        end
    end

    local model = tdef.models[math.random(1, #tdef.models)]
    local sp = SRPUnderworldConfig.boostSpawns[math.random(1, #SRPUnderworldConfig.boostSpawns)]
    local dr = SRPUnderworldConfig.boostDropoffs[math.random(1, #SRPUnderworldConfig.boostDropoffs)]
    local plate = ('BST%05d'):format(math.random(10000, 99999))

    local netId, veh = spawnBoostVehicle(model, sp.coords, plate)
    if not veh or veh == 0 then
        return { ok = false, message = 'Could not locate target vehicle — try again.' }
    end

    if type(Entity) == 'function' then
        pcall(function()
            local st = Entity(veh).state
            st:set('srp:boost', true, true)
            st:set('srp:boostTier', rawTier, true)
        end)
    end

    boostCooldowns[cid] = now
    activeBoosts[source] = {
        tier = rawTier,
        model = model,
        entity = veh,
        netId = netId,
        plate = plate,
        pickup = { label = sp.label, x = sp.coords.x, y = sp.coords.y, z = sp.coords.z },
        dropoff = { label = dr.label, x = dr.coords.x, y = dr.coords.y, z = dr.coords.z },
        claimedKeys = false,
        citizenid = cid,
    }

    return {
        ok = true,
        contract = activeBoosts[source],
        message = ('Class %s contract active: steal the %s [%s] at %s!'):format(rawTier, model:upper(), plate, sp.label),
    }
end)

lib.callback.register('srp_underworld:hackBoostVehicle', function(source)
    local b = activeBoosts[source]
    if not b or not b.entity or not DoesEntityExist(b.entity) then
        return { ok = false, message = 'No active boost vehicle found.' }
    end
    local vCoords = GetEntityCoords(b.entity)
    if not exports.srp_security:AssertNearCoords(source, vCoords, SRPUnderworldConfig.boostPickupRadius or 14.0) then
        return { ok = false, message = 'Move right next to the target vehicle to bypass its ignition.' }
    end

    b.claimedKeys = true
    if GetResourceState('qbx_vehiclekeys') == 'started' then
        pcall(function() exports.qbx_vehiclekeys:GiveKeys(source, b.entity, false) end)
    end

    -- Notify on-duty LEO via knb_cad if running and police are online
    if countOnlinePolice() > 0 and GetResourceState('knb_cad') == 'started' then
        pcall(function()
            exports['knb_cad']:CreateCall({
                code = '10-35',
                title = ('Grand Theft Auto (Class %s Boost)'):format(b.tier),
                priority = (b.tier == 'A' or b.tier == 'B') and 1 or 2,
                address = b.pickup.label,
                coords = { x = vCoords.x, y = vCoords.y, z = vCoords.z },
                message = ('Stolen %s, plate %s — tracker ping detected.'):format(b.model:upper(), b.plate),
                jobs = { 'leo' },
            })
        end)
    end

    return { ok = true, dropoff = b.dropoff, message = ('Ignition bypassed! Deliver to %s.'):format(b.dropoff.label) }
end)

lib.callback.register('srp_underworld:deliverBoost', function(source)
    if not exports.srp_security:CheckRateLimit(source, 'underworld:boost') then
        return { ok = false, message = 'Slow down.' }
    end
    local b = activeBoosts[source]
    if not b or not b.entity or not DoesEntityExist(b.entity) then
        activeBoosts[source] = nil
        return { ok = false, message = 'No active boost vehicle to deliver.' }
    end
    if not b.claimedKeys then
        return { ok = false, message = 'Bypass the vehicle ignition first.' }
    end
    local dropVec = vec3(b.dropoff.x, b.dropoff.y, b.dropoff.z)
    if not exports.srp_security:AssertNearCoords(source, dropVec, SRPUnderworldConfig.boostDropRadius or 18.0) then
        return { ok = false, message = ('Drive to %s to complete delivery.'):format(b.dropoff.label) }
    end
    local vDist = #(GetEntityCoords(b.entity) - dropVec)
    if vDist > (SRPUnderworldConfig.boostDropRadius or 18.0) + 6.0 then
        return { ok = false, message = 'Bring the boosted vehicle inside the drop-off zone.' }
    end

    local player = exports.qbx_core:GetPlayer(source)
    if not player or not player.PlayerData then return { ok = false, message = 'Character not loaded.' } end

    local tdef = SRPUnderworldConfig.boostTiers[b.tier]
    local crimeMult = tonumber(exports.srp_config:Get('crime.crimeRewardMultiplier', exports.srp_config:Get('economy.crimeRewardMultiplier', 1.35))) or 1.35
    local skillMult = exports.srp_skills:GetBonusMultiplier(source, 'criminal') or 1.0
    local payout = math.max(100, math.floor((tdef.basePay * crimeMult * skillMult) + 0.5))

    safeDeleteBoostVehicle(b.entity)
    activeBoosts[source] = nil

    player.Functions.AddMoney('cash', payout, 'srp-boost-' .. b.tier)
    if tdef.partsQty and tdef.partsQty > 0 and exports.ox_inventory:CanCarryItem(source, 'srp_car_parts', tdef.partsQty) then
        exports.ox_inventory:AddItem(source, 'srp_car_parts', tdef.partsQty)
    end
    exports.srp_skills:AddXP(source, 'criminal', tdef.xp or 30)
    logTel('faucet', 'boost_' .. b.tier, payout, player.PlayerData.citizenid)

    exports.srp_security:LogAudit({
        severity = 'info',
        category = 'underworld',
        rule = 'boost_delivered',
        source = source,
        citizenid = player.PlayerData.citizenid,
        details = { tier = b.tier, model = b.model, payout = payout },
    })
    return {
        ok = true,
        payout = payout,
        message = ('Delivered %s! Paid $%d cash + %dx Stripped Auto Parts (+%d Underworld XP).'):format(b.model:upper(), payout, tdef.partsQty or 0, tdef.xp or 30),
    }
end)

lib.callback.register('srp_underworld:cancelBoost', function(source)
    if not activeBoosts[source] then
        return { ok = false, message = 'No active boost contract.' }
    end
    clearBoost(source)
    return { ok = true, message = 'Boost contract abandoned.' }
end)

-- ============================================================================
-- 4. Gang Territory / Turf Contestation (/turfs)
-- ============================================================================
local function getPlayerGang(src)
    local p = exports.qbx_core:GetPlayer(src)
    local g = p and p.PlayerData and p.PlayerData.gang
    if type(g) ~= 'table' or not g.name or g.name == 'none' or g.name == '' then
        return nil, nil
    end
    return tostring(g.name), tostring(g.label or g.name)
end

lib.callback.register('srp_underworld:getTurfs', function(source)
    local rows = MySQL.query.await(
        'SELECT `zone_id`, `label`, `owner_gang`, `owner_label`, `captures_count`, `cooldown_until_unix` FROM `srp_turf_zones` ORDER BY `label` ASC'
    ) or {}
    local now = os.time()
    local gangName, gangLabel = getPlayerGang(source)
    local out = {}
    for i = 1, #rows do
        local r = rows[i]
        local z = turfById[r.zone_id]
        local rem = math.max(0, (tonumber(r.cooldown_until_unix) or 0) - now)
        out[#out + 1] = {
            zoneId = r.zone_id,
            label = r.label,
            ownerGang = r.owner_gang,
            ownerLabel = r.owner_label,
            capturesCount = tonumber(r.captures_count) or 0,
            cooldownRemainingSec = rem,
            coords = z and { x = z.coords.x, y = z.coords.y, z = z.coords.z } or nil,
        }
    end
    return { zones = out, playerGang = gangName, playerGangLabel = gangLabel }
end)

lib.callback.register('srp_underworld:startTurfCapture', function(source, rawZoneId)
    if not exports.srp_security:CheckRateLimit(source, 'underworld:turf') then
        return { ok = false, message = 'Slow down a moment.' }
    end
    local gang, gangLabel = getPlayerGang(source)
    if not gang then
        return { ok = false, message = 'Only official gang members can contest territory.' }
    end
    local z = type(rawZoneId) == 'string' and turfById[rawZoneId] or nil
    if not z then return { ok = false, message = 'Unknown turf zone.' } end

    if not exports.srp_security:AssertNearCoords(source, z.coords, SRPUnderworldConfig.turfCaptureRadius or 45.0) then
        return { ok = false, message = ('Travel inside %s first (set GPS via /turfs).'):format(z.label) }
    end

    local row = MySQL.single.await('SELECT `owner_gang`, `cooldown_until_unix` FROM `srp_turf_zones` WHERE `zone_id` = ?', { z.id })
    local now = os.time()
    if row and row.owner_gang == gang then
        return { ok = false, message = 'Your gang already controls this turf!' }
    end
    if row and (tonumber(row.cooldown_until_unix) or 0) > now then
        local mins = math.ceil(((tonumber(row.cooldown_until_unix) or 0) - now) / 60)
        return { ok = false, message = ('Turf is locked for %d more minute(s) (anti-wipe protection).'):format(mins) }
    end

    activeCaptures[source] = { zoneId = z.id, gang = gang, gangLabel = gangLabel, startedMs = GetGameTimer() }
    return { ok = true, durationMs = SRPUnderworldConfig.turfCaptureDurationMs or 15000, label = z.label }
end)

lib.callback.register('srp_underworld:finishTurfCapture', function(source, rawZoneId)
    local cap = activeCaptures[source]
    activeCaptures[source] = nil
    if not cap or cap.zoneId ~= rawZoneId then
        return { ok = false, message = 'No active turf capture in progress.' }
    end
    local z = turfById[cap.zoneId]
    if not z or not exports.srp_security:AssertNearCoords(source, z.coords, SRPUnderworldConfig.turfCaptureRadius or 45.0) then
        return { ok = false, message = 'You left the turf zone before completing capture.' }
    end
    local now = os.time()
    local nextCd = now + (SRPUnderworldConfig.turfCooldownSec or 1800)
    local affected = MySQL.update.await(
        'UPDATE `srp_turf_zones` SET `owner_gang` = ?, `owner_label` = ?, `captures_count` = `captures_count` + 1, `cooldown_until_unix` = ? WHERE `zone_id` = ? AND `cooldown_until_unix` <= ?',
        { cap.gang, cap.gangLabel, nextCd, z.id, now }
    )
    if not affected or affected ~= 1 then
        return { ok = false, message = 'Another gang captured this zone just before you!' }
    end

    exports.srp_skills:AddXP(source, 'criminal', 40)
    exports.srp_security:LogAudit({
        severity = 'info',
        category = 'underworld',
        rule = 'turf_captured',
        source = source,
        details = { zoneId = z.id, gang = cap.gang },
    })
    return { ok = true, message = ('%s claimed %s! Protected for 30 minutes (+40 Underworld XP).'):format(cap.gangLabel, z.label) }
end)

local function cleanupPlayer(src)
    local s = tonumber(src)
    if not s then return end
    activeCaptures[s] = nil
    clearBoost(s)
end

AddEventHandler('QBCore:Server:OnPlayerUnload', cleanupPlayer)
AddEventHandler('playerDropped', function() cleanupPlayer(source) end)
AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    for src in pairs(activeBoosts) do clearBoost(src) end
end)

MySQL.ready(function()
    local ok, err = pcall(function()
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_turf_zones` (
                `zone_id` VARCHAR(32) NOT NULL,
                `label` VARCHAR(64) NOT NULL,
                `owner_gang` VARCHAR(32) NOT NULL DEFAULT 'none',
                `owner_label` VARCHAR(64) NOT NULL DEFAULT 'Unclaimed',
                `captures_count` INT UNSIGNED NOT NULL DEFAULT 0,
                `cooldown_until_unix` BIGINT UNSIGNED NOT NULL DEFAULT 0,
                `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (`zone_id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        for i = 1, #SRPUnderworldConfig.turfZones do
            local z = SRPUnderworldConfig.turfZones[i]
            MySQL.query.await(
                'INSERT IGNORE INTO `srp_turf_zones` (`zone_id`, `label`, `owner_gang`, `owner_label`) VALUES (?, ?, ?, ?)',
                { z.id, z.label, 'none', 'Unclaimed' }
            )
        end
    end)
    if ok then
        local scKey = getScarcity()
        print(('[srp_underworld] Ready (scarcity=%s, marketSpot=%s, %d recipes, %d turfs, /%s, /%s).'):format(
            scKey, activeMarketSpot.id, #SRPUnderworldConfig.recipes, #SRPUnderworldConfig.turfZones,
            SRPUnderworldConfig.boostCommand, SRPUnderworldConfig.turfsCommand
        ))
    else
        print('[srp_underworld] WARNING: Schema check failed: ' .. tostring(err))
    end
end)
