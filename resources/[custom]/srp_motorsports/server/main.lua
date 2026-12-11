-- SPDX-License-Identifier: GPL-3.0-or-later
-- Server-authoritative legal motorsport league, car clubs, mechanic sponsorships,
-- and velocity-verified checkpoint time trials (Workstream A). No separate currency.

local activeTrials = {} -- [src] = { trackId, vehicleClass, nextCp, startedAt }

local validClasses = {}
for i = 1, #SRPMotorsportsConfig.vehicleClasses do
    validClasses[SRPMotorsportsConfig.vehicleClasses[i]] = true
end

local function isEnabled()
    local ok, val = pcall(function()
        return exports.srp_config and exports.srp_config:GetFeatureFlag(SRPMotorsportsConfig.featureFlag or 'motorsportLeaguesEnabled')
    end)
    return ok and val == true
end

local function seasonKey()
    return 'S:' .. tostring(os.date('!%Y-%m')):gsub('^!', '')
end

local function getCharName(player, src)
    local ci = player and player.PlayerData and player.PlayerData.charinfo
    if type(ci) == 'table' and (ci.firstname or ci.lastname) then
        return exports.srp_security:SanitizeText(('%s %s'):format(tostring(ci.firstname or ''), tostring(ci.lastname or '')), 64)
    end
    return ('Driver #%d'):format(src)
end

MySQL.ready(function()
    local ok, err = pcall(function()
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_motorsport_clubs` (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `name` VARCHAR(48) NOT NULL,
                `tag` VARCHAR(8) NOT NULL,
                `owner_cid` VARCHAR(50) NOT NULL,
                `owner_name` VARCHAR(80) NOT NULL,
                `sponsor_job` VARCHAR(32) NULL,
                `sponsor_pledge` INT UNSIGNED NOT NULL DEFAULT 0,
                `points` INT UNSIGNED NOT NULL DEFAULT 0,
                `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (`id`),
                UNIQUE KEY `uq_srp_ms_club_name` (`name`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_motorsport_standings` (
                `season_key` VARCHAR(16) NOT NULL,
                `vehicle_class` VARCHAR(4) NOT NULL,
                `citizenid` VARCHAR(50) NOT NULL,
                `driver_name` VARCHAR(80) NOT NULL,
                `points` INT UNSIGNED NOT NULL DEFAULT 0,
                `trials_completed` INT UNSIGNED NOT NULL DEFAULT 0,
                `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (`season_key`, `vehicle_class`, `citizenid`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_motorsport_trials` (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `track_id` VARCHAR(32) NOT NULL,
                `vehicle_class` VARCHAR(4) NOT NULL,
                `citizenid` VARCHAR(50) NOT NULL,
                `driver_name` VARCHAR(80) NOT NULL,
                `elapsed_ms` INT UNSIGNED NOT NULL,
                `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (`id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_ms_trial_top` ON `srp_motorsport_trials` (`track_id`, `vehicle_class`, `elapsed_ms`)')
    end)
    if ok then
        print('[srp_motorsports] Ready (feature-flagged OFF by default via motorsportLeaguesEnabled).')
    else
        print('[srp_motorsports] WARNING: Schema init failed: ' .. tostring(err))
    end
end)

lib.callback.register('srp_motorsports:getOverview', function(source, rawClass)
    if not isEnabled() then return { enabled = false, message = 'Motorsport leagues are currently disabled.' } end
    local vClass = validClasses[rawClass] and rawClass or 'A'
    local skey = seasonKey()
    local standings = MySQL.query.await(
        'SELECT `driver_name`, `points`, `trials_completed` FROM `srp_motorsport_standings` WHERE `season_key` = ? AND `vehicle_class` = ? ORDER BY `points` DESC LIMIT 15',
        { skey, vClass }
    ) or {}
    local clubs = MySQL.query.await(
        'SELECT `id`, `name`, `tag`, `owner_name`, `sponsor_job`, `sponsor_pledge`, `points` FROM `srp_motorsport_clubs` ORDER BY `points` DESC, `id` ASC LIMIT 20'
    ) or {}
    local active = activeTrials[source]
    local activeInfo = nil
    if active and SRPMotorsportsConfig.tracks[active.trackId] then
        local tr = SRPMotorsportsConfig.tracks[active.trackId]
        local cp = tr.checkpoints[active.nextCp]
        activeInfo = {
            trackId = tr.id,
            label = tr.label,
            vehicleClass = active.vehicleClass,
            nextCp = active.nextCp,
            totalCp = #tr.checkpoints,
            coords = cp and { x = cp.x, y = cp.y, z = cp.z } or nil,
        }
    end
    return {
        enabled = true,
        season = skey,
        vehicleClass = vClass,
        standings = standings,
        clubs = clubs,
        activeTrial = activeInfo,
    }
end)

lib.callback.register('srp_motorsports:createClub', function(source, rawName, rawTag)
    if not isEnabled() then return { ok = false, message = 'Motorsport leagues disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'motorsports:action') then return { ok = false, message = 'Slow down.' } end
    local okN, name = exports.srp_security:AssertString(rawName, 3, 44)
    local okT, tag = exports.srp_security:AssertString(rawTag, 2, 6)
    if not okN or not okT then return { ok = false, message = 'Club name (3–44) and tag (2–6) required.' } end
    tag = tag:upper():gsub('[^%w]', '')
    if #tag < 2 then return { ok = false, message = 'Club tag must be alphanumeric (2–6 chars).' } end
    local dup = MySQL.single.await('SELECT `id` FROM `srp_motorsport_clubs` WHERE LOWER(`name`) = LOWER(?)', { name })
    if dup then return { ok = false, message = 'A car club with that name already exists.' } end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end
    local fee = SRPMotorsportsConfig.clubCreationFee or 4000
    if not p.Functions.RemoveMoney('bank', fee, 'srp-motorsport-club-create') then
        return { ok = false, message = ('Need $%d bank to charter a car club.'):format(fee) }
    end
    local id = MySQL.insert.await(
        'INSERT INTO `srp_motorsport_clubs` (`name`, `tag`, `owner_cid`, `owner_name`, `sponsor_pledge`, `points`) VALUES (?, ?, ?, ?, 0, 0)',
        { name, tag, cid, getCharName(p, source) }
    )
    if GetResourceState('srp_telemetry') == 'started' then
        pcall(function() exports.srp_telemetry:LogSink('motorsport_club', fee, cid) end)
    end
    return { ok = true, clubId = id, message = ('Chartered car club [%s] %s!'):format(tag, name) }
end)

lib.callback.register('srp_motorsports:sponsorClub', function(source, rawClubId, rawAmount)
    if not isEnabled() then return { ok = false, message = 'Motorsport leagues disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'motorsports:action') then return { ok = false, message = 'Slow down.' } end
    local okId, clubId = exports.srp_security:AssertPositiveInt(tonumber(rawClubId))
    local okA, amt = exports.srp_security:AssertPositiveInt(math.floor(tonumber(rawAmount) or 0), SRPMotorsportsConfig.maxSponsorship or 25000)
    if not okId or not okA or amt < (SRPMotorsportsConfig.minSponsorship or 500) then
        return { ok = false, message = ('Sponsorship must be $%d–$%d bank.'):format(SRPMotorsportsConfig.minSponsorship or 500, SRPMotorsportsConfig.maxSponsorship or 25000) }
    end
    local club = MySQL.single.await('SELECT `id`, `name`, `owner_cid` FROM `srp_motorsport_clubs` WHERE `id` = ?', { clubId })
    if not club then return { ok = false, message = 'Car club not found.' } end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end
    local jobName = p.PlayerData.job and p.PlayerData.job.name or 'private'
    if not (SRPMotorsportsConfig.sponsorJobs and SRPMotorsportsConfig.sponsorJobs[jobName]) then
        return { ok = false, message = 'Only mechanic or cardealer businesses can issue official club sponsorships.' }
    end
    if not p.Functions.RemoveMoney('bank', amt, 'srp-motorsport-sponsor-' .. clubId) then
        return { ok = false, message = ('Need $%d bank to fund sponsorship.'):format(amt) }
    end
    MySQL.update.await(
        'UPDATE `srp_motorsport_clubs` SET `sponsor_job` = ?, `sponsor_pledge` = `sponsor_pledge` + ? WHERE `id` = ?',
        { jobName, amt, clubId }
    )
    local owner = exports.qbx_core:GetPlayerByCitizenId(club.owner_cid)
    if owner then
        owner.Functions.AddMoney('bank', amt, 'srp-club-sponsor-grant-' .. clubId)
    elseif GetResourceState('srp_telemetry') == 'started' then
        pcall(function() exports.srp_telemetry:LogSink('motorsport_sponsor_pool', amt, cid) end)
    end
    return { ok = true, sponsorJob = jobName, amount = amt, message = ('%s sponsored "%s" for $%d!'):format(jobName, club.name, amt) }
end)

lib.callback.register('srp_motorsports:startTrial', function(source, rawTrackId, rawClass)
    if not isEnabled() then return { ok = false, message = 'Motorsport leagues disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'motorsports:action') then return { ok = false, message = 'Slow down.' } end
    local track = type(rawTrackId) == 'string' and SRPMotorsportsConfig.tracks[rawTrackId] or nil
    if not track then return { ok = false, message = 'Unknown time-trial track.' } end
    local vClass = validClasses[rawClass] and rawClass or 'A'
    local startCp = track.checkpoints[1]
    if not exports.srp_security:AssertNearCoords(source, startCp, SRPMotorsportsConfig.checkpointRadius or 32.0) then
        return { ok = false, message = ('Line up at the start gate of %s first.'):format(track.label), startCoords = { x = startCp.x, y = startCp.y, z = startCp.z } }
    end
    activeTrials[source] = {
        trackId = track.id,
        vehicleClass = vClass,
        nextCp = 2,
        startedAt = GetGameTimer(),
    }
    local cp2 = track.checkpoints[2]
    return {
        ok = true,
        trackId = track.id,
        nextCp = 2,
        totalCp = #track.checkpoints,
        coords = { x = cp2.x, y = cp2.y, z = cp2.z },
        message = ('Time trial started on %s (Class %s) — proceed to checkpoint 2/%d!'):format(track.label, vClass, #track.checkpoints),
    }
end)

lib.callback.register('srp_motorsports:hitCheckpoint', function(source, rawIndex)
    if not isEnabled() then return { ok = false, message = 'Motorsport leagues disabled.' } end
    local trState = activeTrials[source]
    local track = trState and SRPMotorsportsConfig.tracks[trState.trackId] or nil
    if not track then return { ok = false, message = 'No active time trial.' } end
    local idx = math.floor(tonumber(rawIndex) or 0)
    if idx ~= trState.nextCp then
        return { ok = false, message = ('Expected checkpoint %d.'):format(trState.nextCp) }
    end
    local cp = track.checkpoints[idx]
    if not cp or not exports.srp_security:AssertNearCoords(source, cp, SRPMotorsportsConfig.checkpointRadius or 32.0) then
        return { ok = false, message = 'Move closer to the marked checkpoint gate.' }
    end
    if idx < #track.checkpoints then
        trState.nextCp = idx + 1
        local nextCp = track.checkpoints[trState.nextCp]
        return {
            ok = true,
            finished = false,
            nextCp = trState.nextCp,
            totalCp = #track.checkpoints,
            coords = { x = nextCp.x, y = nextCp.y, z = nextCp.z },
            message = ('Checkpoint %d/%d cleared!'):format(idx, #track.checkpoints),
        }
    end

    activeTrials[source] = nil
    local elapsedMs = GetGameTimer() - (trState.startedAt or 0)
    if elapsedMs < (track.minElapsedMs or 14000) then
        exports.srp_security:RecordViolation(source, 'motorsports_impossible_lap', { track = track.id, elapsedMs = elapsedMs, minMs = track.minElapsedMs }, 'high')
        return { ok = false, message = 'Trial time below minimum physical limit; discarded.' }
    end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end
    local dName = getCharName(p, source)
    MySQL.insert.await(
        'INSERT INTO `srp_motorsport_trials` (`track_id`, `vehicle_class`, `citizenid`, `driver_name`, `elapsed_ms`) VALUES (?, ?, ?, ?, ?)',
        { track.id, trState.vehicleClass, cid, dName, elapsedMs }
    )
    local pts = SRPMotorsportsConfig.pointsPerTrial or 15
    MySQL.query.await(
        'INSERT INTO `srp_motorsport_standings` (`season_key`, `vehicle_class`, `citizenid`, `driver_name`, `points`, `trials_completed`) VALUES (?, ?, ?, ?, ?, 1) ON DUPLICATE KEY UPDATE `driver_name` = VALUES(`driver_name`), `points` = `points` + VALUES(`points`), `trials_completed` = `trials_completed` + 1',
        { seasonKey(), trState.vehicleClass, cid, dName, pts }
    )
    return {
        ok = true,
        finished = true,
        elapsedMs = elapsedMs,
        pointsAdded = pts,
        message = ('Finished %s (Class %s) in %.2fs (+%d league pts)!'):format(track.label, trState.vehicleClass, elapsedMs / 1000.0, pts),
    }
end)

AddEventHandler('QBCore:Server:OnPlayerUnload', function(src)
    local s = tonumber(src)
    if s then activeTrials[s] = nil end
end)
AddEventHandler('playerDropped', function() activeTrials[source] = nil end)
AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    activeTrials = {}
end)
