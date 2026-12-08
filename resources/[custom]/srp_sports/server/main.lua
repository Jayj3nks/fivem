-- Server-authoritative session validation & MariaDB leaderboards for srp_sports.

local activeSessions = {} -- [src] = { sportId, startedAt }

local function nearSportVenue(src, sportDef)
    for i = 1, #(sportDef.venues or {}) do
        local v = sportDef.venues[i]
        if exports.srp_security:AssertNearCoords(src, v.coords, (v.radius or 18.0) + 4.0) then
            return true, v
        end
    end
    return false, nil
end

local function getCharName(player, src)
    local ci = player and player.PlayerData and player.PlayerData.charinfo
    if type(ci) == 'table' and (ci.firstname or ci.lastname) then
        return exports.srp_security:SanitizeText(('%s %s'):format(tostring(ci.firstname or ''), tostring(ci.lastname or '')), 64)
    end
    return ('Player #%d'):format(src)
end

lib.callback.register('srp_sports:startSession', function(source, rawSportId)
    if not exports.srp_security:CheckRateLimit(source, 'sports:start') then
        return { ok = false, message = 'Wait a moment before starting another match.' }
    end
    local okS, sportId = exports.srp_security:AssertString(rawSportId, 1, 24)
    local sdef = okS and SRPSportsConfig.sports[sportId] or nil
    if not sdef then return { ok = false, message = 'Unknown sport.' } end

    if not nearSportVenue(source, sdef) then
        return { ok = false, message = ('Head to a %s venue first (/sports for GPS).'):format(sdef.label) }
    end

    local player = exports.qbx_core:GetPlayer(source)
    if not player or not player.PlayerData then return { ok = false, message = 'Character not loaded.' } end

    local fee = tonumber(sdef.fee) or 0
    if fee > 0 then
        local paid = player.Functions.RemoveMoney('cash', fee, 'srp-sport-' .. sportId)
            or player.Functions.RemoveMoney('bank', fee, 'srp-sport-' .. sportId)
        if not paid then
            return { ok = false, message = ('Need $%d entry fee for %s.'):format(fee, sdef.label) }
        end
        if GetResourceState('srp_telemetry') == 'started' then
            pcall(function() exports.srp_telemetry:LogSink('sport_' .. sportId, fee, player.PlayerData.citizenid) end)
        end
    end

    activeSessions[source] = { sportId = sportId, startedAt = GetGameTimer() }
    return { ok = true, sportId = sportId, label = sdef.label, fee = fee, unit = sdef.unit or 'pts' }
end)

lib.callback.register('srp_sports:submitScore', function(source, rawSportId, rawScore, rawSummary)
    if not exports.srp_security:CheckRateLimit(source, 'sports:score') then
        return { ok = false, message = 'Rate limited.' }
    end
    local sess = activeSessions[source]
    activeSessions[source] = nil
    if not sess or sess.sportId ~= rawSportId then
        exports.srp_security:RecordViolation(source, 'sports_no_active_session', { sport = tostring(rawSportId) }, 'warn')
        return { ok = false, message = 'No active match session.' }
    end
    local sdef = SRPSportsConfig.sports[rawSportId]
    if not sdef then return { ok = false } end

    local okSc, score = exports.srp_security:AssertPositiveInt(math.floor(tonumber(rawScore) or 0), sdef.maxScore)
    if not okSc then
        return { ok = false, message = 'Score not recorded (must be 1–' .. tostring(sdef.maxScore) .. ').' }
    end
    local _, summary = exports.srp_security:AssertString(rawSummary or '', 0, 72)
    if summary == '' then summary = nil end

    local player = exports.qbx_core:GetPlayer(source)
    if not player or not player.PlayerData then return { ok = false } end

    MySQL.insert.await(
        'INSERT INTO `srp_sports_stats` (`sport_id`, `citizenid`, `player_name`, `score`, `summary`) VALUES (?, ?, ?, ?, ?)',
        { rawSportId, player.PlayerData.citizenid, getCharName(player, source), score, summary }
    )
    return { ok = true, score = score }
end)

lib.callback.register('srp_sports:getLeaderboard', function(_, rawSportId)
    if not (type(rawSportId) == 'string' and SRPSportsConfig.sports[rawSportId]) then return {} end
    return MySQL.query.await(
        'SELECT `player_name`, `score`, `summary`, `created_at` FROM `srp_sports_stats` WHERE `sport_id` = ? ORDER BY `score` DESC, `id` ASC LIMIT 10',
        { rawSportId }
    ) or {}
end)

AddEventHandler('QBCore:Server:OnPlayerUnload', function(src)
    local s = tonumber(src)
    if s then activeSessions[s] = nil end
end)

AddEventHandler('playerDropped', function()
    activeSessions[source] = nil
end)

MySQL.ready(function()
    local ok, err = pcall(function()
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_sports_stats` (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                `sport_id` VARCHAR(24) NOT NULL,
                `citizenid` VARCHAR(50) NOT NULL,
                `player_name` VARCHAR(80) NOT NULL,
                `score` INT UNSIGNED NOT NULL,
                `summary` VARCHAR(80) NULL DEFAULT NULL,
                PRIMARY KEY (`id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_sports_top` ON `srp_sports_stats` (`sport_id`, `score`)')
    end)
    if ok then
        print('[srp_sports] Ready (Bowling, 8-Ball Pool, Golf, Basketball, Tennis — /sports).')
    else
        print('[srp_sports] WARNING: Schema check failed: ' .. tostring(err))
    end
end)
