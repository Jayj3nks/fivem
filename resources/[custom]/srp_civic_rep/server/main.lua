-- Server-authoritative civic reputation tracking and subtle, daily-capped Good Samaritan rebates.

local lastActionMs = {} -- [src] = GetGameTimer()

local function isEnabled()
    return exports.srp_config:GetFeatureFlag('civicReputation') == true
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
    end)
    if ok then
        print(('[srp_civic_rep] Ready (enabled=%s, maxDailyBonus=%d, /%s).'):format(
            tostring(isEnabled()),
            SRPCivicRepConfig.maxDailyBonus or 3,
            SRPCivicRepConfig.command
        ))
    else
        print('[srp_civic_rep] WARNING: Schema check failed: ' .. tostring(err))
    end
end)

exports('RecordPositiveAction', recordPositiveAction)
exports('GetStanding', getStanding)
