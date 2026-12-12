-- SPDX-License-Identifier: GPL-3.0-or-later
-- Session-bound sports leaderboards & tournament escrow for srp_sports (Workstream G).
--
-- INTEGRITY BOUNDARY (Honest Classification — Do NOT overclaim):
--   * Casual NUI sports execute in client JavaScript (Chromium). Nonce tokens, elapsed-time floors,
--     and maxScorePerSec bounds block naive replay and instant-max spoofs ('plausibility_checked').
--   * Bowling and Golf also emit structured roll/stroke logs deterministically replayed on the server
--     ('input_replayed'). While this guarantees rules-legal arithmetic matching the submitted sequence,
--     inputs still originate from the client NUI — so paid buy-in tournaments (buy_in > 0) are locked
--     behind a separate `paidTournamentsEnabled` flag (default false).

local activeSessions = {} -- [src] = { sportId, citizenid, startedAt, startedAtUnix, token, tournamentId, competitionStartedAt }
local tourneyLocks = {}   -- [tourneyId] = true
local sessionTokenSeq = 0

local function isTourneyEnabled()
    local ok, val = pcall(function()
        return exports.srp_config and exports.srp_config:GetFeatureFlag(SRPSportsConfig.tournamentFlag or 'competitiveTournamentsEnabled')
    end)
    return ok and val == true
end

local function isPaidTourneyEnabled()
    local ok, val = pcall(function()
        return exports.srp_config and exports.srp_config:GetFeatureFlag(SRPSportsConfig.paidTournamentFlag or 'paidTournamentsEnabled')
    end)
    return ok and val == true
end

local function isIntInRange(v, lo, hi)
    return type(v) == 'number' and v == v and math.floor(v) == v and v >= lo and v <= hi
end

local function removeBankNoOverdraft(player, amount, reason)
    if amount <= 0 then return true end
    local bal = (player.Functions and player.Functions.GetMoney and player.Functions.GetMoney('bank'))
        or (player.PlayerData and player.PlayerData.money and player.PlayerData.money.bank)
    if type(bal) ~= 'number' or bal < amount then return false end
    return player.Functions.RemoveMoney('bank', amount, reason)
end

-- Deterministic USBC 10-frame bowling roll replay.
local function replayBowlingRolls(rolls)
    if type(rolls) ~= 'table' or #rolls < 12 or #rolls > 21 then
        return false, 'invalid_roll_count'
    end
    local idx = 1
    local total = 0
    for frame = 1, 9 do
        local r1 = rolls[idx]
        if not isIntInRange(r1, 0, 10) then return false, 'invalid_pinfall' end
        if r1 == 10 then
            local b1, b2 = rolls[idx + 1], rolls[idx + 2]
            if not isIntInRange(b1, 0, 10) or not isIntInRange(b2, 0, 10) then
                return false, 'missing_strike_bonus'
            end
            total = total + 10 + b1 + b2
            idx = idx + 1
        else
            local r2 = rolls[idx + 1]
            if not isIntInRange(r2, 0, 10) or (r1 + r2) > 10 then
                return false, 'invalid_frame_sum'
            end
            if (r1 + r2) == 10 then
                local b1 = rolls[idx + 2]
                if not isIntInRange(b1, 0, 10) then return false, 'missing_spare_bonus' end
                total = total + 10 + b1
            else
                total = total + r1 + r2
            end
            idx = idx + 2
        end
    end
    -- Frame 10 rules
    local f1, f2 = rolls[idx], rolls[idx + 1]
    if not isIntInRange(f1, 0, 10) or not isIntInRange(f2, 0, 10) then
        return false, 'invalid_tenth_frame'
    end
    if f1 == 10 then
        local f3 = rolls[idx + 2]
        if not isIntInRange(f3, 0, 10) then return false, 'missing_tenth_bonus' end
        if f2 < 10 and (f2 + f3) > 10 then return false, 'invalid_tenth_pinfall' end
        if #rolls ~= (idx + 2) then return false, 'trailing_rolls' end
        total = total + f1 + f2 + f3
    else
        if (f1 + f2) > 10 then return false, 'invalid_tenth_sum' end
        if (f1 + f2) == 10 then
            local f3 = rolls[idx + 2]
            if not isIntInRange(f3, 0, 10) then return false, 'missing_tenth_spare_bonus' end
            if #rolls ~= (idx + 2) then return false, 'trailing_rolls' end
            total = total + 10 + f3
        else
            if #rolls ~= (idx + 1) then return false, 'trailing_rolls' end
            total = total + f1 + f2
        end
    end
    return true, total
end

-- Deterministic 9-hole Stableford golf replay matching srp_sports/html/index.html pars.
local function replayGolfStrokes(strokes)
    local pars = SRPSportsConfig.golfPars or { 3, 4, 3, 5, 4, 3, 4, 5, 4 }
    if type(strokes) ~= 'table' or #strokes ~= #pars then
        return false, 'invalid_hole_count'
    end
    local total = 0
    for i = 1, #pars do
        local s = strokes[i]
        local par = pars[i]
        if not isIntInRange(s, 1, par + 3) then
            return false, 'invalid_hole_strokes'
        end
        local diff = s - par
        total = total + math.max(0, math.min(6, 2 - diff))
    end
    return true, total
end

local function evaluateProof(sportId, claimedScore, rawProof, requireReplay)
    local supportsReplay = SRPSportsConfig.replaySupportedSports and SRPSportsConfig.replaySupportedSports[sportId] == true
    if requireReplay and not supportsReplay then
        return false, nil, nil, 'Sport does not support deterministic server replay.'
    end
    if rawProof == nil then
        if requireReplay then
            return false, nil, nil, 'Deterministic gameplay input log is required for this tournament.'
        end
        return true, claimedScore, 'plausibility_checked', nil
    end
    if type(rawProof) ~= 'table' then
        return false, nil, nil, 'Malformed gameplay proof payload.'
    end
    if sportId == 'bowling' then
        local ok, result = replayBowlingRolls(rawProof.rolls)
        if not ok then return false, nil, nil, 'Invalid bowling roll sequence: ' .. tostring(result) end
        if result ~= claimedScore then return false, nil, nil, 'Replayed bowling score does not match submitted score.' end
        return true, result, 'input_replayed', nil
    elseif sportId == 'golf' then
        local ok, result = replayGolfStrokes(rawProof.strokes)
        if not ok then return false, nil, nil, 'Invalid golf stroke card: ' .. tostring(result) end
        if result ~= claimedScore then return false, nil, nil, 'Replayed golf Stableford score does not match submitted score.' end
        return true, result, 'input_replayed', nil
    end
    return true, claimedScore, 'plausibility_checked', nil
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

local function validateSessionAndScore(source, sess, expectedSportId, rawScore, rawToken, rawProof, requireReplay)
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return false, { ok = false, message = 'Character not loaded.' } end
    if not sess or sess.sportId ~= expectedSportId or sess.citizenid ~= cid then
        exports.srp_security:RecordViolation(source, 'sports_no_active_session', { sport = tostring(expectedSportId) }, 'warn')
        return false, { ok = false, message = 'No active match session for this character.' }
    end
    if type(rawToken) ~= 'string' or rawToken ~= sess.token then
        exports.srp_security:RecordViolation(source, 'sports_invalid_token', { sport = tostring(expectedSportId) }, 'high')
        return false, { ok = false, message = 'Invalid or missing match session token.' }
    end
    local sdef = SRPSportsConfig.sports[expectedSportId]
    if not sdef then return false, { ok = false, message = 'Unknown sport.' } end

    local elapsedMs = GetGameTimer() - (sess.startedAt or 0)
    local minMs = sdef.minDurationMs or 4000
    if elapsedMs < minMs then
        exports.srp_security:RecordViolation(source, 'sports_score_too_fast', { sport = expectedSportId, elapsedMs = elapsedMs, minMs = minMs }, 'high')
        return false, { ok = false, message = 'Match finished too quickly.' }
    end
    local okSc, score = exports.srp_security:AssertPositiveInt(math.floor(tonumber(rawScore) or 0), sdef.maxScore)
    if not okSc then
        return false, { ok = false, message = 'Score not recorded (must be 1–' .. tostring(sdef.maxScore) .. ').' }
    end
    local plausibleCap = math.ceil((elapsedMs / 1000.0) * (sdef.maxScorePerSec or 50))
    if score > plausibleCap then
        exports.srp_security:RecordViolation(source, 'sports_score_rate_implausible', { sport = expectedSportId, score = score, elapsedMs = elapsedMs, cap = plausibleCap }, 'high')
        return false, { ok = false, message = 'Score exceeded plausible rate for elapsed duration.' }
    end
    local okProof, finalScore, tier, proofErr = evaluateProof(expectedSportId, score, rawProof, requireReplay)
    if not okProof then
        exports.srp_security:RecordViolation(source, 'sports_proof_mismatch', { sport = expectedSportId, claimed = score, reason = proofErr }, 'high')
        return false, { ok = false, message = proofErr or 'Score validation failed.' }
    end
    return true, { player = player, cid = cid, score = finalScore, tier = tier, elapsedMs = elapsedMs }
end

local function mintSession(source, cid, sportId, tournamentId, competitionStartedAt)
    sessionTokenSeq = sessionTokenSeq + 1
    local startedAt = GetGameTimer()
    local startedAtUnix = os.time()
    local token = ('spt_%d_%d_%d'):format(source, startedAt, sessionTokenSeq)
    activeSessions[source] = {
        sportId = sportId,
        citizenid = cid,
        startedAt = startedAt,
        startedAtUnix = startedAtUnix,
        token = token,
        tournamentId = tournamentId,
        competitionStartedAt = competitionStartedAt,
    }
    return token
end

-- ============================================================================
-- Casual Venue Sports (/sports — preserved intact for all 5 games)
-- ============================================================================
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
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    local fee = tonumber(sdef.fee) or 0
    if fee > 0 then
        local paid = player.Functions.RemoveMoney('cash', fee, 'srp-sport-' .. sportId)
            or removeBankNoOverdraft(player, fee, 'srp-sport-' .. sportId)
        if not paid then
            return { ok = false, message = ('Need $%d entry fee for %s.'):format(fee, sdef.label) }
        end
        if GetResourceState('srp_telemetry') == 'started' then
            pcall(function() exports.srp_telemetry:LogSink('sport_' .. sportId, fee, cid) end)
        end
    end

    local token = mintSession(source, cid, sportId, nil, nil)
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

lib.callback.register('srp_sports:submitScore', function(source, rawSportId, rawScore, rawSummary, rawToken, rawProof)
    if not exports.srp_security:CheckRateLimit(source, 'sports:score') then
        return { ok = false, message = 'Rate limited.' }
    end
    local sess = activeSessions[source]
    activeSessions[source] = nil
    local ok, data = validateSessionAndScore(source, sess, rawSportId, rawScore, rawToken, rawProof, false)
    if not ok then return data end

    local _, summary = exports.srp_security:AssertString(rawSummary or '', 0, 72)
    if summary == '' then summary = nil end

    MySQL.insert.await(
        'INSERT INTO `srp_sports_stats` (`sport_id`, `citizenid`, `player_name`, `score`, `summary`) VALUES (?, ?, ?, ?, ?)',
        { rawSportId, data.cid, getCharName(data.player, source), data.score, summary }
    )
    return {
        ok = true,
        score = data.score,
        clientSubmitted = true,
        validationTier = data.tier,
        elapsedMs = data.elapsedMs,
    }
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

-- ============================================================================
-- Bound-Session Sports Tournaments (/tourney, Workstream G)
-- Every attempt is bound strictly to (character, tournament, active window, sessionToken, submitted=0).
-- Financial buy-in tournaments (buy_in > 0) require BOTH competitiveTournamentsEnabled AND
-- paidTournamentsEnabled (default false), and permit only input-replayed sports (bowling, golf).
-- ============================================================================
lib.callback.register('srp_sports:getTournaments', function(source)
    if not isTourneyEnabled() then
        return { enabled = false, message = 'Sports tournaments are currently disabled.' }
    end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid or nil
    local rows = MySQL.query.await(
        'SELECT `id`, `sport_id`, `title`, `host_cid`, `host_name`, `buy_in`, `max_players`, `escrow_pot`, `status`, `started_at_unix`, `winner_cid`, `winner_name`, `payout_claimed` FROM `srp_tournaments` WHERE `status` IN (?, ?) ORDER BY `id` DESC LIMIT 20',
        { 'open', 'active' }
    ) or {}
    return {
        enabled = true,
        paidEnabled = isPaidTourneyEnabled(),
        viewerCid = cid,
        isAdmin = exports.srp_security:AssertAdmin(source, 'admin'),
        tournaments = rows,
    }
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
    if buyIn > 0 then
        if not isPaidTourneyEnabled() then
            return { ok = false, message = 'Cash buy-in tournaments are disabled (paidTournamentsEnabled = false). Host a $0 friendly bracket instead.' }
        end
        if not (SRPSportsConfig.replaySupportedSports and SRPSportsConfig.replaySupportedSports[sportId]) then
            return { ok = false, message = 'Buy-in tournaments are restricted to replay-checked sports (bowling, golf).' }
        end
    end
    local maxP = math.max(SRPSportsConfig.minPlayers or 2, math.min(SRPSportsConfig.maxPlayers or 8, math.floor(tonumber(rawMaxPlayers) or 4)))
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end
    if buyIn > 0 and not removeBankNoOverdraft(p, buyIn, 'srp-tourney-create') then
        return { ok = false, message = ('Need $%d bank for your tournament buy-in.'):format(buyIn) }
    end
    local hostName = getCharName(p, source)
    local tid = MySQL.insert.await(
        'INSERT INTO `srp_tournaments` (`sport_id`, `title`, `host_cid`, `host_name`, `buy_in`, `max_players`, `escrow_pot`, `status`, `payout_claimed`) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)',
        { sportId, title, cid, hostName, buyIn, maxP, buyIn, 'open' }
    )
    MySQL.query.await(
        'INSERT INTO `srp_tournament_entries` (`tournament_id`, `citizenid`, `player_name`, `best_score`, `submitted`, `refunded`) VALUES (?, ?, ?, 0, 0, 0)',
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
    local buyIn = math.floor(tonumber(row.buy_in) or 0)
    if buyIn > 0 and not isPaidTourneyEnabled() then
        tourneyLocks[tid] = nil
        return { ok = false, message = 'Cash buy-in tournaments are currently disabled.' }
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
    if buyIn > 0 and not removeBankNoOverdraft(p, buyIn, 'srp-tourney-join-' .. tid) then
        tourneyLocks[tid] = nil
        return { ok = false, message = ('Need $%d bank for entry escrow.'):format(buyIn) }
    end
    local inserted = MySQL.update.await(
        'INSERT IGNORE INTO `srp_tournament_entries` (`tournament_id`, `citizenid`, `player_name`, `best_score`, `submitted`, `refunded`) VALUES (?, ?, ?, 0, 0, 0)',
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
    local row = MySQL.single.await('SELECT `host_cid`, `status`, `title`, `buy_in` FROM `srp_tournaments` WHERE `id` = ?', { tid })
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
    local startedUnix = os.time()
    MySQL.update.await(
        'UPDATE `srp_tournaments` SET `status` = ?, `started_at_unix` = ? WHERE `id` = ? AND `status` = ?',
        { 'active', startedUnix, tid, 'open' }
    )
    return { ok = true, startedAtUnix = startedUnix, message = ('Tournament "%s" is LIVE! Launch your bound attempt inside /tourney.'):format(row.title) }
end)

-- Starts a dedicated session strictly bound to (citizenid, tournamentId, competition window, sportId).
lib.callback.register('srp_sports:startTournamentMatch', function(source, rawId)
    if not isTourneyEnabled() then return { ok = false, message = 'Sports tournaments disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'sports:start') then return { ok = false, message = 'Wait a moment.' } end
    local okId, tid = exports.srp_security:AssertPositiveInt(tonumber(rawId))
    if not okId then return { ok = false, message = 'Invalid tournament.' } end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    local row = MySQL.single.await('SELECT `id`, `sport_id`, `title`, `status`, `started_at_unix`, `buy_in` FROM `srp_tournaments` WHERE `id` = ?', { tid })
    if not row or row.status ~= 'active' then
        return { ok = false, message = 'Tournament is not currently active.' }
    end
    local startUnix = tonumber(row.started_at_unix) or 0
    if startUnix <= 0 or (os.time() - startUnix) > (SRPSportsConfig.tournamentMaxDurationSec or 3600) then
        return { ok = false, message = 'Tournament competition window has expired.' }
    end
    local sdef = SRPSportsConfig.sports[row.sport_id]
    if not sdef or not nearSportVenue(source, sdef) then
        return { ok = false, message = ('Stand at a %s venue to launch your tournament match.'):format(sdef and sdef.label or row.sport_id) }
    end
    local entry = MySQL.single.await(
        'SELECT `submitted` FROM `srp_tournament_entries` WHERE `tournament_id` = ? AND `citizenid` = ?',
        { tid, cid }
    )
    if not entry then return { ok = false, message = 'You are not entered in this tournament.' } end
    if tonumber(entry.submitted) == 1 then
        return { ok = false, message = 'You have already recorded your single official tournament attempt.' }
    end

    local token = mintSession(source, cid, row.sport_id, tid, startUnix)
    return {
        ok = true,
        tournamentId = tid,
        sportId = row.sport_id,
        label = ('[TOURNEY] %s — %s'):format(row.title, sdef.label),
        unit = sdef.unit or 'pts',
        sessionToken = token,
        minDurationMs = sdef.minDurationMs or 4000,
    }
end)

-- Submits the single bound tournament attempt; rejects casual sessions, stale windows, cross-tournament, or mismatched characters.
lib.callback.register('srp_sports:submitTournamentScore', function(source, rawId, rawScore, rawSummary, rawToken, rawProof)
    if not isTourneyEnabled() then return { ok = false, message = 'Sports tournaments disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'sports:score') then return { ok = false, message = 'Rate limited.' } end
    local okId, tid = exports.srp_security:AssertPositiveInt(tonumber(rawId))
    local sess = activeSessions[source]
    activeSessions[source] = nil
    if not okId or not sess or sess.tournamentId ~= tid then
        exports.srp_security:RecordViolation(source, 'sports_unbound_tournament_submit', { tournamentId = tostring(rawId) }, 'high')
        return { ok = false, message = 'Session is not bound to this tournament. Start via /tourney.' }
    end
    local row = MySQL.single.await('SELECT `sport_id`, `status`, `started_at_unix`, `buy_in` FROM `srp_tournaments` WHERE `id` = ?', { tid })
    if not row or row.status ~= 'active' then
        return { ok = false, message = 'Tournament is no longer accepting submissions.' }
    end
    local compStart = tonumber(row.started_at_unix) or 0
    if compStart <= 0 or sess.competitionStartedAt ~= compStart or (sess.startedAtUnix or 0) < compStart or (os.time() - compStart) > (SRPSportsConfig.tournamentMaxDurationSec or 3600) then
        exports.srp_security:RecordViolation(source, 'sports_stale_tournament_session', { tournamentId = tid }, 'high')
        return { ok = false, message = 'Tournament session is stale or outside the eligible period.' }
    end
    local requireReplay = (tonumber(row.buy_in) or 0) > 0
        or (SRPSportsConfig.replaySupportedSports and SRPSportsConfig.replaySupportedSports[row.sport_id] == true and rawProof ~= nil)
    local ok, data = validateSessionAndScore(source, sess, row.sport_id, rawScore, rawToken, rawProof, requireReplay)
    if not ok then return data end

    local updated = MySQL.update.await(
        'UPDATE `srp_tournament_entries` SET `best_score` = ?, `submitted` = 1, `session_token` = ?, `validation_tier` = ? WHERE `tournament_id` = ? AND `citizenid` = ? AND `submitted` = 0',
        { data.score, sess.token, data.tier, tid, data.cid }
    )
    if (tonumber(updated) or 0) ~= 1 then
        return { ok = false, message = 'Your official attempt was already submitted or entry is invalid.' }
    end

    local _, summary = exports.srp_security:AssertString(rawSummary or '', 0, 72)
    MySQL.insert.await(
        'INSERT INTO `srp_sports_stats` (`sport_id`, `citizenid`, `player_name`, `score`, `summary`) VALUES (?, ?, ?, ?, ?)',
        { row.sport_id, data.cid, getCharName(data.player, source), data.score, summary ~= '' and summary or 'tournament' }
    )
    return {
        ok = true,
        score = data.score,
        validationTier = data.tier,
        clientSubmitted = true,
        message = ('Recorded official tournament score: %d (%s).'):format(data.score, data.tier),
    }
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
                    local okCall, okAdd = pcall(function()
                        return target.Functions.AddMoney('bank', buyIn, 'srp-tourney-refund-' .. tid)
                    end)
                    if not okCall or okAdd == false then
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
    for src, s in pairs(activeSessions) do
        if s.tournamentId == tid then activeSessions[src] = nil end
    end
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
        'SELECT `citizenid`, `player_name`, `best_score`, `submitted` FROM `srp_tournament_entries` WHERE `tournament_id` = ? ORDER BY `best_score` DESC, `citizenid` ASC',
        { tid }
    ) or {}
    local top = entries[1]
    local second = entries[2]
    local topScore = top and tonumber(top.submitted) == 1 and tonumber(top.best_score) or 0
    local secondScore = second and tonumber(second.submitted) == 1 and tonumber(second.best_score) or 0
    if topScore <= 0 or secondScore == topScore then
        MySQL.update.await('UPDATE `srp_tournaments` SET `status` = ? WHERE `id` = ? AND `status` = ?', { 'cancelled', tid, 'active' })
        for src, s in pairs(activeSessions) do
            if s.tournamentId == tid then activeSessions[src] = nil end
        end
        local refunded = refundAllEntrants(tid, math.floor(tonumber(row.buy_in) or 0))
        return { ok = true, draw = true, refundedOnline = refunded, message = 'Draw or no official submissions — buy-ins refunded.' }
    end
    local upd = MySQL.update.await(
        'UPDATE `srp_tournaments` SET `status` = ?, `winner_cid` = ?, `winner_name` = ? WHERE `id` = ? AND `status` = ?',
        { 'settled', top.citizenid, top.player_name, tid, 'active' }
    )
    if (tonumber(upd) or 0) ~= 1 then return { ok = false, message = 'Already settled.' } end
    for src, s in pairs(activeSessions) do
        if s.tournamentId == tid then activeSessions[src] = nil end
    end
    local pot = math.floor(tonumber(row.escrow_pot) or 0)
    local paidOnline = false
    if pot > 0 then
        local winner = exports.qbx_core:GetPlayerByCitizenId(top.citizenid)
        if winner then
            local claimed = MySQL.update.await('UPDATE `srp_tournaments` SET `payout_claimed` = 1 WHERE `id` = ? AND `winner_cid` = ? AND `payout_claimed` = 0', { tid, top.citizenid })
            if (tonumber(claimed) or 0) == 1 then
                local okCall, okAdd = pcall(function()
                    return winner.Functions.AddMoney('bank', pot, 'srp-tourney-win-' .. tid)
                end)
                if not okCall or okAdd == false then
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
        if pot > 0 then
            local okCall, okAdd = pcall(function()
                return p.Functions.AddMoney('bank', pot, 'srp-tourney-claim-' .. tid)
            end)
            if not okCall or okAdd == false then
                MySQL.update.await('UPDATE `srp_tournaments` SET `payout_claimed` = 0 WHERE `id` = ?', { tid })
                return { ok = false, message = 'Bank error; prize preserved for retry.' }
            end
        end
        return { ok = true, amount = pot, message = ('Claimed $%d tournament prize!'):format(pot) }
    end
    if row.status == 'cancelled' then
        local buyIn = math.floor(tonumber(row.buy_in) or 0)
        local upd = MySQL.update.await('UPDATE `srp_tournament_entries` SET `refunded` = 1 WHERE `tournament_id` = ? AND `citizenid` = ? AND `refunded` = 0', { tid, cid })
        if (tonumber(upd) or 0) ~= 1 then return { ok = false, message = 'No pending refund.' } end
        if buyIn > 0 then
            local okCall, okAdd = pcall(function()
                return p.Functions.AddMoney('bank', buyIn, 'srp-tourney-refund-' .. tid)
            end)
            if not okCall or okAdd == false then
                MySQL.update.await('UPDATE `srp_tournament_entries` SET `refunded` = 0 WHERE `tournament_id` = ? AND `citizenid` = ?', { tid, cid })
                return { ok = false, message = 'Bank error; refund preserved.' }
            end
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
                `started_at_unix` BIGINT UNSIGNED NULL,
                `winner_cid` VARCHAR(50) NULL,
                `winner_name` VARCHAR(80) NULL,
                `payout_claimed` TINYINT(1) NOT NULL DEFAULT 0,
                `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (`id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await('ALTER TABLE `srp_tournaments` ADD COLUMN IF NOT EXISTS `started_at_unix` BIGINT UNSIGNED NULL')
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_tournament_entries` (
                `tournament_id` BIGINT UNSIGNED NOT NULL,
                `citizenid` VARCHAR(50) NOT NULL,
                `player_name` VARCHAR(80) NOT NULL,
                `best_score` INT UNSIGNED NOT NULL DEFAULT 0,
                `submitted` TINYINT(1) NOT NULL DEFAULT 0,
                `session_token` VARCHAR(64) NULL,
                `validation_tier` VARCHAR(24) NULL,
                `refunded` TINYINT(1) NOT NULL DEFAULT 0,
                `joined_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (`tournament_id`, `citizenid`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await('ALTER TABLE `srp_tournament_entries` ADD COLUMN IF NOT EXISTS `submitted` TINYINT(1) NOT NULL DEFAULT 0')
        MySQL.query.await('ALTER TABLE `srp_tournament_entries` ADD COLUMN IF NOT EXISTS `session_token` VARCHAR(64) NULL')
        MySQL.query.await('ALTER TABLE `srp_tournament_entries` ADD COLUMN IF NOT EXISTS `validation_tier` VARCHAR(24) NULL')
    end)
    if ok then
        print('[srp_sports] Ready (Bowling, 8-Ball Pool, Golf, Basketball, Tennis — /sports, /tourney).')
    else
        print('[srp_sports] WARNING: Schema check failed: ' .. tostring(err))
    end
end)

exports('ReplayBowlingRolls', replayBowlingRolls)
exports('ReplayGolfStrokes', replayGolfStrokes)
