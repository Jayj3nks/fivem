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

    local done = lib.progressBar({
        duration = 6000,
        label = 'Recording & mastering track...',
        canCancel = true,
        disable = { move = true, car = true, combat = true },
    })
    if not done then return end

    local res = lib.callback.await('srp_venues:recordTrack', false, studio.id, inp[1], inp[2], inp[3])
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
            local dzid = exports.ox_target:addSphereZone({
                coords = v.djBooth.coords,
                radius = 2.4,
                options = {
                    { name = 'srp_vdj_' .. v.id, icon = 'fa-solid fa-compact-disc', label = 'Use DJ Booth', onSelect = function() openDjMenu(v) end },
                },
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

RegisterCommand(SRPVenuesConfig.directoryCommand, openDirectory, false)
RegisterCommand(SRPVenuesConfig.chartsCommand, openChartsMenu, false)
RegisterCommand(SRPVenuesConfig.invoiceCommand, openInvoiceDialog, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPVenuesConfig.directoryCommand, 'GPS guide for restaurants, cafes, nightclubs, DJ stages & recording studios')
TriggerEvent('chat:addSuggestion', '/' .. SRPVenuesConfig.chartsCommand, 'View the Top 20 player-made music charts, tip artists & claim offline royalties')
TriggerEvent('chat:addSuggestion', '/' .. SRPVenuesConfig.invoiceCommand, 'Send a mutual-consent business invoice to a nearby player')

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
