-- Server-authoritative Fishing, Mining, Farming, and Hunting engine.
-- Enforces coordinates, tool ownership, cooldowns, rate limits, inventory weight,
-- skill XP bonus (srp_skills), 1.25x co-op bonus (srp_groups), and telemetry logging.

local lastGatherMs = {} -- [src] = { [activityId] = GetGameTimer() }

local function nearAnyZone(src, zones)
    if type(zones) ~= 'table' then return false end
    for i = 1, #zones do
        local z = zones[i]
        if exports.srp_security:AssertNearCoords(src, z.coords, z.radius) then
            return true, z.label
        end
    end
    return false, nil
end

local function rollWeightedLoot(lootTable, skillLevel)
    local total = 0
    local weights = {}
    local rareBoost = 1.0 + math.max(0, (skillLevel - 1) * 0.08)
    for i = 1, #lootTable do
        local w = lootTable[i].weight
        if lootTable[i].rare then w = w * rareBoost end
        weights[i] = w
        total = total + w
    end
    local r = math.random() * total
    local acc = 0
    for i = 1, #lootTable do
        acc = acc + weights[i]
        if r <= acc then
            return lootTable[i]
        end
    end
    return lootTable[1]
end

local function logTelemetry(kind, key, amount, cid, isCoop)
    if GetResourceState('srp_telemetry') == 'started' then
        pcall(function()
            if kind == 'faucet' then
                exports.srp_telemetry:LogFaucet(key, amount, cid, isCoop)
            else
                exports.srp_telemetry:LogSink(key, amount, cid)
            end
        end)
    end
end

lib.callback.register('srp_activities:buyTool', function(source, toolId)
    if not exports.srp_security:CheckRateLimit(source, 'activities:buy_tool') then
        return { ok = false, message = 'Slow down a moment.' }
    end
    local okId, cleanTool = exports.srp_security:AssertString(toolId, 1, 48)
    local def = okId and SRPActivitiesConfig.tools[cleanTool] or nil
    if not def then
        exports.srp_security:RecordViolation(source, 'activities_invalid_tool', { toolId = tostring(toolId) }, 'warn')
        return { ok = false, message = 'Invalid tool.' }
    end

    if not nearAnyZone(source, SRPActivitiesConfig.toolShops) then
        return { ok = false, message = 'Visit an Outfitter / Tool Shop (or set GPS via /activities).' }
    end

    local player = exports.qbx_core:GetPlayer(source)
    if not player or not player.PlayerData then
        return { ok = false, message = 'Character not loaded.' }
    end

    local costMult = exports.srp_config:Get('economy.essentialCostMultiplier', 1.0)
    local price = math.max(1, math.floor(def.price * (type(costMult) == 'number' and costMult or 1.0)))

    if not exports.ox_inventory:CanCarryItem(source, cleanTool, 1) then
        return { ok = false, message = 'Your inventory is too full.' }
    end

    local paid = player.Functions.RemoveMoney('cash', price, 'srp-tool-' .. cleanTool)
        or player.Functions.RemoveMoney('bank', price, 'srp-tool-' .. cleanTool)
    if not paid then
        return { ok = false, message = ('Need $%d (cash or bank) to buy %s.'):format(price, def.label) }
    end

    local added = exports.ox_inventory:AddItem(source, cleanTool, 1)
    if not added then
        player.Functions.AddMoney('bank', price, 'srp-tool-refund')
        return { ok = false, message = 'Could not add tool to inventory (refunded).' }
    end

    logTelemetry('sink', 'tool_' .. cleanTool, price, player.PlayerData.citizenid, false)
    return { ok = true, message = ('Purchased %s for $%d.'):format(def.label, price) }
end)

lib.callback.register('srp_activities:canGather', function(source, activityId)
    local okId, cleanId = exports.srp_security:AssertString(activityId, 1, 32)
    local act = okId and SRPActivitiesConfig.activities[cleanId] or nil
    if not act then return { ok = false, message = 'Unknown activity.' } end

    if not nearAnyZone(source, act.zones) then
        return { ok = false, message = ('Head to a %s zone first (use /activities for GPS).'):format(act.label) }
    end

    if act.requiredTool then
        local count = exports.ox_inventory:Search(source, 'count', act.requiredTool) or 0
        if count < 1 then
            local toolDef = SRPActivitiesConfig.tools[act.requiredTool]
            return { ok = false, message = ('You need a %s ($%d at an Outfitter in /activities).'):format(toolDef and toolDef.label or act.requiredTool, toolDef and toolDef.price or 0) }
        end
    end

    local now = GetGameTimer()
    local cdMs = math.max(SRPActivitiesConfig.minCooldownSeconds or 5, act.cooldownSec or 6) * 1000
    local prev = lastGatherMs[source] and lastGatherMs[source][cleanId] or 0
    if (now - prev) < cdMs then
        return { ok = false, message = ('Wait %ds before doing that again.'):format(math.ceil((cdMs - (now - prev)) / 1000)) }
    end

    return { ok = true }
end)

lib.callback.register('srp_activities:completeGather', function(source, activityId)
    if not exports.srp_security:CheckRateLimit(source, 'activities:gather') then
        exports.srp_security:RecordViolation(source, 'activities_gather_ratelimit', { activity = tostring(activityId) }, 'warn')
        return { ok = false, message = 'Slow down — too many gather attempts.' }
    end

    local okId, cleanId = exports.srp_security:AssertString(activityId, 1, 32)
    local act = okId and SRPActivitiesConfig.activities[cleanId] or nil
    if not act then
        exports.srp_security:RecordViolation(source, 'activities_invalid_id', { activity = tostring(activityId) }, 'warn')
        return { ok = false, message = 'Unknown activity.' }
    end

    if not nearAnyZone(source, act.zones) then
        exports.srp_security:RecordViolation(source, 'activities_out_of_zone', { activity = cleanId }, 'high')
        return { ok = false, message = 'You moved out of the activity zone.' }
    end

    if act.requiredTool then
        local count = exports.ox_inventory:Search(source, 'count', act.requiredTool) or 0
        if count < 1 then
            return { ok = false, message = 'Missing required tool.' }
        end
    end

    local now = GetGameTimer()
    local cdMs = math.max(SRPActivitiesConfig.minCooldownSeconds or 5, act.cooldownSec or 6) * 1000
    lastGatherMs[source] = lastGatherMs[source] or {}
    local prev = lastGatherMs[source][cleanId] or 0
    if (now - prev) < cdMs then
        exports.srp_security:RecordViolation(source, 'activities_cooldown_bypass', { activity = cleanId, deltaMs = now - prev }, 'warn')
        return { ok = false, message = 'Still on cooldown.' }
    end

    local skillInfo = exports.srp_skills:GetSkill(source, act.skill)
    local picked = rollWeightedLoot(act.loot, skillInfo and skillInfo.level or 1)
    local qty = math.random(picked.min or 1, picked.max or 1)

    if not exports.ox_inventory:CanCarryItem(source, picked.item, qty) then
        return { ok = false, message = 'Inventory full — go sell your haul!' }
    end

    local added = exports.ox_inventory:AddItem(source, picked.item, qty)
    if not added then
        return { ok = false, message = 'Could not add item to inventory.' }
    end

    lastGatherMs[source][cleanId] = now

    local xpRes = exports.srp_skills:AddXP(source, act.skill, act.xpPerGather or 15)
    return {
        ok = true,
        item = picked.item,
        label = picked.label,
        qty = qty,
        rare = picked.rare == true,
        xpGained = xpRes and xpRes.gained or 0,
        message = ('Collected %dx %s (+%d %s XP)%s'):format(
            qty,
            picked.label,
            xpRes and xpRes.gained or 0,
            act.label,
            picked.rare and ' — RARE!' or ''
        ),
    }
end)

lib.callback.register('srp_activities:sellAll', function(source, activityId)
    if not exports.srp_security:CheckRateLimit(source, 'activities:sell') then
        return { ok = false, message = 'Please wait a moment.' }
    end
    local okId, cleanId = exports.srp_security:AssertString(activityId, 1, 32)
    local act = okId and SRPActivitiesConfig.activities[cleanId] or nil
    if not act or not act.buyer then
        return { ok = false, message = 'Invalid buyer.' }
    end

    local nearOk = exports.srp_security:AssertNearCoords(source, act.buyer.coords, (act.buyer.radius or 12.0) + 4.0)
    if not nearOk then
        exports.srp_security:RecordViolation(source, 'activities_sell_distance', { activity = cleanId }, 'high')
        return { ok = false, message = ('Move closer to %s to sell.'):format(act.buyer.label) }
    end

    local player = exports.qbx_core:GetPlayer(source)
    if not player or not player.PlayerData then
        return { ok = false, message = 'Character not loaded.' }
    end

    local jobMult, isCoop = exports.srp_groups:GetEffectiveJobMultiplier(source)
    local skillMult = exports.srp_skills:GetBonusMultiplier(source, act.skill) or 1.0
    local totalPay = 0
    local totalItems = 0

    for i = 1, #act.loot do
        local entry = act.loot[i]
        local count = exports.ox_inventory:Search(source, 'count', entry.item) or 0
        if count > 0 then
            local removed = exports.ox_inventory:RemoveItem(source, entry.item, count)
            if removed then
                totalItems = totalItems + count
                totalPay = totalPay + math.floor((count * entry.price * jobMult * skillMult) + 0.5)
            end
        end
    end

    if totalItems == 0 or totalPay <= 0 then
        return { ok = false, message = ('You have no %s items to sell.'):format(act.label:lower()) }
    end

    player.Functions.AddMoney('cash', totalPay, 'srp-sell-' .. cleanId)
    logTelemetry('faucet', 'sell_' .. cleanId, totalPay, player.PlayerData.citizenid, isCoop)

    if GetResourceState('srp_civic_rep') == 'started' then
        pcall(function()
            exports.srp_civic_rep:RecordPositiveAction(source, 'sell_' .. cleanId, math.min(12, totalItems))
        end)
    end

    local tag = isCoop and (' (incl. %.2fx Co-op Crew bonus!)'):format(jobMult) or ''
    return {
        ok = true,
        totalPay = totalPay,
        totalItems = totalItems,
        isCoop = isCoop,
        message = ('Sold %d item(s) for $%d%s'):format(totalItems, totalPay, tag),
    }
end)

AddEventHandler('QBCore:Server:OnPlayerUnload', function(src)
    local s = tonumber(src)
    if s then lastGatherMs[s] = nil end
end)

AddEventHandler('playerDropped', function()
    lastGatherMs[source] = nil
end)

AddEventHandler('onResourceStart', function(res)
    if res ~= GetCurrentResourceName() then return end
    print('[srp_activities] Ready (Fishing, Mining, Farming, Hunting, Construction — /activities, /fish, /mine, /harvest, /hunt, /build).')
end)
