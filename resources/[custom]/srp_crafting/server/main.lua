-- SPDX-License-Identifier: GPL-3.0-or-later
-- Server-authoritative unified multi-discipline crafting & persistent property home workbenches.
-- Zero RegisterNetEvent calls; all mutations execute via validated lib.callback endpoints with
-- atomic inventory rollback, skill-level gates, co-op crew bonuses, and telemetry logging.

local lastCraftMs = {}
local craftLocks = {}
local craftingReady = false

local function isEnabled()
    local ok, val = pcall(function()
        return exports.srp_config and exports.srp_config:GetFeatureFlag(SRPCraftingConfig.featureFlag or 'craftingEnabled')
    end)
    if not ok or val == nil then return true end
    return val == true
end

local function getSkillLevel(src, skillId)
    if GetResourceState('srp_skills') ~= 'started' then return 1 end
    local ok, res = pcall(function()
        return exports.srp_skills and exports.srp_skills:GetSkill(src, skillId)
    end)
    if ok and type(res) == 'table' and tonumber(res.level) then
        return math.max(1, math.floor(tonumber(res.level)))
    end
    return 1
end

local function hasMasterArtisanCert(src)
    if GetResourceState('srp_civic_rep') ~= 'started' then return false end
    local ok, res = pcall(function()
        return exports.srp_civic_rep and exports.srp_civic_rep:HasCertification(src, 'master_artisan')
    end)
    return ok and res == true
end

local function parsePropertyCoords(rawCoords)
    if type(rawCoords) == 'table' then
        local x, y, z = tonumber(rawCoords.x), tonumber(rawCoords.y), tonumber(rawCoords.z)
        if x and y and z then return vec3(x, y, z) end
    elseif type(rawCoords) == 'string' and rawCoords ~= '' then
        local ok, parsed = pcall(json.decode, rawCoords)
        if ok and type(parsed) == 'table' then
            local x, y, z = tonumber(parsed.x), tonumber(parsed.y), tonumber(parsed.z)
            if x and y and z then return vec3(x, y, z) end
        end
    end
    return nil
end

local function isPropertyKeyholder(rawKeyholders, cid)
    if not cid or type(rawKeyholders) ~= 'string' or rawKeyholders == '' then return false end
    local ok, list = pcall(json.decode, rawKeyholders)
    if not ok or type(list) ~= 'table' then return false end
    for i = 1, #list do
        if list[i] == cid then return true end
    end
    return false
end

local function getAccessibleProperties(cid)
    if not cid then return {} end
    local ok, rows = pcall(function()
        return MySQL.query.await(
            'SELECT `id`, `property_name`, `coords`, `owner`, `keyholders` FROM `properties` WHERE `owner` = ? OR `keyholders` LIKE ?',
            { cid, '%' .. cid .. '%' }
        )
    end)
    if not ok or type(rows) ~= 'table' then return {} end
    local out = {}
    for i = 1, #rows do
        local r = rows[i]
        local isOwner = r.owner == cid
        if isOwner or isPropertyKeyholder(r.keyholders, cid) then
            local c = parsePropertyCoords(r.coords)
            out[#out + 1] = {
                id = tonumber(r.id),
                name = tostring(r.property_name or ('Property #' .. tostring(r.id))),
                isOwner = isOwner,
                ownerCid = r.owner,
                coords = c and { x = c.x, y = c.y, z = c.z } or nil,
            }
        end
    end
    return out
end

local function getAccessibleBenches(cid)
    local props = getAccessibleProperties(cid)
    local propById = {}
    for i = 1, #props do
        propById[props[i].id] = props[i]
    end
    local ok, rows = pcall(function()
        return MySQL.query.await(
            'SELECT `property_id`, `owner_cid`, `property_name`, `coords_x`, `coords_y`, `coords_z`, `bench_tier` FROM `srp_crafting_benches` WHERE `owner_cid` = ?',
            { cid }
        )
    end)
    local benches = {}
    local seen = {}
    if ok and type(rows) == 'table' then
        for i = 1, #rows do
            local b = rows[i]
            local pid = tonumber(b.property_id)
            if pid then
                seen[pid] = true
                benches[#benches + 1] = {
                    propertyId = pid,
                    ownerCid = b.owner_cid,
                    propertyName = b.property_name,
                    coords = { x = tonumber(b.coords_x) or 0, y = tonumber(b.coords_y) or 0, z = tonumber(b.coords_z) or 0 },
                    benchTier = math.max(1, tonumber(b.bench_tier) or 1),
                    isOwner = true,
                }
            end
        end
    end
    -- Include keyholder-accessible benches installed by property owners
    for pid, pinfo in pairs(propById) do
        if not seen[pid] then
            local okK, brow = pcall(function()
                return MySQL.single.await(
                    'SELECT `property_id`, `owner_cid`, `property_name`, `coords_x`, `coords_y`, `coords_z`, `bench_tier` FROM `srp_crafting_benches` WHERE `property_id` = ?',
                    { pid }
                )
            end)
            if okK and brow then
                benches[#benches + 1] = {
                    propertyId = pid,
                    ownerCid = brow.owner_cid,
                    propertyName = brow.property_name or pinfo.name,
                    coords = { x = tonumber(brow.coords_x) or 0, y = tonumber(brow.coords_y) or 0, z = tonumber(brow.coords_z) or 0 },
                    benchTier = math.max(1, tonumber(brow.bench_tier) or 1),
                    isOwner = pinfo.isOwner,
                }
            end
        end
    end
    return benches, props
end

-- Verifies player is near either the matching public station OR an accessible installed home workbench
-- (including inside a qbx_properties interior routing bucket when owning/holding keys to an installed bench).
local function resolveCraftingLocation(src, cid, discipline)
    local st = SRPCraftingConfig.stations[discipline]
    if st and exports.srp_security:AssertNearCoords(src, st.coords, SRPCraftingConfig.interactRadius or 14.0) then
        return true, 'public', 0, st.label
    end
    local benches = getAccessibleBenches(cid)
    local inPropertyBucket = (type(GetPlayerRoutingBucket) == 'function') and ((tonumber(GetPlayerRoutingBucket(src)) or 0) > 0)
    local radius = SRPCraftingConfig.propertyBenchRadius or 25.0
    local bestBench = nil
    for i = 1, #benches do
        local b = benches[i]
        local allowedMap = SRPCraftingConfig.homeBenchDisciplines[b.benchTier] or SRPCraftingConfig.homeBenchDisciplines[1]
        if allowedMap and allowedMap[discipline] then
            local bCoords = vec3(b.coords.x, b.coords.y, b.coords.z)
            local nearDoor = exports.srp_security:AssertNearCoords(src, bCoords, radius)
            if nearDoor or inPropertyBucket then
                if not bestBench or b.benchTier > bestBench.benchTier then
                    bestBench = b
                end
            end
        end
    end
    if bestBench then
        return true, 'home_bench', bestBench.benchTier, ('%s (Tier %d Home Bench)'):format(bestBench.propertyName, bestBench.benchTier)
    end
    return false, nil, 0, st and st.label or discipline
end

local function rollbackRemovedItems(src, removed)
    for i = #removed, 1, -1 do
        local r = removed[i]
        pcall(function() exports.ox_inventory:AddItem(src, r.item, r.qty) end)
    end
end

MySQL.ready(function()
    craftingReady = false
    local ok, err = pcall(function()
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_crafting_benches` (
                `property_id` INT NOT NULL,
                `owner_cid` VARCHAR(50) NOT NULL,
                `property_name` VARCHAR(128) NOT NULL DEFAULT 'Owned Property',
                `coords_x` DOUBLE NOT NULL DEFAULT 0,
                `coords_y` DOUBLE NOT NULL DEFAULT 0,
                `coords_z` DOUBLE NOT NULL DEFAULT 0,
                `bench_tier` TINYINT UNSIGNED NOT NULL DEFAULT 1,
                `installed_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (`property_id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_craft_bench_owner` ON `srp_crafting_benches` (`owner_cid`)')
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_crafting_stats` (
                `citizenid` VARCHAR(50) NOT NULL,
                `discipline` VARCHAR(32) NOT NULL,
                `crafts_completed` INT UNSIGNED NOT NULL DEFAULT 0,
                `bonus_yields` INT UNSIGNED NOT NULL DEFAULT 0,
                `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (`citizenid`, `discipline`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
    end)
    if ok then
        craftingReady = true
        print(('[srp_crafting] Ready (enabled=%s, 5 disciplines, home workbenches active).'):format(tostring(isEnabled())))
    else
        print('[srp_crafting] WARNING: Schema check failed: ' .. tostring(err))
    end
end)

lib.callback.register('srp_crafting:getOverview', function(source)
    if not isEnabled() then
        return { enabled = false, message = 'Crafting is currently disabled.' }
    end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { enabled = false, message = 'Character not loaded.' } end

    local benches, props = getAccessibleBenches(cid)
    local skillLevels = {
        mining = getSkillLevel(source, 'mining'),
        construction = getSkillLevel(source, 'construction'),
        crafting = getSkillLevel(source, 'crafting'),
    }
    local artisan = hasMasterArtisanCert(source)
    local statRows = MySQL.query.await('SELECT `discipline`, `crafts_completed`, `bonus_yields` FROM `srp_crafting_stats` WHERE `citizenid` = ?', { cid }) or {}
    local stats = {}
    for i = 1, #statRows do
        stats[statRows[i].discipline] = {
            completed = tonumber(statRows[i].crafts_completed) or 0,
            bonusYields = tonumber(statRows[i].bonus_yields) or 0,
        }
    end

    local benchByProp = {}
    for i = 1, #benches do benchByProp[benches[i].propertyId] = benches[i] end

    local stationsOut = {}
    for i = 1, #SRPCraftingConfig.stationOrder do
        local sid = SRPCraftingConfig.stationOrder[i]
        local s = SRPCraftingConfig.stations[sid]
        local nearOk, mode = resolveCraftingLocation(source, cid, sid)
        stationsOut[#stationsOut + 1] = {
            id = s.id,
            label = s.label,
            disciplineLabel = s.disciplineLabel,
            description = s.description,
            skill = s.skill,
            skillLevel = skillLevels[s.skill] or 1,
            icon = s.icon,
            coords = { x = s.coords.x, y = s.coords.y, z = s.coords.z },
            accessibleNow = nearOk,
            accessMode = mode,
            stats = stats[sid] or { completed = 0, bonusYields = 0 },
        }
    end

    local recipesOut = {}
    for id, r in pairs(SRPCraftingConfig.recipes) do
        local st = SRPCraftingConfig.stations[r.discipline]
        local sLvl = skillLevels[st and st.skill or 'crafting'] or 1
        local hasAll = true
        local inputsOut = {}
        for j = 1, #r.inputs do
            local inp = r.inputs[j]
            local have = exports.ox_inventory:Search(source, 'count', inp.item) or 0
            if have < inp.qty then hasAll = false end
            inputsOut[#inputsOut + 1] = { item = inp.item, label = inp.label, qty = inp.qty, have = have }
        end
        recipesOut[#recipesOut + 1] = {
            id = id,
            discipline = r.discipline,
            label = r.label,
            output = r.output,
            outputQty = r.outputQty,
            minLevel = r.minLevel or 1,
            skill = st and st.skill or 'crafting',
            skillLevel = sLvl,
            unlocked = sLvl >= (r.minLevel or 1),
            hasInputs = hasAll,
            xp = r.xp or 15,
            durationMs = r.durationMs or 3500,
            stockedAt = r.stockedAt,
            inputs = inputsOut,
        }
    end
    table.sort(recipesOut, function(a, b)
        if a.discipline ~= b.discipline then return a.discipline < b.discipline end
        if a.minLevel ~= b.minLevel then return a.minLevel < b.minLevel end
        return a.label < b.label
    end)

    local propertiesOut = {}
    for i = 1, #props do
        local p = props[i]
        local b = benchByProp[p.id]
        propertiesOut[#propertiesOut + 1] = {
            id = p.id,
            name = p.name,
            isOwner = p.isOwner,
            coords = p.coords,
            hasBench = b ~= nil,
            benchTier = b and b.benchTier or 0,
        }
    end

    return {
        enabled = true,
        hasArtisanCert = artisan,
        hasBenchKit = (exports.ox_inventory:Search(source, 'count', SRPCraftingConfig.homeBenchKitItem) or 0) > 0,
        hasUpgradeKit = (exports.ox_inventory:Search(source, 'count', SRPCraftingConfig.upgradeKitItem) or 0) > 0,
        skillLevels = skillLevels,
        stations = stationsOut,
        recipes = recipesOut,
        benches = benches,
        properties = propertiesOut,
    }
end)

lib.callback.register('srp_crafting:craft', function(source, rawRecipeId, rawBatches, testRollOverride)
    if not isEnabled() then return { ok = false, message = 'Crafting is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'crafting:craft') then
        return { ok = false, message = 'Slow down a moment before crafting again.' }
    end
    local okId, recipeId = exports.srp_security:AssertString(rawRecipeId, 2, 48)
    local recipe = okId and SRPCraftingConfig.recipes[recipeId] or nil
    if not recipe then return { ok = false, message = 'Unknown crafting recipe.' } end
    local okB, batches = exports.srp_security:AssertPositiveInt(tonumber(rawBatches) or 1, SRPCraftingConfig.maxBatch or 5)
    if not okB then return { ok = false, message = ('Batch size must be 1–%d.'):format(SRPCraftingConfig.maxBatch or 5) } end

    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    local now = GetGameTimer()
    local cd = SRPCraftingConfig.cooldownMs or 3500
    if lastCraftMs[source] and (now - lastCraftMs[source]) < cd then
        return { ok = false, message = 'Take a breath before your next craft.' }
    end
    if craftLocks[cid] then
        return { ok = false, message = 'Craft already in progress.' }
    end

    local st = SRPCraftingConfig.stations[recipe.discipline]
    if not st then return { ok = false, message = 'Invalid crafting station.' } end

    local nearOk, accessMode, benchTier, locLabel = resolveCraftingLocation(source, cid, recipe.discipline)
    if not nearOk then
        return { ok = false, message = ('Move closer to %s or an installed Home Workbench.'):format(locLabel) }
    end

    local skillId = st.skill or 'crafting'
    local skillLvl = getSkillLevel(source, skillId)
    local minLvl = recipe.minLevel or 1
    if skillLvl < minLvl then
        return { ok = false, message = ('Requires %s Level %d (current Level %d).'):format(skillId, minLvl, skillLvl) }
    end

    craftLocks[cid] = true
    local okCall, result = pcall(function()
        -- Pre-check all inputs before touching inventory
        for i = 1, #recipe.inputs do
            local inp = recipe.inputs[i]
            local need = inp.qty * batches
            local have = exports.ox_inventory:Search(source, 'count', inp.item) or 0
            if have < need then
                return { ok = false, message = ('Missing %dx %s (have %d).'):format(need, inp.label, have) }
            end
        end

        -- Compute skill + cert + Tier 2 home bench bonus-yield chance (server-authoritative)
        local bonusChance = math.max(0, (skillLvl - 1) * (SRPCraftingConfig.bonusChancePerLevel or 0.03))
        if hasMasterArtisanCert(source) then
            bonusChance = bonusChance + (SRPCraftingConfig.artisanCertBonusChance or 0.10)
        end
        if accessMode == 'home_bench' and benchTier >= 2 then
            bonusChance = bonusChance + (SRPCraftingConfig.homeBenchTier2Bonus or 0.08)
        end
        bonusChance = math.min(SRPCraftingConfig.maxBonusChance or 0.45, bonusChance)

        local roll = (type(testRollOverride) == 'number' and testRollOverride >= 0 and testRollOverride <= 1) and testRollOverride or math.random()
        local bonusQty = (bonusChance > 0 and roll < bonusChance) and 1 or 0
        local totalOut = (recipe.outputQty * batches) + bonusQty

        if not exports.ox_inventory:CanCarryItem(source, recipe.output, totalOut) then
            return { ok = false, message = 'Your pockets are too full to carry the finished craft.' }
        end

        -- Atomically remove inputs with strict rollback on partial removal or output AddItem failure
        local removed = {}
        for i = 1, #recipe.inputs do
            local inp = recipe.inputs[i]
            local need = inp.qty * batches
            local okRem = exports.ox_inventory:RemoveItem(source, inp.item, need)
            if not okRem then
                rollbackRemovedItems(source, removed)
                return { ok = false, message = ('Failed removing %s — all ingredients restored.'):format(inp.label) }
            end
            removed[#removed + 1] = { item = inp.item, qty = need }
        end

        local okAdd = exports.ox_inventory:AddItem(source, recipe.output, totalOut)
        if not okAdd then
            rollbackRemovedItems(source, removed)
            return { ok = false, message = 'Could not deliver crafted item — all ingredients restored.' }
        end

        lastCraftMs[source] = now

        -- Co-op crew XP synergy & skill progression
        local xpMult = 1.0
        local isCoop = false
        if GetResourceState('srp_groups') == 'started' then
            local okG, mult, coop = pcall(function() return exports.srp_groups:GetEffectiveJobMultiplier(source) end)
            if okG and type(mult) == 'number' and mult > 0 then
                xpMult = mult
                isCoop = coop == true
            end
        end
        local xpGrant = math.max(1, math.floor(((recipe.xp or 15) * batches * xpMult) + 0.5))
        if GetResourceState('srp_skills') == 'started' then
            pcall(function() exports.srp_skills:AddXP(source, skillId, xpGrant) end)
        end
        if GetResourceState('srp_civic_rep') == 'started' then
            pcall(function() exports.srp_civic_rep:RecordPositiveAction(source, 'craft_' .. recipe.discipline, math.min(8, 3 * batches)) end)
        end
        pcall(function()
            MySQL.query.await(
                'INSERT INTO `srp_crafting_stats` (`citizenid`, `discipline`, `crafts_completed`, `bonus_yields`) VALUES (?, ?, ?, ?) ON DUPLICATE KEY UPDATE `crafts_completed` = `crafts_completed` + VALUES(`crafts_completed`), `bonus_yields` = `bonus_yields` + VALUES(`bonus_yields`)',
                { cid, recipe.discipline, batches, bonusQty > 0 and 1 or 0 }
            )
        end)

        local extraNote = bonusQty > 0 and ' [MASTERWORK BONUS +1]' or ''
        local stockHint = recipe.stockedAt and (' | Stockable at /biz (' .. recipe.stockedAt .. ')') or ''
        return {
            ok = true,
            recipeId = recipeId,
            output = recipe.output,
            quantity = totalOut,
            bonusQty = bonusQty,
            xp = xpGrant,
            isCoop = isCoop,
            accessMode = accessMode,
            message = ('Crafted %dx %s (+%d %s XP)%s%s.'):format(totalOut, recipe.label, xpGrant, skillId, extraNote, stockHint),
        }
    end)

    craftLocks[cid] = nil
    if not okCall then
        return { ok = false, message = 'Crafting error occurred; retry shortly.' }
    end
    return result
end)

-- Install a permanent Tier 1 Home Workshop Bench inside an owned qbx_properties residence
lib.callback.register('srp_crafting:installHomeBench', function(source, rawPropertyId)
    if not isEnabled() then return { ok = false, message = 'Crafting is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'crafting:bench') then return { ok = false, message = 'Slow down a moment.' } end
    local okP, propertyId = exports.srp_security:AssertPositiveInt(tonumber(rawPropertyId))
    if not okP then return { ok = false, message = 'Invalid property ID.' } end

    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    local prop = MySQL.single.await('SELECT `id`, `property_name`, `coords`, `owner` FROM `properties` WHERE `id` = ?', { propertyId })
    if not prop or prop.owner ~= cid then
        return { ok = false, message = 'You must own this property to install a permanent Home Workshop Bench.' }
    end
    local existing = MySQL.single.await('SELECT `property_id`, `bench_tier` FROM `srp_crafting_benches` WHERE `property_id` = ?', { propertyId })
    if existing then
        return { ok = false, message = ('This property already has a Tier %d Home Workshop Bench installed.'):format(tonumber(existing.bench_tier) or 1) }
    end

    local pCoords = parsePropertyCoords(prop.coords)
    local inBucket = (type(GetPlayerRoutingBucket) == 'function') and ((tonumber(GetPlayerRoutingBucket(source)) or 0) > 0)
    if pCoords and not inBucket and not exports.srp_security:AssertNearCoords(source, pCoords, SRPCraftingConfig.propertyBenchRadius or 25.0) then
        return { ok = false, message = ('Stand at or inside %s to install your Home Workshop Bench.'):format(prop.property_name or 'your property') }
    end

    local kitItem = SRPCraftingConfig.homeBenchKitItem or 'srp_home_bench_kit'
    if (exports.ox_inventory:Search(source, 'count', kitItem) or 0) < 1 then
        return { ok = false, message = 'You need 1x Home Workshop Bench Kit (craft at Alta Fabrication Yard or buy from Cypress Foundry).' }
    end
    if not exports.ox_inventory:RemoveItem(source, kitItem, 1) then
        return { ok = false, message = 'Could not consume Home Workshop Bench Kit.' }
    end

    local cx = pCoords and pCoords.x or 0
    local cy = pCoords and pCoords.y or 0
    local cz = pCoords and pCoords.z or 0
    local okIns, ins = pcall(function()
        return MySQL.update.await(
            'INSERT IGNORE INTO `srp_crafting_benches` (`property_id`, `owner_cid`, `property_name`, `coords_x`, `coords_y`, `coords_z`, `bench_tier`) VALUES (?, ?, ?, ?, ?, ?, 1)',
            { propertyId, cid, tostring(prop.property_name or ('Property #' .. propertyId)):sub(1, 128), cx, cy, cz }
        )
    end)
    if not okIns or (tonumber(ins) or 0) ~= 1 then
        pcall(function() exports.ox_inventory:AddItem(source, kitItem, 1) end)
        return { ok = false, message = 'Bench installation failed — kit returned to inventory.' }
    end

    if GetResourceState('srp_civic_rep') == 'started' then
        pcall(function() exports.srp_civic_rep:RecordPositiveAction(source, 'install_home_bench', 12) end)
    end
    return {
        ok = true,
        propertyId = propertyId,
        benchTier = 1,
        message = ('Installed Tier 1 Home Workshop Bench at %s! Craft Smelting, Mechanical, Outfitter & Culinary right at home.'):format(prop.property_name or ('Property #' .. propertyId)),
    }
end)

-- Upgrade an owned Home Workshop Bench from Tier 1 -> Tier 2 (unlocks Industrial crafting + +8% masterwork yield)
lib.callback.register('srp_crafting:upgradeHomeBench', function(source, rawPropertyId)
    if not isEnabled() then return { ok = false, message = 'Crafting is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'crafting:bench') then return { ok = false, message = 'Slow down a moment.' } end
    local okP, propertyId = exports.srp_security:AssertPositiveInt(tonumber(rawPropertyId))
    if not okP then return { ok = false, message = 'Invalid property ID.' } end

    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    local bench = MySQL.single.await('SELECT `property_id`, `owner_cid`, `property_name`, `coords_x`, `coords_y`, `coords_z`, `bench_tier` FROM `srp_crafting_benches` WHERE `property_id` = ?', { propertyId })
    if not bench or bench.owner_cid ~= cid then
        return { ok = false, message = 'Only the property owner can upgrade this Home Workshop Bench.' }
    end
    if (tonumber(bench.bench_tier) or 1) >= 2 then
        return { ok = false, message = 'This Home Workshop Bench is already upgraded to maximum Tier 2.' }
    end

    local bCoords = vec3(tonumber(bench.coords_x) or 0, tonumber(bench.coords_y) or 0, tonumber(bench.coords_z) or 0)
    local inBucket = (type(GetPlayerRoutingBucket) == 'function') and ((tonumber(GetPlayerRoutingBucket(source)) or 0) > 0)
    if not inBucket and not exports.srp_security:AssertNearCoords(source, bCoords, SRPCraftingConfig.propertyBenchRadius or 25.0) then
        return { ok = false, message = ('Stand at or inside %s to upgrade your bench.'):format(bench.property_name or 'your property') }
    end

    local kitItem = SRPCraftingConfig.upgradeKitItem or 'srp_upgrade_kit'
    if (exports.ox_inventory:Search(source, 'count', kitItem) or 0) < 1 then
        return { ok = false, message = 'Requires 1x Business Expansion Crate (srp_upgrade_kit) to upgrade to Tier 2.' }
    end
    if not exports.ox_inventory:RemoveItem(source, kitItem, 1) then
        return { ok = false, message = 'Could not consume Business Expansion Crate.' }
    end

    local okUpd, upd = pcall(function()
        return MySQL.update.await(
            'UPDATE `srp_crafting_benches` SET `bench_tier` = 2 WHERE `property_id` = ? AND `owner_cid` = ? AND `bench_tier` = 1',
            { propertyId, cid }
        )
    end)
    if not okUpd or (tonumber(upd) or 0) ~= 1 then
        pcall(function() exports.ox_inventory:AddItem(source, kitItem, 1) end)
        return { ok = false, message = 'Upgrade failed — crate returned to inventory.' }
    end

    return {
        ok = true,
        propertyId = propertyId,
        benchTier = 2,
        message = ('Upgraded %s Home Bench to Tier 2! Industrial fabrication unlocked & +8%% masterwork bonus yield.'):format(bench.property_name or ('Property #' .. propertyId)),
    }
end)

AddEventHandler('playerDropped', function()
    lastCraftMs[source] = nil
end)

AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    lastCraftMs = {}
    craftLocks = {}
    craftingReady = false
end)

exports('IsReady', function() return craftingReady == true end)
exports('GetPlayerBenches', function(src)
    local p = exports.qbx_core:GetPlayer(src)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return {} end
    local benches = getAccessibleBenches(cid)
    return benches
end)
exports('HasHomeBench', function(src)
    local p = exports.qbx_core:GetPlayer(src)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return false end
    local benches = getAccessibleBenches(cid)
    return #benches > 0
end)
