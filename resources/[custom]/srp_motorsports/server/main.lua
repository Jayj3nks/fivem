-- SPDX-License-Identifier: GPL-3.0-or-later
-- Server-authoritative legal motorsport league, car clubs, mechanic sponsorships,
-- and continuous vehicle-verified checkpoint time trials (Workstream A).
-- Uses ONLY documented FiveM OneSync server natives + qbx_core:GetVehiclesByHash.
-- Never trusts client-claimed vehicle class. No separate racing currency.

local activeTrials = {}  -- [src] = { trackId, citizenid, vehicle, netId, modelHash, modelName, plate, vehicleClass, nextCp, startedAt, startedAtUnix, lastCpAt, lastCpCoords, totalDist }
local trialCooldowns = {} -- ['cid:trackId'] = os.time()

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

local function todayUtcKey()
    return tostring(os.date('!%Y-%m-%d')):gsub('^!', ''):sub(1, 10)
end

local function normalizePlate(raw)
    return tostring(raw or ''):gsub('^%s+', ''):gsub('%s+$', ''):upper()
end

local function removeBankNoOverdraft(player, amount, reason)
    if amount <= 0 then return true end
    local bal = (player.Functions and player.Functions.GetMoney and player.Functions.GetMoney('bank'))
        or (player.PlayerData and player.PlayerData.money and player.PlayerData.money.bank)
    if type(bal) ~= 'number' or bal < amount then return false end
    return player.Functions.RemoveMoney('bank', amount, reason)
end

local function getCharName(player, src)
    local ci = player and player.PlayerData and player.PlayerData.charinfo
    if type(ci) == 'table' and (ci.firstname or ci.lastname) then
        return exports.srp_security:SanitizeText(('%s %s'):format(tostring(ci.firstname or ''), tostring(ci.lastname or '')), 64)
    end
    return ('Driver #%d'):format(src)
end

local function resolveAuthoritativeVehicleClass(modelHash)
    if type(modelHash) ~= 'number' or modelHash == 0 then
        return nil, nil, 'unrecognized_model'
    end
    local ok, vehInfo = pcall(function()
        return exports.qbx_core and exports.qbx_core:GetVehiclesByHash(modelHash)
    end)
    if not ok or type(vehInfo) ~= 'table' then
        return nil, nil, 'model_not_in_qbox_catalog'
    end
    local cat = type(vehInfo.category) == 'string' and string.lower(vehInfo.category) or ''
    local vClass = SRPMotorsportsConfig.categoryToClass and SRPMotorsportsConfig.categoryToClass[cat] or nil
    if not vClass then
        return nil, vehInfo.model or tostring(modelHash), 'category_ineligible:' .. cat
    end
    if vehInfo.type and SRPMotorsportsConfig.allowedVehicleTypes[vehInfo.type] ~= true then
        return nil, vehInfo.model or tostring(modelHash), 'type_ineligible:' .. tostring(vehInfo.type)
    end
    return vClass, tostring(vehInfo.model or vehInfo.name or modelHash), nil
end

-- Verifies ped is actively seated in driver seat (-1) of an existing road-legal vehicle using OneSync server natives.
local function inspectDriverVehicle(src)
    local ped = GetPlayerPed(src)
    if not ped or ped == 0 or not DoesEntityExist(ped) then
        return false, 'Invalid driver ped.'
    end
    if type(GetVehiclePedIsIn) ~= 'function' or type(GetPedInVehicleSeat) ~= 'function' then
        return false, 'Server vehicle verification natives unavailable (OneSync required).'
    end
    local veh = GetVehiclePedIsIn(ped, false)
    if not veh or veh == 0 or not DoesEntityExist(veh) then
        return false, 'You must be driving an eligible vehicle (on-foot not allowed).'
    end
    if GetPedInVehicleSeat(veh, -1) ~= ped then
        return false, 'Only the driver (seat -1) can run an official time trial.'
    end
    if type(GetVehicleType) == 'function' then
        local vtype = GetVehicleType(veh)
        if vtype and SRPMotorsportsConfig.allowedVehicleTypes[vtype] ~= true then
            return false, ('Vehicle type "%s" is not eligible for road time trials.'):format(tostring(vtype))
        end
    end
    local modelHash = type(GetEntityModel) == 'function' and GetEntityModel(veh) or 0
    local vClass, modelName, classErr = resolveAuthoritativeVehicleClass(modelHash)
    if not vClass then
        return false, ('Vehicle is not eligible for league trials (%s).'):format(tostring(classErr))
    end
    local netId = type(NetworkGetNetworkIdFromEntity) == 'function' and NetworkGetNetworkIdFromEntity(veh) or 0
    local plate = type(GetVehicleNumberPlateText) == 'function' and normalizePlate(GetVehicleNumberPlateText(veh)) or ''
    local speed = type(GetEntitySpeed) == 'function' and (tonumber(GetEntitySpeed(veh)) or 0.0) or 0.0
    local vehCoords = GetEntityCoords(veh)
    local pedCoords = GetEntityCoords(ped)
    return true, {
        ped = ped,
        vehicle = veh,
        netId = netId,
        modelHash = modelHash,
        modelName = modelName,
        plate = plate,
        vehicleClass = vClass,
        speed = speed,
        vehCoords = vehCoords,
        pedCoords = pedCoords,
    }
end

local function vecDist(a, b)
    local dx = a.x - b.x
    local dy = a.y - b.y
    local dz = a.z - b.z
    return math.sqrt(dx * dx + dy * dy + dz * dz)
end

local function abortTrial(src, rule, details, msg)
    activeTrials[src] = nil
    if rule then
        exports.srp_security:RecordViolation(src, rule, details or {}, 'high')
    end
    return { ok = false, aborted = true, message = msg }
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
                `model_name` VARCHAR(48) NOT NULL DEFAULT '',
                `day_key` VARCHAR(16) NOT NULL DEFAULT '',
                `citizenid` VARCHAR(50) NOT NULL,
                `driver_name` VARCHAR(80) NOT NULL,
                `elapsed_ms` INT UNSIGNED NOT NULL,
                `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (`id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await("ALTER TABLE `srp_motorsport_trials` ADD COLUMN IF NOT EXISTS `model_name` VARCHAR(48) NOT NULL DEFAULT ''")
        MySQL.query.await("ALTER TABLE `srp_motorsport_trials` ADD COLUMN IF NOT EXISTS `day_key` VARCHAR(16) NOT NULL DEFAULT ''")
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_ms_trial_top` ON `srp_motorsport_trials` (`track_id`, `vehicle_class`, `elapsed_ms`)')
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_ms_trial_day` ON `srp_motorsport_trials` (`citizenid`, `track_id`, `day_key`)')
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
            modelName = active.modelName,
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
    if not removeBankNoOverdraft(p, fee, 'srp-motorsport-club-create') then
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
    if not removeBankNoOverdraft(p, amt, 'srp-motorsport-sponsor-' .. clubId) then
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

-- Starts a server-verified time trial; client class parameter (if passed) is ignored in favor of authoritative Qbox hash lookup.
lib.callback.register('srp_motorsports:startTrial', function(source, rawTrackId)
    if not isEnabled() then return { ok = false, message = 'Motorsport leagues disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'motorsports:action') then return { ok = false, message = 'Slow down.' } end
    local track = type(rawTrackId) == 'string' and SRPMotorsportsConfig.tracks[rawTrackId] or nil
    if not track or #(track.checkpoints or {}) < 2 then
        return { ok = false, message = 'Unknown time-trial track.' }
    end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    local startCp = track.checkpoints[1]
    local radius = SRPMotorsportsConfig.checkpointRadius or 30.0
    if not exports.srp_security:AssertNearCoords(source, startCp, radius) then
        return { ok = false, message = ('Drive up to the start gate of %s first.'):format(track.label), startCoords = { x = startCp.x, y = startCp.y, z = startCp.z } }
    end

    local okVeh, vinfo = inspectDriverVehicle(source)
    if not okVeh then
        return { ok = false, message = vinfo }
    end
    if vecDist(vinfo.vehCoords, startCp) > (radius + 6.0) then
        return { ok = false, message = 'Bring your vehicle inside the start gate.' }
    end

    local nowUnix = os.time()
    local cdKey = cid .. ':' .. track.id
    local cdSec = SRPMotorsportsConfig.trialCooldownSec or 90
    if trialCooldowns[cdKey] and (nowUnix - trialCooldowns[cdKey]) < cdSec then
        return { ok = false, message = ('Track cooldown active (%ds remaining).'):format(cdSec - (nowUnix - trialCooldowns[cdKey])) }
    end

    local nowMs = GetGameTimer()
    trialCooldowns[cdKey] = nowUnix
    activeTrials[source] = {
        trackId = track.id,
        citizenid = cid,
        vehicle = vinfo.vehicle,
        netId = vinfo.netId,
        modelHash = vinfo.modelHash,
        modelName = vinfo.modelName,
        plate = vinfo.plate,
        vehicleClass = vinfo.vehicleClass,
        nextCp = 2,
        startedAt = nowMs,
        startedAtUnix = nowUnix,
        lastCpAt = nowMs,
        lastCpCoords = { x = vinfo.vehCoords.x, y = vinfo.vehCoords.y, z = vinfo.vehCoords.z },
        totalDist = 0.0,
    }
    local cp2 = track.checkpoints[2]
    return {
        ok = true,
        trackId = track.id,
        label = track.label,
        vehicleClass = vinfo.vehicleClass,
        modelName = vinfo.modelName,
        plate = vinfo.plate,
        nextCp = 2,
        totalCp = #track.checkpoints,
        coords = { x = cp2.x, y = cp2.y, z = cp2.z },
        message = ('Started %s in %s [Class %s] — drive through checkpoint 2/%d!'):format(track.label, vinfo.modelName:upper(), vinfo.vehicleClass, #track.checkpoints),
    }
end)

lib.callback.register('srp_motorsports:cancelTrial', function(source)
    if not activeTrials[source] then return { ok = false, message = 'No active time trial.' } end
    activeTrials[source] = nil
    return { ok = true, message = 'Time trial cancelled.' }
end)

lib.callback.register('srp_motorsports:hitCheckpoint', function(source, rawIndex)
    if not isEnabled() then return { ok = false, message = 'Motorsport leagues disabled.' } end
    local trState = activeTrials[source]
    local track = trState and SRPMotorsportsConfig.tracks[trState.trackId] or nil
    if not track then return { ok = false, message = 'No active time trial.' } end

    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid or cid ~= trState.citizenid then
        return abortTrial(source, 'motorsports_driver_mismatch', {}, 'Driver character changed; trial aborted.')
    end
    if (os.time() - (trState.startedAtUnix or 0)) > (SRPMotorsportsConfig.maxTrialDurationSec or 900) then
        return abortTrial(source, nil, nil, 'Time trial timed out.')
    end

    local idx = math.floor(tonumber(rawIndex) or 0)
    if idx ~= trState.nextCp then
        return { ok = false, message = ('Expected checkpoint %d.'):format(trState.nextCp) }
    end

    local okVeh, vinfo = inspectDriverVehicle(source)
    if not okVeh then
        return abortTrial(source, 'motorsports_invalid_driver_state', { reason = vinfo }, vinfo .. ' Trial aborted.')
    end
    if vinfo.vehicle ~= trState.vehicle or vinfo.netId ~= trState.netId or vinfo.modelHash ~= trState.modelHash or vinfo.plate ~= trState.plate then
        return abortTrial(source, 'motorsports_vehicle_swap', { expected = trState.modelName, actual = vinfo.modelName }, 'Vehicle switch detected; trial aborted.')
    end

    local cp = track.checkpoints[idx]
    local radius = SRPMotorsportsConfig.checkpointRadius or 30.0
    if not cp or vecDist(vinfo.pedCoords, cp) > radius or vecDist(vinfo.vehCoords, cp) > (radius + 6.0) then
        return { ok = false, message = 'Drive through the marked checkpoint gate.' }
    end

    local maxMps = (SRPMotorsportsConfig.classMaxSpeedMps and SRPMotorsportsConfig.classMaxSpeedMps[trState.vehicleClass]) or 60.0
    if vinfo.speed > (maxMps * 1.35) then
        return abortTrial(source, 'motorsports_speed_anomaly', { speed = math.floor(vinfo.speed), class = trState.vehicleClass }, 'Excessive vehicle velocity detected; trial aborted.')
    end

    local nowMs = GetGameTimer()
    local segDist = vecDist(trState.lastCpCoords, vinfo.vehCoords)
    local segElapsedSec = (nowMs - (trState.lastCpAt or trState.startedAt)) / 1000.0
    local minSegSec = math.max(SRPMotorsportsConfig.minSegmentSeconds or 2.0, math.max(0, segDist - radius) / maxMps)
    if segElapsedSec < minSegSec then
        return abortTrial(source, 'motorsports_segment_teleport', {
            track = track.id,
            cp = idx,
            segDist = math.floor(segDist),
            segSec = segElapsedSec,
            minSegSec = minSegSec,
            class = trState.vehicleClass,
        }, 'Segment split exceeded physical vehicle class limit; trial discarded.')
    end

    trState.totalDist = (trState.totalDist or 0.0) + segDist
    trState.lastCpAt = nowMs
    trState.lastCpCoords = { x = vinfo.vehCoords.x, y = vinfo.vehCoords.y, z = vinfo.vehCoords.z }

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
    local elapsedMs = nowMs - (trState.startedAt or 0)
    local minTotalMs = math.floor((math.max(0, trState.totalDist - (radius * #track.checkpoints)) / maxMps) * 1000)
    if elapsedMs < math.max(4000, minTotalMs) then
        exports.srp_security:RecordViolation(source, 'motorsports_impossible_lap', { track = track.id, elapsedMs = elapsedMs, minMs = minTotalMs, class = trState.vehicleClass }, 'high')
        return { ok = false, message = 'Trial time below minimum physical limit for class; discarded.' }
    end

    local dayKey = todayUtcKey()
    local dayRow = MySQL.single.await(
        'SELECT COUNT(*) AS cnt FROM `srp_motorsport_trials` WHERE `citizenid` = ? AND `track_id` = ? AND `day_key` = ?',
        { cid, track.id, dayKey }
    )
    local runsToday = dayRow and tonumber(dayRow.cnt) or 0
    local maxScored = SRPMotorsportsConfig.maxScoredTrialsPerDay or 3
    local pts = runsToday < maxScored and (SRPMotorsportsConfig.pointsPerTrial or 15) or 0
    local dName = getCharName(p, source)

    MySQL.insert.await(
        'INSERT INTO `srp_motorsport_trials` (`track_id`, `vehicle_class`, `model_name`, `day_key`, `citizenid`, `driver_name`, `elapsed_ms`) VALUES (?, ?, ?, ?, ?, ?, ?)',
        { track.id, trState.vehicleClass, trState.modelName, dayKey, cid, dName, elapsedMs }
    )
    if pts > 0 then
        MySQL.query.await(
            'INSERT INTO `srp_motorsport_standings` (`season_key`, `vehicle_class`, `citizenid`, `driver_name`, `points`, `trials_completed`) VALUES (?, ?, ?, ?, ?, 1) ON DUPLICATE KEY UPDATE `driver_name` = VALUES(`driver_name`), `points` = `points` + VALUES(`points`), `trials_completed` = `trials_completed` + 1',
            { seasonKey(), trState.vehicleClass, cid, dName, pts }
        )
    end
    local suffix = pts > 0
        and ('(+%d league pts — %d/%d scored today)'):format(pts, runsToday + 1, maxScored)
        or '(daily points cap reached — personal-best run logged)'
    return {
        ok = true,
        finished = true,
        vehicleClass = trState.vehicleClass,
        modelName = trState.modelName,
        elapsedMs = elapsedMs,
        pointsAdded = pts,
        dailyCapReached = pts == 0,
        message = ('Finished %s in %s [Class %s] — %.2fs %s'):format(track.label, trState.modelName:upper(), trState.vehicleClass, elapsedMs / 1000.0, suffix),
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

exports('ResolveVehicleClass', resolveAuthoritativeVehicleClass)
