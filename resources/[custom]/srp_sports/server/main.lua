-- Server-authoritative session validation & MariaDB leaderboards for srp_sports.

local activeSessions = {}    -- [src] = { sportId, startedAt, token }
local lastVerifiedScore = {} -- [src] = { sportId, score, recordedAt }
local tourneyLocks = {}      -- [tourneyId] = true
local sessionTokenSeq = 0

local function isTourneyEnabled()
    local ok, val = pcall(function()
        return exports.srp_config and exports.srp_config:GetFeatureFlag(SRPSportsConfig.tournamentFlag or 'competitiveTournamentsEnabled')
    end)
    return ok and val == true
end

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

    sessionTokenSeq = sessionTokenSeq + 1
    local startedAt = GetGameTimer()
    local token = ('spt_%d_%d_%d'):format(source, startedAt, sessionTokenSeq)
    activeSessions[source] = { sportId = sportId, startedAt = startedAt, token = token }
    return {
        ok = true,
        sportId = sportId,
        label = sdef.label,
        fee = fee,
        unit = sdef.unit or 'pts',
        sessionToken = token,
        minDurationMs = sdef.minDurationMs or 4000,
    }
end)

lib.callback.register('srp_sports:submitScore', function(source, rawSportId, rawScore, rawSummary, rawToken)
    if not exports.srp_security:CheckRateLimit(source, 'sports:score') then
        return { ok = false, message = 'Rate limited.' }
    end
    local sess = activeSessions[source]
    activeSessions[source] = nil
    if not sess or sess.sportId ~= rawSportId then
        exports.srp_security:RecordViolation(source, 'sports_no_active_session', { sport = tostring(rawSportId) }, 'warn')
        return { ok = false, message = 'No active match session.' }
    end
    if type(rawToken) ~= 'string' or rawToken ~= sess.token then
        exports.srp_security:RecordViolation(source, 'sports_invalid_token', { sport = tostring(rawSportId) }, 'high')
        return { ok = false, message = 'Invalid or missing match session token.' }
    end
    local sdef = SRPSportsConfig.sports[rawSportId]
    if not sdef then return { ok = false } end

    local elapsedMs = GetGameTimer() - (sess.startedAt or 0)
    local minMs = sdef.minDurationMs or 4000
    if elapsedMs < minMs then
        exports.srp_security:RecordViolation(source, 'sports_score_too_fast', { sport = rawSportId, elapsedMs = elapsedMs, minMs = minMs }, 'high')
        return { ok = false, message = 'Match finished too quickly to verify score.' }
    end

    local okSc, score = exports.srp_security:AssertPositiveInt(math.floor(tonumber(rawScore) or 0), sdef.maxScore)
    if not okSc then
        return { ok = false, message = 'Score not recorded (must be 1–' .. tostring(sdef.maxScore) .. ').' }
    end
    local plausibleCap = math.ceil((elapsedMs / 1000.0) * (sdef.maxScorePerSec or 50))
    if score > plausibleCap then
        exports.srp_security:RecordViolation(source, 'sports_score_rate_implausible', { sport = rawSportId, score = score, elapsedMs = elapsedMs, cap = plausibleCap }, 'high')
        return { ok = false, message = 'Score exceeded plausible rate for elapsed duration.' }
    end

    local _, summary = exports.srp_security:AssertString(rawSummary or '', 0, 72)
    if summary == '' then summary = nil end

    local player = exports.qbx_core:GetPlayer(source)
    if not player or not player.PlayerData then return { ok = false } end

    MySQL.insert.await(
        'INSERT INTO `srp_sports_stats` (`sport_id`, `citizenid`, `player_name`, `score`, `summary`) VALUES (?, ?, ?, ?, ?)',
        { rawSportId, player.PlayerData.citizenid, getCharName(player, source), score, summary }
    )
    lastVerifiedScore[source] = { sportId = rawSportId, score = score, recordedAt = GetGameTimer() }
    return { ok = true, score = score, verified = true, elapsedMs = elapsedMs }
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
    if s then
        activeSessions[s] = nil
        lastVerifiedScore[s] = nil
    end
end)

AddEventHandler('playerDropped', function()
    activeSessions[source] = nil
    lastVerifiedScore[source] = nil
end)

-- ============================================================================
-- Escrowed Multiplayer Sports Tournaments (/tourney, Workstream G)
-- Strictly player-funded escrow (zero faucet creation); gated OFF by default.
-- ============================================================================
lib.callback.register('srp_sports:getTournaments', function(source)
    if not isTourneyEnabled() then
        return { enabled = false, message = 'Sports tournaments are currently disabled.' }
    end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid or nil
    local rows = MySQL.query.await(
        'SELECT `id`, `sport_id`, `title`, `host_cid`, `host_name`, `buy_in`, `max_players`, `escrow_pot`, `status`, `winner_cid`, `winner_name`, `payout_claimed` FROM `srp_tournaments` WHERE `status` IN (?, ?) ORDER BY `id` DESC LIMIT 20',
        { 'open', 'active' }
    ) or {}
    return { enabled = true, viewerCid = cid, isAdmin = exports.srp_security:AssertAdmin(source, 'admin'), tournaments = rows }
end)

lib.callback.register('srp_sports:createTournament', function(source, rawSportId, rawTitle, rawBuyIn, rawMaxPlayers)
    if not isTourneyEnabled() then return { ok = false, message = 'Sports tournaments disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'sports:tourney') then return { ok = false, message = 'Slow down.' } end
    local okS, sportId = exports.srp_security:AssertString(rawSportId, 2, 24)
    local sdef = okS and SRPSportsConfig.sports[sportId] or nil
    if not sdef then return { ok = false, message = 'Unknown sport.' } end
    local okT, title = exports.srp_security:AssertString(rawTitle, 3, 56)
    if not okT then return { ok = false, message = 'Title must be 3–56 characters.' } end
    local buyIn = math.floor(tonumber(rawBuyIn) or 0)
    if buyIn < 0 or buyIn > (SRPSportsConfig.maxBuyIn or 5000) then
        return { ok = false, message = ('Buy-in must be $0–$%d.'):format(SRPSportsConfig.maxBuyIn or 5000) }
    end
    local maxP = math.max(SRPSportsConfig.minPlayers or 2, math.min(SRPSportsConfig.maxPlayers or 8, math.floor(tonumber(rawMaxPlayers) or 4)))
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end
    if buyIn > 0 and not p.Functions.RemoveMoney('bank', buyIn, 'srp-tourney-create') then
        return { ok = false, message = ('Need $%d bank for your tournament buy-in.'):format(buyIn) }
    end
    local hostName = getCharName(p, source)
    local tid = MySQL.insert.await(
        'INSERT INTO `srp_tournaments` (`sport_id`, `title`, `host_cid`, `host_name`, `buy_in`, `max_players`, `escrow_pot`, `status`, `payout_claimed`) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)',
        { sportId, title, cid, hostName, buyIn, maxP, buyIn, 'open' }
    )
    MySQL.query.await(
        'INSERT INTO `srp_tournament_entries` (`tournament_id`, `citizenid`, `player_name`, `best_score`, `refunded`) VALUES (?, ?, ?, 0, 0)',
        { tid, cid, hostName }
    )
    return { ok = true, id = tid, escrowPot = buyIn, message = ('Created "%s" (%s, $%d buy-in, max %d players).'):format(title, sdef.label, buyIn, maxP) }
end)

lib.callback.register('srp_sports:joinTournament', function(source, rawId)
    if not isTourneyEnabled() then return { ok = false, message = 'Sports tournaments disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'sports:tourney') then return { ok = false, message = 'Slow down.' } end
    local okId, tid = exports.srp_security:AssertPositiveInt(tonumber(rawId))
    if not okId then return { ok = false, message = 'Invalid tournament ID.' } end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end
    if tourneyLocks[tid] then return { ok = false, message = 'Busy, retry shortly.' } end
    tourneyLocks[tid] = true

    local row = MySQL.single.await('SELECT `id`, `title`, `buy_in`, `max_players`, `status` FROM `srp_tournaments` WHERE `id` = ?', { tid })
    if not row or row.status ~= 'open' then
        tourneyLocks[tid] = nil
        return { ok = false, message = 'Tournament is not open for signup.' }
    end
    local entries = MySQL.query.await('SELECT `citizenid` FROM `srp_tournament_entries` WHERE `tournament_id` = ?', { tid }) or {}
    if #entries >= (tonumber(row.max_players) or 8) then
        tourneyLocks[tid] = nil
        return { ok = false, message = 'Tournament bracket is full.' }
    end
    for i = 1, #entries do
        if entries[i].citizenid == cid then
            tourneyLocks[tid] = nil
            return { ok = false, message = 'You are already entered.' }
        end
    end
    local buyIn = math.floor(tonumber(row.buy_in) or 0)
    if buyIn > 0 and not p.Functions.RemoveMoney('bank', buyIn, 'srp-tourney-join-' .. tid) then
        tourneyLocks[tid] = nil
        return { ok = false, message = ('Need $%d bank for entry escrow.'):format(buyIn) }
    end
    local inserted = MySQL.update.await(
        'INSERT IGNORE INTO `srp_tournament_entries` (`tournament_id`, `citizenid`, `player_name`, `best_score`, `refunded`) VALUES (?, ?, ?, 0, 0)',
        { tid, cid, getCharName(p, source) }
    )
    if (tonumber(inserted) or 0) ~= 1 then
        if buyIn > 0 then p.Functions.AddMoney('bank', buyIn, 'srp-tourney-join-refund') end
        tourneyLocks[tid] = nil
        return { ok = false, message = 'Already entered (refunded).' }
    end
    if buyIn > 0 then
        MySQL.update.await('UPDATE `srp_tournaments` SET `escrow_pot` = `escrow_pot` + ? WHERE `id` = ?', { buyIn, tid })
    end
    tourneyLocks[tid] = nil
    return { ok = true, message = ('Entered "%s" ($%d escrowed).'):format(row.title, buyIn) }
end)

lib.callback.register('srp_sports:startTournament', function(source, rawId)
    if not isTourneyEnabled() then return { ok = false, message = 'Sports tournaments disabled.' } end
    local okId, tid = exports.srp_security:AssertPositiveInt(tonumber(rawId))
    if not okId then return { ok = false, message = 'Invalid tournament.' } end
    local row = MySQL.single.await('SELECT `host_cid`, `status`, `title` FROM `srp_tournaments` WHERE `id` = ?', { tid })
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not row or row.status ~= 'open' then return { ok = false, message = 'Tournament is not open.' } end
    if row.host_cid ~= cid and not exports.srp_security:AssertAdmin(source, 'admin') then
        return { ok = false, message = 'Only the host or an admin can start.' }
    end
    local entries = MySQL.query.await('SELECT `citizenid` FROM `srp_tournament_entries` WHERE `tournament_id` = ?', { tid }) or {}
    if #entries < (SRPSportsConfig.minPlayers or 2) then
        return { ok = false, message = 'At least 2 entrants are required to start.' }
    end
    MySQL.update.await('UPDATE `srp_tournaments` SET `status` = ? WHERE `id` = ? AND `status` = ?', { 'active', tid, 'open' })
    return { ok = true, message = ('Tournament "%s" is LIVE! Complete a match via /sports and submit your verified score.'):format(row.title) }
end)

lib.callback.register('srp_sports:postVerifiedScore', function(source, rawId)
    if not isTourneyEnabled() then return { ok = false, message = 'Sports tournaments disabled.' } end
    local okId, tid = exports.srp_security:AssertPositiveInt(tonumber(rawId))
    if not okId then return { ok = false, message = 'Invalid tournament.' } end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end
    local row = MySQL.single.await('SELECT `sport_id`, `status` FROM `srp_tournaments` WHERE `id` = ?', { tid })
    if not row or row.status ~= 'active' then return { ok = false, message = 'Tournament is not active.' } end
    local verified = lastVerifiedScore[source]
    if not verified or verified.sportId ~= row.sport_id then
        return { ok = false, message = 'Finish a verified /sports match for this sport first.' }
    end
    lastVerifiedScore[source] = nil -- Single-use per verified match
    local updated = MySQL.update.await(
        'UPDATE `srp_tournament_entries` SET `best_score` = GREATEST(`best_score`, ?) WHERE `tournament_id` = ? AND `citizenid` = ?',
        { verified.score, tid, cid }
    )
    if (tonumber(updated) or 0) ~= 1 then
        return { ok = false, message = 'You are not entered in this tournament.' }
    end
    return { ok = true, score = verified.score, message = ('Posted verified tournament score: %d!'):format(verified.score) }
end)

local function refundAllEntrants(tid, buyIn)
    if buyIn <= 0 then return 0 end
    local entries = MySQL.query.await('SELECT `citizenid`, `refunded` FROM `srp_tournament_entries` WHERE `tournament_id` = ?', { tid }) or {}
    local count = 0
    for i = 1, #entries do
        if tonumber(entries[i].refunded) == 0 then
            local target = exports.qbx_core:GetPlayerByCitizenId(entries[i].citizenid)
            if target then
                local upd = MySQL.update.await(
                    'UPDATE `srp_tournament_entries` SET `refunded` = 1 WHERE `tournament_id` = ? AND `citizenid` = ? AND `refunded` = 0',
                    { tid, entries[i].citizenid }
                )
                if (tonumber(upd) or 0) == 1 then
                    if target.Functions.AddMoney('bank', buyIn, 'srp-tourney-refund-' .. tid) == false then
                        MySQL.update.await('UPDATE `srp_tournament_entries` SET `refunded` = 0 WHERE `tournament_id` = ? AND `citizenid` = ?', { tid, entries[i].citizenid })
                    else
                        count = count + 1
                    end
                end
            end
        end
    end
    return count
end

lib.callback.register('srp_sports:cancelTournament', function(source, rawId)
    if not isTourneyEnabled() then return { ok = false, message = 'Sports tournaments disabled.' } end
    local okId, tid = exports.srp_security:AssertPositiveInt(tonumber(rawId))
    if not okId then return { ok = false, message = 'Invalid tournament.' } end
    local row = MySQL.single.await('SELECT `host_cid`, `buy_in`, `status`, `title` FROM `srp_tournaments` WHERE `id` = ?', { tid })
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not row or (row.status ~= 'open' and row.status ~= 'active') then
        return { ok = false, message = 'Tournament already closed.' }
    end
    if row.host_cid ~= cid and not exports.srp_security:AssertAdmin(source, 'admin') then
        return { ok = false, message = 'Only the host or an admin can cancel.' }
    end
    local upd = MySQL.update.await(
        'UPDATE `srp_tournaments` SET `status` = ? WHERE `id` = ? AND `status` IN (?, ?)',
        { 'cancelled', tid, 'open', 'active' }
    )
    if (tonumber(upd) or 0) ~= 1 then return { ok = false, message = 'Already closed.' } end
    local refunded = refundAllEntrants(tid, math.floor(tonumber(row.buy_in) or 0))
    return { ok = true, refundedOnline = refunded, message = ('Cancelled "%s" — refunded %d online entrant(s).'):format(row.title, refunded) }
end)

lib.callback.register('srp_sports:settleTournament', function(source, rawId)
    if not isTourneyEnabled() then return { ok = false, message = 'Sports tournaments disabled.' } end
    local okId, tid = exports.srp_security:AssertPositiveInt(tonumber(rawId))
    if not okId then return { ok = false, message = 'Invalid tournament.' } end
    local row = MySQL.single.await('SELECT `host_cid`, `buy_in`, `escrow_pot`, `status`, `title` FROM `srp_tournaments` WHERE `id` = ?', { tid })
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not row or row.status ~= 'active' then return { ok = false, message = 'Tournament is not active.' } end
    if row.host_cid ~= cid and not exports.srp_security:AssertAdmin(source, 'admin') then
        return { ok = false, message = 'Only the host or an admin can settle.' }
    end
    local entries = MySQL.query.await(
        'SELECT `citizenid`, `player_name`, `best_score` FROM `srp_tournament_entries` WHERE `tournament_id` = ? ORDER BY `best_score` DESC, `citizenid` ASC',
        { tid }
    ) or {}
    local top = entries[1]
    local second = entries[2]
    local topScore = top and tonumber(top.best_score) or 0
    local tied = second and (tonumber(second.best_score) or 0) == topScore
    if topScore <= 0 or tied then
        MySQL.update.await('UPDATE `srp_tournaments` SET `status` = ? WHERE `id` = ? AND `status` = ?', { 'cancelled', tid, 'active' })
        local refunded = refundAllEntrants(tid, math.floor(tonumber(row.buy_in) or 0))
        return { ok = true, draw = true, refundedOnline = refunded, message = 'Draw or no scores recorded — buy-ins refunded.' }
    end
    local upd = MySQL.update.await(
        'UPDATE `srp_tournaments` SET `status` = ?, `winner_cid` = ?, `winner_name` = ? WHERE `id` = ? AND `status` = ?',
        { 'settled', top.citizenid, top.player_name, tid, 'active' }
    )
    if (tonumber(upd) or 0) ~= 1 then return { ok = false, message = 'Already settled.' } end
    local pot = math.floor(tonumber(row.escrow_pot) or 0)
    local paidOnline = false
    if pot > 0 then
        local winner = exports.qbx_core:GetPlayerByCitizenId(top.citizenid)
        if winner then
            local claimed = MySQL.update.await('UPDATE `srp_tournaments` SET `payout_claimed` = 1 WHERE `id` = ? AND `payout_claimed` = 0', { tid })
            if (tonumber(claimed) or 0) == 1 then
                if winner.Functions.AddMoney('bank', pot, 'srp-tourney-win-' .. tid) == false then
                    MySQL.update.await('UPDATE `srp_tournaments` SET `payout_claimed` = 0 WHERE `id` = ?', { tid })
                else
                    paidOnline = true
                end
            end
        end
    end
    return {
        ok = true,
        winnerCid = top.citizenid,
        winnerName = top.player_name,
        pot = pot,
        paidOnline = paidOnline,
        message = ('Winner: %s (%d pts) — escrowed pot $%d %s.'):format(top.player_name, topScore, pot, paidOnline and 'paid to bank' or 'held for claim'),
    }
end)

lib.callback.register('srp_sports:claimTournamentPrize', function(source, rawId)
    if not isTourneyEnabled() then return { ok = false, message = 'Sports tournaments disabled.' } end
    local okId, tid = exports.srp_security:AssertPositiveInt(tonumber(rawId))
    if not okId then return { ok = false, message = 'Invalid tournament.' } end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end
    local row = MySQL.single.await('SELECT `status`, `winner_cid`, `escrow_pot`, `payout_claimed`, `buy_in` FROM `srp_tournaments` WHERE `id` = ?', { tid })
    if not row then return { ok = false, message = 'Not found.' } end
    if row.status == 'settled' and row.winner_cid == cid and tonumber(row.payout_claimed) == 0 then
        local pot = math.floor(tonumber(row.escrow_pot) or 0)
        local upd = MySQL.update.await('UPDATE `srp_tournaments` SET `payout_claimed` = 1 WHERE `id` = ? AND `winner_cid` = ? AND `payout_claimed` = 0', { tid, cid })
        if (tonumber(upd) or 0) ~= 1 then return { ok = false, message = 'Already claimed.' } end
        if pot > 0 and p.Functions.AddMoney('bank', pot, 'srp-tourney-claim-' .. tid) == false then
            MySQL.update.await('UPDATE `srp_tournaments` SET `payout_claimed` = 0 WHERE `id` = ?', { tid })
            return { ok = false, message = 'Bank error; prize preserved.' }
        end
        return { ok = true, amount = pot, message = ('Claimed $%d tournament prize!'):format(pot) }
    end
    if row.status == 'cancelled' then
        local buyIn = math.floor(tonumber(row.buy_in) or 0)
        local upd = MySQL.update.await('UPDATE `srp_tournament_entries` SET `refunded` = 1 WHERE `tournament_id` = ? AND `citizenid` = ? AND `refunded` = 0', { tid, cid })
        if (tonumber(upd) or 0) ~= 1 then return { ok = false, message = 'No pending refund.' } end
        if buyIn > 0 and p.Functions.AddMoney('bank', buyIn, 'srp-tourney-refund-' .. tid) == false then
            MySQL.update.await('UPDATE `srp_tournament_entries` SET `refunded` = 0 WHERE `tournament_id` = ? AND `citizenid` = ?', { tid, cid })
            return { ok = false, message = 'Bank error; refund preserved.' }
        end
        return { ok = true, amount = buyIn, message = ('Refunded $%d cancelled buy-in.'):format(buyIn) }
    end
    return { ok = false, message = 'Nothing eligible to claim.' }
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
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_tournaments` (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `sport_id` VARCHAR(24) NOT NULL,
                `title` VARCHAR(64) NOT NULL,
                `host_cid` VARCHAR(50) NOT NULL,
                `host_name` VARCHAR(80) NOT NULL,
                `buy_in` INT UNSIGNED NOT NULL DEFAULT 0,
                `max_players` TINYINT UNSIGNED NOT NULL DEFAULT 4,
                `escrow_pot` INT UNSIGNED NOT NULL DEFAULT 0,
                `status` VARCHAR(16) NOT NULL DEFAULT 'open',
                `winner_cid` VARCHAR(50) NULL,
                `winner_name` VARCHAR(80) NULL,
                `payout_claimed` TINYINT(1) NOT NULL DEFAULT 0,
                `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (`id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_tournament_entries` (
                `tournament_id` BIGINT UNSIGNED NOT NULL,
                `citizenid` VARCHAR(50) NOT NULL,
                `player_name` VARCHAR(80) NOT NULL,
                `best_score` INT UNSIGNED NOT NULL DEFAULT 0,
                `refunded` TINYINT(1) NOT NULL DEFAULT 0,
                `joined_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (`tournament_id`, `citizenid`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
    end)
    if ok then
        print('[srp_sports] Ready (Bowling, 8-Ball Pool, Golf, Basketball, Tennis — /sports, /tourney).')
    else
        print('[srp_sports] WARNING: Schema check failed: ' .. tostring(err))
    end
end)
