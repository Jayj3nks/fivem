-- Event/zone-driven client for srp_sports (0.00 ms idle — zero tick loops).

local createdBlips = {}
local createdZones = {}
local nuiOpen = false
local activeSportToken = nil
local activeTournamentId = nil

local function closeNui()
    if not nuiOpen then return end
    nuiOpen = false
    activeSportToken = nil
    activeTournamentId = nil
    SetNuiFocus(false, false)
    SendNUIMessage({ action = 'close' })
end

RegisterNUICallback('close', function(_, cb)
    closeNui()
    cb({ ok = true })
end)

RegisterNUICallback('submitScore', function(data, cb)
    if type(data) == 'table' and data.sportId and data.score then
        local tok = activeSportToken
        local tid = activeTournamentId
        activeSportToken = nil
        activeTournamentId = nil
        local res
        if tid then
            res = lib.callback.await('srp_sports:submitTournamentScore', false, tid, data.score, data.summary, tok, data.proof)
            lib.notify({
                title = 'Tournament Attempt',
                description = (res and res.message) or 'Score could not be recorded.',
                type = (res and res.ok) and 'success' or 'error',
                duration = 7000,
            })
        else
            res = lib.callback.await('srp_sports:submitScore', false, data.sportId, data.score, data.summary, tok, data.proof)
        end
        if res and res.ok then
            PlaySoundFrontend(-1, 'CHECKPOINT_NORMAL', 'HUD_MINI_GAME_SOUNDSET', false)
        end
        local board = lib.callback.await('srp_sports:getLeaderboard', false, data.sportId)
        cb({ ok = res and res.ok == true, leaderboard = board or {} })
    else
        cb({ ok = false, leaderboard = {} })
    end
end)

local function openSportNui(sportId, res, tournamentId)
    local board = lib.callback.await('srp_sports:getLeaderboard', false, sportId) or {}
    activeSportToken = res.sessionToken
    activeTournamentId = tournamentId
    nuiOpen = true
    SetNuiFocus(true, true)
    SendNUIMessage({
        action = 'open',
        sportId = sportId,
        label = res.label,
        unit = res.unit or 'pts',
        leaderboard = board,
    })
end

local function launchSport(sportId)
    local res = lib.callback.await('srp_sports:startSession', false, sportId)
    if not res or not res.ok then
        lib.notify({ title = 'Sports', description = (res and res.message) or 'Visit the sport venue first.', type = 'error' })
        return
    end
    openSportNui(sportId, res, nil)
end

local function launchTournamentMatch(tournamentId)
    local res = lib.callback.await('srp_sports:startTournamentMatch', false, tournamentId)
    if not res or not res.ok then
        lib.notify({ title = 'Tournament', description = (res and res.message) or 'Cannot launch match.', type = 'error' })
        return
    end
    openSportNui(res.sportId, res, tournamentId)
end

local function openDirectory()
    local order = { 'bowling', 'pool', 'golf', 'basketball', 'tennis' }
    local options = {}
    for _, sid in ipairs(order) do
        local s = SRPSportsConfig.sports[sid]
        if s then
            options[#options + 1] = {
                title = ('%s — $%d'):format(s.label, s.fee or 0),
                description = ('Venue: %s (+ leaderboard)'):format(s.venues[1].label),
                icon = s.icon or 'trophy',
                arrow = true,
                onSelect = function()
                    local sub = {
                        { title = 'Play Here ($' .. tostring(s.fee or 0) .. ')', icon = 'play', onSelect = function() launchSport(sid) end },
                    }
                    for _, v in ipairs(s.venues) do
                        sub[#sub + 1] = {
                            title = 'Set GPS -> ' .. v.label,
                            icon = 'location-dot',
                            onSelect = function()
                                SetNewWaypoint(v.coords.x + 0.0, v.coords.y + 0.0)
                                lib.notify({ title = 'GPS Set', description = v.label, type = 'inform' })
                            end,
                        }
                    end
                    lib.registerContext({ id = 'srp_sport_sub_' .. sid, title = s.label, menu = 'srp_sports_dir', options = sub })
                    lib.showContext('srp_sport_sub_' .. sid)
                end,
            }
        end
    end
    lib.registerContext({ id = 'srp_sports_dir', title = 'Los Santos Leisure Sports', options = options })
    lib.showContext('srp_sports_dir')
end

CreateThread(function()
    for sid, s in pairs(SRPSportsConfig.sports) do
        for _, v in ipairs(s.venues) do
            local b = AddBlipForCoord(v.coords.x, v.coords.y, v.coords.z)
            SetBlipSprite(b, s.blip.sprite)
            SetBlipColour(b, s.blip.color)
            SetBlipScale(b, s.blip.scale)
            SetBlipAsShortRange(b, true)
            BeginTextCommandSetBlipName('STRING')
            AddTextComponentSubstringPlayerName(v.label)
            EndTextCommandSetBlipName(b)
            createdBlips[#createdBlips + 1] = b

            local zid = exports.ox_target:addSphereZone({
                coords = v.coords,
                radius = 2.8,
                options = {
                    {
                        name = 'srp_sp_' .. v.id,
                        icon = 'fa-solid fa-trophy',
                        label = ('Play %s ($%d)'):format(s.label, s.fee or 0),
                        onSelect = function() launchSport(sid) end,
                    },
                },
            })
            if zid then createdZones[#createdZones + 1] = zid end
        end
    end
end)

local function openTournamentMenu()
    local data = lib.callback.await('srp_sports:getTournaments', false)
    if not data or not data.enabled then
        lib.notify({ title = 'Tournaments', description = (data and data.message) or 'Sports tournaments are currently disabled.', type = 'inform' })
        return
    end
    local options = {
        {
            title = data.paidEnabled and 'Host Sports Tournament' or 'Host Friendly Sports Tournament ($0)',
            description = data.paidEnabled and 'Bound single-attempt sessions; buy-ins restricted to bowling/golf.' or 'Cash buy-ins locked OFF by server policy; host free friendly brackets.',
            icon = 'trophy',
            onSelect = function()
                local sOpts = {}
                for sid, s in pairs(SRPSportsConfig.sports) do
                    sOpts[#sOpts + 1] = { value = sid, label = s.label }
                end
                local fields = {
                    { type = 'select', label = 'Sport', options = sOpts, default = 'bowling', required = true },
                    { type = 'input', label = 'Tournament Title', min = 3, max = 56, required = true },
                    { type = 'number', label = 'Max Players', default = 4, min = 2, max = 8, required = true },
                }
                if data.paidEnabled then
                    fields[#fields + 1] = { type = 'number', label = 'Buy-In ($ bank, 0 for free)', default = 0, min = 0, max = SRPSportsConfig.maxBuyIn or 5000, required = true }
                end
                local inp = lib.inputDialog('Host Tournament', fields)
                if not inp then return end
                local r = lib.callback.await('srp_sports:createTournament', false, inp[1], inp[2], data.paidEnabled and inp[4] or 0, inp[3])
                lib.notify({ title = 'Tournaments', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                openTournamentMenu()
            end,
        },
    }
    for i = 1, #(data.tournaments or {}) do
        local t = data.tournaments[i]
        local isHost = t.host_cid == data.viewerCid or data.isAdmin
        options[#options + 1] = {
            title = ('[%s] %s — Pot: $%d'):format(tostring(t.status):upper(), t.title, t.escrow_pot or 0),
            description = ('Sport: %s | Buy-in: $%d | Host: %s'):format(t.sport_id, t.buy_in or 0, t.host_name),
            icon = 'medal',
            arrow = true,
            onSelect = function()
                local sub = {}
                if t.status == 'open' then
                    sub[#sub + 1] = {
                        title = ('Join Bracket ($%d bank escrow)'):format(t.buy_in or 0),
                        icon = 'user-plus',
                        onSelect = function()
                            local r = lib.callback.await('srp_sports:joinTournament', false, t.id)
                            lib.notify({ title = t.title, description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                            openTournamentMenu()
                        end,
                    }
                    if isHost then
                        sub[#sub + 1] = {
                            title = 'Start Tournament (min 2 players)',
                            icon = 'play',
                            onSelect = function()
                                local r = lib.callback.await('srp_sports:startTournament', false, t.id)
                                lib.notify({ title = t.title, description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                                openTournamentMenu()
                            end,
                        }
                    end
                elseif t.status == 'active' then
                    sub[#sub + 1] = {
                        title = 'Play Official Tournament Attempt (Single Try)',
                        description = 'Launches a match session bound to this bracket (stand at the venue).',
                        icon = 'play',
                        onSelect = function() launchTournamentMatch(t.id) end,
                    }
                    if isHost then
                        sub[#sub + 1] = {
                            title = 'Settle & Pay Escrow Pot',
                            icon = 'flag-checkered',
                            onSelect = function()
                                local r = lib.callback.await('srp_sports:settleTournament', false, t.id)
                                lib.notify({ title = t.title, description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                                openTournamentMenu()
                            end,
                        }
                    end
                end
                if isHost then
                    sub[#sub + 1] = {
                        title = 'Cancel & Refund Buy-Ins',
                        icon = 'ban',
                        iconColor = '#fa5252',
                        onSelect = function()
                            local r = lib.callback.await('srp_sports:cancelTournament', false, t.id)
                            lib.notify({ title = t.title, description = (r and r.message) or 'Done.', type = 'inform' })
                            openTournamentMenu()
                        end,
                    }
                end
                lib.registerContext({ id = 'srp_tourney_' .. t.id, title = t.title, menu = 'srp_tourney_main', options = sub })
                lib.showContext('srp_tourney_' .. t.id)
            end,
        }
    end
    lib.registerContext({ id = 'srp_tourney_main', title = 'Escrowed Sports Tournaments', options = options })
    lib.showContext('srp_tourney_main')
end

RegisterCommand(SRPSportsConfig.command, openDirectory, false)
RegisterCommand(SRPSportsConfig.tournamentCommand or 'tourney', openTournamentMenu, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPSportsConfig.command, 'GPS & leaderboards for Bowling, 8-Ball Pool, Golf, Basketball & Tennis')
TriggerEvent('chat:addSuggestion', '/' .. (SRPSportsConfig.tournamentCommand or 'tourney'), 'Host or join escrowed multiplayer sports tournaments')

RegisterNetEvent('QBCore:Client:OnPlayerUnload', closeNui)
AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    closeNui()
    for i = 1, #createdZones do pcall(function() exports.ox_target:removeZone(createdZones[i]) end) end
    for i = 1, #createdBlips do if DoesBlipExist(createdBlips[i]) then RemoveBlip(createdBlips[i]) end end
end)
