-- Event/zone-driven client for srp_venues (0.00 ms idle — zero tick loops).
-- Supports MIT xsound for 3D zone-scoped DJ audio + /streamer mute toggle.

local streamerMuted = false
local knownDjStates = {}
local createdBlips = {}
local createdZones = {}

local function hasXsound()
    return GetResourceState('xsound') == 'started'
end

local function applyDjAudio(venueId, state)
    local soundId = 'srp_dj_' .. venueId
    if not hasXsound() then return end
    if streamerMuted or not state then
        pcall(function() exports.xsound:Destroy(soundId) end)
        return
    end
    pcall(function()
        local pos = vector3(state.coords.x, state.coords.y, state.coords.z)
        exports.xsound:PlayUrlPos(soundId, state.url, state.volume or 0.35, pos, false)
        exports.xsound:Distance(soundId, state.range or 32.0)
    end)
end

RegisterNetEvent('srp_venues:client:djSync', function(venueId, state)
    knownDjStates[venueId] = state
    applyDjAudio(venueId, state)
end)

RegisterCommand(SRPVenuesConfig.streamerCommand, function()
    streamerMuted = not streamerMuted
    for venueId, state in pairs(knownDjStates) do
        applyDjAudio(venueId, state)
    end
    lib.notify({
        title = 'Streamer Mode',
        description = streamerMuted and 'Muted all custom venue DJ audio.' or 'Unmuted venue DJ audio.',
        type = 'inform',
    })
end, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPVenuesConfig.streamerCommand, 'Toggle Streamer Mode (mutes custom nightclub/DJ audio)')

local function openVenueMenu(venue)
    local options = {}
    for i = 1, #venue.menu do
        local m = venue.menu[i]
        options[#options + 1] = {
            title = ('%s — $%d'):format(m.label, m.price),
            icon = 'utensils',
            onSelect = function()
                local res = lib.callback.await('srp_venues:orderItem', false, venue.id, m.item, 1)
                lib.notify({ title = venue.label, description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error' })
            end,
        }
    end
    if #options == 0 then
        options[1] = { title = 'Open Performance Venue', description = 'Step up to the DJ Booth to play music!', icon = 'music', readOnly = true }
    end
    lib.registerContext({ id = 'srp_venue_' .. venue.id, title = venue.label, options = options })
    lib.showContext('srp_venue_' .. venue.id)
end

local function openDjMenu(venue)
    local options = {
        {
            title = 'Play Audio Stream (https://)',
            description = hasXsound() and 'Plays 3D spatial audio scoped to this venue.' or 'xsound audio engine not running.',
            icon = 'play',
            onSelect = function()
                local inp = lib.inputDialog(venue.label .. ' — DJ Deck', {
                    { type = 'input', label = 'Direct https:// Audio / Stream URL', placeholder = 'https://...', required = true },
                    { type = 'slider', label = 'Volume (%)', min = 5, max = math.floor((SRPVenuesConfig.djMaxVolume or 0.65) * 100), default = 35 },
                })
                if not inp then return end
                local res = lib.callback.await('srp_venues:djControl', false, venue.id, 'play', inp[1], (inp[2] or 35) / 100)
                lib.notify({ title = 'DJ Deck', description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error' })
            end,
        },
        {
            title = 'Adjust Volume',
            icon = 'volume-high',
            onSelect = function()
                local inp = lib.inputDialog('DJ Volume', {
                    { type = 'slider', label = 'Volume (%)', min = 5, max = math.floor((SRPVenuesConfig.djMaxVolume or 0.65) * 100), default = 35 },
                })
                if not inp then return end
                local res = lib.callback.await('srp_venues:djControl', false, venue.id, 'volume', nil, (inp[1] or 35) / 100)
                lib.notify({ title = 'DJ Deck', description = res and res.message or 'Done', type = 'inform' })
            end,
        },
        {
            title = 'Stop Music',
            icon = 'stop',
            iconColor = '#fa5252',
            onSelect = function()
                local res = lib.callback.await('srp_venues:djControl', false, venue.id, 'stop')
                lib.notify({ title = 'DJ Deck', description = res and res.message or 'Done', type = 'inform' })
            end,
        },
    }
    lib.registerContext({ id = 'srp_dj_menu_' .. venue.id, title = venue.label .. ' — DJ Booth', options = options })
    lib.showContext('srp_dj_menu_' .. venue.id)
end

local function openStudioMenu(studio)
    local inp = lib.inputDialog(studio.label .. (' — Record Track ($%d)'):format(SRPVenuesConfig.studioSessionFee), {
        { type = 'input', label = 'Track Title', placeholder = 'Midnight in Los Santos', min = 2, max = 56, required = true },
        { type = 'select', label = 'Genre', options = SRPVenuesConfig.genres, default = 'Hip-Hop', required = true },
        { type = 'input', label = 'Record Label (optional)', placeholder = 'Independent', max = 48, required = false },
    })
    if not inp then return end

    local mastered = lib.skillCheck({ 'easy', 'medium' }, { 'w', 'a', 's', 'd' })
    if not mastered then
        pcall(PlaySoundFrontend, -1, 'CHECKPOINT_MISSED', 'HUD_MINI_GAME_SOUNDSET', false)
        lib.notify({ title = 'Recording Studio', description = 'Missed the vocal cue — take discarded (no fee charged). Try again!', type = 'inform' })
        return
    end

    local ped = cache and cache.ped or PlayerPedId()
    TaskStartScenarioInPlace(ped, 'WORLD_HUMAN_MUSICIAN', 0, true)
    local done = lib.progressBar({
        duration = 6000,
        label = 'Recording & mastering track...',
        canCancel = true,
        disable = { move = true, car = true, combat = true },
    })
    ClearPedTasks(ped)
    if not done then return end

    local res = lib.callback.await('srp_venues:recordTrack', false, studio.id, inp[1], inp[2], inp[3])
    if res and res.ok then pcall(PlaySoundFrontend, -1, 'FIRST_PLACE', 'HUD_MINI_GAME_SOUNDSET', false) end
    lib.notify({ title = 'Recording Studio', description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error', duration = 7000 })
end

local function openChartsMenu()
    local data = lib.callback.await('srp_venues:getCharts', false)
    if not data or not data.enabled then
        lib.notify({ title = 'City Charts', description = 'Music charts are currently disabled.', type = 'inform' })
        return
    end
    local options = {}
    local pending = tonumber(data.pendingRoyalties) or 0
    if pending > 0 then
        options[#options + 1] = {
            title = ('Claim Pending Royalties — $%d'):format(pending),
            description = 'Fan tips earned while you were offline. Click to deposit to your bank!',
            icon = 'money-bill-wave',
            iconColor = '#40c057',
            onSelect = function()
                local cr = lib.callback.await('srp_venues:claimRoyalties', false)
                lib.notify({ title = 'Music Royalties', description = cr and cr.message or 'Done', type = cr and cr.ok and 'success' or 'error' })
                openChartsMenu()
            end,
        }
    end
    local tracks = data.tracks or {}
    if #tracks == 0 then
        options[#options + 1] = { title = 'No tracks released yet!', description = 'Visit Record A Studios (/venues) to drop the first single.', icon = 'record-vinyl', readOnly = true }
    else
        for i = 1, #tracks do
            local t = tracks[i]
            options[#options + 1] = {
                title = ('#%d  "%s" — %s'):format(i, t.title, t.artist_name),
                description = ('%s%s | Quality: %d/100 | Streams: %d | Royalties: $%d'):format(
                    t.genre,
                    t.label_name and (' (' .. t.label_name .. ')') or '',
                    t.quality_score,
                    t.streams,
                    t.royalties_earned
                ),
                icon = 'music',
                arrow = true,
                onSelect = function()
                    local tips = {}
                    for _, amt in ipairs(SRPVenuesConfig.fanTipOptions) do
                        tips[#tips + 1] = {
                            title = ('Stream & Tip $%d Royalty'):format(amt),
                            icon = 'heart',
                            onSelect = function()
                                local res = lib.callback.await('srp_venues:supportTrack', false, t.id, amt)
                                lib.notify({ title = 'City Charts', description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error' })
                                openChartsMenu()
                            end,
                        }
                    end
                    lib.registerContext({ id = 'srp_track_tip_' .. t.id, title = t.title, menu = 'srp_music_charts', options = tips })
                    lib.showContext('srp_track_tip_' .. t.id)
                end,
            }
        end
    end
    lib.registerContext({ id = 'srp_music_charts', title = 'Los Santos Top 20 Music Charts', options = options })
    lib.showContext('srp_music_charts')
end

local function openDirectory()
    local options = {}
    for i = 1, #SRPVenuesConfig.venues do
        local v = SRPVenuesConfig.venues[i]
        options[#options + 1] = {
            title = v.label,
            description = (v.djBooth and 'Food/Drinks + Live DJ Booth' or 'Food & Drinks Hub') .. ' — Click for GPS',
            icon = v.djBooth and 'compact-disc' or 'mug-hot',
            onSelect = function()
                SetNewWaypoint(v.coords.x + 0.0, v.coords.y + 0.0)
                lib.notify({ title = 'GPS Set', description = v.label, type = 'inform' })
            end,
        }
    end
    for i = 1, #SRPVenuesConfig.studios do
        local s = SRPVenuesConfig.studios[i]
        options[#options + 1] = {
            title = s.label,
            description = 'Recording Studio — Drop tracks onto /charts (Click for GPS)',
            icon = 'microphone',
            onSelect = function()
                SetNewWaypoint(s.coords.x + 0.0, s.coords.y + 0.0)
                lib.notify({ title = 'GPS Set', description = s.label, type = 'inform' })
            end,
        }
    end
    lib.registerContext({ id = 'srp_venues_dir', title = 'Social Venues, Clubs & Studios', options = options })
    lib.showContext('srp_venues_dir')
end

CreateThread(function()
    for i = 1, #SRPVenuesConfig.venues do
        local v = SRPVenuesConfig.venues[i]
        local b = AddBlipForCoord(v.coords.x, v.coords.y, v.coords.z)
        SetBlipSprite(b, v.blip.sprite)
        SetBlipColour(b, v.blip.color)
        SetBlipScale(b, v.blip.scale)
        SetBlipAsShortRange(b, true)
        BeginTextCommandSetBlipName('STRING')
        AddTextComponentSubstringPlayerName(v.label)
        EndTextCommandSetBlipName(b)
        createdBlips[#createdBlips + 1] = b

        if #v.menu > 0 then
            local zid = exports.ox_target:addSphereZone({
                coords = v.coords,
                radius = 2.6,
                options = {
                    { name = 'srp_vmenu_' .. v.id, icon = 'fa-solid fa-utensils', label = 'Open ' .. v.label .. ' Menu', onSelect = function() openVenueMenu(v) end },
                },
            })
            if zid then createdZones[#createdZones + 1] = zid end
        end
        if v.djBooth then
            local djOpts = {
                { name = 'srp_vdj_' .. v.id, icon = 'fa-solid fa-compact-disc', label = 'Use DJ Booth', onSelect = function() openDjMenu(v) end },
                {
                    name = 'srp_vconc_' .. v.id,
                    icon = 'fa-solid fa-ticket',
                    label = 'Concert Box Office & Ticketing',
                    canInteract = function()
                        local ok, val = pcall(function() return exports.srp_config and exports.srp_config:GetFeatureFlag(SRPVenuesConfig.musicExpansionFlag or 'musicIndustryExpansionEnabled') end)
                        return ok and val == true
                    end,
                    onSelect = function() ExecuteCommand(SRPVenuesConfig.concertCommand or 'concert') end,
                },
            }
            local dzid = exports.ox_target:addSphereZone({
                coords = v.djBooth.coords,
                radius = 2.4,
                options = djOpts,
            })
            if dzid then createdZones[#createdZones + 1] = dzid end
        end
    end

    for i = 1, #SRPVenuesConfig.studios do
        local s = SRPVenuesConfig.studios[i]
        local b = AddBlipForCoord(s.coords.x, s.coords.y, s.coords.z)
        SetBlipSprite(b, s.blip.sprite)
        SetBlipColour(b, s.blip.color)
        SetBlipScale(b, s.blip.scale)
        SetBlipAsShortRange(b, true)
        BeginTextCommandSetBlipName('STRING')
        AddTextComponentSubstringPlayerName(s.label)
        EndTextCommandSetBlipName(b)
        createdBlips[#createdBlips + 1] = b

        local szid = exports.ox_target:addSphereZone({
            coords = s.coords,
            radius = 2.8,
            options = {
                { name = 'srp_studio_' .. s.id, icon = 'fa-solid fa-microphone', label = 'Record a Track ($' .. SRPVenuesConfig.studioSessionFee .. ')', onSelect = function() openStudioMenu(s) end },
                {
                    name = 'srp_studio_lbl_' .. s.id,
                    icon = 'fa-solid fa-compact-disc',
                    label = 'Artist Profile, Labels & Royalty Splits',
                    canInteract = function()
                        local ok, val = pcall(function() return exports.srp_config and exports.srp_config:GetFeatureFlag(SRPVenuesConfig.musicExpansionFlag or 'musicIndustryExpansionEnabled') end)
                        return ok and val == true
                    end,
                    onSelect = function() ExecuteCommand(SRPVenuesConfig.labelCommand or 'label') end,
                },
            },
        })
        if szid then createdZones[#createdZones + 1] = szid end
    end

    local states = lib.callback.await('srp_venues:getDjStates', false)
    if type(states) == 'table' then
        for vid, st in pairs(states) do
            knownDjStates[vid] = st
            applyDjAudio(vid, st)
        end
    end
end)

local function openInvoiceDialog()
    local inp = lib.inputDialog('Send Business Invoice', {
        { type = 'number', label = 'Customer Server ID', required = true, min = 1 },
        { type = 'number', label = ('Amount ($1–$%d)'):format(SRPVenuesConfig.invoiceMaxAmount or 25000), required = true, min = 1, max = SRPVenuesConfig.invoiceMaxAmount or 25000 },
        { type = 'input', label = 'Reason / Service', placeholder = 'VIP table, engine repair, legal retainer...', required = true, min = 3, max = 90 },
        { type = 'checkbox', label = 'Deposit to on-duty business society account (if eligible)', checked = true },
    })
    if not inp then return end
    local res = lib.callback.await('srp_venues:sendInvoice', false, inp[1], inp[2], inp[3], inp[4] == true)
    lib.notify({ title = 'Invoice', description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error' })
end

RegisterNetEvent('srp_venues:client:invoicePrompt', function(inv)
    if type(inv) ~= 'table' or not inv.id then return end
    local dest = inv.societyJob and (' (' .. inv.societyJob .. ' business account)') or ''
    local choice = lib.alertDialog({
        header = ('Invoice #%d — $%d'):format(inv.id, inv.amount or 0),
        content = ('From: **%s**%s\n\nReason: %s\n\nAccept and pay now?'):format(tostring(inv.fromName), dest, tostring(inv.reason)),
        centered = true,
        cancel = true,
        labels = { confirm = 'Pay $' .. tostring(inv.amount or 0), cancel = 'Decline' },
    })
    local res = lib.callback.await('srp_venues:respondInvoice', false, inv.id, choice == 'confirm')
    lib.notify({ title = 'Invoice', description = res and res.message or 'Done', type = (res and res.ok and res.paid) and 'success' or 'inform' })
end)

local function openLabelMenu()
    local data = lib.callback.await('srp_venues:getMusicHub', false)
    if not data or not data.enabled then
        lib.notify({ title = 'Music Labels', description = (data and data.message) or 'Music industry expansion is currently disabled.', type = 'inform' })
        return
    end
    local options = {
        {
            title = ('Artist Fame Tier: %s (%d score)'):format(data.fameTier or 'Bedroom Artist', tonumber(data.fameScore) or 0),
            description = 'Built strictly from unique audience streams and fan royalty support.',
            icon = 'star',
            iconColor = '#fab005',
            readOnly = true,
        },
    }
    local pendingSplit = tonumber(data.pendingSplitRoyalties) or 0
    if pendingSplit > 0 then
        options[#options + 1] = {
            title = ('Claim Split Royalties — $%d'):format(pendingSplit),
            icon = 'money-bill-wave',
            iconColor = '#40c057',
            onSelect = function()
                local r = lib.callback.await('srp_venues:claimSplitRoyalties', false)
                lib.notify({ title = 'Royalty Splits', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                openLabelMenu()
            end,
        }
    end
    options[#options + 1] = {
        title = data.profile and ('Edit Artist Profile (%s)'):format(data.profile.stage_name) or 'Create Artist Profile',
        description = data.profile and (data.profile.primary_genre .. ' — ' .. (data.profile.bio or '')) or 'Set your stage name, genre, and bio.',
        icon = 'user-astronaut',
        onSelect = function()
            local inp = lib.inputDialog('Artist Profile', {
                { type = 'input', label = 'Stage Name', default = data.profile and data.profile.stage_name or '', min = 2, max = 44, required = true },
                { type = 'select', label = 'Primary Genre', options = SRPVenuesConfig.genres, default = data.profile and data.profile.primary_genre or 'Hip-Hop', required = true },
                { type = 'textarea', label = 'Short Bio', default = data.profile and data.profile.bio or '', max = 175 },
            })
            if not inp then return end
            local r = lib.callback.await('srp_venues:setArtistProfile', false, inp[1], inp[2], inp[3])
            lib.notify({ title = 'Artist Profile', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
        end,
    }
    options[#options + 1] = {
        title = ('Register Record Label ($%d bank)'):format(SRPVenuesConfig.labelCreationFee or 5000),
        icon = 'compact-disc',
        onSelect = function()
            local inp = lib.inputDialog('Register Record Label', {
                { type = 'input', label = 'Label Name', min = 3, max = 44, required = true },
                { type = 'slider', label = 'Default Cut (%)', min = 0, max = 50, default = 15 },
            })
            if not inp then return end
            local r = lib.callback.await('srp_venues:createLabel', false, inp[1], (inp[2] or 15) * 100)
            lib.notify({ title = 'Record Label', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
        end,
    }
    if #(data.myTracks or {}) > 0 then
        options[#options + 1] = {
            title = 'Lock Track Royalty Split Sheet (100%)',
            description = 'Assign immutable percentage shares between you and up to 2 collaborators.',
            icon = 'file-signature',
            onSelect = function()
                local tOpts = {}
                for i = 1, #data.myTracks do
                    local t = data.myTracks[i]
                    tOpts[#tOpts + 1] = { value = tostring(t.id), label = ('#%d "%s" (%s)'):format(t.id, t.title, t.genre) }
                end
                local inp = lib.inputDialog('Lock Immutable Royalty Splits', {
                    { type = 'select', label = 'Track', options = tOpts, required = true },
                    { type = 'input', label = 'Your Citizen ID', min = 3, max = 50, required = true },
                    { type = 'number', label = 'Your Share (%)', default = 70, min = 1, max = 99, required = true },
                    { type = 'input', label = 'Collaborator 1 Citizen ID', min = 3, max = 50, required = true },
                    { type = 'number', label = 'Collaborator 1 Share (%)', default = 30, min = 1, max = 99, required = true },
                    { type = 'input', label = 'Collaborator 2 Citizen ID (optional)', max = 50, required = false },
                    { type = 'number', label = 'Collaborator 2 Share (%)', default = 0, min = 0, max = 98, required = false },
                })
                if not inp then return end
                local splits = {
                    { citizenid = inp[2], role = 'artist', share_bps = math.floor(inp[3]) * 100 },
                    { citizenid = inp[4], role = 'producer', share_bps = math.floor(inp[5]) * 100 },
                }
                if inp[6] and inp[6] ~= '' and (tonumber(inp[7]) or 0) > 0 then
                    splits[#splits + 1] = { citizenid = inp[6], role = 'feature', share_bps = math.floor(inp[7]) * 100 }
                end
                local r = lib.callback.await('srp_venues:setTrackSplits', false, tonumber(inp[1]), splits)
                lib.notify({ title = 'Royalty Splits', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error', duration = 8000 })
            end,
        }
    end
    for i = 1, #(data.awards or {}) do
        local a = data.awards[i]
        options[#options + 1] = {
            title = ('Music Award #%d: %s'):format(i, a.name),
            description = ('Weighted chart score: %d across %d release(s)'):format(a.score, a.tracks),
            icon = 'trophy',
            readOnly = true,
        }
    end
    for i = 1, #(data.labels or {}) do
        local l = data.labels[i]
        options[#options + 1] = {
            title = l.name,
            description = ('Founder: %s | Default split: %.1f%%'):format(l.owner_name, (tonumber(l.default_cut_bps) or 0) / 100),
            icon = 'building',
            readOnly = true,
        }
    end
    lib.registerContext({ id = 'srp_music_label_hub', title = 'Artist Profiles & Record Labels', options = options })
    lib.showContext('srp_music_label_hub')
end

local function openConcertMenu()
    local data = lib.callback.await('srp_venues:getConcerts', false)
    if not data or not data.enabled then
        lib.notify({ title = 'Concerts', description = (data and data.message) or 'Concert ticketing is currently disabled.', type = 'inform' })
        return
    end
    local options = {
        {
            title = 'Book a Ticketed Concert',
            description = data.isPromoter and 'Event Promoter cert active (max 200 cap).' or 'Uses venue DJ stage & respects /streamer mute mode.',
            icon = 'ticket',
            onSelect = function()
                local stageOpts = {}
                for i = 1, #SRPVenuesConfig.venues do
                    local v = SRPVenuesConfig.venues[i]
                    if v.djBooth then stageOpts[#stageOpts + 1] = { value = v.id, label = v.label } end
                end
                local inp = lib.inputDialog('Book Ticketed Concert', {
                    { type = 'select', label = 'Stage Venue', options = stageOpts, required = true },
                    { type = 'input', label = 'Show Title', min = 3, max = 60, required = true },
                    { type = 'input', label = 'Showtime Label', placeholder = 'Friday 10:00 PM EST', min = 3, max = 44, required = true },
                    { type = 'number', label = 'Ticket Price ($)', default = 50, min = 0, max = SRPVenuesConfig.maxTicketPrice or 1000, required = true },
                    { type = 'number', label = 'Capacity', default = 40, min = 5, max = data.isPromoter and 200 or 100, required = true },
                    { type = 'input', label = 'Direct https:// Stream URL (optional)', required = false },
                })
                if not inp then return end
                local r = lib.callback.await('srp_venues:createConcert', false, inp[1], inp[2], inp[3], inp[4], inp[5], inp[6])
                lib.notify({ title = 'Concerts', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                openConcertMenu()
            end,
        },
    }
    for i = 1, #(data.concerts or {}) do
        local c = data.concerts[i]
        local isHost = c.host_cid == data.viewerCid
        options[#options + 1] = {
            title = ('[%s] %s (%d/%d sold — $%d)'):format(tostring(c.status):upper(), c.title, c.tickets_sold or 0, c.capacity or 0, c.ticket_price or 0),
            description = ('%s | Host: %s | Venue: %s'):format(c.starts_at_label, c.host_name, c.venue_id),
            icon = 'music',
            arrow = true,
            onSelect = function()
                local sub = {}
                if not isHost then
                    sub[#sub + 1] = {
                        title = ('Buy Ticket ($%d)'):format(c.ticket_price or 0),
                        icon = 'ticket',
                        onSelect = function()
                            local r = lib.callback.await('srp_venues:buyConcertTicket', false, c.id)
                            lib.notify({ title = c.title, description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error', duration = 10000 })
                        end,
                    }
                else
                    sub[#sub + 1] = {
                        title = c.status == 'live' and 'End Concert & Stop Audio' or 'Start Concert (Sync Stage Audio)',
                        icon = c.status == 'live' and 'stop' or 'play',
                        onSelect = function()
                            local r = lib.callback.await('srp_venues:setConcertState', false, c.id, c.status == 'live' and 'ended' or 'live')
                            lib.notify({ title = c.title, description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                            openConcertMenu()
                        end,
                    }
                    sub[#sub + 1] = {
                        title = 'Scan / Redeem Ticket Code',
                        icon = 'qrcode',
                        onSelect = function()
                            local inp = lib.inputDialog('Redeem Ticket', { { type = 'input', label = 'Ticket Code', required = true } })
                            if not inp then return end
                            local r = lib.callback.await('srp_venues:redeemConcertTicket', false, c.id, inp[1])
                            lib.notify({ title = 'Check-In', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                        end,
                    }
                    if (tonumber(c.revenue_pending) or 0) > 0 then
                        sub[#sub + 1] = {
                            title = ('Claim Box Office ($%d)'):format(c.revenue_pending),
                            icon = 'dollar-sign',
                            onSelect = function()
                                local r = lib.callback.await('srp_venues:claimConcertRevenue', false, c.id)
                                lib.notify({ title = 'Box Office', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                                openConcertMenu()
                            end,
                        }
                    end
                end
                lib.registerContext({ id = 'srp_concert_' .. c.id, title = c.title, menu = 'srp_concerts_menu', options = sub })
                lib.showContext('srp_concert_' .. c.id)
            end,
        }
    end
    lib.registerContext({ id = 'srp_concerts_menu', title = 'Live Concerts & Ticketing', options = options })
    lib.showContext('srp_concerts_menu')
end

RegisterCommand(SRPVenuesConfig.directoryCommand, openDirectory, false)
RegisterCommand(SRPVenuesConfig.chartsCommand, openChartsMenu, false)
RegisterCommand(SRPVenuesConfig.invoiceCommand, openInvoiceDialog, false)
RegisterCommand(SRPVenuesConfig.labelCommand or 'label', openLabelMenu, false)
RegisterCommand(SRPVenuesConfig.concertCommand or 'concert', openConcertMenu, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPVenuesConfig.directoryCommand, 'GPS guide for restaurants, cafes, nightclubs, DJ stages & recording studios')
TriggerEvent('chat:addSuggestion', '/' .. SRPVenuesConfig.chartsCommand, 'View the Top 20 player-made music charts, tip artists & claim offline royalties')
TriggerEvent('chat:addSuggestion', '/' .. SRPVenuesConfig.invoiceCommand, 'Send a mutual-consent business invoice to a nearby player')
TriggerEvent('chat:addSuggestion', '/' .. (SRPVenuesConfig.labelCommand or 'label'), 'Manage artist profile, record labels & collaborator royalty splits')
TriggerEvent('chat:addSuggestion', '/' .. (SRPVenuesConfig.concertCommand or 'concert'), 'Book concerts, buy/redeem tickets & collect box-office revenue')

AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    for vid in pairs(knownDjStates) do applyDjAudio(vid, nil) end
    for i = 1, #createdZones do
        pcall(function() exports.ox_target:removeZone(createdZones[i]) end)
    end
    for i = 1, #createdBlips do
        if DoesBlipExist(createdBlips[i]) then RemoveBlip(createdBlips[i]) end
    end
end)
