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
-- Pending mutual-consent P2P invoices: [invoiceId] = { id, fromSrc, fromCid, fromName, targetSrc, amount, reason, societyJob, expiresAt }
local pendingInvoices = {}
local nextInvoiceId = 1
local ticketSeq = 0

local function isMusicExtEnabled()
    local ok, base = pcall(function() return exports.srp_config and exports.srp_config:GetFeatureFlag('musicIndustry') end)
    local ok2, ext = pcall(function() return exports.srp_config and exports.srp_config:GetFeatureFlag(SRPVenuesConfig.musicExpansionFlag or 'musicIndustryExpansionEnabled') end)
    return ok and base == true and ok2 and ext == true
end

local function todayUtcKey()
    return tostring(os.date('!%Y-%m-%d')):gsub('^!', '')
end

local function removeBankNoOverdraft(player, amount, reason)
    if amount <= 0 then return true end
    local bal = (player.Functions and player.Functions.GetMoney and player.Functions.GetMoney('bank'))
        or (player.PlayerData and player.PlayerData.money and player.PlayerData.money.bank)
    if type(bal) ~= 'number' or bal < amount then return false end
    return player.Functions.RemoveMoney('bank', amount, reason)
end

local function hasPromoterCert(src)
    if GetResourceState('srp_civic_rep') ~= 'started' then return false end
    local ok, res = pcall(function()
        return exports.srp_civic_rep and exports.srp_civic_rep:HasCertification(src, 'event_promoter')
    end)
    return ok and res == true
end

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
        or removeBankNoOverdraft(player, total, 'srp-venue-' .. cleanV)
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
    local paid = removeBankNoOverdraft(player, fee, 'srp-studio-session')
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
        'INSERT INTO `srp_music_tracks` (`artist_cid`, `artist_name`, `label_name`, `title`, `genre`, `quality_score`, `streams`, `royalties_earned`, `pending_royalties`) VALUES (?, ?, ?, ?, ?, ?, 1, 0, 0)',
        { cid, artistName, labelName, title, genre, quality }
    )
    exports.ox_inventory:AddItem(source, 'srp_demo_tape', 1, { description = ('"%s" by %s (%s, Q:%d)'):format(title, artistName, genre, quality) })
    exports.srp_skills:AddXP(source, 'music', 35)
    logTel('sink', 'studio_session', fee, cid)
    if GetResourceState('srp_civic_rep') == 'started' then
        pcall(function() exports.srp_civic_rep:RecordPositiveAction(source, 'studio_release', 8) end)
    end

    return {
        ok = true,
        trackId = trackId,
        quality = quality,
        message = ('Released "%s" (%s, Quality %d/100)! Check /charts to see it live.'):format(title, genre, quality),
    }
end)

lib.callback.register('srp_venues:getCharts', function(source)
    if exports.srp_config:GetFeatureFlag('musicIndustry') ~= true then
        return { enabled = false, tracks = {}, pendingRoyalties = 0 }
    end
    local rows = MySQL.query.await(
        'SELECT `id`, `artist_cid`, `artist_name`, `label_name`, `title`, `genre`, `quality_score`, `streams`, `royalties_earned`, `pending_royalties` FROM `srp_music_tracks` ORDER BY `streams` DESC, `royalties_earned` DESC, `id` DESC LIMIT 20'
    ) or {}
    local pending = 0
    local viewer = exports.qbx_core:GetPlayer(source)
    local viewerCid = viewer and viewer.PlayerData and viewer.PlayerData.citizenid or nil
    if viewerCid then
        local agg = MySQL.single.await(
            'SELECT COALESCE(SUM(`pending_royalties`), 0) AS total_pending FROM `srp_music_tracks` WHERE `artist_cid` = ? AND `pending_royalties` > 0',
            { viewerCid }
        )
        pending = agg and tonumber(agg.total_pending) or 0
    end
    return { enabled = true, tracks = rows, pendingRoyalties = pending }
end)

-- Claim accumulated offline royalties atomically (rollback if bank deposit fails)
lib.callback.register('srp_venues:claimRoyalties', function(source)
    if exports.srp_config:GetFeatureFlag('musicIndustry') ~= true then
        return { ok = false, message = 'Music charts disabled.' }
    end
    if not exports.srp_security:CheckRateLimit(source, 'venues:royalties') then
        return { ok = false, message = 'Slow down before claiming again.' }
    end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid or nil
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    local rows = MySQL.query.await(
        'SELECT `id`, `pending_royalties` FROM `srp_music_tracks` WHERE `artist_cid` = ? AND `pending_royalties` > 0',
        { cid }
    ) or {}
    if #rows == 0 then
        return { ok = false, message = 'No pending offline royalties to claim.' }
    end

    local claimedTotal = 0
    local claimedRows = {}
    for i = 1, #rows do
        local tid = tonumber(rows[i].id)
        local amt = math.floor(tonumber(rows[i].pending_royalties) or 0)
        if tid and amt > 0 then
            local affected = MySQL.update.await(
                'UPDATE `srp_music_tracks` SET `pending_royalties` = `pending_royalties` - ? WHERE `id` = ? AND `artist_cid` = ? AND `pending_royalties` >= ?',
                { amt, tid, cid, amt }
            )
            if affected == 1 then
                claimedTotal = claimedTotal + amt
                claimedRows[#claimedRows + 1] = { id = tid, amt = amt }
            end
        end
    end

    if claimedTotal <= 0 then
        return { ok = false, message = 'No pending offline royalties to claim.' }
    end

    local okAdd, added = pcall(function()
        return player.Functions.AddMoney('bank', claimedTotal, 'srp-music-royalty-claim')
    end)
    if not okAdd or added == false then
        for i = 1, #claimedRows do
            MySQL.update.await(
                'UPDATE `srp_music_tracks` SET `pending_royalties` = `pending_royalties` + ? WHERE `id` = ?',
                { claimedRows[i].amt, claimedRows[i].id }
            )
        end
        return { ok = false, message = 'Bank transfer failed — pending royalties preserved.' }
    end

    exports.srp_security:LogAudit({
        severity = 'info',
        category = 'venues',
        rule = 'royalties_claimed',
        source = source,
        citizenid = cid,
        details = { amount = claimedTotal, trackCount = #claimedRows },
    })
    return { ok = true, amount = claimedTotal, message = ('Claimed $%d in offline music royalties!'):format(claimedTotal) }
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

    local paid = removeBankNoOverdraft(fan, amt, 'srp-music-tip-' .. tid)
        or fan.Functions.RemoveMoney('cash', amt, 'srp-music-tip-' .. tid)
    if not paid then return { ok = false, message = ('Need $%d to support this track.'):format(amt) } end

    -- Extended music industry path (unique daily listener dedup + immutable 10,000 bps royalty splits)
    if isMusicExtEnabled() then
        local splits = MySQL.query.await(
            'SELECT `recipient_cid`, `share_bps` FROM `srp_music_splits` WHERE `track_id` = ? ORDER BY `share_bps` DESC, `recipient_cid` ASC',
            { tid }
        ) or {}
        if #splits > 0 then
            local sumBps = 0
            for i = 1, #splits do
                if splits[i].recipient_cid == fan.PlayerData.citizenid then
                    fan.Functions.AddMoney('bank', amt, 'srp-music-tip-self-refund')
                    return { ok = false, message = 'Collaborators cannot tip their own split track.' }
                end
                sumBps = sumBps + (tonumber(splits[i].share_bps) or 0)
            end
            if sumBps == 10000 then
                local uniq = MySQL.update.await(
                    'INSERT IGNORE INTO `srp_music_streams` (`track_id`, `listener_cid`, `day_key`) VALUES (?, ?, ?)',
                    { tid, fan.PlayerData.citizenid, todayUtcKey() }
                )
                local streamInc = (tonumber(uniq) or 0) == 1 and 1 or 0
                MySQL.update.await(
                    'UPDATE `srp_music_tracks` SET `streams` = `streams` + ?, `royalties_earned` = `royalties_earned` + ? WHERE `id` = ?',
                    { streamInc, amt, tid }
                )
                local allocated = 0
                local payouts = {}
                for i = 1, #splits do
                    local share = math.floor((amt * tonumber(splits[i].share_bps)) / 10000)
                    payouts[i] = { cid = splits[i].recipient_cid, amount = share }
                    allocated = allocated + share
                end
                payouts[1].amount = payouts[1].amount + (amt - allocated)
                for i = 1, #payouts do
                    local pShare = payouts[i]
                    if pShare.amount > 0 then
                        local recip = exports.qbx_core:GetPlayerByCitizenId(pShare.cid)
                        if recip and recip.Functions.AddMoney('bank', pShare.amount, 'srp-music-split-' .. tid) ~= false then
                            TriggerClientEvent('ox_lib:notify', recip.PlayerData.source, {
                                title = 'Royalty Split Received',
                                description = ('+$%d split royalty for "%s".'):format(pShare.amount, track.title),
                                type = 'success',
                            })
                        else
                            MySQL.update.await(
                                'UPDATE `srp_music_splits` SET `pending_payout` = `pending_payout` + ? WHERE `track_id` = ? AND `recipient_cid` = ?',
                                { pShare.amount, tid, pShare.cid }
                            )
                        end
                    end
                end
                return {
                    ok = true,
                    splitCount = #payouts,
                    uniqueStreamCounted = streamInc == 1,
                    message = ('Tipped $%d to "%s" across %d collaborator split(s).'):format(amt, track.title, #payouts),
                }
            end
        end
    end

    -- Pay artist bank account if online; otherwise accumulate safely in pending_royalties for next-login claim
    local artistPlayer = exports.qbx_core:GetPlayerByCitizenId(track.artist_cid)
    if artistPlayer then
        MySQL.update.await(
            'UPDATE `srp_music_tracks` SET `streams` = `streams` + 1, `royalties_earned` = `royalties_earned` + ? WHERE `id` = ?',
            { amt, tid }
        )
        artistPlayer.Functions.AddMoney('bank', amt, 'srp-music-royalty-' .. tid)
        TriggerClientEvent('ox_lib:notify', artistPlayer.PlayerData.source, {
            title = 'Music Royalty!',
            description = ('+$%d royalty for "%s" from a fan!'):format(amt, track.title),
            type = 'success',
        })
        return { ok = true, offlineQueued = false, message = ('Streamed & tipped $%d to %s for "%s"!'):format(amt, track.artist_name, track.title) }
    else
        MySQL.update.await(
            'UPDATE `srp_music_tracks` SET `streams` = `streams` + 1, `royalties_earned` = `royalties_earned` + ?, `pending_royalties` = `pending_royalties` + ? WHERE `id` = ?',
            { amt, amt, tid }
        )
        return { ok = true, offlineQueued = true, message = ('Streamed & queued $%d royalty for %s (claimable on /charts)!'):format(amt, track.artist_name) }
    end
end)

-- ============================================================================
-- Mutual-consent player-to-player business invoicing (/invoice)
-- Routes to Renewed-Banking society account when valid job account exists;
-- otherwise pays issuer's bank account directly.
-- ============================================================================
local function depositToSociety(jobName, amount, reason, payerName, issuerName)
    if not jobName or not (SRPVenuesConfig.societyJobs and SRPVenuesConfig.societyJobs[jobName]) then
        return false
    end
    if GetResourceState('Renewed-Banking') ~= 'started' then
        return false
    end
    local okAcct, acct = pcall(function()
        return exports['Renewed-Banking']:GetJobAccount(jobName)
    end)
    if not okAcct or not acct then
        return false
    end
    local okAdd, res = pcall(function()
        return exports['Renewed-Banking']:addAccountMoney(jobName, amount)
    end)
    if okAdd and res == true then
        pcall(function()
            exports['Renewed-Banking']:handleTransaction(
                jobName,
                ('Business Invoice (%s)'):format(jobName),
                amount,
                reason,
                payerName,
                issuerName,
                'deposit'
            )
        end)
        return true
    end
    return false
end

lib.callback.register('srp_venues:sendInvoice', function(source, rawTargetId, rawAmount, rawReason, useSociety)
    if not exports.srp_security:CheckRateLimit(source, 'venues:invoice') then
        return { ok = false, message = 'Slow down before sending another invoice.' }
    end
    local okT, target = exports.srp_security:AssertPositiveInt(tonumber(rawTargetId))
    if not okT or target == source then
        return { ok = false, message = 'Enter a valid nearby customer server ID.' }
    end
    local okA, amount = exports.srp_security:AssertPositiveInt(math.floor(tonumber(rawAmount) or 0), SRPVenuesConfig.invoiceMaxAmount or 25000)
    if not okA then
        return { ok = false, message = ('Amount must be $1–$%d.'):format(SRPVenuesConfig.invoiceMaxAmount or 25000) }
    end
    local okR, reason = exports.srp_security:AssertString(rawReason, 3, 90)
    if not okR then
        return { ok = false, message = 'Include a brief reason (3–90 characters).' }
    end

    local issuer = exports.qbx_core:GetPlayer(source)
    local customer = exports.qbx_core:GetPlayer(target)
    if not issuer or not issuer.PlayerData then return { ok = false, message = 'Character not loaded.' } end
    if not customer or not customer.PlayerData then return { ok = false, message = 'Customer is not online.' } end

    local cPed = GetPlayerPed(target)
    if not cPed or cPed == 0 or not DoesEntityExist(cPed) then
        return { ok = false, message = 'Customer is unreachable.' }
    end
    local cCoords = GetEntityCoords(cPed)
    if not exports.srp_security:AssertNearCoords(source, cCoords, SRPVenuesConfig.invoiceMaxDistance or 14.0) then
        return { ok = false, message = 'Move closer to the customer to hand them an invoice.' }
    end

    local job = issuer.PlayerData.job
    local societyJob = nil
    if useSociety == true and job and job.onduty == true and SRPVenuesConfig.societyJobs[job.name] then
        societyJob = job.name
    end

    local id = nextInvoiceId
    nextInvoiceId = nextInvoiceId + 1
    local inv = {
        id = id,
        fromSrc = source,
        fromCid = issuer.PlayerData.citizenid,
        fromName = getCharName(issuer, source),
        targetSrc = target,
        targetCid = customer.PlayerData.citizenid,
        amount = amount,
        reason = reason,
        societyJob = societyJob,
        expiresAt = GetGameTimer() + (SRPVenuesConfig.invoiceExpireMs or 60000),
    }
    pendingInvoices[id] = inv

    TriggerClientEvent('srp_venues:client:invoicePrompt', target, {
        id = id,
        fromName = inv.fromName,
        amount = amount,
        reason = reason,
        societyJob = societyJob,
    })
    return { ok = true, id = id, message = ('Sent $%d invoice to %s — waiting for approval.'):format(amount, getCharName(customer, target)) }
end)

lib.callback.register('srp_venues:respondInvoice', function(source, rawId, accept)
    local okId, id = exports.srp_security:AssertPositiveInt(tonumber(rawId))
    local inv = okId and pendingInvoices[id] or nil
    if not inv or inv.targetSrc ~= source then
        return { ok = false, message = 'Invoice expired or not found.' }
    end
    pendingInvoices[id] = nil

    if inv.expiresAt < GetGameTimer() then
        return { ok = false, message = 'Invoice expired.' }
    end
    if accept ~= true then
        if exports.qbx_core:GetPlayer(inv.fromSrc) then
            TriggerClientEvent('ox_lib:notify', inv.fromSrc, { title = 'Invoice Declined', description = ('Invoice #%d ($%d) was declined.'):format(id, inv.amount), type = 'warning' })
        end
        return { ok = true, paid = false, message = 'Invoice declined.' }
    end

    local customer = exports.qbx_core:GetPlayer(source)
    if not customer or not customer.PlayerData or customer.PlayerData.citizenid ~= inv.targetCid then
        return { ok = false, message = 'Character changed — invoice cancelled.' }
    end
    local payerName = getCharName(customer, source)

    local paid = removeBankNoOverdraft(customer, inv.amount, 'srp-invoice-' .. id)
        or customer.Functions.RemoveMoney('cash', inv.amount, 'srp-invoice-' .. id)
    if not paid then
        return { ok = false, message = ('Insufficient funds ($%d required).'):format(inv.amount) }
    end

    local routedToSociety = false
    if inv.societyJob then
        routedToSociety = depositToSociety(inv.societyJob, inv.amount, inv.reason, payerName, inv.fromName)
    end
    if not routedToSociety then
        local issuer = exports.qbx_core:GetPlayerByCitizenId(inv.fromCid)
        if issuer then
            issuer.Functions.AddMoney('bank', inv.amount, 'srp-invoice-paid-' .. id)
        else
            -- Refund customer cleanly rather than voiding funds if issuer logged off mid-accept
            customer.Functions.AddMoney('bank', inv.amount, 'srp-invoice-refund-' .. id)
            return { ok = false, message = 'Issuer went offline — payment refunded.' }
        end
    end

    if exports.qbx_core:GetPlayer(inv.fromSrc) then
        local dest = routedToSociety and (inv.societyJob .. ' society account') or 'your bank account'
        TriggerClientEvent('ox_lib:notify', inv.fromSrc, {
            title = 'Invoice Paid',
            description = ('%s paid $%d -> %s.'):format(payerName, inv.amount, dest),
            type = 'success',
        })
    end

    exports.srp_security:LogAudit({
        severity = 'info',
        category = 'venues',
        rule = 'invoice_paid',
        source = source,
        citizenid = inv.targetCid,
        details = { invoiceId = id, fromCid = inv.fromCid, amount = inv.amount, society = routedToSociety and inv.societyJob or nil, reason = inv.reason },
    })
    return { ok = true, paid = true, society = routedToSociety, message = ('Paid $%d to %s.'):format(inv.amount, inv.fromName) }
end)

local function clearInvoicesFor(src)
    local s = tonumber(src)
    if not s then return end
    for id, inv in pairs(pendingInvoices) do
        if inv.fromSrc == s or inv.targetSrc == s then
            pendingInvoices[id] = nil
        end
    end
end

AddEventHandler('QBCore:Server:OnPlayerUnload', clearInvoicesFor)
AddEventHandler('playerDropped', function() clearInvoicesFor(source) end)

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
                `pending_royalties` INT UNSIGNED NOT NULL DEFAULT 0,
                PRIMARY KEY (`id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await('ALTER TABLE `srp_music_tracks` ADD COLUMN IF NOT EXISTS `pending_royalties` INT UNSIGNED NOT NULL DEFAULT 0')
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_music_charts` ON `srp_music_tracks` (`streams`, `royalties_earned`)')
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_music_artist` ON `srp_music_tracks` (`artist_cid`)')
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_music_labels` (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `name` VARCHAR(48) NOT NULL,
                `owner_cid` VARCHAR(50) NOT NULL,
                `owner_name` VARCHAR(80) NOT NULL,
                `default_cut_bps` SMALLINT UNSIGNED NOT NULL DEFAULT 1500,
                `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (`id`),
                UNIQUE KEY `uq_srp_music_label_name` (`name`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_music_profiles` (
                `citizenid` VARCHAR(50) NOT NULL,
                `stage_name` VARCHAR(48) NOT NULL,
                `primary_genre` VARCHAR(32) NOT NULL DEFAULT 'Hip-Hop',
                `bio` VARCHAR(180) NOT NULL DEFAULT '',
                `label_id` BIGINT UNSIGNED NULL,
                `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (`citizenid`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_music_splits` (
                `track_id` BIGINT UNSIGNED NOT NULL,
                `recipient_cid` VARCHAR(50) NOT NULL,
                `role_label` VARCHAR(32) NOT NULL DEFAULT 'artist',
                `share_bps` SMALLINT UNSIGNED NOT NULL,
                `pending_payout` INT UNSIGNED NOT NULL DEFAULT 0,
                `locked` TINYINT(1) NOT NULL DEFAULT 1,
                PRIMARY KEY (`track_id`, `recipient_cid`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_music_streams` (
                `track_id` BIGINT UNSIGNED NOT NULL,
                `listener_cid` VARCHAR(50) NOT NULL,
                `day_key` VARCHAR(16) NOT NULL,
                `streamed_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (`track_id`, `listener_cid`, `day_key`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_music_concerts` (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `venue_id` VARCHAR(32) NOT NULL,
                `title` VARCHAR(64) NOT NULL,
                `host_cid` VARCHAR(50) NOT NULL,
                `host_name` VARCHAR(80) NOT NULL,
                `starts_at_label` VARCHAR(48) NOT NULL,
                `ticket_price` INT UNSIGNED NOT NULL DEFAULT 0,
                `capacity` SMALLINT UNSIGNED NOT NULL DEFAULT 50,
                `tickets_sold` SMALLINT UNSIGNED NOT NULL DEFAULT 0,
                `revenue_pending` INT UNSIGNED NOT NULL DEFAULT 0,
                `status` VARCHAR(16) NOT NULL DEFAULT 'scheduled',
                `stream_url` VARCHAR(300) NULL,
                `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (`id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_music_tickets` (
                `ticket_code` VARCHAR(48) NOT NULL,
                `concert_id` BIGINT UNSIGNED NOT NULL,
                `buyer_cid` VARCHAR(50) NOT NULL,
                `buyer_name` VARCHAR(80) NOT NULL,
                `redeemed` TINYINT(1) NOT NULL DEFAULT 0,
                `redeemed_at` TIMESTAMP NULL,
                `purchased_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (`ticket_code`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
    end)
    if ok then
        print(('[srp_venues] Ready (%d venues, %d studio(s), /venues, /charts, /invoice, /streamer, /label, /concert).'):format(
            #SRPVenuesConfig.venues,
            #SRPVenuesConfig.studios
        ))
    else
        print('[srp_venues] WARNING: Schema check failed: ' .. tostring(err))
    end
end)

-- ============================================================================
-- Music Industry Expansion: Profiles, Labels, Immutable Splits & Concerts (Workstream F)
-- Gated by musicIndustry AND musicIndustryExpansionEnabled (default OFF).
-- ============================================================================
lib.callback.register('srp_venues:getMusicHub', function(source)
    if not isMusicExtEnabled() then
        return { enabled = false, message = 'Expanded music labels & splits are currently disabled.' }
    end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return { enabled = false, message = 'Character not loaded.' } end
    local profile = MySQL.single.await('SELECT `stage_name`, `primary_genre`, `bio`, `label_id` FROM `srp_music_profiles` WHERE `citizenid` = ?', { cid })
    local labels = MySQL.query.await('SELECT `id`, `name`, `owner_name`, `default_cut_bps` FROM `srp_music_labels` ORDER BY `id` DESC LIMIT 20') or {}
    local splitAgg = MySQL.single.await('SELECT COALESCE(SUM(`pending_payout`), 0) AS total_pending FROM `srp_music_splits` WHERE `recipient_cid` = ? AND `pending_payout` > 0', { cid })
    local allTracks = MySQL.query.await(
        'SELECT `id`, `artist_cid`, `artist_name`, `title`, `genre`, `streams`, `royalties_earned` FROM `srp_music_tracks` ORDER BY `streams` DESC, `royalties_earned` DESC LIMIT 50'
    ) or {}
    local myTracks = {}
    local fameScore = 0
    local artistScores = {}
    for i = 1, #allTracks do
        local t = allTracks[i]
        local sc = ((tonumber(t.streams) or 0) * 10) + (tonumber(t.royalties_earned) or 0)
        local key = t.artist_cid or t.artist_name
        if not artistScores[key] then
            artistScores[key] = { name = t.artist_name, score = 0, tracks = 0 }
        end
        artistScores[key].score = artistScores[key].score + sc
        artistScores[key].tracks = artistScores[key].tracks + 1
        if t.artist_cid == cid then
            fameScore = fameScore + sc
            myTracks[#myTracks + 1] = { id = t.id, title = t.title, genre = t.genre, streams = t.streams }
        end
    end
    local awards = {}
    for _, v in pairs(artistScores) do awards[#awards + 1] = v end
    table.sort(awards, function(a, b) if a.score ~= b.score then return a.score > b.score end return tostring(a.name) < tostring(b.name) end)
    while #awards > 3 do awards[#awards] = nil end
    local fameTier = fameScore >= 1500 and 'City Icon' or (fameScore >= 600 and 'Club Headliner' or (fameScore >= 200 and 'Local Act' or 'Bedroom Artist'))
    return {
        enabled = true,
        profile = profile,
        labels = labels,
        myTracks = myTracks,
        fameScore = fameScore,
        fameTier = fameTier,
        awards = awards,
        pendingSplitRoyalties = splitAgg and tonumber(splitAgg.total_pending) or 0,
    }
end)

lib.callback.register('srp_venues:setArtistProfile', function(source, rawStageName, rawGenre, rawBio)
    if not isMusicExtEnabled() then return { ok = false, message = 'Music industry expansion disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'venues:music_ext') then return { ok = false, message = 'Slow down.' } end
    local okN, stageName = exports.srp_security:AssertString(rawStageName, 2, 44)
    if not okN then return { ok = false, message = 'Stage name must be 2–44 characters.' } end
    local genre = validGenres[rawGenre] and rawGenre or 'Hip-Hop'
    local bio = exports.srp_security:SanitizeText(tostring(rawBio or ''), 175)
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end
    MySQL.query.await(
        'INSERT INTO `srp_music_profiles` (`citizenid`, `stage_name`, `primary_genre`, `bio`) VALUES (?, ?, ?, ?) ON DUPLICATE KEY UPDATE `stage_name` = VALUES(`stage_name`), `primary_genre` = VALUES(`primary_genre`), `bio` = VALUES(`bio`)',
        { cid, stageName, genre, bio }
    )
    return { ok = true, message = ('Saved artist profile "%s" (%s).'):format(stageName, genre) }
end)

lib.callback.register('srp_venues:createLabel', function(source, rawName, rawCutBps)
    if not isMusicExtEnabled() then return { ok = false, message = 'Music industry expansion disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'venues:music_ext') then return { ok = false, message = 'Slow down.' } end
    local okN, name = exports.srp_security:AssertString(rawName, 3, 44)
    if not okN then return { ok = false, message = 'Label name must be 3–44 characters.' } end
    local cutBps = math.floor(tonumber(rawCutBps) or 1500)
    if cutBps < 0 or cutBps > 5000 then
        return { ok = false, message = 'Default label cut must be 0–5000 bps (0%–50%).' }
    end
    local existing = MySQL.single.await('SELECT `id` FROM `srp_music_labels` WHERE LOWER(`name`) = LOWER(?)', { name })
    if existing then return { ok = false, message = 'A record label with that name already exists.' } end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end
    local fee = SRPVenuesConfig.labelCreationFee or 5000
    if not removeBankNoOverdraft(p, fee, 'srp-music-label-create') then
        return { ok = false, message = ('Need $%d bank to register a record label.'):format(fee) }
    end
    local ownerName = getCharName(p, source)
    local id = MySQL.insert.await(
        'INSERT INTO `srp_music_labels` (`name`, `owner_cid`, `owner_name`, `default_cut_bps`) VALUES (?, ?, ?, ?)',
        { name, cid, ownerName, cutBps }
    )
    logTel('sink', 'music_label_register', fee, cid)
    return { ok = true, labelId = id, message = ('Registered record label "%s" (%.1f%% default cut).'):format(name, cutBps / 100) }
end)

-- Register immutable collaborator royalty splits on a track (SUM of share_bps MUST equal 10000)
lib.callback.register('srp_venues:setTrackSplits', function(source, rawTrackId, rawSplits)
    if not isMusicExtEnabled() then return { ok = false, message = 'Music industry expansion disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'venues:music_ext') then return { ok = false, message = 'Slow down.' } end
    local okId, tid = exports.srp_security:AssertPositiveInt(tonumber(rawTrackId))
    if not okId or type(rawSplits) ~= 'table' or #rawSplits < 1 or #rawSplits > (SRPVenuesConfig.maxCollaboratorSplits or 5) then
        return { ok = false, message = 'Provide 1–5 collaborator split entries.' }
    end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    local track = MySQL.single.await('SELECT `id`, `artist_cid`, `title` FROM `srp_music_tracks` WHERE `id` = ?', { tid })
    if not track or track.artist_cid ~= cid then
        return { ok = false, message = 'Only the track\'s primary artist can set royalty splits.' }
    end
    local existing = MySQL.query.await('SELECT `recipient_cid` FROM `srp_music_splits` WHERE `track_id` = ?', { tid }) or {}
    if #existing > 0 then
        return { ok = false, message = 'Royalty splits for this track are already locked and immutable.' }
    end

    local totalBps = 0
    local seen = {}
    local clean = {}
    for i = 1, #rawSplits do
        local entry = rawSplits[i]
        if type(entry) ~= 'table' then return { ok = false, message = 'Malformed split entry.' } end
        local okC, rcid = exports.srp_security:AssertString(entry.citizenid, 3, 50)
        local okB, bps = exports.srp_security:AssertPositiveInt(tonumber(entry.share_bps), 10000)
        if not okC or not okB then
            return { ok = false, message = 'Each split requires a valid citizenid and share_bps (1–10000).' }
        end
        if seen[rcid] then
            return { ok = false, message = 'Duplicate collaborator citizenid in split sheet.' }
        end
        seen[rcid] = true
        totalBps = totalBps + bps
        local role = exports.srp_security:SanitizeText(tostring(entry.role or 'collaborator'), 28)
        clean[#clean + 1] = { citizenid = rcid, role = role ~= '' and role or 'collaborator', share_bps = bps }
    end
    if totalBps ~= 10000 then
        return { ok = false, message = ('Royalty split basis points must equal exactly 10000 (100%%); got %d.'):format(totalBps) }
    end

    for i = 1, #clean do
        MySQL.query.await(
            'INSERT INTO `srp_music_splits` (`track_id`, `recipient_cid`, `role_label`, `share_bps`, `pending_payout`, `locked`) VALUES (?, ?, ?, ?, 0, 1)',
            { tid, clean[i].citizenid, clean[i].role, clean[i].share_bps }
        )
    end
    return { ok = true, count = #clean, message = ('Locked immutable royalty split sheet (%d recipients, 100.00%%) on "%s".'):format(#clean, track.title) }
end)

lib.callback.register('srp_venues:claimSplitRoyalties', function(source)
    if not isMusicExtEnabled() then return { ok = false, message = 'Music industry expansion disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'venues:royalties') then return { ok = false, message = 'Slow down.' } end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end
    local rows = MySQL.query.await(
        'SELECT `track_id`, `pending_payout` FROM `srp_music_splits` WHERE `recipient_cid` = ? AND `pending_payout` > 0',
        { cid }
    ) or {}
    if #rows == 0 then return { ok = false, message = 'No pending collaborator split royalties.' } end
    local total = 0
    local taken = {}
    for i = 1, #rows do
        local tid = tonumber(rows[i].track_id)
        local amt = math.floor(tonumber(rows[i].pending_payout) or 0)
        if tid and amt > 0 then
            local upd = MySQL.update.await(
                'UPDATE `srp_music_splits` SET `pending_payout` = `pending_payout` - ? WHERE `track_id` = ? AND `recipient_cid` = ? AND `pending_payout` >= ?',
                { amt, tid, cid, amt }
            )
            if (tonumber(upd) or 0) == 1 then
                total = total + amt
                taken[#taken + 1] = { track_id = tid, amt = amt }
            end
        end
    end
    if total <= 0 then return { ok = false, message = 'No pending collaborator split royalties.' } end
    if p.Functions.AddMoney('bank', total, 'srp-music-split-claim') == false then
        for i = 1, #taken do
            MySQL.update.await(
                'UPDATE `srp_music_splits` SET `pending_payout` = `pending_payout` + ? WHERE `track_id` = ? AND `recipient_cid` = ?',
                { taken[i].amt, taken[i].track_id, cid }
            )
        end
        return { ok = false, message = 'Bank deposit failed; split royalties preserved.' }
    end
    return { ok = true, amount = total, message = ('Claimed $%d in collaborator royalty splits!'):format(total) }
end)

lib.callback.register('srp_venues:getConcerts', function(source)
    if not isMusicExtEnabled() then return { enabled = false, message = 'Concert ticketing is currently disabled.' } end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid or nil
    local rows = MySQL.query.await(
        'SELECT `id`, `venue_id`, `title`, `host_cid`, `host_name`, `starts_at_label`, `ticket_price`, `capacity`, `tickets_sold`, `revenue_pending`, `status`, `stream_url` FROM `srp_music_concerts` WHERE `status` IN (?, ?) ORDER BY `id` DESC LIMIT 20',
        { 'scheduled', 'live' }
    ) or {}
    return { enabled = true, viewerCid = cid, isPromoter = hasPromoterCert(source), concerts = rows }
end)

lib.callback.register('srp_venues:createConcert', function(source, rawVenueId, rawTitle, rawStartsAt, rawPrice, rawCap, rawUrl)
    if not isMusicExtEnabled() then return { ok = false, message = 'Concert ticketing is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'venues:music_ext') then return { ok = false, message = 'Slow down.' } end
    local okV, vid = exports.srp_security:AssertString(rawVenueId, 2, 32)
    local venue = okV and venueById[vid] or nil
    if not venue or not venue.djBooth then return { ok = false, message = 'Select a venue with a DJ / concert stage.' } end
    local okT, title = exports.srp_security:AssertString(rawTitle, 3, 60)
    local okS, startsAt = exports.srp_security:AssertString(rawStartsAt, 3, 44)
    if not okT or not okS then return { ok = false, message = 'Enter a valid title and showtime.' } end
    local price = math.floor(tonumber(rawPrice) or 0)
    if price < 0 or price > (SRPVenuesConfig.maxTicketPrice or 1000) then
        return { ok = false, message = ('Ticket price must be $0–$%d.'):format(SRPVenuesConfig.maxTicketPrice or 1000) }
    end
    local maxCap = hasPromoterCert(source) and (SRPVenuesConfig.promoterConcertCapacity or 200) or (SRPVenuesConfig.maxConcertCapacity or 100)
    local cap = math.max(5, math.min(maxCap, math.floor(tonumber(rawCap) or 40)))
    local url = nil
    if type(rawUrl) == 'string' and rawUrl ~= '' then
        if not isSafeAudioUrl(rawUrl) then return { ok = false, message = 'Concert stream URL must be a valid https:// link.' } end
        url = rawUrl
    end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end
    local id = MySQL.insert.await(
        'INSERT INTO `srp_music_concerts` (`venue_id`, `title`, `host_cid`, `host_name`, `starts_at_label`, `ticket_price`, `capacity`, `tickets_sold`, `revenue_pending`, `status`, `stream_url`) VALUES (?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?)',
        { vid, title, cid, getCharName(p, source), startsAt, price, cap, 'scheduled', url }
    )
    return { ok = true, concertId = id, capacity = cap, message = ('Posted concert "%s" at %s ($%d, cap %d).'):format(title, venue.label, price, cap) }
end)

lib.callback.register('srp_venues:setConcertState', function(source, rawConcertId, nextState)
    if not isMusicExtEnabled() then return { ok = false, message = 'Concert ticketing disabled.' } end
    local okId, cidNum = exports.srp_security:AssertPositiveInt(tonumber(rawConcertId))
    if not okId or (nextState ~= 'live' and nextState ~= 'ended') then return { ok = false, message = 'Invalid state.' } end
    local row = MySQL.single.await('SELECT `id`, `venue_id`, `title`, `host_cid`, `host_name`, `stream_url`, `status` FROM `srp_music_concerts` WHERE `id` = ?', { cidNum })
    if not row then return { ok = false, message = 'Concert not found.' } end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if row.host_cid ~= cid and not exports.srp_security:AssertAdmin(source, 'admin') then
        return { ok = false, message = 'Only the concert host or an admin can change show state.' }
    end
    MySQL.update.await('UPDATE `srp_music_concerts` SET `status` = ? WHERE `id` = ?', { nextState, cidNum })
    local venue = venueById[row.venue_id]
    if venue and venue.djBooth then
        if nextState == 'live' and row.stream_url and isSafeAudioUrl(row.stream_url) then
            local state = {
                boothId = 'srp_dj_' .. row.venue_id,
                venueLabel = venue.label,
                url = row.stream_url,
                volume = SRPVenuesConfig.djDefaultVolume or 0.35,
                range = math.min(60.0, (venue.djBooth.soundRange or 32.0) + 12.0),
                coords = { x = venue.djBooth.coords.x, y = venue.djBooth.coords.y, z = venue.djBooth.coords.z },
                djName = row.host_name,
            }
            activeDj[row.venue_id] = state
            TriggerClientEvent('srp_venues:client:djSync', -1, row.venue_id, state)
        elseif nextState == 'ended' then
            activeDj[row.venue_id] = nil
            TriggerClientEvent('srp_venues:client:djSync', -1, row.venue_id, nil)
        end
    end
    return { ok = true, status = nextState, message = ('Concert "%s" is now %s.'):format(row.title, nextState) }
end)

lib.callback.register('srp_venues:buyConcertTicket', function(source, rawConcertId)
    if not isMusicExtEnabled() then return { ok = false, message = 'Concert ticketing disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'venues:music_ext') then return { ok = false, message = 'Slow down.' } end
    local okId, concertId = exports.srp_security:AssertPositiveInt(tonumber(rawConcertId))
    if not okId then return { ok = false, message = 'Invalid concert.' } end
    local row = MySQL.single.await('SELECT `id`, `title`, `host_cid`, `ticket_price`, `capacity`, `tickets_sold`, `status` FROM `srp_music_concerts` WHERE `id` = ?', { concertId })
    if not row or (row.status ~= 'scheduled' and row.status ~= 'live') then
        return { ok = false, message = 'Ticket sales are closed for this concert.' }
    end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end
    if row.host_cid == cid then return { ok = false, message = 'Hosts cannot purchase their own tickets.' } end

    local reserved = MySQL.update.await(
        'UPDATE `srp_music_concerts` SET `tickets_sold` = `tickets_sold` + 1 WHERE `id` = ? AND `tickets_sold` < `capacity` AND `status` IN (?, ?)',
        { concertId, 'scheduled', 'live' }
    )
    if (tonumber(reserved) or 0) ~= 1 then
        return { ok = false, message = 'This concert is sold out.' }
    end
    local price = math.floor(tonumber(row.ticket_price) or 0)
    if price > 0 then
        local paid = removeBankNoOverdraft(p, price, 'srp-concert-ticket-' .. concertId)
            or p.Functions.RemoveMoney('cash', price, 'srp-concert-ticket-' .. concertId)
        if not paid then
            MySQL.update.await('UPDATE `srp_music_concerts` SET `tickets_sold` = `tickets_sold` - 1 WHERE `id` = ? AND `tickets_sold` > 0', { concertId })
            return { ok = false, message = ('Need $%d for a ticket.'):format(price) }
        end
        MySQL.update.await('UPDATE `srp_music_concerts` SET `revenue_pending` = `revenue_pending` + ? WHERE `id` = ?', { price, concertId })
    end
    ticketSeq = ticketSeq + 1
    local code = ('SRP-C%d-%d-%d'):format(concertId, ticketSeq, math.random(1000, 9999))
    MySQL.insert.await(
        'INSERT INTO `srp_music_tickets` (`ticket_code`, `concert_id`, `buyer_cid`, `buyer_name`, `redeemed`) VALUES (?, ?, ?, ?, 0)',
        { code, concertId, cid, getCharName(p, source) }
    )
    return { ok = true, ticketCode = code, message = ('Ticket issued for "%s": %s'):format(row.title, code) }
end)

lib.callback.register('srp_venues:redeemConcertTicket', function(source, rawConcertId, rawCode)
    if not isMusicExtEnabled() then return { ok = false, message = 'Concert ticketing disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'venues:music_ext') then return { ok = false, message = 'Slow down.' } end
    local okId, concertId = exports.srp_security:AssertPositiveInt(tonumber(rawConcertId))
    local okC, code = exports.srp_security:AssertString(rawCode, 6, 48)
    if not okId or not okC then return { ok = false, message = 'Invalid concert or ticket code.' } end
    local concert = MySQL.single.await('SELECT `host_cid` FROM `srp_music_concerts` WHERE `id` = ?', { concertId })
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not concert or (concert.host_cid ~= cid and not exports.srp_security:AssertAdmin(source, 'admin')) then
        return { ok = false, message = 'Only the concert host or an admin can scan tickets.' }
    end
    local updated = MySQL.update.await(
        'UPDATE `srp_music_tickets` SET `redeemed` = 1, `redeemed_at` = CURRENT_TIMESTAMP WHERE `ticket_code` = ? AND `concert_id` = ? AND `redeemed` = 0',
        { code, concertId }
    )
    if (tonumber(updated) or 0) ~= 1 then
        return { ok = false, message = 'Ticket invalid or already redeemed.' }
    end
    return { ok = true, message = ('Ticket %s validated and checked in!'):format(code) }
end)

lib.callback.register('srp_venues:claimConcertRevenue', function(source, rawConcertId)
    if not isMusicExtEnabled() then return { ok = false, message = 'Concert ticketing disabled.' } end
    local okId, concertId = exports.srp_security:AssertPositiveInt(tonumber(rawConcertId))
    if not okId then return { ok = false, message = 'Invalid concert.' } end
    local row = MySQL.single.await('SELECT `host_cid`, `revenue_pending`, `title` FROM `srp_music_concerts` WHERE `id` = ?', { concertId })
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not row or row.host_cid ~= cid then return { ok = false, message = 'Only the host can claim box-office revenue.' } end
    local amt = math.floor(tonumber(row.revenue_pending) or 0)
    if amt <= 0 then return { ok = false, message = 'No pending box-office revenue.' } end
    local upd = MySQL.update.await(
        'UPDATE `srp_music_concerts` SET `revenue_pending` = `revenue_pending` - ? WHERE `id` = ? AND `host_cid` = ? AND `revenue_pending` >= ?',
        { amt, concertId, cid, amt }
    )
    if (tonumber(upd) or 0) ~= 1 then return { ok = false, message = 'Revenue already claimed.' } end
    if p.Functions.AddMoney('bank', amt, 'srp-concert-boxoffice-' .. concertId) == false then
        MySQL.update.await('UPDATE `srp_music_concerts` SET `revenue_pending` = `revenue_pending` + ? WHERE `id` = ?', { amt, concertId })
        return { ok = false, message = 'Bank deposit failed; box-office balance preserved.' }
    end
    return { ok = true, amount = amt, message = ('Collected $%d ticket revenue from "%s"!'):format(amt, row.title) }
end)
