-- Server-authoritative civic reputation tracking and subtle, daily-capped Good Samaritan rebates.

local lastActionMs = {} -- [src] = GetGameTimer()

local function isEnabled()
    return exports.srp_config:GetFeatureFlag('civicReputation') == true
end

local function isOpportunitiesEnabled()
    if not isEnabled() then return false end
    local ok, val = pcall(function()
        return exports.srp_config and exports.srp_config:GetFeatureFlag(SRPCivicRepConfig.opportunitiesFlag or 'civicOpportunitiesEnabled')
    end)
    return ok and val == true
end

local function currentWeekKey()
    return 'W:' .. tostring(os.date('!%Y-%W')):gsub('^!', '')
end

local function todayUtcKey()
    return tostring(os.date('!%Y-%m-%d')):gsub('^!', ''):sub(1, 10)
end

local function computeTier(points)
    local label = 'New Resident'
    local tiers = SRPCivicRepConfig.tiers or {}
    for i = 1, #tiers do
        if points >= tiers[i].minPoints then
            label = tiers[i].label
        end
    end
    return label
end

local function getOrCreateRow(cid)
    local row = MySQL.single.await(
        'SELECT `citizenid`, `points`, `positive_actions`, `bonus_day_key`, `bonus_count_today`, `total_bonuses_earned` FROM `srp_civic_reputation` WHERE `citizenid` = ?',
        { cid }
    )
    if row then return row end
    MySQL.query.await(
        'INSERT IGNORE INTO `srp_civic_reputation` (`citizenid`, `points`, `positive_actions`, `bonus_day_key`, `bonus_count_today`, `total_bonuses_earned`) VALUES (?, 0, 0, ?, 0, 0)',
        { cid, todayUtcKey() }
    )
    return {
        citizenid = cid,
        points = 0,
        positive_actions = 0,
        bonus_day_key = todayUtcKey(),
        bonus_count_today = 0,
        total_bonuses_earned = 0,
    }
end

local function getStanding(src)
    if not isEnabled() then
        return { enabled = false }
    end
    local p = exports.qbx_core:GetPlayer(src)
    local cid = p and p.PlayerData and p.PlayerData.citizenid or nil
    if not cid then return { enabled = true, loaded = false } end
    local row = getOrCreateRow(cid)
    local pts = tonumber(row.points) or 0
    local today = todayUtcKey()
    local todayCount = (row.bonus_day_key == today) and (tonumber(row.bonus_count_today) or 0) or 0
    return {
        enabled = true,
        loaded = true,
        tier = computeTier(pts),
        points = pts,
        positiveActions = tonumber(row.positive_actions) or 0,
        bonusesToday = todayCount,
        maxDailyBonus = SRPCivicRepConfig.maxDailyBonus or 3,
        totalBonusesEarned = tonumber(row.total_bonuses_earned) or 0,
    }
end

local function recordPositiveAction(src, actionKey, rawPoints, opts)
    if not isEnabled() then return { ok = false, reason = 'disabled' } end
    local s = tonumber(src)
    if not s or s <= 0 then return { ok = false, reason = 'invalid_source' } end
    s = math.floor(s)

    local bypassCooldown = type(opts) == 'table' and opts.bypassCooldown == true
    local now = GetGameTimer()
    local cd = SRPCivicRepConfig.actionCooldownMs or 30000
    if not bypassCooldown and lastActionMs[s] and (now - lastActionMs[s]) < cd then
        return { ok = false, reason = 'cooldown' }
    end

    local okPts, pts = exports.srp_security:AssertPositiveInt(
        math.floor(tonumber(rawPoints) or 1),
        SRPCivicRepConfig.maxPointsPerAction or 25
    )
    if not okPts then return { ok = false, reason = 'invalid_points' } end

    local player = exports.qbx_core:GetPlayer(s)
    local cid = player and player.PlayerData and player.PlayerData.citizenid or nil
    if not cid then return { ok = false, reason = 'not_loaded' } end

    lastActionMs[s] = now
    local row = getOrCreateRow(cid)
    local today = todayUtcKey()
    local countToday = (row.bonus_day_key == today) and (tonumber(row.bonus_count_today) or 0) or 0
    local maxDaily = SRPCivicRepConfig.maxDailyBonus or 3
    local chance = tonumber(exports.srp_config:Get('civic.hiddenBonusChance', 0.08)) or 0.08
    if chance < 0 then chance = 0 elseif chance > 0.5 then chance = 0.5 end

    local bonusAwarded = 0
    local forceRoll = type(opts) == 'table' and opts.rollValue or math.random()
    if countToday < maxDaily and forceRoll < chance then
        local lo = SRPCivicRepConfig.minBonusBank or 150
        local hi = SRPCivicRepConfig.maxBonusBank or 375
        bonusAwarded = math.random(lo, hi)
        countToday = countToday + 1
    end

    local newPoints = (tonumber(row.points) or 0) + pts
    local newActions = (tonumber(row.positive_actions) or 0) + 1
    local newBonusTotal = (tonumber(row.total_bonuses_earned) or 0) + bonusAwarded

    MySQL.query.await(
        'INSERT INTO `srp_civic_reputation` (`citizenid`, `points`, `positive_actions`, `bonus_day_key`, `bonus_count_today`, `total_bonuses_earned`) VALUES (?, ?, ?, ?, ?, ?) ON DUPLICATE KEY UPDATE `points` = VALUES(`points`), `positive_actions` = VALUES(`positive_actions`), `bonus_day_key` = VALUES(`bonus_day_key`), `bonus_count_today` = VALUES(`bonus_count_today`), `total_bonuses_earned` = VALUES(`total_bonuses_earned`)',
        { cid, newPoints, newActions, today, countToday, newBonusTotal }
    )
    if isOpportunitiesEnabled() then
        local cleanKey = tostring(actionKey or 'general'):lower():gsub('[^%w_%-]', ''):sub(1, 32)
        if cleanKey == '' then cleanKey = 'general' end
        MySQL.query.await(
            'INSERT INTO `srp_civic_action_log` (`citizenid`, `action_key`, `hits`) VALUES (?, ?, 1) ON DUPLICATE KEY UPDATE `hits` = `hits` + 1',
            { cid, cleanKey }
        )
    end

    if bonusAwarded > 0 then
        player.Functions.AddMoney('bank', bonusAwarded, 'srp-civic-rebate')
        if GetResourceState('srp_telemetry') == 'started' then
            pcall(function() exports.srp_telemetry:LogFaucet('civic_rebate', bonusAwarded, cid, false) end)
        end
        TriggerClientEvent('ox_lib:notify', s, {
            title = 'City Treasurer — Civic Rebate',
            description = ('Your positive community standing earned a $%d tax rebate!'):format(bonusAwarded),
            type = 'success',
            duration = 7000,
        })
        exports.srp_security:LogAudit({
            severity = 'info',
            category = 'civic_rep',
            rule = 'rebate_awarded',
            source = s,
            citizenid = cid,
            details = { action = tostring(actionKey or 'general'), bonus = bonusAwarded, dayCount = countToday },
        })
    end

    return {
        ok = true,
        points = newPoints,
        tier = computeTier(newPoints),
        bonusAwarded = bonusAwarded,
        bonusesToday = countToday,
    }
end

lib.callback.register('srp_civic_rep:getStanding', function(source)
    if not exports.srp_security:CheckRateLimit(source, 'civic:action') then return nil end
    return getStanding(source)
end)

lib.callback.register('srp_civic_rep:commend', function(source, rawTargetId, rawReason)
    local isStaff = exports.srp_security:AssertAdmin(source, 'admin') or exports.srp_security:AssertAdmin(source, 'mod')
    if not isStaff then
        exports.srp_security:RecordViolation(source, 'civic_unauthorized_commend', {}, 'warn')
        return { ok = false, message = 'Staff permission required.' }
    end
    if not exports.srp_security:CheckRateLimit(source, 'civic:action') then
        return { ok = false, message = 'Rate limited.' }
    end
    local okId, target = exports.srp_security:AssertPositiveInt(tonumber(rawTargetId))
    if not okId or not exports.qbx_core:GetPlayer(target) then
        return { ok = false, message = 'Target player is not online.' }
    end
    local okR, reason = exports.srp_security:AssertString(rawReason, 3, 120)
    if not okR then return { ok = false, message = 'Provide a short commendation reason.' } end

    local res = recordPositiveAction(target, 'staff_commendation', 20, { bypassCooldown = true })
    if not res or not res.ok then
        return { ok = false, message = 'Civic reputation is currently disabled.' }
    end
    TriggerClientEvent('ox_lib:notify', target, {
        title = 'Civic Commendation',
        description = ('Staff commended you (+20 standing): %s'):format(reason),
        type = 'success',
        duration = 8000,
    })
    exports.srp_security:LogAudit({
        severity = 'info',
        category = 'civic_rep',
        rule = 'staff_commendation',
        source = source,
        details = { target = target, reason = reason, newTier = res.tier },
    })
    return { ok = true, message = ('Commended player #%d (now %s).'):format(target, res.tier) }
end)

AddEventHandler('QBCore:Server:OnPlayerUnload', function(src)
    local s = tonumber(src)
    if s then lastActionMs[s] = nil end
end)

AddEventHandler('playerDropped', function()
    lastActionMs[source] = nil
end)

MySQL.ready(function()
    local ok, err = pcall(function()
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_civic_reputation` (
                `citizenid` VARCHAR(50) NOT NULL,
                `points` INT UNSIGNED NOT NULL DEFAULT 0,
                `positive_actions` INT UNSIGNED NOT NULL DEFAULT 0,
                `bonus_day_key` VARCHAR(10) NOT NULL DEFAULT '',
                `bonus_count_today` TINYINT UNSIGNED NOT NULL DEFAULT 0,
                `total_bonuses_earned` INT UNSIGNED NOT NULL DEFAULT 0,
                `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (`citizenid`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_civic_action_log` (
                `citizenid` VARCHAR(50) NOT NULL,
                `action_key` VARCHAR(32) NOT NULL,
                `hits` INT UNSIGNED NOT NULL DEFAULT 1,
                `last_seen_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (`citizenid`, `action_key`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_civic_certs` (
                `citizenid` VARCHAR(50) NOT NULL,
                `cert_id` VARCHAR(32) NOT NULL,
                `granted_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (`citizenid`, `cert_id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_civic_offer_claims` (
                `week_key` VARCHAR(16) NOT NULL,
                `offer_id` VARCHAR(32) NOT NULL,
                `citizenid` VARCHAR(50) NOT NULL,
                `claimed_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (`week_key`, `offer_id`, `citizenid`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
    end)
    if ok then
        print(('[srp_civic_rep] Ready (enabled=%s, maxDailyBonus=%d, /%s, /%s).'):format(
            tostring(isEnabled()),
            SRPCivicRepConfig.maxDailyBonus or 3,
            SRPCivicRepConfig.command,
            SRPCivicRepConfig.certsCommand or 'certs'
        ))
    else
        print('[srp_civic_rep] WARNING: Schema check failed: ' .. tostring(err))
    end
end)

-- ============================================================================
-- Earned Certifications & Rotating Weekly Career Opportunities (/certs, Workstream L)
-- Requires standing points AND distinct verified action diversity (anti-staged farming).
-- ============================================================================
local function hasCertification(src, certId)
    if not isOpportunitiesEnabled() then return false end
    if type(certId) ~= 'string' or not (SRPCivicRepConfig.certifications and SRPCivicRepConfig.certifications[certId]) then
        return false
    end
    local p = exports.qbx_core:GetPlayer(src)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return false end
    local row = MySQL.single.await('SELECT `cert_id` FROM `srp_civic_certs` WHERE `citizenid` = ? AND `cert_id` = ?', { cid, certId })
    return row ~= nil
end

lib.callback.register('srp_civic_rep:getOpportunities', function(source)
    if not isOpportunitiesEnabled() then
        return { enabled = false, message = 'Civic certifications & opportunities are currently disabled.' }
    end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return { enabled = false, message = 'Character not loaded.' } end
    local row = getOrCreateRow(cid)
    local points = tonumber(row.points) or 0
    local actions = MySQL.query.await('SELECT `action_key`, `hits` FROM `srp_civic_action_log` WHERE `citizenid` = ?', { cid }) or {}
    local distinctActions = #actions
    local certRows = MySQL.query.await('SELECT `cert_id` FROM `srp_civic_certs` WHERE `citizenid` = ?', { cid }) or {}
    local owned = {}
    for i = 1, #certRows do owned[certRows[i].cert_id] = true end
    local wkey = currentWeekKey()
    local claimRows = MySQL.query.await('SELECT `offer_id` FROM `srp_civic_offer_claims` WHERE `week_key` = ? AND `citizenid` = ?', { wkey, cid }) or {}
    local claimed = {}
    for i = 1, #claimRows do claimed[claimRows[i].offer_id] = true end

    local certs = {}
    for id, def in pairs(SRPCivicRepConfig.certifications or {}) do
        certs[#certs + 1] = {
            id = id,
            label = def.label,
            description = def.description,
            minPoints = def.minPoints,
            minDistinctActions = def.minDistinctActions,
            fee = def.fee,
            owned = owned[id] == true,
            eligible = (not owned[id]) and points >= def.minPoints and distinctActions >= def.minDistinctActions,
        }
    end
    table.sort(certs, function(a, b) return a.id < b.id end)

    local offers = {}
    for id, def in pairs(SRPCivicRepConfig.weeklyOffers or {}) do
        offers[#offers + 1] = {
            id = id,
            label = def.label,
            requiredCert = def.requiredCert,
            minPoints = def.minPoints,
            rewardBank = def.rewardBank,
            claimed = claimed[id] == true,
            eligible = (not claimed[id]) and owned[def.requiredCert] == true and points >= def.minPoints,
        }
    end
    table.sort(offers, function(a, b) return a.id < b.id end)

    return { enabled = true, points = points, distinctActions = distinctActions, weekKey = wkey, certs = certs, offers = offers }
end)

lib.callback.register('srp_civic_rep:earnCertification', function(source, rawCertId)
    if not isOpportunitiesEnabled() then return { ok = false, message = 'Civic certifications disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'civic:cert') then return { ok = false, message = 'Slow down.' } end
    local def = type(rawCertId) == 'string' and SRPCivicRepConfig.certifications and SRPCivicRepConfig.certifications[rawCertId] or nil
    if not def then return { ok = false, message = 'Unknown certification.' } end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end
    local existing = MySQL.single.await('SELECT `cert_id` FROM `srp_civic_certs` WHERE `citizenid` = ? AND `cert_id` = ?', { cid, rawCertId })
    if existing then return { ok = false, message = 'You already hold this certification.' } end

    local rep = getOrCreateRow(cid)
    local points = tonumber(rep.points) or 0
    if points < def.minPoints then
        return { ok = false, message = ('Requires %d civic standing points (have %d).'):format(def.minPoints, points) }
    end
    local actions = MySQL.query.await('SELECT `action_key` FROM `srp_civic_action_log` WHERE `citizenid` = ?', { cid }) or {}
    if #actions < def.minDistinctActions then
        return { ok = false, message = ('Requires %d distinct verified civic activity types (have %d).'):format(def.minDistinctActions, #actions) }
    end
    local fee = math.max(0, math.floor(tonumber(def.fee) or 0))
    local bankBal = (p.Functions and p.Functions.GetMoney and p.Functions.GetMoney('bank'))
        or (p.PlayerData and p.PlayerData.money and p.PlayerData.money.bank)
    if fee > 0 and (type(bankBal) ~= 'number' or bankBal < fee or not p.Functions.RemoveMoney('bank', fee, 'srp-civic-cert-' .. rawCertId)) then
        return { ok = false, message = ('Need $%d bank for certification exam & filing fee.'):format(fee) }
    end
    local ins = MySQL.update.await('INSERT IGNORE INTO `srp_civic_certs` (`citizenid`, `cert_id`) VALUES (?, ?)', { cid, rawCertId })
    if (tonumber(ins) or 0) ~= 1 then
        if fee > 0 then p.Functions.AddMoney('bank', fee, 'srp-civic-cert-refund') end
        return { ok = false, message = 'Already certified (refunded).' }
    end
    if fee > 0 and GetResourceState('srp_telemetry') == 'started' then
        pcall(function() exports.srp_telemetry:LogSink('civic_cert_' .. rawCertId, fee, cid) end)
    end
    return { ok = true, certId = rawCertId, message = ('Earned certification: %s!'):format(def.label) }
end)

lib.callback.register('srp_civic_rep:claimOffer', function(source, rawOfferId)
    if not isOpportunitiesEnabled() then return { ok = false, message = 'Civic opportunities disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'civic:cert') then return { ok = false, message = 'Slow down.' } end
    local def = type(rawOfferId) == 'string' and SRPCivicRepConfig.weeklyOffers and SRPCivicRepConfig.weeklyOffers[rawOfferId] or nil
    if not def then return { ok = false, message = 'Unknown career grant.' } end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end
    if not hasCertification(source, def.requiredCert) then
        return { ok = false, message = ('Requires the %s certification first.'):format(def.requiredCert) }
    end
    local rep = getOrCreateRow(cid)
    if (tonumber(rep.points) or 0) < def.minPoints then
        return { ok = false, message = ('Requires %d civic standing points.'):format(def.minPoints) }
    end
    local wkey = currentWeekKey()
    local ins = MySQL.update.await(
        'INSERT IGNORE INTO `srp_civic_offer_claims` (`week_key`, `offer_id`, `citizenid`) VALUES (?, ?, ?)',
        { wkey, rawOfferId, cid }
    )
    if (tonumber(ins) or 0) ~= 1 then
        return { ok = false, message = 'You already claimed this weekly grant.' }
    end
    if p.Functions.AddMoney('bank', def.rewardBank, 'srp-civic-grant-' .. rawOfferId) == false then
        MySQL.update.await('DELETE FROM `srp_civic_offer_claims` WHERE `week_key` = ? AND `offer_id` = ? AND `citizenid` = ?', { wkey, rawOfferId, cid })
        return { ok = false, message = 'Bank payout failed; grant preserved.' }
    end
    if GetResourceState('srp_telemetry') == 'started' then
        pcall(function() exports.srp_telemetry:LogFaucet('civic_grant_' .. rawOfferId, def.rewardBank, cid, false) end)
    end
    return { ok = true, reward = def.rewardBank, message = ('Claimed "%s": +$%d bank!'):format(def.label, def.rewardBank) }
end)

exports('RecordPositiveAction', recordPositiveAction)
exports('GetStanding', getStanding)
exports('HasCertification', hasCertification)
