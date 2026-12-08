-- Event/zone-driven client for srp_sports (0.00 ms idle — zero tick loops).

local createdBlips = {}
local createdZones = {}
local nuiOpen = false

local function closeNui()
    if not nuiOpen then return end
    nuiOpen = false
    SetNuiFocus(false, false)
    SendNUIMessage({ action = 'close' })
end

RegisterNUICallback('close', function(_, cb)
    closeNui()
    cb({ ok = true })
end)

RegisterNUICallback('submitScore', function(data, cb)
    if type(data) == 'table' and data.sportId and data.score then
        local res = lib.callback.await('srp_sports:submitScore', false, data.sportId, data.score, data.summary)
        local board = lib.callback.await('srp_sports:getLeaderboard', false, data.sportId)
        cb({ ok = res and res.ok == true, leaderboard = board or {} })
    else
        cb({ ok = false, leaderboard = {} })
    end
end)

local function launchSport(sportId)
    local res = lib.callback.await('srp_sports:startSession', false, sportId)
    if not res or not res.ok then
        lib.notify({ title = 'Sports', description = (res and res.message) or 'Visit the sport venue first.', type = 'error' })
        return
    end
    local board = lib.callback.await('srp_sports:getLeaderboard', false, sportId) or {}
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

RegisterCommand(SRPSportsConfig.command, openDirectory, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPSportsConfig.command, 'GPS & leaderboards for Bowling, 8-Ball Pool, Golf, Basketball & Tennis')

RegisterNetEvent('QBCore:Client:OnPlayerUnload', closeNui)
AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    closeNui()
    for i = 1, #createdZones do pcall(function() exports.ox_target:removeZone(createdZones[i]) end) end
    for i = 1, #createdBlips do if DoesBlipExist(createdBlips[i]) then RemoveBlip(createdBlips[i]) end end
end)
