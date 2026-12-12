-- Server-authoritative arcade sessions/leaderboards + community events / car meets.

local activeArcadeSessions = {} -- [src] = { gameId, startedAt, token }
local arcadeTokenSeq = 0
local activeEvents = {}         -- [eventId] = { id, title, desc, category, sprite, color, hostName, hostSrc, coords, rsvps = { [cid]=true }, createdAt }
local nextEventId = 1
local activeSeason = 'none'
local seasonalInFlight = {}     -- ['season:spot:cid'] = true
local calendarRsvpLocks = {}    -- [scheduledId] = true
local activeScheduledLinks = {} -- [scheduledId] = { eventId = number, hasWeatherOverride = boolean }
local savedPreDrillWeather = nil

local schedCatByValue = {}
for i = 1, #(SRPLeisureConfig.scheduledCategories or {}) do
    schedCatByValue[SRPLeisureConfig.scheduledCategories[i].value] = SRPLeisureConfig.scheduledCategories[i]
end

local function isCalendarEnabled()
    local ok, val = pcall(function()
        return exports.srp_config and exports.srp_config:GetFeatureFlag(SRPLeisureConfig.scheduledEventsFlag or 'scheduledEventsEnabled')
    end)
    return ok and val == true
end

local function copyWeatherState(w)
    if type(w) ~= 'table' then return nil end
    local copy = {}
    for k, v in pairs(w) do copy[k] = v end
    return copy
end

local function restorePreDrillWeatherIfIdle()
    if not savedPreDrillWeather then return end
    for _, link in pairs(activeScheduledLinks) do
        if link.hasWeatherOverride then
            return
        end
    end
    if type(GlobalState) == 'table' then
        GlobalState.weather = copyWeatherState(savedPreDrillWeather)
    end
    savedPreDrillWeather = nil
end

local function decodeRsvpList(raw)
    if type(raw) ~= 'string' or raw == '' then return {} end
    local ok, parsed = pcall(json.decode, raw)
    if not ok or type(parsed) ~= 'table' then return {} end
    local list = {}
    local seen = {}
    for i = 1, #parsed do
        local cid = tostring(parsed[i])
        if cid ~= '' and not seen[cid] then
            seen[cid] = true
            list[#list + 1] = cid
        end
    end
    return list
end

local spotById = {}
for i = 1, #(SRPLeisureConfig.scavengerSpots or {}) do
    spotById[SRPLeisureConfig.scavengerSpots[i].id] = SRPLeisureConfig.scavengerSpots[i]
end

local catByValue = {}
for i = 1, #SRPLeisureConfig.eventCategories do
    catByValue[SRPLeisureConfig.eventCategories[i].value] = SRPLeisureConfig.eventCategories[i]
end

local function nearAnyArcade(src)
    for i = 1, #SRPLeisureConfig.arcadeLocations do
        local loc = SRPLeisureConfig.arcadeLocations[i]
        if exports.srp_security:AssertNearCoords(src, loc.coords, loc.radius + 4.0) then
            return true, loc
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

lib.callback.register('srp_leisure:startArcade', function(source, gameId)
    if not exports.srp_security:CheckRateLimit(source, 'leisure:arcade_start') then
        return { ok = false, message = 'Wait a moment before inserting another coin.' }
    end
    local okG, cleanGame = exports.srp_security:AssertString(gameId, 1, 24)
    local gdef = okG and SRPLeisureConfig.games[cleanGame] or nil
    if not gdef then return { ok = false, message = 'Unknown arcade game.' } end

    if not nearAnyArcade(source) then
        return { ok = false, message = 'Visit an Arcade Cabinet first (check /arcade for GPS).' }
    end

    local player = exports.qbx_core:GetPlayer(source)
    if not player or not player.PlayerData then return { ok = false, message = 'Character not loaded.' } end

    local fee = SRPLeisureConfig.arcadeCoinFee or 25
    if fee > 0 then
        local bankBal = (player.Functions and player.Functions.GetMoney and player.Functions.GetMoney('bank'))
            or (player.PlayerData and player.PlayerData.money and player.PlayerData.money.bank)
        local paid = player.Functions.RemoveMoney('cash', fee, 'srp-arcade-' .. cleanGame)
            or (type(bankBal) == 'number' and bankBal >= fee and player.Functions.RemoveMoney('bank', fee, 'srp-arcade-' .. cleanGame))
        if not paid then
            return { ok = false, message = ('Need $%d for an arcade token.'):format(fee) }
        end
        if GetResourceState('srp_telemetry') == 'started' then
            pcall(function() exports.srp_telemetry:LogSink('arcade_token', fee, player.PlayerData.citizenid) end)
        end
    end

    arcadeTokenSeq = arcadeTokenSeq + 1
    local startedAt = GetGameTimer()
    local token = ('arc_%d_%d_%d'):format(source, startedAt, arcadeTokenSeq)
    activeArcadeSessions[source] = { gameId = cleanGame, citizenid = player.PlayerData.citizenid, startedAt = startedAt, token = token }
    return {
        ok = true,
        gameId = cleanGame,
        label = gdef.label,
        fee = fee,
        sessionToken = token,
        minDurationMs = gdef.minDurationMs or 3000,
    }
end)

lib.callback.register('srp_leisure:submitScore', function(source, gameId, rawScore, rawToken)
    if not exports.srp_security:CheckRateLimit(source, 'leisure:arcade_score') then
        return { ok = false, message = 'Rate limited.' }
    end
    local sess = activeArcadeSessions[source]
    activeArcadeSessions[source] = nil
    local player = exports.qbx_core:GetPlayer(source)
    if not player or not player.PlayerData then return { ok = false, message = 'Character not loaded.' } end
    if not sess or sess.gameId ~= gameId or sess.citizenid ~= player.PlayerData.citizenid then
        exports.srp_security:RecordViolation(source, 'arcade_no_active_session', { gameId = tostring(gameId) }, 'warn')
        return { ok = false, message = 'No active arcade session for this character.' }
    end
    if type(rawToken) ~= 'string' or rawToken ~= sess.token then
        exports.srp_security:RecordViolation(source, 'arcade_invalid_token', { gameId = tostring(gameId) }, 'high')
        return { ok = false, message = 'Invalid or missing session token.' }
    end

    local gdef = SRPLeisureConfig.games[gameId]
    if not gdef then return { ok = false } end

    local elapsedMs = GetGameTimer() - (sess.startedAt or 0)
    local minMs = gdef.minDurationMs or 3000
    if elapsedMs < minMs then
        exports.srp_security:RecordViolation(source, 'arcade_score_too_fast', { gameId = gameId, elapsedMs = elapsedMs, minMs = minMs }, 'high')
        return { ok = false, message = 'Session duration too short.' }
    end

    local okScore, score = exports.srp_security:AssertPositiveInt(math.floor(tonumber(rawScore) or 0), gdef.maxScore)
    if not okScore then
        return { ok = false, message = 'Score not recorded.' }
    end

    local maxPerSec = gdef.maxScorePerSec or 120
    local plausibleCap = math.ceil((elapsedMs / 1000.0) * maxPerSec)
    if score > plausibleCap then
        exports.srp_security:RecordViolation(source, 'arcade_score_rate_implausible', { gameId = gameId, score = score, elapsedMs = elapsedMs, cap = plausibleCap }, 'high')
        return { ok = false, message = 'Score rate exceeded plausibility limit.' }
    end

    MySQL.insert.await(
        'INSERT INTO `srp_arcade_scores` (`game_id`, `citizenid`, `player_name`, `score`) VALUES (?, ?, ?, ?)',
        { gameId, player.PlayerData.citizenid, getCharName(player, source), score }
    )
    -- NOTE: Client-submitted casual score gated by nonce/timing/rate only — NOT classified as server-proven.
    return { ok = true, score = score, clientSubmitted = true, validationTier = 'plausibility_checked', elapsedMs = elapsedMs }
end)

lib.callback.register('srp_leisure:getLeaderboard', function(_, gameId)
    if not SRPLeisureConfig.games[gameId] then return {} end
    return MySQL.query.await(
        'SELECT `player_name`, `score`, `created_at` FROM `srp_arcade_scores` WHERE `game_id` = ? ORDER BY `score` DESC, `id` ASC LIMIT 10',
        { gameId }
    ) or {}
end)

-- ============================================================================
-- Community Events & Car Meets (/events)
-- ============================================================================
local function serializeEvents(viewerCid)
    local list = {}
    for _, ev in pairs(activeEvents) do
        local count = 0
        for _ in pairs(ev.rsvps) do count = count + 1 end
        list[#list + 1] = {
            id = ev.id,
            title = ev.title,
            description = ev.description,
            category = ev.category,
            categoryLabel = ev.categoryLabel,
            sprite = ev.sprite,
            color = ev.color,
            hostName = ev.hostName,
            hostCid = ev.hostCid,
            coords = ev.coords,
            rsvpCount = count,
            isRsvped = viewerCid and ev.rsvps[viewerCid] == true or false,
        }
    end
    table.sort(list, function(a, b) return a.id < b.id end)
    return list
end

local function broadcastEventSync()
    TriggerClientEvent('srp_leisure:client:syncEvents', -1, serializeEvents(nil))
end

lib.callback.register('srp_leisure:getEvents', function(source)
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid or nil
    return {
        events = serializeEvents(cid),
        viewerCid = cid,
        isAdmin = exports.srp_security:AssertAdmin(source, 'admin'),
    }
end)

lib.callback.register('srp_leisure:createEvent', function(source, rawTitle, rawDesc, rawCat)
    if not exports.srp_security:CheckRateLimit(source, 'leisure:event') then
        return { ok = false, message = 'Wait a moment.' }
    end
    local count = 0
    for _ in pairs(activeEvents) do count = count + 1 end
    if count >= (SRPLeisureConfig.maxActiveEvents or 5) then
        return { ok = false, message = 'Maximum active city events reached.' }
    end

    local okT, title = exports.srp_security:AssertString(rawTitle, 3, 48)
    if not okT then return { ok = false, message = 'Title must be 3–48 characters.' } end
    local okD, desc = exports.srp_security:AssertString(rawDesc, 4, 160)
    if not okD then return { ok = false, message = 'Description must be 4–160 characters.' } end
    local cat = catByValue[rawCat] or SRPLeisureConfig.eventCategories[1]

    local player = exports.qbx_core:GetPlayer(source)
    if not player or not player.PlayerData then return { ok = false, message = 'Character not loaded.' } end
    local ped = GetPlayerPed(source)
    if not ped or ped == 0 or not DoesEntityExist(ped) then return { ok = false, message = 'Invalid position.' } end
    local pos = GetEntityCoords(ped)

    local id = nextEventId
    nextEventId = nextEventId + 1
    local hostName = getCharName(player, source)
    activeEvents[id] = {
        id = id,
        title = title,
        description = desc,
        category = cat.value,
        categoryLabel = cat.label,
        sprite = cat.sprite,
        color = cat.color,
        hostName = hostName,
        hostCid = player.PlayerData.citizenid,
        coords = { x = pos.x, y = pos.y, z = pos.z },
        rsvps = { [player.PlayerData.citizenid] = true },
    }

    broadcastEventSync()
    TriggerClientEvent('ox_lib:notify', -1, {
        title = ('City Event: %s'):format(title),
        description = ('[%s] Hosted by %s — type /%s to RSVP & set GPS!'):format(cat.label, hostName, SRPLeisureConfig.eventsCommand),
        type = 'inform',
        duration = 10000,
    })
    if GetResourceState('srp_civic_rep') == 'started' then
        pcall(function() exports.srp_civic_rep:RecordPositiveAction(source, 'event_host', 12) end)
    end
    return { ok = true, id = id, message = ('Published "%s" to all citizens!'):format(title) }
end)

lib.callback.register('srp_leisure:toggleRsvp', function(source, rawId)
    if not exports.srp_security:CheckRateLimit(source, 'leisure:event') then return { ok = false } end
    local okId, id = exports.srp_security:AssertPositiveInt(tonumber(rawId))
    local ev = okId and activeEvents[id] or nil
    if not ev then return { ok = false, message = 'Event ended.' } end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return { ok = false } end

    if ev.rsvps[cid] then
        ev.rsvps[cid] = nil
        return { ok = true, rsvped = false, message = 'Removed RSVP.' }
    else
        ev.rsvps[cid] = true
        return { ok = true, rsvped = true, message = ('RSVP confirmed for "%s"!'):format(ev.title) }
    end
end)

lib.callback.register('srp_leisure:endEvent', function(source, rawId)
    local okId, id = exports.srp_security:AssertPositiveInt(tonumber(rawId))
    local ev = okId and activeEvents[id] or nil
    if not ev then return { ok = false, message = 'Event not found.' } end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if ev.hostCid ~= cid and not exports.srp_security:AssertAdmin(source, 'admin') then
        return { ok = false, message = 'Only the host or an admin can end this event.' }
    end
    activeEvents[id] = nil
    for schedId, link in pairs(activeScheduledLinks) do
        if link.eventId == id then
            activeScheduledLinks[schedId] = nil
            MySQL.update.await('UPDATE `srp_scheduled_events` SET `status` = ? WHERE `id` = ?', { 'ended', schedId })
        end
    end
    restorePreDrillWeatherIfIdle()
    broadcastEventSync()
    return { ok = true, message = 'Event ended and map blip cleared.' }
end)

-- ============================================================================
-- Seasonal Event Pack (admin /season + collectible scavenger hunt /seasonal)
-- Syncs weather via Renewed-Weathersync GlobalState.weather contract.
-- ============================================================================
local function setActiveSeason(source, seasonKey)
    if source ~= 0 and not exports.srp_security:AssertAdmin(source, 'admin') then
        exports.srp_security:RecordViolation(source, 'leisure_unauthorized_season', { season = tostring(seasonKey) }, 'warn')
        return { ok = false, message = 'Admin permission required.' }
    end
    local key = tostring(seasonKey or ''):lower()
    local def = SRPLeisureConfig.seasons and SRPLeisureConfig.seasons[key] or nil
    if not def then
        return { ok = false, message = 'Valid seasons: none, winter, summer, halloween, holiday.' }
    end
    activeSeason = key

    if type(GlobalState) == 'table' then
        GlobalState.weather = {
            weather = def.weather,
            time = key == 'none' and 30 or 999999,
            hasSnow = def.hasSnow == true,
            windSpeed = def.wind or 0.1,
            windDirection = 0.0,
            isRain = false,
        }
    end
    TriggerClientEvent('srp_leisure:client:seasonChanged', -1, activeSeason, def.label)
    TriggerClientEvent('ox_lib:notify', -1, {
        title = 'Seasonal Event Pack',
        description = key == 'none'
            and 'Seasonal event ended — normal Los Santos weather restored.'
            or ('%s is LIVE! Type /%s to join the Scavenger Hunt!'):format(def.label, SRPLeisureConfig.seasonalCommand),
        type = 'inform',
        duration = 10000,
    })
    exports.srp_security:LogAudit({
        severity = 'info',
        category = 'leisure',
        rule = 'season_changed',
        source = source,
        details = { season = key, weather = def.weather, hasSnow = def.hasSnow == true },
    })
    return { ok = true, season = key, label = def.label, message = ('Season set to %s (%s).'):format(def.label, def.weather) }
end

RegisterCommand(SRPLeisureConfig.seasonAdminCommand or 'season', function(source, args)
    local res = setActiveSeason(source, args and args[1])
    if source == 0 then
        print('[srp_leisure] ' .. tostring(res.message))
    else
        TriggerClientEvent('ox_lib:notify', source, { title = 'Season Control', description = res.message, type = res.ok and 'success' or 'error' })
    end
end, false)

lib.callback.register('srp_leisure:setSeason', function(source, seasonKey)
    return setActiveSeason(source, seasonKey)
end)

lib.callback.register('srp_leisure:getSeasonalState', function(source)
    local def = SRPLeisureConfig.seasons[activeSeason] or SRPLeisureConfig.seasons.none
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid or nil
    local claimed = {}
    local claimedCount = 0
    if activeSeason ~= 'none' and cid then
        local rows = MySQL.query.await(
            'SELECT `spot_id` FROM `srp_seasonal_claims` WHERE `season_key` = ? AND `citizenid` = ?',
            { activeSeason, cid }
        ) or {}
        for i = 1, #rows do
            claimed[rows[i].spot_id] = true
            claimedCount = claimedCount + 1
        end
    end
    return {
        season = activeSeason,
        label = def.label,
        active = activeSeason ~= 'none',
        claimed = claimed,
        claimedCount = claimedCount,
        totalSpots = #(SRPLeisureConfig.scavengerSpots or {}),
        rewardPerSpot = SRPLeisureConfig.seasonalRewardPerSpot or 250,
        completionBonus = SRPLeisureConfig.seasonalCompletionBonus or 750,
        isAdmin = exports.srp_security:AssertAdmin(source, 'admin'),
    }
end)

lib.callback.register('srp_leisure:claimSeasonalSpot', function(source, rawSpotId)
    if not exports.srp_security:CheckRateLimit(source, 'leisure:seasonal') then
        return { ok = false, message = 'Slow down a moment.' }
    end
    if activeSeason == 'none' then
        return { ok = false, message = 'No seasonal scavenger hunt is currently active.' }
    end
    local spot = type(rawSpotId) == 'string' and spotById[rawSpotId] or nil
    if not spot then return { ok = false, message = 'Unknown collectible spot.' } end

    if not exports.srp_security:AssertNearCoords(source, spot.coords, 18.0) then
        return { ok = false, message = ('Move closer to %s to claim this collectible.'):format(spot.label) }
    end

    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    local lockKey = activeSeason .. ':' .. spot.id .. ':' .. cid
    if seasonalInFlight[lockKey] then
        return { ok = false, message = 'Claim already in progress.' }
    end
    seasonalInFlight[lockKey] = true

    local existing = MySQL.single.await(
        'SELECT `spot_id` FROM `srp_seasonal_claims` WHERE `season_key` = ? AND `spot_id` = ? AND `citizenid` = ?',
        { activeSeason, spot.id, cid }
    )
    if existing then
        seasonalInFlight[lockKey] = nil
        return { ok = false, message = 'You already claimed this seasonal collectible!' }
    end

    local inserted = MySQL.update.await(
        'INSERT IGNORE INTO `srp_seasonal_claims` (`season_key`, `spot_id`, `citizenid`) VALUES (?, ?, ?)',
        { activeSeason, spot.id, cid }
    )
    if (tonumber(inserted) or 0) ~= 1 then
        seasonalInFlight[lockKey] = nil
        return { ok = false, message = 'You already claimed this seasonal collectible!' }
    end

    local cntRow = MySQL.single.await(
        'SELECT COUNT(*) AS cnt FROM `srp_seasonal_claims` WHERE `season_key` = ? AND `citizenid` = ?',
        { activeSeason, cid }
    )
    local found = cntRow and tonumber(cntRow.cnt) or 1
    local total = #(SRPLeisureConfig.scavengerSpots or {})
    local reward = SRPLeisureConfig.seasonalRewardPerSpot or 250
    local completedAll = (found >= total)
    if completedAll then
        reward = reward + (SRPLeisureConfig.seasonalCompletionBonus or 750)
    end

    local paid = player.Functions.AddMoney('bank', reward, 'srp-seasonal-' .. activeSeason)
    if paid == false then
        MySQL.update.await(
            'DELETE FROM `srp_seasonal_claims` WHERE `season_key` = ? AND `spot_id` = ? AND `citizenid` = ?',
            { activeSeason, spot.id, cid }
        )
        seasonalInFlight[lockKey] = nil
        return { ok = false, message = 'Bank payout failed; collectible was not consumed.' }
    end
    seasonalInFlight[lockKey] = nil
    if GetResourceState('srp_telemetry') == 'started' then
        pcall(function() exports.srp_telemetry:LogFaucet('seasonal_' .. activeSeason, reward, cid, false) end)
    end

    return {
        ok = true,
        reward = reward,
        found = found,
        total = total,
        completedAll = completedAll,
        message = completedAll
            and ('Found %s (%d/%d) — ALL COMPLETE! +$%d bank bonus!'):format(spot.label, found, total, reward)
            or ('Found %s (%d/%d)! +$%d bank reward.'):format(spot.label, found, total, reward),
    }
end)

AddEventHandler('QBCore:Server:OnPlayerUnload', function(src)
    local s = tonumber(src)
    if s then activeArcadeSessions[s] = nil end
end)

AddEventHandler('playerDropped', function()
    activeArcadeSessions[source] = nil
end)

MySQL.ready(function()
    local ok, err = pcall(function()
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_arcade_scores` (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                `game_id` VARCHAR(24) NOT NULL,
                `citizenid` VARCHAR(50) NOT NULL,
                `player_name` VARCHAR(80) NOT NULL,
                `score` INT UNSIGNED NOT NULL,
                PRIMARY KEY (`id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_arcade_top` ON `srp_arcade_scores` (`game_id`, `score`)')
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_seasonal_claims` (
                `season_key` VARCHAR(24) NOT NULL,
                `spot_id` VARCHAR(32) NOT NULL,
                `citizenid` VARCHAR(50) NOT NULL,
                `claimed_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (`season_key`, `spot_id`, `citizenid`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_scheduled_events` (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                `title` VARCHAR(64) NOT NULL,
                `description` VARCHAR(220) NOT NULL,
                `category` VARCHAR(24) NOT NULL,
                `starts_at_label` VARCHAR(48) NOT NULL,
                `coords_x` DOUBLE NOT NULL DEFAULT 198.4,
                `coords_y` DOUBLE NOT NULL DEFAULT -935.2,
                `coords_z` DOUBLE NOT NULL DEFAULT 30.7,
                `host_cid` VARCHAR(50) NOT NULL,
                `host_name` VARCHAR(80) NOT NULL,
                `rsvp_cids` TEXT NOT NULL,
                `status` VARCHAR(16) NOT NULL DEFAULT 'scheduled',
                `weather_preset` VARCHAR(24) NULL,
                `meta_json` TEXT NULL,
                PRIMARY KEY (`id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_sched_status` ON `srp_scheduled_events` (`status`, `id`)')
    end)
    if ok then
        print('[srp_leisure] Ready (3 NUI arcade games + /events car meets + /seasonal hunt + unified /calendar).')
    else
        print('[srp_leisure] WARNING: Schema check failed: ' .. tostring(err))
    end
end)

-- ============================================================================
-- Unified Scheduled Event Calendar, City Cup & Safe Drills (/calendar, Workstream K)
-- Feature-flagged OFF by default via srp_config scheduledEventsEnabled.
-- ============================================================================
lib.callback.register('srp_leisure:getCalendar', function(source)
    if not isCalendarEnabled() then
        return { enabled = false, message = 'Scheduled city calendar is currently disabled.' }
    end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid or nil
    local rows = MySQL.query.await(
        'SELECT `id`, `title`, `description`, `category`, `starts_at_label`, `coords_x`, `coords_y`, `coords_z`, `host_cid`, `host_name`, `rsvp_cids`, `status`, `weather_preset`, `meta_json` FROM `srp_scheduled_events` WHERE `status` IN (?, ?) ORDER BY `id` ASC LIMIT 25',
        { 'scheduled', 'active' }
    ) or {}
    local entries = {}
    for i = 1, #rows do
        local r = rows[i]
        local cat = schedCatByValue[r.category] or { label = r.category, sprite = 304, color = 2 }
        local rsvps = decodeRsvpList(r.rsvp_cids)
        local isRsvped = false
        for j = 1, #rsvps do
            if cid and rsvps[j] == cid then isRsvped = true break end
        end
        entries[#entries + 1] = {
            id = tonumber(r.id),
            title = r.title,
            description = r.description,
            category = r.category,
            categoryLabel = cat.label,
            startsAt = r.starts_at_label,
            coords = { x = tonumber(r.coords_x) or 198.4, y = tonumber(r.coords_y) or -935.2, z = tonumber(r.coords_z) or 30.7 },
            hostCid = r.host_cid,
            hostName = r.host_name,
            rsvpCount = #rsvps,
            isRsvped = isRsvped,
            status = r.status,
            weatherPreset = r.weather_preset,
            metaJson = r.meta_json,
        }
    end
    return {
        enabled = true,
        viewerCid = cid,
        isAdmin = exports.srp_security:AssertAdmin(source, 'admin'),
        entries = entries,
    }
end)

lib.callback.register('srp_leisure:scheduleEvent', function(source, rawTitle, rawDesc, rawCat, rawStartsAt, rawWeatherPreset)
    if not isCalendarEnabled() then
        return { ok = false, message = 'Scheduled city calendar is currently disabled.' }
    end
    if not exports.srp_security:CheckRateLimit(source, 'leisure:calendar') then
        return { ok = false, message = 'Wait a moment before scheduling another event.' }
    end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    local cat = type(rawCat) == 'string' and schedCatByValue[rawCat] or nil
    if not cat then return { ok = false, message = 'Invalid event category.' } end

    local isAdmin = exports.srp_security:AssertAdmin(source, 'admin')
    if cat.adminOnly and not isAdmin then
        exports.srp_security:RecordViolation(source, 'leisure_unauthorized_schedule', { category = cat.value }, 'warn')
        return { ok = false, message = 'Admin permission required to schedule this category.' }
    end

    local okT, title
    local okD, desc
    local metaJson = nil
    if cat.value == 'city_cup' and (rawTitle == nil or rawTitle == '') then
        title = SRPLeisureConfig.cityCupTemplate.title
        desc = SRPLeisureConfig.cityCupTemplate.description
        metaJson = json.encode({ stages = SRPLeisureConfig.cityCupTemplate.stages })
        okT, okD = true, true
    else
        okT, title = exports.srp_security:AssertString(rawTitle, 3, 60)
        okD, desc = exports.srp_security:AssertString(rawDesc, 4, 210)
        if cat.value == 'city_cup' then
            metaJson = json.encode({ stages = SRPLeisureConfig.cityCupTemplate.stages })
        end
    end
    if not okT then return { ok = false, message = 'Title must be 3–60 characters.' } end
    if not okD then return { ok = false, message = 'Description must be 4–210 characters.' } end

    local okS, startsAt = exports.srp_security:AssertString(rawStartsAt, 3, 44)
    if not okS then return { ok = false, message = 'Schedule time label must be 3–44 characters (e.g. "Friday 9:00 PM EST").' } end

    local weatherPreset = nil
    if cat.value == 'disaster_drill' and type(rawWeatherPreset) == 'string' and rawWeatherPreset ~= '' then
        if not (SRPLeisureConfig.drillWeatherPresets and SRPLeisureConfig.drillWeatherPresets[rawWeatherPreset]) then
            return { ok = false, message = 'Unknown drill weather preset.' }
        end
        weatherPreset = rawWeatherPreset
    end

    local openRows = MySQL.query.await(
        'SELECT `id` FROM `srp_scheduled_events` WHERE `status` IN (?, ?)',
        { 'scheduled', 'active' }
    ) or {}
    if #openRows >= (SRPLeisureConfig.maxScheduledEvents or 25) then
        return { ok = false, message = 'Calendar has reached maximum open scheduled events.' }
    end

    local cx, cy, cz = 198.4, -935.2, 30.7
    local ped = GetPlayerPed(source)
    if ped and ped ~= 0 and DoesEntityExist(ped) then
        local pos = GetEntityCoords(ped)
        cx, cy, cz = pos.x, pos.y, pos.z
    end

    local hostName = getCharName(player, source)
    local rsvpJson = json.encode({ cid })
    local id = MySQL.insert.await(
        'INSERT INTO `srp_scheduled_events` (`title`, `description`, `category`, `starts_at_label`, `coords_x`, `coords_y`, `coords_z`, `host_cid`, `host_name`, `rsvp_cids`, `status`, `weather_preset`, `meta_json`) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
        { title, desc, cat.value, startsAt, cx, cy, cz, cid, hostName, rsvpJson, 'scheduled', weatherPreset, metaJson }
    )
    return {
        ok = true,
        id = id,
        title = title,
        message = ('Scheduled "%s" (%s) for %s.'):format(title, cat.label, startsAt),
    }
end)

lib.callback.register('srp_leisure:toggleCalendarRsvp', function(source, rawId)
    if not isCalendarEnabled() then
        return { ok = false, message = 'Scheduled city calendar is currently disabled.' }
    end
    if not exports.srp_security:CheckRateLimit(source, 'leisure:calendar') then
        return { ok = false, message = 'Wait a moment.' }
    end
    local okId, id = exports.srp_security:AssertPositiveInt(tonumber(rawId))
    if not okId then return { ok = false, message = 'Invalid event ID.' } end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end
    if calendarRsvpLocks[id] then return { ok = false, message = 'Busy, retry shortly.' } end
    calendarRsvpLocks[id] = true

    local row = MySQL.single.await(
        'SELECT `id`, `title`, `rsvp_cids`, `status` FROM `srp_scheduled_events` WHERE `id` = ?',
        { id }
    )
    if not row or (row.status ~= 'scheduled' and row.status ~= 'active') then
        calendarRsvpLocks[id] = nil
        return { ok = false, message = 'Scheduled event is no longer open.' }
    end

    local list = decodeRsvpList(row.rsvp_cids)
    local nextList = {}
    local removed = false
    for i = 1, #list do
        if list[i] == cid then
            removed = true
        else
            nextList[#nextList + 1] = list[i]
        end
    end
    if not removed then
        nextList[#nextList + 1] = cid
    end
    MySQL.update.await(
        'UPDATE `srp_scheduled_events` SET `rsvp_cids` = ? WHERE `id` = ?',
        { json.encode(nextList), id }
    )
    calendarRsvpLocks[id] = nil
    return {
        ok = true,
        rsvped = not removed,
        rsvpCount = #nextList,
        message = removed and 'RSVP cancelled.' or ('RSVP confirmed for "%s" (%d signed up).'):format(row.title, #nextList),
    }
end)

lib.callback.register('srp_leisure:activateScheduledEvent', function(source, rawId)
    if not isCalendarEnabled() then
        return { ok = false, message = 'Scheduled city calendar is currently disabled.' }
    end
    if not exports.srp_security:AssertAdmin(source, 'admin') then
        return { ok = false, message = 'Admin permission required to launch a scheduled event.' }
    end
    local okId, id = exports.srp_security:AssertPositiveInt(tonumber(rawId))
    if not okId then return { ok = false, message = 'Invalid event ID.' } end
    local row = MySQL.single.await(
        'SELECT `id`, `title`, `description`, `category`, `coords_x`, `coords_y`, `coords_z`, `host_cid`, `host_name`, `rsvp_cids`, `status`, `weather_preset` FROM `srp_scheduled_events` WHERE `id` = ?',
        { id }
    )
    if not row or row.status ~= 'scheduled' then
        return { ok = false, message = 'Event is not in scheduled status.' }
    end
    local updated = MySQL.update.await(
        'UPDATE `srp_scheduled_events` SET `status` = ? WHERE `id` = ? AND `status` = ?',
        { 'active', id, 'scheduled' }
    )
    if (tonumber(updated) or 0) ~= 1 then
        return { ok = false, message = 'Event could not be activated.' }
    end

    local cat = schedCatByValue[row.category] or { value = row.category, label = row.category, sprite = 304, color = 2 }
    local rsvpMap = {}
    local rsvpList = decodeRsvpList(row.rsvp_cids)
    for i = 1, #rsvpList do rsvpMap[rsvpList[i]] = true end

    local liveId = nextEventId
    nextEventId = nextEventId + 1
    activeEvents[liveId] = {
        id = liveId,
        title = row.title,
        description = row.description,
        category = cat.value,
        categoryLabel = cat.label,
        sprite = cat.sprite,
        color = cat.color,
        hostName = row.host_name,
        hostCid = row.host_cid,
        coords = { x = tonumber(row.coords_x) or 198.4, y = tonumber(row.coords_y) or -935.2, z = tonumber(row.coords_z) or 30.7 },
        rsvps = rsvpMap,
    }

    local weatherApplied = false
    local preset = row.weather_preset and SRPLeisureConfig.drillWeatherPresets and SRPLeisureConfig.drillWeatherPresets[row.weather_preset] or nil
    if preset and type(GlobalState) == 'table' then
        if not savedPreDrillWeather then
            savedPreDrillWeather = copyWeatherState(GlobalState.weather) or { weather = 'CLEAR', time = 30, hasSnow = false, windSpeed = 0.1, windDirection = 0.0, isRain = false }
        end
        GlobalState.weather = {
            weather = preset.weather,
            time = 999999,
            hasSnow = preset.hasSnow == true,
            windSpeed = preset.wind or 0.5,
            windDirection = 0.0,
            isRain = preset.isRain == true,
        }
        weatherApplied = true
    end

    activeScheduledLinks[id] = { eventId = liveId, hasWeatherOverride = weatherApplied }
    broadcastEventSync()
    TriggerClientEvent('ox_lib:notify', -1, {
        title = ('Now Live: %s'):format(row.title),
        description = ('[%s] Open /%s or /%s for GPS waypoint.'):format(cat.label, SRPLeisureConfig.calendarCommand, SRPLeisureConfig.eventsCommand),
        type = 'inform',
        duration = 10000,
    })
    return { ok = true, liveEventId = liveId, weatherApplied = weatherApplied, message = ('Launched "%s" live!'):format(row.title) }
end)

lib.callback.register('srp_leisure:endScheduledEvent', function(source, rawId)
    if not isCalendarEnabled() then
        return { ok = false, message = 'Scheduled city calendar is currently disabled.' }
    end
    local okId, id = exports.srp_security:AssertPositiveInt(tonumber(rawId))
    if not okId then return { ok = false, message = 'Invalid event ID.' } end
    local row = MySQL.single.await(
        'SELECT `id`, `title`, `host_cid`, `status` FROM `srp_scheduled_events` WHERE `id` = ?',
        { id }
    )
    if not row or (row.status ~= 'scheduled' and row.status ~= 'active') then
        return { ok = false, message = 'Event already closed.' }
    end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if row.host_cid ~= cid and not exports.srp_security:AssertAdmin(source, 'admin') then
        return { ok = false, message = 'Only the host or an admin can close this scheduled event.' }
    end
    local nextStatus = row.status == 'active' and 'ended' or 'cancelled'
    MySQL.update.await(
        'UPDATE `srp_scheduled_events` SET `status` = ? WHERE `id` = ?',
        { nextStatus, id }
    )
    local link = activeScheduledLinks[id]
    activeScheduledLinks[id] = nil
    if link and link.eventId then
        activeEvents[link.eventId] = nil
        broadcastEventSync()
    end
    restorePreDrillWeatherIfIdle()
    return { ok = true, status = nextStatus, weatherRestored = savedPreDrillWeather == nil, message = ('Event "%s" marked %s.'):format(row.title, nextStatus) }
end)

AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    activeScheduledLinks = {}
    restorePreDrillWeatherIfIdle()
end)

exports('GetActiveSeason', function() return activeSeason end)
exports('GetActiveEventCount', function()
    local n = 0
    for _ in pairs(activeEvents) do n = n + 1 end
    return n
end)
exports('GetScheduledEventCount', function()
    if not isCalendarEnabled() then return 0 end
    local rows = MySQL.query.await(
        'SELECT `id` FROM `srp_scheduled_events` WHERE `status` = ?',
        { 'scheduled' }
    ) or {}
    return #rows
end)
