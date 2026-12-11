-- SPDX-License-Identifier: GPL-3.0-or-later
-- Server-authoritative player-owned supply chain, durable tx compensation journal,
-- and freight logistics exchange for srp_commerce (Workstreams B & D).
-- Zero RegisterNetEvent calls; all mutations execute through validated lib.callback endpoints.

local inFlightLocks = {}
local lastFallbackUnix = 0
local txSeq = 0

local function isEnabled()
    local ok, val = pcall(function()
        return exports.srp_config and exports.srp_config:GetFeatureFlag(SRPCommerceConfig.featureFlag or 'commerceSupplyChainEnabled')
    end)
    return ok and val == true
end

local function acquireLock(key)
    if inFlightLocks[key] then return false end
    inFlightLocks[key] = true
    return true
end

local function releaseLock(key)
    inFlightLocks[key] = nil
end

local function countLoadedPlayers()
    local ok, list = pcall(function()
        return exports.qbx_core and exports.qbx_core:GetQBPlayers()
    end)
    if not ok or type(list) ~= 'table' then return 0 end
    local n = 0
    for _ in pairs(list) do n = n + 1 end
    return n
end

local function getCharName(player, src)
    local ci = player and player.PlayerData and player.PlayerData.charinfo
    if type(ci) == 'table' and (ci.firstname or ci.lastname) then
        return exports.srp_security:SanitizeText(('%s %s'):format(tostring(ci.firstname or ''), tostring(ci.lastname or '')), 64)
    end
    return ('Player #%d'):format(src)
end

local function logTelemetry(kind, key, amount, cid, isCoop)
    if amount <= 0 then return end
    if GetResourceState('srp_telemetry') == 'started' then
        pcall(function()
            if kind == 'faucet' then
                exports.srp_telemetry:LogFaucet(key, amount, cid, isCoop == true)
            else
                exports.srp_telemetry:LogSink(key, amount, cid)
            end
        end)
    end
end

local function hasFreightCert(src)
    if GetResourceState('srp_civic_rep') ~= 'started' then
        return false, false
    end
    local ok, res = pcall(function()
        return exports.srp_civic_rep and exports.srp_civic_rep:HasCertification(src, 'commercial_freight')
    end)
    if not ok then
        return false, false
    end
    return res == true, true
end

local function syncSocietyDeposit(jobName, amount, reason, payerName)
    if not jobName or amount <= 0 or GetResourceState('Renewed-Banking') ~= 'started' then
        return false
    end
    local ok, exists = pcall(function()
        return exports['Renewed-Banking']:GetJobAccount(jobName)
    end)
    if not ok or not exists then return false end
    local addOk, added = pcall(function()
        return exports['Renewed-Banking']:addAccountMoney(jobName, amount)
    end)
    if addOk and added then
        pcall(function()
            exports['Renewed-Banking']:handleTransaction(jobName, 'Commerce Sale', amount, reason, payerName or 'Customer', jobName, 'deposit')
        end)
        return true
    end
    return false
end

local function resolveDriverTier(runs)
    local r = tonumber(runs) or 0
    local best = SRPCommerceConfig.driverTiers[1]
    for i = 1, #SRPCommerceConfig.driverTiers do
        if r >= SRPCommerceConfig.driverTiers[i].minRuns then
            best = SRPCommerceConfig.driverTiers[i]
        end
    end
    return best
end

local function makeIdempotencyKey(prefix, src, clientKey)
    if type(clientKey) == 'string' and #clientKey >= 8 and #clientKey <= 64 then
        local clean = clientKey:gsub('[^%w%-%_:]', '')
        if #clean >= 8 then
            return prefix .. ':' .. clean
        end
    end
    txSeq = txSeq + 1
    return ('%s:%d:%d:%d'):format(prefix, src, os.time(), txSeq)
end

local function beginJournal(idempKey, kind, citizenid, amount, payload)
    local inserted = MySQL.update.await(
        'INSERT IGNORE INTO `srp_commerce_tx_journal` (`idempotency_key`, `tx_kind`, `citizenid`, `amount`, `status`, `payload_json`) VALUES (?, ?, ?, ?, ?, ?)',
        { idempKey, kind, citizenid, amount, 'pending', json.encode(payload or {}) }
    )
    return (tonumber(inserted) or 0) == 1
end

local function finishJournal(idempKey, status, note)
    MySQL.update.await(
        'UPDATE `srp_commerce_tx_journal` SET `status` = ?, `note` = ? WHERE `idempotency_key` = ?',
        { status, note and tostring(note):sub(1, 200) or nil, idempKey }
    )
end

local function recordLedger(businessId, entryType, amount, actorCid, note)
    MySQL.insert.await(
        'INSERT INTO `srp_commerce_ledger` (`business_id`, `entry_type`, `amount`, `actor_cid`, `note`) VALUES (?, ?, ?, ?, ?)',
        { businessId, entryType, math.floor(amount), actorCid, tostring(note or ''):sub(1, 160) }
    )
end

local function getMemberRoleRank(businessId, player, src)
    if exports.srp_security:AssertAdmin(src, 'admin') then
        return 3, 'admin'
    end
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return 0, nil end
    local biz = MySQL.single.await('SELECT `owner_cid`, `job_name` FROM `srp_commerce_businesses` WHERE `business_id` = ?', { businessId })
    if not biz then return 0, nil end
    if biz.owner_cid == cid then
        return 3, 'owner'
    end
    local emp = MySQL.single.await('SELECT `role` FROM `srp_commerce_employees` WHERE `business_id` = ? AND `citizenid` = ?', { businessId, cid })
    if emp and SRPCommerceConfig.validRoles[emp.role] then
        return SRPCommerceConfig.validRoles[emp.role], emp.role
    end
    local pJob = player.PlayerData.job and player.PlayerData.job.name
    if pJob and biz.job_name and pJob == biz.job_name then
        return 1, 'staff'
    end
    return 0, nil
end

local function seedDefaults()
    for itemName, _ in pairs(SRPCommerceConfig.rawItems) do
        MySQL.query.await(
            'INSERT IGNORE INTO `srp_commerce_stock` (`owner_id`, `item_name`, `quantity`, `unit_price`) VALUES (?, ?, ?, ?)',
            { SRPCommerceConfig.distributorId, itemName, 6, 0 }
        )
    end
    for bizId, def in pairs(SRPCommerceConfig.businesses) do
        MySQL.query.await(
            'INSERT IGNORE INTO `srp_commerce_businesses` (`business_id`, `label`, `job_name`, `owner_cid`, `owner_name`, `balance`) VALUES (?, ?, ?, NULL, NULL, ?)',
            { bizId, def.label, def.job, def.startingBalance or 2000 }
        )
        for itemName, _ in pairs(SRPCommerceConfig.rawItems) do
            MySQL.query.await(
                'INSERT IGNORE INTO `srp_commerce_stock` (`owner_id`, `item_name`, `quantity`, `unit_price`) VALUES (?, ?, ?, ?)',
                { bizId, itemName, 0, 0 }
            )
        end
    end
    for itemName, rdef in pairs(SRPCommerceConfig.recipes) do
        MySQL.query.await(
            'INSERT IGNORE INTO `srp_commerce_stock` (`owner_id`, `item_name`, `quantity`, `unit_price`) VALUES (?, ?, ?, ?)',
            { rdef.business, itemName, 0, rdef.defaultPrice }
        )
    end
end

MySQL.ready(function()
    local ok, err = pcall(function()
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_commerce_businesses` (
                `business_id` VARCHAR(32) NOT NULL,
                `label` VARCHAR(64) NOT NULL,
                `job_name` VARCHAR(32) NOT NULL,
                `owner_cid` VARCHAR(50) NULL,
                `owner_name` VARCHAR(80) NULL,
                `balance` INT NOT NULL DEFAULT 0,
                `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (`business_id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_commerce_employees` (
                `business_id` VARCHAR(32) NOT NULL,
                `citizenid` VARCHAR(50) NOT NULL,
                `employee_name` VARCHAR(80) NOT NULL,
                `role` VARCHAR(16) NOT NULL DEFAULT 'staff',
                `wage` INT UNSIGNED NOT NULL DEFAULT 0,
                `hired_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (`business_id`, `citizenid`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_commerce_stock` (
                `owner_id` VARCHAR(32) NOT NULL,
                `item_name` VARCHAR(48) NOT NULL,
                `quantity` INT UNSIGNED NOT NULL DEFAULT 0,
                `unit_price` INT UNSIGNED NOT NULL DEFAULT 0,
                `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (`owner_id`, `item_name`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_commerce_freight` (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `business_id` VARCHAR(32) NOT NULL,
                `item_name` VARCHAR(48) NOT NULL,
                `quantity` INT UNSIGNED NOT NULL,
                `delivery_fee` INT UNSIGNED NOT NULL,
                `status` VARCHAR(16) NOT NULL DEFAULT 'open',
                `requires_cert` TINYINT(1) NOT NULL DEFAULT 0,
                `created_by_cid` VARCHAR(50) NOT NULL,
                `driver_cid` VARCHAR(50) NULL,
                `driver_name` VARCHAR(80) NULL,
                `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                `completed_at` TIMESTAMP NULL,
                PRIMARY KEY (`id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_freight_status` ON `srp_commerce_freight` (`status`, `id`)')
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_commerce_ledger` (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `business_id` VARCHAR(32) NOT NULL,
                `entry_type` VARCHAR(24) NOT NULL,
                `amount` INT NOT NULL,
                `actor_cid` VARCHAR(50) NOT NULL,
                `note` VARCHAR(160) NOT NULL,
                `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (`id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_ledger_biz` ON `srp_commerce_ledger` (`business_id`, `id`)')
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_commerce_tx_journal` (
                `idempotency_key` VARCHAR(96) NOT NULL,
                `tx_kind` VARCHAR(32) NOT NULL,
                `citizenid` VARCHAR(50) NOT NULL,
                `amount` INT NOT NULL DEFAULT 0,
                `status` VARCHAR(16) NOT NULL DEFAULT 'pending',
                `payload_json` TEXT NULL,
                `note` VARCHAR(200) NULL,
                `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (`idempotency_key`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_commerce_drivers` (
                `citizenid` VARCHAR(50) NOT NULL,
                `completed_runs` INT UNSIGNED NOT NULL DEFAULT 0,
                `reputation` INT UNSIGNED NOT NULL DEFAULT 0,
                `total_earned` INT UNSIGNED NOT NULL DEFAULT 0,
                `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (`citizenid`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        seedDefaults()
    end)
    if ok then
        print('[srp_commerce] Ready (feature-flagged OFF by default via commerceSupplyChainEnabled).')
    else
        print('[srp_commerce] WARNING: Schema init failed: ' .. tostring(err))
    end
end)

-- Read overview of distributor, businesses, and stock levels
lib.callback.register('srp_commerce:getOverview', function(source)
    if not isEnabled() then
        return { enabled = false, message = 'Player supply-chain commerce is currently disabled.' }
    end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid or nil
    local bizRows = MySQL.query.await('SELECT `business_id`, `label`, `job_name`, `owner_cid`, `owner_name`, `balance` FROM `srp_commerce_businesses` ORDER BY `business_id` ASC') or {}
    local stockRows = MySQL.query.await('SELECT `owner_id`, `item_name`, `quantity`, `unit_price` FROM `srp_commerce_stock`') or {}
    local stockMap = {}
    for i = 1, #stockRows do
        local s = stockRows[i]
        stockMap[s.owner_id] = stockMap[s.owner_id] or {}
        stockMap[s.owner_id][s.item_name] = { quantity = tonumber(s.quantity) or 0, unitPrice = tonumber(s.unit_price) or 0 }
    end
    local businesses = {}
    for i = 1, #bizRows do
        local b = bizRows[i]
        local def = SRPCommerceConfig.businesses[b.business_id]
        local rank, role = getMemberRoleRank(b.business_id, player, source)
        local bStock = stockMap[b.business_id] or {}
        local shortages = {}
        for rawItem, rinfo in pairs(SRPCommerceConfig.rawItems) do
            local qty = bStock[rawItem] and bStock[rawItem].quantity or 0
            if qty < (def and def.lowStockThreshold or 6) then
                shortages[#shortages + 1] = { item = rawItem, label = rinfo.label, quantity = qty }
            end
        end
        businesses[#businesses + 1] = {
            id = b.business_id,
            label = b.label,
            job = b.job_name,
            ownerCid = b.owner_cid,
            ownerName = b.owner_name,
            claimPrice = def and def.claimPrice or 15000,
            balance = tonumber(b.balance) or 0,
            roleRank = rank,
            role = role,
            stock = bStock,
            shortages = shortages,
            coords = def and { x = def.coords.x, y = def.coords.y, z = def.coords.z } or nil,
        }
    end
    return {
        enabled = true,
        viewerCid = cid,
        activePlayers = countLoadedPlayers(),
        lowPopFallbackEligible = countLoadedPlayers() <= (SRPCommerceConfig.lowPopMaxPlayers or 4),
        distributorStock = stockMap[SRPCommerceConfig.distributorId] or {},
        businesses = businesses,
    }
end)

-- Stage 1: Farmer delivers harvested raw crops into the regional distributor pool
lib.callback.register('srp_commerce:supplyDistributor', function(source, rawItem, rawQty)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:action') then return { ok = false, message = 'Slow down a moment.' } end
    local okI, itemName = exports.srp_security:AssertString(rawItem, 2, 48)
    local def = okI and SRPCommerceConfig.rawItems[itemName] or nil
    if not def then return { ok = false, message = 'Item is not accepted by the regional distributor.' } end
    local okQ, qty = exports.srp_security:AssertPositiveInt(tonumber(rawQty), SRPCommerceConfig.maxOrderQty or 40)
    if not okQ then return { ok = false, message = 'Enter a valid quantity (1–40).' } end
    if not exports.srp_security:AssertNearCoords(source, SRPCommerceConfig.distributor.coords, SRPCommerceConfig.interactRadius) then
        return { ok = false, message = 'Move closer to the Grapeseed Regional Food Distributor.' }
    end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    local lockKey = 'supply:' .. cid
    if not acquireLock(lockKey) then return { ok = false, message = 'Supply transaction in progress.' } end

    local owned = exports.ox_inventory:Search(source, 'count', itemName) or 0
    if owned < qty then
        releaseLock(lockKey)
        return { ok = false, message = ('You only have %dx %s.'):format(owned, def.label) }
    end
    if not exports.ox_inventory:RemoveItem(source, itemName, qty) then
        releaseLock(lockKey)
        return { ok = false, message = 'Could not remove crops from inventory.' }
    end

    local jobMult, isCoop = exports.srp_groups:GetEffectiveJobMultiplier(source)
    local payout = math.max(1, math.floor((qty * def.farmBuyPrice * jobMult) + 0.5))
    local paid = player.Functions.AddMoney('bank', payout, 'srp-commerce-supply-' .. itemName)
    if paid == false then
        exports.ox_inventory:AddItem(source, itemName, qty)
        releaseLock(lockKey)
        return { ok = false, message = 'Bank payout failed; items were returned.' }
    end

    MySQL.query.await(
        'INSERT INTO `srp_commerce_stock` (`owner_id`, `item_name`, `quantity`, `unit_price`) VALUES (?, ?, ?, 0) ON DUPLICATE KEY UPDATE `quantity` = `quantity` + VALUES(`quantity`)',
        { SRPCommerceConfig.distributorId, itemName, qty }
    )
    releaseLock(lockKey)
    logTelemetry('faucet', 'commerce_supply_' .. itemName, payout, cid, isCoop)
    return {
        ok = true,
        payout = payout,
        quantity = qty,
        message = ('Supplied %dx %s to distributor for $%d bank.'):format(qty, def.label, payout),
    }
end)

-- Bounded NPC fallback replenishment strictly at low population when player supply runs low
lib.callback.register('srp_commerce:restockFallback', function(source, rawItem)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:action') then return { ok = false, message = 'Slow down a moment.' } end
    local okI, itemName = exports.srp_security:AssertString(rawItem, 2, 48)
    local def = okI and SRPCommerceConfig.rawItems[itemName] or nil
    if not def then return { ok = false, message = 'Unknown commodity.' } end
    local online = countLoadedPlayers()
    if online > (SRPCommerceConfig.lowPopMaxPlayers or 4) and not exports.srp_security:AssertAdmin(source, 'admin') then
        return { ok = false, message = ('Fallback stock is disabled above %d online players — source from local farmers.'):format(SRPCommerceConfig.lowPopMaxPlayers or 4) }
    end
    local now = os.time()
    local cd = SRPCommerceConfig.fallbackCooldownSec or 300
    if (now - lastFallbackUnix) < cd then
        return { ok = false, message = ('Fallback shipment on cooldown (%ds remaining).'):format(cd - (now - lastFallbackUnix)) }
    end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    local row = MySQL.single.await(
        'SELECT `quantity` FROM `srp_commerce_stock` WHERE `owner_id` = ? AND `item_name` = ?',
        { SRPCommerceConfig.distributorId, itemName }
    )
    local current = row and tonumber(row.quantity) or 0
    local cap = SRPCommerceConfig.fallbackTargetQty or 15
    if current >= cap then
        return { ok = false, message = ('Distributor already holds %d/%d %s.'):format(current, cap, def.label) }
    end
    local delta = cap - current
    local surcharge = math.max(1, math.floor((delta * def.wholesalePrice * (SRPCommerceConfig.fallbackSurchargeMult or 1.35)) + 0.5))
    if not player.Functions.RemoveMoney('bank', surcharge, 'srp-commerce-fallback-' .. itemName) then
        return { ok = false, message = ('Need $%d bank for emergency NPC import of %dx %s.'):format(surcharge, delta, def.label) }
    end
    lastFallbackUnix = now
    MySQL.query.await(
        'INSERT INTO `srp_commerce_stock` (`owner_id`, `item_name`, `quantity`, `unit_price`) VALUES (?, ?, ?, 0) ON DUPLICATE KEY UPDATE `quantity` = `quantity` + VALUES(`quantity`)',
        { SRPCommerceConfig.distributorId, itemName, delta }
    )
    logTelemetry('sink', 'commerce_fallback_' .. itemName, surcharge, cid, false)
    return {
        ok = true,
        added = delta,
        cost = surcharge,
        message = ('Imported %dx fallback %s to distributor for $%d bank.'):format(delta, def.label, surcharge),
    }
end)

-- Claim ownership of an unowned co-op business
lib.callback.register('srp_commerce:claimBusiness', function(source, rawBizId)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:action') then return { ok = false, message = 'Slow down a moment.' } end
    local okB, bizId = exports.srp_security:AssertString(rawBizId, 2, 32)
    local def = okB and SRPCommerceConfig.businesses[bizId] or nil
    if not def then return { ok = false, message = 'Unknown business.' } end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    local lockKey = 'claim:' .. bizId
    if not acquireLock(lockKey) then return { ok = false, message = 'Claim in progress.' } end
    local row = MySQL.single.await('SELECT `owner_cid` FROM `srp_commerce_businesses` WHERE `business_id` = ?', { bizId })
    if not row or (row.owner_cid ~= nil and row.owner_cid ~= '') then
        releaseLock(lockKey)
        return { ok = false, message = 'This business is already owned.' }
    end
    local price = def.claimPrice or 15000
    if not player.Functions.RemoveMoney('bank', price, 'srp-commerce-claim-' .. bizId) then
        releaseLock(lockKey)
        return { ok = false, message = ('Need $%d bank to register ownership of %s.'):format(price, def.label) }
    end
    local ownerName = getCharName(player, source)
    local updated = MySQL.update.await(
        'UPDATE `srp_commerce_businesses` SET `owner_cid` = ?, `owner_name` = ? WHERE `business_id` = ? AND `owner_cid` IS NULL',
        { cid, ownerName, bizId }
    )
    if (tonumber(updated) or 0) ~= 1 then
        player.Functions.AddMoney('bank', price, 'srp-commerce-claim-refund')
        releaseLock(lockKey)
        return { ok = false, message = 'Business was already claimed (refunded).' }
    end
    MySQL.query.await(
        'INSERT INTO `srp_commerce_employees` (`business_id`, `citizenid`, `employee_name`, `role`, `wage`) VALUES (?, ?, ?, ?, 0) ON DUPLICATE KEY UPDATE `role` = VALUES(`role`)',
        { bizId, cid, ownerName, 'owner' }
    )
    releaseLock(lockKey)
    logTelemetry('sink', 'commerce_claim_' .. bizId, price, cid, false)
    return { ok = true, message = ('You now own %s!'):format(def.label) }
end)

-- Hire, update role, or remove an employee (owner/manager only)
lib.callback.register('srp_commerce:setEmployee', function(source, rawBizId, rawTargetCid, rawRole, rawWage)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:action') then return { ok = false, message = 'Slow down a moment.' } end
    local okB, bizId = exports.srp_security:AssertString(rawBizId, 2, 32)
    if not okB or not SRPCommerceConfig.businesses[bizId] then return { ok = false, message = 'Unknown business.' } end
    local okC, targetCid = exports.srp_security:AssertString(rawTargetCid, 3, 50)
    if not okC then return { ok = false, message = 'Invalid citizen ID.' } end
    local player = exports.qbx_core:GetPlayer(source)
    local rank = getMemberRoleRank(bizId, player, source)
    if rank < 2 then
        exports.srp_security:RecordViolation(source, 'commerce_forged_permission', { bizId = bizId, action = 'setEmployee' }, 'high')
        return { ok = false, message = 'Owner or manager permission required.' }
    end
    if rawRole == 'fire' or rawRole == 'remove' then
        MySQL.update.await('DELETE FROM `srp_commerce_employees` WHERE `business_id` = ? AND `citizenid` = ? AND `role` <> ?', { bizId, targetCid, 'owner' })
        return { ok = true, message = ('Removed employee %s.'):format(targetCid) }
    end
    if rawRole ~= 'manager' and rawRole ~= 'staff' then
        return { ok = false, message = 'Role must be manager, staff, or remove.' }
    end
    local wage = math.max(0, math.min(SRPCommerceConfig.maxWagePayout or 5000, math.floor(tonumber(rawWage) or 0)))
    local target = exports.qbx_core:GetPlayerByCitizenId(targetCid)
    local tName = target and getCharName(target, 0) or targetCid
    MySQL.query.await(
        'INSERT INTO `srp_commerce_employees` (`business_id`, `citizenid`, `employee_name`, `role`, `wage`) VALUES (?, ?, ?, ?, ?) ON DUPLICATE KEY UPDATE `role` = VALUES(`role`), `wage` = VALUES(`wage`)',
        { bizId, targetCid, tName, rawRole, wage }
    )
    return { ok = true, message = ('Set %s as %s (suggested wage $%d).'):format(tName, rawRole, wage) }
end)

-- Pay an online employee from business balance
lib.callback.register('srp_commerce:payWage', function(source, rawBizId, rawTargetCid, rawAmount)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:action') then return { ok = false, message = 'Slow down a moment.' } end
    local okB, bizId = exports.srp_security:AssertString(rawBizId, 2, 32)
    if not okB or not SRPCommerceConfig.businesses[bizId] then return { ok = false, message = 'Unknown business.' } end
    local okC, targetCid = exports.srp_security:AssertString(rawTargetCid, 3, 50)
    local okA, amount = exports.srp_security:AssertPositiveInt(tonumber(rawAmount), SRPCommerceConfig.maxWagePayout or 5000)
    if not okC or not okA then return { ok = false, message = 'Invalid employee ID or wage amount.' } end
    local player = exports.qbx_core:GetPlayer(source)
    local actorCid = player and player.PlayerData and player.PlayerData.citizenid
    if getMemberRoleRank(bizId, player, source) < 2 then
        return { ok = false, message = 'Owner or manager permission required.' }
    end
    local target = exports.qbx_core:GetPlayerByCitizenId(targetCid)
    if not target or not target.PlayerData then
        return { ok = false, message = 'Employee must be online to receive direct wage transfer.' }
    end
    local debited = MySQL.update.await(
        'UPDATE `srp_commerce_businesses` SET `balance` = `balance` - ? WHERE `business_id` = ? AND `balance` >= ?',
        { amount, bizId, amount }
    )
    if (tonumber(debited) or 0) ~= 1 then
        return { ok = false, message = 'Insufficient business balance.' }
    end
    if target.Functions.AddMoney('bank', amount, 'srp-commerce-wage-' .. bizId) == false then
        MySQL.update.await('UPDATE `srp_commerce_businesses` SET `balance` = `balance` + ? WHERE `business_id` = ?', { amount, bizId })
        return { ok = false, message = 'Wage deposit failed; business balance restored.' }
    end
    recordLedger(bizId, 'wage', -amount, actorCid or 'system', 'Wage paid to ' .. targetCid)
    return { ok = true, message = ('Paid $%d wage to %s.'):format(amount, targetCid) }
end)

-- Stage 2: Business places wholesale purchase order, reserving distributor stock and posting a freight contract
lib.callback.register('srp_commerce:createWholesaleOrder', function(source, rawBizId, rawItem, rawQty)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:freight') then return { ok = false, message = 'Slow down a moment.' } end
    local okB, bizId = exports.srp_security:AssertString(rawBizId, 2, 32)
    local bdef = okB and SRPCommerceConfig.businesses[bizId] or nil
    if not bdef then return { ok = false, message = 'Unknown business.' } end
    local okI, itemName = exports.srp_security:AssertString(rawItem, 2, 48)
    local rdef = okI and SRPCommerceConfig.rawItems[itemName] or nil
    if not rdef then return { ok = false, message = 'Unknown wholesale commodity.' } end
    local okQ, qty = exports.srp_security:AssertPositiveInt(tonumber(rawQty), SRPCommerceConfig.maxOrderQty or 40)
    if not okQ then return { ok = false, message = 'Order quantity must be 1–40.' } end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid or getMemberRoleRank(bizId, player, source) < 2 then
        return { ok = false, message = 'Owner or manager permission required to place wholesale orders.' }
    end

    local wholesaleCost = qty * rdef.wholesalePrice
    local deliveryFee = (SRPCommerceConfig.freightDepot.baseDeliveryFee or 320) + (qty * (SRPCommerceConfig.freightDepot.perUnitDeliveryFee or 22))
    local lockKey = 'order:' .. bizId .. ':' .. itemName
    if not acquireLock(lockKey) then return { ok = false, message = 'Order already processing.' } end

    local reserved = MySQL.update.await(
        'UPDATE `srp_commerce_stock` SET `quantity` = `quantity` - ? WHERE `owner_id` = ? AND `item_name` = ? AND `quantity` >= ?',
        { qty, SRPCommerceConfig.distributorId, itemName, qty }
    )
    if (tonumber(reserved) or 0) ~= 1 then
        releaseLock(lockKey)
        return { ok = false, message = ('Insufficient distributor stock for %dx %s. Ask farmers to supply or use low-pop fallback.'):format(qty, rdef.label) }
    end

    local paidBiz = MySQL.update.await(
        'UPDATE `srp_commerce_businesses` SET `balance` = `balance` - ? WHERE `business_id` = ? AND `balance` >= ?',
        { wholesaleCost, bizId, wholesaleCost }
    )
    if (tonumber(paidBiz) or 0) ~= 1 then
        MySQL.update.await(
            'UPDATE `srp_commerce_stock` SET `quantity` = `quantity` + ? WHERE `owner_id` = ? AND `item_name` = ?',
            { qty, SRPCommerceConfig.distributorId, itemName }
        )
        releaseLock(lockKey)
        return { ok = false, message = ('Insufficient business balance (need $%d wholesale).'):format(wholesaleCost) }
    end

    local needsCert = qty > (SRPCommerceConfig.freightDepot.certFeeTierThreshold or 20) and 1 or 0
    local contractId = MySQL.insert.await(
        'INSERT INTO `srp_commerce_freight` (`business_id`, `item_name`, `quantity`, `delivery_fee`, `status`, `requires_cert`, `created_by_cid`) VALUES (?, ?, ?, ?, ?, ?, ?)',
        { bizId, itemName, qty, deliveryFee, 'open', needsCert, cid }
    )
    recordLedger(bizId, 'wholesale', -wholesaleCost, cid, ('Ordered %dx %s (freight #%s)'):format(qty, rdef.label, tostring(contractId)))
    releaseLock(lockKey)
    logTelemetry('sink', 'commerce_wholesale_' .. itemName, wholesaleCost, cid, false)
    return {
        ok = true,
        contractId = contractId,
        wholesaleCost = wholesaleCost,
        deliveryFee = deliveryFee,
        message = ('Posted freight #%d: %dx %s -> %s (wholesale $%d paid; driver fee $%d).'):format(contractId, qty, rdef.label, bdef.label, wholesaleCost, deliveryFee),
    }
end)

-- Stage 3: Freight Exchange (/freight) linking driver haul contracts directly to wholesale inventory
lib.callback.register('srp_commerce:getFreightBoard', function(source)
    if not isEnabled() then return { enabled = false, message = 'Freight exchange is currently disabled.' } end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid or nil
    local rows = MySQL.query.await(
        'SELECT `id`, `business_id`, `item_name`, `quantity`, `delivery_fee`, `status`, `requires_cert`, `driver_cid`, `driver_name` FROM `srp_commerce_freight` WHERE `status` IN (?, ?) ORDER BY `id` ASC LIMIT 30',
        { 'open', 'accepted' }
    ) or {}
    local driverRow = cid and MySQL.single.await('SELECT `completed_runs`, `reputation`, `total_earned` FROM `srp_commerce_drivers` WHERE `citizenid` = ?', { cid }) or nil
    local runs = driverRow and tonumber(driverRow.completed_runs) or 0
    local tier = resolveDriverTier(runs)
    local certified = hasFreightCert(source)
    local list = {}
    for i = 1, #rows do
        local r = rows[i]
        local bdef = SRPCommerceConfig.businesses[r.business_id]
        local rdef = SRPCommerceConfig.rawItems[r.item_name]
        list[#list + 1] = {
            id = tonumber(r.id),
            businessId = r.business_id,
            businessLabel = bdef and bdef.label or r.business_id,
            itemName = r.item_name,
            itemLabel = rdef and rdef.label or r.item_name,
            quantity = tonumber(r.quantity) or 0,
            deliveryFee = tonumber(r.delivery_fee) or 0,
            status = r.status,
            requiresCert = tonumber(r.requires_cert) == 1,
            driverCid = r.driver_cid,
            driverName = r.driver_name,
            destCoords = bdef and { x = bdef.coords.x, y = bdef.coords.y, z = bdef.coords.z } or nil,
        }
    end
    return {
        enabled = true,
        viewerCid = cid,
        certified = certified,
        driver = { runs = runs, reputation = driverRow and tonumber(driverRow.reputation) or 0, totalEarned = driverRow and tonumber(driverRow.total_earned) or 0, tierLabel = tier.label, tierMult = tier.repBonusMult },
        contracts = list,
    }
end)

lib.callback.register('srp_commerce:acceptContract', function(source, rawContractId)
    if not isEnabled() then return { ok = false, message = 'Freight exchange is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:freight') then return { ok = false, message = 'Slow down a moment.' } end
    local okId, contractId = exports.srp_security:AssertPositiveInt(tonumber(rawContractId))
    if not okId then return { ok = false, message = 'Invalid contract ID.' } end
    local nearDepot = exports.srp_security:AssertNearCoords(source, SRPCommerceConfig.freightDepot.coords, SRPCommerceConfig.interactRadius + 8.0)
        or exports.srp_security:AssertNearCoords(source, SRPCommerceConfig.distributor.coords, SRPCommerceConfig.interactRadius + 8.0)
    if not nearDepot then
        return { ok = false, message = 'Pick up freight at the Port Freight Exchange or Regional Distributor.' }
    end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    local row = MySQL.single.await('SELECT `id`, `business_id`, `status`, `requires_cert` FROM `srp_commerce_freight` WHERE `id` = ?', { contractId })
    if not row or row.status ~= 'open' then
        return { ok = false, message = 'Contract is no longer available.' }
    end
    if tonumber(row.requires_cert) == 1 then
        local hasCert, certSystemReady = hasFreightCert(source)
        if certSystemReady and not hasCert then
            return { ok = false, message = 'Heavy freight (>20 units) requires the Commercial Freight certification (/certs).' }
        end
    end

    local dName = getCharName(player, source)
    local updated = MySQL.update.await(
        'UPDATE `srp_commerce_freight` SET `status` = ?, `driver_cid` = ?, `driver_name` = ? WHERE `id` = ? AND `status` = ?',
        { 'accepted', cid, dName, contractId, 'open' }
    )
    if (tonumber(updated) or 0) ~= 1 then
        return { ok = false, message = 'Another driver already accepted that contract.' }
    end
    local bdef = SRPCommerceConfig.businesses[row.business_id]
    return {
        ok = true,
        businessId = row.business_id,
        destCoords = bdef and { x = bdef.coords.x, y = bdef.coords.y, z = bdef.coords.z } or nil,
        message = ('Accepted freight #%d — deliver to %s!'):format(contractId, bdef and bdef.label or row.business_id),
    }
end)

lib.callback.register('srp_commerce:completeContract', function(source, rawContractId)
    if not isEnabled() then return { ok = false, message = 'Freight exchange is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:freight') then return { ok = false, message = 'Slow down a moment.' } end
    local okId, contractId = exports.srp_security:AssertPositiveInt(tonumber(rawContractId))
    if not okId then return { ok = false, message = 'Invalid contract ID.' } end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    local lockKey = 'freight:' .. tostring(contractId)
    if not acquireLock(lockKey) then return { ok = false, message = 'Delivery completion in progress.' } end

    local row = MySQL.single.await(
        'SELECT `id`, `business_id`, `item_name`, `quantity`, `delivery_fee`, `status`, `driver_cid` FROM `srp_commerce_freight` WHERE `id` = ?',
        { contractId }
    )
    if not row or row.status ~= 'accepted' or row.driver_cid ~= cid then
        releaseLock(lockKey)
        return { ok = false, message = 'You do not have this freight contract active.' }
    end
    local bdef = SRPCommerceConfig.businesses[row.business_id]
    if not bdef or not exports.srp_security:AssertNearCoords(source, bdef.coords, SRPCommerceConfig.interactRadius + 8.0) then
        releaseLock(lockKey)
        return { ok = false, message = ('Deliver closer to %s to sign off the manifest.'):format(bdef and bdef.label or row.business_id) }
    end

    local updated = MySQL.update.await(
        'UPDATE `srp_commerce_freight` SET `status` = ?, `completed_at` = CURRENT_TIMESTAMP WHERE `id` = ? AND `status` = ? AND `driver_cid` = ?',
        { 'completed', contractId, 'accepted', cid }
    )
    if (tonumber(updated) or 0) ~= 1 then
        releaseLock(lockKey)
        return { ok = false, message = 'Contract already completed.' }
    end

    local qty = tonumber(row.quantity) or 0
    local driverRow = MySQL.single.await('SELECT `completed_runs` FROM `srp_commerce_drivers` WHERE `citizenid` = ?', { cid })
    local tier = resolveDriverTier(driverRow and driverRow.completed_runs or 0)
    local jobMult, isCoop = exports.srp_groups:GetEffectiveJobMultiplier(source)
    local hasCert = hasFreightCert(source)
    local certMult = hasCert and (SRPCommerceConfig.freightDepot.certifiedBonusMult or 1.15) or 1.0
    local payout = math.max(1, math.floor(((tonumber(row.delivery_fee) or 320) * jobMult * tier.repBonusMult * certMult) + 0.5))

    local paid = player.Functions.AddMoney('bank', payout, 'srp-commerce-freight-' .. contractId)
    if paid == false then
        MySQL.update.await('UPDATE `srp_commerce_freight` SET `status` = ?, `completed_at` = NULL WHERE `id` = ?', { 'accepted', contractId })
        releaseLock(lockKey)
        return { ok = false, message = 'Bank payout failed; contract kept active.' }
    end

    MySQL.query.await(
        'INSERT INTO `srp_commerce_stock` (`owner_id`, `item_name`, `quantity`, `unit_price`) VALUES (?, ?, ?, 0) ON DUPLICATE KEY UPDATE `quantity` = `quantity` + VALUES(`quantity`)',
        { row.business_id, row.item_name, qty }
    )
    MySQL.query.await(
        'INSERT INTO `srp_commerce_drivers` (`citizenid`, `completed_runs`, `reputation`, `total_earned`) VALUES (?, 1, ?, ?) ON DUPLICATE KEY UPDATE `completed_runs` = `completed_runs` + 1, `reputation` = `reputation` + VALUES(`reputation`), `total_earned` = `total_earned` + VALUES(`total_earned`)',
        { cid, math.max(10, qty), payout }
    )
    releaseLock(lockKey)
    logTelemetry('faucet', 'commerce_freight_delivery', payout, cid, isCoop)
    if GetResourceState('srp_civic_rep') == 'started' then
        pcall(function() exports.srp_civic_rep:RecordPositiveAction(source, 'freight_delivery', 10) end)
    end
    return {
        ok = true,
        payout = payout,
        isCoop = isCoop,
        tier = tier.label,
        message = ('Delivered %dx %s to %s! Earned $%d bank%s.'):format(qty, row.item_name, bdef.label, payout, isCoop and ' (incl. convoy bonus)' or ''),
    }
end)

lib.callback.register('srp_commerce:cancelContract', function(source, rawContractId)
    if not isEnabled() then return { ok = false, message = 'Freight exchange is currently disabled.' } end
    local okId, contractId = exports.srp_security:AssertPositiveInt(tonumber(rawContractId))
    if not okId then return { ok = false, message = 'Invalid contract ID.' } end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end
    local updated = MySQL.update.await(
        'UPDATE `srp_commerce_freight` SET `status` = ?, `driver_cid` = NULL, `driver_name` = NULL WHERE `id` = ? AND `status` = ? AND `driver_cid` = ?',
        { 'open', contractId, 'accepted', cid }
    )
    if (tonumber(updated) or 0) ~= 1 then
        return { ok = false, message = 'Cannot release this contract.' }
    end
    return { ok = true, message = ('Released freight #%d back to the open board.'):format(contractId) }
end)

-- Stage 4: Set retail storefront price within server-clamped min/max limits
lib.callback.register('srp_commerce:setItemPrice', function(source, rawBizId, rawItem, rawPrice)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:action') then return { ok = false, message = 'Slow down a moment.' } end
    local okB, bizId = exports.srp_security:AssertString(rawBizId, 2, 32)
    local okI, itemName = exports.srp_security:AssertString(rawItem, 2, 48)
    local recipe = okI and SRPCommerceConfig.recipes[itemName] or nil
    if not okB or not recipe or recipe.business ~= bizId then
        return { ok = false, message = 'Invalid item for this business.' }
    end
    local player = exports.qbx_core:GetPlayer(source)
    if getMemberRoleRank(bizId, player, source) < 2 then
        return { ok = false, message = 'Owner or manager permission required.' }
    end
    local okP, reqPrice = exports.srp_security:AssertPositiveInt(math.floor(tonumber(rawPrice) or 0), recipe.maxPrice * 4)
    if not okP then return { ok = false, message = 'Enter a valid integer price.' } end
    if reqPrice < recipe.minPrice or reqPrice > recipe.maxPrice then
        return { ok = false, message = ('Price must stay between $%d and $%d.'):format(recipe.minPrice, recipe.maxPrice) }
    end
    MySQL.query.await(
        'INSERT INTO `srp_commerce_stock` (`owner_id`, `item_name`, `quantity`, `unit_price`) VALUES (?, ?, 0, ?) ON DUPLICATE KEY UPDATE `unit_price` = VALUES(`unit_price`)',
        { bizId, itemName, reqPrice }
    )
    return { ok = true, price = reqPrice, message = ('Updated %s price to $%d.'):format(recipe.label, reqPrice) }
end)

-- Stage 4b: Restaurant prepares finished retail products from delivered raw stock
lib.callback.register('srp_commerce:prepareProduct', function(source, rawBizId, rawItem, rawBatches)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:action') then return { ok = false, message = 'Slow down a moment.' } end
    local okB, bizId = exports.srp_security:AssertString(rawBizId, 2, 32)
    local bdef = okB and SRPCommerceConfig.businesses[bizId] or nil
    local okI, itemName = exports.srp_security:AssertString(rawItem, 2, 48)
    local recipe = okI and SRPCommerceConfig.recipes[itemName] or nil
    if not bdef or not recipe or recipe.business ~= bizId then
        return { ok = false, message = 'Invalid recipe for this business.' }
    end
    local okN, batches = exports.srp_security:AssertPositiveInt(tonumber(rawBatches) or 1, SRPCommerceConfig.maxBatchPrep or 10)
    if not okN then return { ok = false, message = 'Batch count must be 1–10.' } end
    if not exports.srp_security:AssertNearCoords(source, bdef.coords, SRPCommerceConfig.interactRadius) then
        return { ok = false, message = ('Stand inside %s to prepare stock.'):format(bdef.label) }
    end
    local player = exports.qbx_core:GetPlayer(source)
    if getMemberRoleRank(bizId, player, source) < 1 then
        return { ok = false, message = 'You must be an employee of this business to prepare stock.' }
    end

    local lockKey = 'prep:' .. bizId
    if not acquireLock(lockKey) then return { ok = false, message = 'Kitchen prep busy, retry shortly.' } end

    local deducted = {}
    for i = 1, #recipe.inputs do
        local inp = recipe.inputs[i]
        local need = inp.qty * batches
        local okSub = MySQL.update.await(
            'UPDATE `srp_commerce_stock` SET `quantity` = `quantity` - ? WHERE `owner_id` = ? AND `item_name` = ? AND `quantity` >= ?',
            { need, bizId, inp.item, need }
        )
        if (tonumber(okSub) or 0) ~= 1 then
            for j = 1, #deducted do
                MySQL.update.await(
                    'UPDATE `srp_commerce_stock` SET `quantity` = `quantity` + ? WHERE `owner_id` = ? AND `item_name` = ?',
                    { deducted[j].qty, bizId, deducted[j].item }
                )
            end
            releaseLock(lockKey)
            return { ok = false, message = ('Not enough %s in business storage (need %d). Order wholesale freight!'):format(inp.item, need) }
        end
        deducted[#deducted + 1] = { item = inp.item, qty = need }
    end

    local produced = batches * (recipe.outputQty or 1)
    MySQL.query.await(
        'INSERT INTO `srp_commerce_stock` (`owner_id`, `item_name`, `quantity`, `unit_price`) VALUES (?, ?, ?, ?) ON DUPLICATE KEY UPDATE `quantity` = `quantity` + VALUES(`quantity`)',
        { bizId, itemName, produced, recipe.defaultPrice }
    )
    releaseLock(lockKey)
    if GetResourceState('srp_skills') == 'started' then
        pcall(function() exports.srp_skills:AddXP(source, 'crafting', batches * 12) end)
    end
    return {
        ok = true,
        produced = produced,
        message = ('Prepared %dx %s and stocked the storefront.'):format(produced, recipe.label),
    }
end)

-- Stage 5: Customer purchases prepared item with durable tx journal & reverse-order compensation
lib.callback.register('srp_commerce:buyFromStorefront', function(source, rawBizId, rawItem, rawQty, clientIdempKey)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:action') then return { ok = false, message = 'Slow down a moment.' } end
    local okB, bizId = exports.srp_security:AssertString(rawBizId, 2, 32)
    local bdef = okB and SRPCommerceConfig.businesses[bizId] or nil
    local okI, itemName = exports.srp_security:AssertString(rawItem, 2, 48)
    local recipe = okI and SRPCommerceConfig.recipes[itemName] or nil
    if not bdef or not recipe or recipe.business ~= bizId then
        return { ok = false, message = 'Item is not sold at this storefront.' }
    end
    local okQ, qty = exports.srp_security:AssertPositiveInt(tonumber(rawQty) or 1, SRPCommerceConfig.maxPurchaseQty or 10)
    if not okQ then return { ok = false, message = 'Quantity must be 1–10.' } end
    if not exports.srp_security:AssertNearCoords(source, bdef.coords, SRPCommerceConfig.interactRadius) then
        return { ok = false, message = ('Move closer to %s to purchase.'):format(bdef.label) }
    end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    local stockRow = MySQL.single.await(
        'SELECT `quantity`, `unit_price` FROM `srp_commerce_stock` WHERE `owner_id` = ? AND `item_name` = ?',
        { bizId, itemName }
    )
    local avail = stockRow and tonumber(stockRow.quantity) or 0
    if avail < qty then
        return { ok = false, message = ('Out of stock (%d available).'):format(avail) }
    end
    local unitPrice = stockRow and tonumber(stockRow.unit_price) or recipe.defaultPrice
    if unitPrice < recipe.minPrice or unitPrice > recipe.maxPrice then
        unitPrice = recipe.defaultPrice
    end
    local totalCost = unitPrice * qty

    if not exports.ox_inventory:CanCarryItem(source, itemName, qty) then
        return { ok = false, message = 'Your inventory is too full.' }
    end

    local idempKey = makeIdempotencyKey('buy', source, clientIdempKey)
    if not beginJournal(idempKey, 'storefront_buy', cid, totalCost, { bizId = bizId, item = itemName, qty = qty, unitPrice = unitPrice }) then
        return { ok = false, duplicate = true, message = 'Duplicate transaction rejected.' }
    end

    -- Step A: Atomically decrement storefront stock
    local dec = MySQL.update.await(
        'UPDATE `srp_commerce_stock` SET `quantity` = `quantity` - ? WHERE `owner_id` = ? AND `item_name` = ? AND `quantity` >= ?',
        { qty, bizId, itemName, qty }
    )
    if (tonumber(dec) or 0) ~= 1 then
        finishJournal(idempKey, 'compensated', 'insufficient_stock_race')
        return { ok = false, message = 'Stock sold out before checkout completed.' }
    end

    -- Step B: Debit customer (cash preferred, fallback bank)
    local payAccount = 'cash'
    local paid = player.Functions.RemoveMoney('cash', totalCost, 'srp-store-' .. bizId)
    if not paid then
        payAccount = 'bank'
        paid = player.Functions.RemoveMoney('bank', totalCost, 'srp-store-' .. bizId)
    end
    if not paid then
        MySQL.update.await(
            'UPDATE `srp_commerce_stock` SET `quantity` = `quantity` + ? WHERE `owner_id` = ? AND `item_name` = ?',
            { qty, bizId, itemName }
        )
        finishJournal(idempKey, 'compensated', 'insufficient_funds')
        return { ok = false, message = ('Need $%d (cash or bank).'):format(totalCost) }
    end

    -- Step C: Grant item via ox_inventory; compensate stock + money on failure
    local granted = exports.ox_inventory:AddItem(source, itemName, qty)
    if not granted then
        MySQL.update.await(
            'UPDATE `srp_commerce_stock` SET `quantity` = `quantity` + ? WHERE `owner_id` = ? AND `item_name` = ?',
            { qty, bizId, itemName }
        )
        local refunded = player.Functions.AddMoney(payAccount, totalCost, 'srp-store-refund-' .. bizId)
        if refunded == false then
            finishJournal(idempKey, 'needs_review', 'additem_failed_and_refund_failed')
            exports.srp_security:LogAudit({ severity = 'critical', category = 'commerce', rule = 'refund_failed', source = source, details = { idempKey = idempKey, totalCost = totalCost } })
            return { ok = false, message = 'Checkout failed; flagged for admin refund review.' }
        end
        finishJournal(idempKey, 'compensated', 'additem_failed_refunded')
        return { ok = false, compensated = true, message = 'Could not deliver item to inventory (payment refunded).' }
    end

    -- Step D: Credit business balance (player-to-business transfer — NOT logged as money faucet)
    MySQL.update.await(
        'UPDATE `srp_commerce_businesses` SET `balance` = `balance` + ? WHERE `business_id` = ?',
        { totalCost, bizId }
    )
    syncSocietyDeposit(bdef.job, totalCost, ('%dx %s'):format(qty, recipe.label), getCharName(player, source))
    recordLedger(bizId, 'income', totalCost, cid, ('Sold %dx %s @ $%d'):format(qty, recipe.label, unitPrice))
    finishJournal(idempKey, 'committed', 'ok')

    return {
        ok = true,
        idempotencyKey = idempKey,
        totalCost = totalCost,
        message = ('Bought %dx %s for $%d (%s).'):format(qty, recipe.label, totalCost, payAccount),
    }
end)

-- Profit & Loss summary for owners/managers
lib.callback.register('srp_commerce:getProfitLoss', function(source, rawBizId)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    local okB, bizId = exports.srp_security:AssertString(rawBizId, 2, 32)
    if not okB or not SRPCommerceConfig.businesses[bizId] then return { ok = false, message = 'Unknown business.' } end
    local player = exports.qbx_core:GetPlayer(source)
    if getMemberRoleRank(bizId, player, source) < 2 then
        return { ok = false, message = 'Owner or manager permission required.' }
    end
    local rows = MySQL.query.await(
        'SELECT `entry_type`, `amount`, `note`, `created_at` FROM `srp_commerce_ledger` WHERE `business_id` = ? ORDER BY `id` DESC LIMIT 25',
        { bizId }
    ) or {}
    local revenue, expenses, wages = 0, 0, 0
    for i = 1, #rows do
        local amt = tonumber(rows[i].amount) or 0
        if rows[i].entry_type == 'income' then
            revenue = revenue + amt
        elseif rows[i].entry_type == 'wage' then
            wages = wages + math.abs(amt)
        else
            expenses = expenses + math.abs(amt)
        end
    end
    return {
        ok = true,
        revenue = revenue,
        expenses = expenses,
        wages = wages,
        net = revenue - expenses - wages,
        entries = rows,
    }
end)

AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    inFlightLocks = {}
end)
