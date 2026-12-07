-- Server-authoritative social venue orders, zone-scoped DJ booth control,
-- and player-driven music studio recording + royalty charts.

local venueById = {}
for i = 1, #SRPVenuesConfig.venues do
    venueById[SRPVenuesConfig.venues[i].id] = SRPVenuesConfig.venues[i]
end

local studioById = {}
for i = 1, #SRPVenuesConfig.studios do
    studioById[SRPVenuesConfig.studios[i].id] = SRPVenuesConfig.studios[i]
end

local validGenres = {}
for i = 1, #SRPVenuesConfig.genres do
    validGenres[SRPVenuesConfig.genres[i].value] = true
end

-- Active DJ state: [venueId] = { url, volume, djName, playing }
local activeDj = {}

local function isSafeAudioUrl(url)
    if type(url) ~= 'string' or #url < 12 or #url > 300 then return false end
    if url:find('[%s<>"\'`\\]') then return false end
    return url:match('^https://[%w%.%-]+/') ~= nil
end

local function getCharName(player, src)
    local ci = player and player.PlayerData and player.PlayerData.charinfo
    if type(ci) == 'table' and (ci.firstname or ci.lastname) then
        return exports.srp_security:SanitizeText(('%s %s'):format(tostring(ci.firstname or ''), tostring(ci.lastname or '')), 64)
    end
    return ('Artist #%d'):format(src)
end

local function logTel(kind, key, amt, cid)
    if GetResourceState('srp_telemetry') == 'started' then
        pcall(function()
            if kind == 'faucet' then exports.srp_telemetry:LogFaucet(key, amt, cid, false)
            else exports.srp_telemetry:LogSink(key, amt, cid) end
        end)
    end
end

-- Order food / drinks at a venue (works even with 0 players staffing the venue!)
lib.callback.register('srp_venues:orderItem', function(source, venueId, itemName, rawQty)
    if not exports.srp_security:CheckRateLimit(source, 'venues:order') then
        return { ok = false, message = 'Slow down a moment.' }
    end
    local okV, cleanV = exports.srp_security:AssertString(venueId, 1, 32)
    local venue = okV and venueById[cleanV] or nil
    if not venue then return { ok = false, message = 'Unknown venue.' } end

    if not exports.srp_security:AssertNearCoords(source, venue.coords, venue.radius + 4.0) then
        exports.srp_security:RecordViolation(source, 'venues_order_distance', { venue = cleanV }, 'high')
        return { ok = false, message = 'Move closer to the venue counter.' }
    end

    local okQ, qty = exports.srp_security:AssertPositiveInt(tonumber(rawQty) or 1, 10)
    if not okQ then return { ok = false, message = 'Quantity must be 1–10.' } end

    local menuItem = nil
    for i = 1, #venue.menu do
        if venue.menu[i].item == itemName then
            menuItem = venue.menu[i]
            break
        end
    end
    if not menuItem then return { ok = false, message = 'Item not on this menu.' } end

    local player = exports.qbx_core:GetPlayer(source)
    if not player or not player.PlayerData then return { ok = false, message = 'Character not loaded.' } end

    local costMult = exports.srp_config:Get('economy.essentialCostMultiplier', 1.0)
    local total = math.max(1, math.floor((menuItem.price * qty * (type(costMult) == 'number' and costMult or 1.0)) + 0.5))

    if not exports.ox_inventory:CanCarryItem(source, menuItem.item, qty) then
        return { ok = false, message = 'Your inventory is too full.' }
    end

    local paid = player.Functions.RemoveMoney('cash', total, 'srp-venue-' .. cleanV)
        or player.Functions.RemoveMoney('bank', total, 'srp-venue-' .. cleanV)
    if not paid then
        return { ok = false, message = ('Need $%d for %dx %s.'):format(total, qty, menuItem.label) }
    end

    local added = exports.ox_inventory:AddItem(source, menuItem.item, qty)
    if not added then
        player.Functions.AddMoney('bank', total, 'srp-venue-refund')
        return { ok = false, message = 'Inventory error — refunded.' }
    end

    if menuItem.xp and menuItem.xp > 0 then
        exports.srp_skills:AddXP(source, 'crafting', math.min(20, menuItem.xp))
    end
    logTel('sink', 'venue_' .. cleanV, total, player.PlayerData.citizenid)
    return { ok = true, message = ('Ordered %dx %s for $%d.'):format(qty, menuItem.label, total) }
end)

-- Zone-scoped live DJ booth control (integrates cleanly with xsound + client /streamer mute)
lib.callback.register('srp_venues:djControl', function(source, venueId, action, url, rawVol)
    if not exports.srp_security:CheckRateLimit(source, 'venues:dj') then
        return { ok = false, message = 'Wait a few seconds before updating the DJ deck.' }
    end
    local okV, cleanV = exports.srp_security:AssertString(venueId, 1, 32)
    local venue = okV and venueById[cleanV] or nil
    if not venue or not venue.djBooth then return { ok = false, message = 'No DJ booth here.' } end

    if not exports.srp_security:AssertNearCoords(source, venue.djBooth.coords, 14.0) then
        exports.srp_security:RecordViolation(source, 'venues_dj_distance', { venue = cleanV }, 'warn')
        return { ok = false, message = 'Stand next to the DJ booth.' }
    end

    local player = exports.qbx_core:GetPlayer(source)
    local djName = getCharName(player, source)
    local boothId = 'srp_dj_' .. cleanV

    if action == 'stop' then
        activeDj[cleanV] = nil
        TriggerClientEvent('srp_venues:client:djSync', -1, cleanV, nil)
        return { ok = true, message = 'Stopped DJ deck.' }
    end

    if action == 'volume' then
        local cur = activeDj[cleanV]
        if not cur then return { ok = false, message = 'Nothing is playing.' } end
        local vol = math.max(0.05, math.min(SRPVenuesConfig.djMaxVolume or 0.65, tonumber(rawVol) or 0.35))
        cur.volume = vol
        TriggerClientEvent('srp_venues:client:djSync', -1, cleanV, cur)
        return { ok = true, message = ('DJ volume set to %d%%.'):format(math.floor(vol * 100)) }
    end

    if action == 'play' then
        if not isSafeAudioUrl(url) then
            return { ok = false, message = 'Enter a valid direct https:// audio stream URL (no spaces).' }
        end
        local vol = math.max(0.05, math.min(SRPVenuesConfig.djMaxVolume or 0.65, tonumber(rawVol) or SRPVenuesConfig.djDefaultVolume))
        local state = {
            boothId = boothId,
            venueLabel = venue.label,
            url = url,
            volume = vol,
            range = venue.djBooth.soundRange or 32.0,
            coords = { x = venue.djBooth.coords.x, y = venue.djBooth.coords.y, z = venue.djBooth.coords.z },
            djName = djName,
        }
        activeDj[cleanV] = state
        TriggerClientEvent('srp_venues:client:djSync', -1, cleanV, state)
        exports.srp_security:LogAudit({
            severity = 'info',
            category = 'venues',
            rule = 'dj_play',
            source = source,
            details = { venue = cleanV, djName = djName, url = url },
        })
        return { ok = true, message = ('Now playing on %s DJ deck (volume %d%%).'):format(venue.label, math.floor(vol * 100)) }
    end

    return { ok = false, message = 'Invalid DJ action.' }
end)

lib.callback.register('srp_venues:getDjStates', function()
    return activeDj
end)

-- Recording Studio: record & release a track onto the city music charts
lib.callback.register('srp_venues:recordTrack', function(source, studioId, rawTitle, rawGenre, rawLabel)
    if exports.srp_config:GetFeatureFlag('musicIndustry') ~= true then
        return { ok = false, message = 'Music industry feature is disabled by server config.' }
    end
    if not exports.srp_security:CheckRateLimit(source, 'venues:record') then
        return { ok = false, message = 'Studio cooldown active — give your voice a minute!' }
    end
    local okS, cleanS = exports.srp_security:AssertString(studioId, 1, 32)
    local studio = okS and studioById[cleanS] or nil
    if not studio then return { ok = false, message = 'Unknown studio.' } end

    if not exports.srp_security:AssertNearCoords(source, studio.coords, studio.radius + 4.0) then
        return { ok = false, message = 'Head inside the Recording Studio first.' }
    end

    local okT, title = exports.srp_security:AssertString(rawTitle, 2, 56)
    if not okT then return { ok = false, message = 'Track title must be 2–56 characters.' } end
    local genre = validGenres[rawGenre] and rawGenre or 'Hip-Hop'
    local _, labelName = exports.srp_security:AssertString(rawLabel or '', 0, 48)
    if labelName == '' then labelName = nil end

    local player = exports.qbx_core:GetPlayer(source)
    if not player or not player.PlayerData then return { ok = false, message = 'Character not loaded.' } end

    local fee = SRPVenuesConfig.studioSessionFee or 250
    local paid = player.Functions.RemoveMoney('bank', fee, 'srp-studio-session')
        or player.Functions.RemoveMoney('cash', fee, 'srp-studio-session')
    if not paid then
        return { ok = false, message = ('Studio session costs $%d.'):format(fee) }
    end

    local cid = player.PlayerData.citizenid
    local artistName = getCharName(player, source)
    local skill = exports.srp_skills:GetSkill(source, 'music')
    local lvl = skill and skill.level or 1
    local quality = math.min(100, math.max(30, 40 + (lvl * 4) + math.random(0, 20)))

    local trackId = MySQL.insert.await(
        'INSERT INTO `srp_music_tracks` (`artist_cid`, `artist_name`, `label_name`, `title`, `genre`, `quality_score`, `streams`, `royalties_earned`) VALUES (?, ?, ?, ?, ?, ?, 1, 0)',
        { cid, artistName, labelName, title, genre, quality }
    )
    exports.ox_inventory:AddItem(source, 'srp_demo_tape', 1, { description = ('"%s" by %s (%s, Q:%d)'):format(title, artistName, genre, quality) })
    exports.srp_skills:AddXP(source, 'music', 35)
    logTel('sink', 'studio_session', fee, cid)

    return {
        ok = true,
        trackId = trackId,
        quality = quality,
        message = ('Released "%s" (%s, Quality %d/100)! Check /charts to see it live.'):format(title, genre, quality),
    }
end)

lib.callback.register('srp_venues:getCharts', function()
    if exports.srp_config:GetFeatureFlag('musicIndustry') ~= true then
        return { enabled = false, tracks = {} }
    end
    local rows = MySQL.query.await(
        'SELECT `id`, `artist_cid`, `artist_name`, `label_name`, `title`, `genre`, `quality_score`, `streams`, `royalties_earned` FROM `srp_music_tracks` ORDER BY `streams` DESC, `royalties_earned` DESC, `id` DESC LIMIT 20'
    ) or {}
    return { enabled = true, tracks = rows }
end)

-- Tip / support an artist on the charts (prevents self-tipping abuse; pays online artist directly!)
lib.callback.register('srp_venues:supportTrack', function(source, rawTrackId, rawAmount)
    if exports.srp_config:GetFeatureFlag('musicIndustry') ~= true then
        return { ok = false, message = 'Music charts disabled.' }
    end
    if not exports.srp_security:CheckRateLimit(source, 'venues:tip') then
        return { ok = false, message = 'Slow down before supporting another track.' }
    end
    local okId, tid = exports.srp_security:AssertPositiveInt(tonumber(rawTrackId))
    if not okId then return { ok = false, message = 'Invalid track.' } end
    local okAmt, amt = exports.srp_security:AssertPositiveInt(tonumber(rawAmount), 1000)
    if not okAmt then return { ok = false, message = 'Invalid tip amount (1–1000).' } end

    local fan = exports.qbx_core:GetPlayer(source)
    if not fan or not fan.PlayerData then return { ok = false, message = 'Character not loaded.' } end

    local track = MySQL.single.await('SELECT `id`, `artist_cid`, `artist_name`, `title` FROM `srp_music_tracks` WHERE `id` = ?', { tid })
    if not track then return { ok = false, message = 'Track not found.' } end
    if track.artist_cid == fan.PlayerData.citizenid then
        return { ok = false, message = 'You cannot tip your own track!' }
    end

    local paid = fan.Functions.RemoveMoney('bank', amt, 'srp-music-tip-' .. tid)
        or fan.Functions.RemoveMoney('cash', amt, 'srp-music-tip-' .. tid)
    if not paid then return { ok = false, message = ('Need $%d to support this track.'):format(amt) } end

    MySQL.update.await(
        'UPDATE `srp_music_tracks` SET `streams` = `streams` + 1, `royalties_earned` = `royalties_earned` + ? WHERE `id` = ?',
        { amt, tid }
    )

    -- Pay artist bank account if online; otherwise queue credit safely in DB or notify
    local artistPlayer = exports.qbx_core:GetPlayerByCitizenId(track.artist_cid)
    if artistPlayer then
        artistPlayer.Functions.AddMoney('bank', amt, 'srp-music-royalty-' .. tid)
        TriggerClientEvent('ox_lib:notify', artistPlayer.PlayerData.source, {
            title = 'Music Royalty!',
            description = ('+$%d royalty for "%s" from a fan!'):format(amt, track.title),
            type = 'success',
        })
    else
        -- Credit offline artist bank JSON directly using Qbox-safe player table update only if desired;
        -- kept clean in royalties_earned ledger to avoid corrupting offline JSON caches.
    end

    return { ok = true, message = ('Streamed & tipped $%d to %s for "%s"!'):format(amt, track.artist_name, track.title) }
end)

MySQL.ready(function()
    local ok, err = pcall(function()
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_music_tracks` (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                `artist_cid` VARCHAR(50) NOT NULL,
                `artist_name` VARCHAR(80) NOT NULL,
                `label_name` VARCHAR(64) NULL DEFAULT NULL,
                `title` VARCHAR(64) NOT NULL,
                `genre` VARCHAR(32) NOT NULL DEFAULT 'Hip-Hop',
                `quality_score` TINYINT UNSIGNED NOT NULL DEFAULT 50,
                `streams` INT UNSIGNED NOT NULL DEFAULT 1,
                `royalties_earned` INT UNSIGNED NOT NULL DEFAULT 0,
                PRIMARY KEY (`id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_music_charts` ON `srp_music_tracks` (`streams`, `royalties_earned`)')
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_music_artist` ON `srp_music_tracks` (`artist_cid`)')
    end)
    if ok then
        print(('[srp_venues] Ready (%d venues, %d studio(s), /venues, /charts, /streamer).'):format(
            #SRPVenuesConfig.venues,
            #SRPVenuesConfig.studios
        ))
    else
        print('[srp_venues] WARNING: Schema check failed: ' .. tostring(err))
    end
end)
