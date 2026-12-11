-- Event/zone-driven client for srp_leisure (0.00 ms idle — zero tick loops).

local arcadeBlips = {}
local arcadeZones = {}
local eventBlips = {}
local nuiOpen = false
local activeArcadeToken = nil

local function rebuildEventBlips(events)
    for i = #eventBlips, 1, -1 do
        if DoesBlipExist(eventBlips[i]) then RemoveBlip(eventBlips[i]) end
        eventBlips[i] = nil
    end
    if type(events) ~= 'table' then return end
    for i = 1, #events do
        local ev = events[i]
        if ev.coords then
            local b = AddBlipForCoord(ev.coords.x, ev.coords.y, ev.coords.z)
            SetBlipSprite(b, ev.sprite or 304)
            SetBlipColour(b, ev.color or 5)
            SetBlipScale(b, 0.95)
            SetBlipAsShortRange(b, false)
            BeginTextCommandSetBlipName('STRING')
            AddTextComponentSubstringPlayerName('[EVENT] ' .. tostring(ev.title or 'Event'))
            EndTextCommandSetBlipName(b)
            eventBlips[#eventBlips + 1] = b
        end
    end
end

RegisterNetEvent('srp_leisure:client:syncEvents', rebuildEventBlips)

local function closeArcadeNui()
    if not nuiOpen then return end
    nuiOpen = false
    activeArcadeToken = nil
    SetNuiFocus(false, false)
    SendNUIMessage({ action = 'close' })
end

RegisterNUICallback('close', function(_, cb)
    closeArcadeNui()
    cb({ ok = true })
end)

RegisterNUICallback('submitScore', function(data, cb)
    if type(data) == 'table' and data.gameId and data.score then
        local tok = activeArcadeToken
        activeArcadeToken = nil
        local res = lib.callback.await('srp_leisure:submitScore', false, data.gameId, data.score, tok)
        local board = lib.callback.await('srp_leisure:getLeaderboard', false, data.gameId)
        cb({ ok = res and res.ok == true, leaderboard = board or {} })
    else
        cb({ ok = false, leaderboard = {} })
    end
end)

local function launchGame(gameId)
    local res = lib.callback.await('srp_leisure:startArcade', false, gameId)
    if not res or not res.ok then
        lib.notify({ title = 'Arcade', description = (res and res.message) or 'Cannot launch game here.', type = 'error' })
        return
    end
    local board = lib.callback.await('srp_leisure:getLeaderboard', false, gameId) or {}
    activeArcadeToken = res.sessionToken
    nuiOpen = true
    SetNuiFocus(true, true)
    SendNUIMessage({
        action = 'open',
        gameId = gameId,
        label = res.label,
        leaderboard = board,
    })
end

local function openArcadeMenu()
    local options = {}
    for gid, gdef in pairs(SRPLeisureConfig.games) do
        options[#options + 1] = {
            title = ('Play %s — $%d token'):format(gdef.label, SRPLeisureConfig.arcadeCoinFee),
            description = 'Compete on the global MariaDB arcade leaderboard!',
            icon = 'gamepad',
            onSelect = function() launchGame(gid) end,
        }
    end
    for i = 1, #SRPLeisureConfig.arcadeLocations do
        local loc = SRPLeisureConfig.arcadeLocations[i]
        options[#options + 1] = {
            title = ('Set GPS -> %s'):format(loc.label),
            icon = 'location-dot',
            onSelect = function()
                SetNewWaypoint(loc.coords.x + 0.0, loc.coords.y + 0.0)
                lib.notify({ title = 'GPS Set', description = loc.label, type = 'inform' })
            end,
        }
    end
    lib.registerContext({ id = 'srp_arcade_menu', title = 'Retro Arcade Cabinets', options = options })
    lib.showContext('srp_arcade_menu')
end

local function openEventsMenu()
    local data = lib.callback.await('srp_leisure:getEvents', false)
    if not data then return end
    local events = data.events or {}
    local options = {
        {
            title = 'Host a Car Meet / Community Event Here',
            description = 'Broadcasts a map blip & invite at your current location.',
            icon = 'bullhorn',
            onSelect = function()
                local catOpts = {}
                for i = 1, #SRPLeisureConfig.eventCategories do
                    catOpts[i] = { value = SRPLeisureConfig.eventCategories[i].value, label = SRPLeisureConfig.eventCategories[i].label }
                end
                local inp = lib.inputDialog('Host City Event', {
                    { type = 'input', label = 'Event Title', placeholder = 'Del Perro Midnight Car Meet', min = 3, max = 48, required = true },
                    { type = 'select', label = 'Category', options = catOpts, default = 'carmeet', required = true },
                    { type = 'textarea', label = 'Details', placeholder = 'Bring your cleanest ride, no weapons!', min = 4, max = 160, required = true },
                })
                if not inp then return end
                local res = lib.callback.await('srp_leisure:createEvent', false, inp[1], inp[3], inp[2])
                lib.notify({ title = 'City Events', description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error' })
                openEventsMenu()
            end,
        },
    }

    if #events == 0 then
        options[#options + 1] = { title = 'No active events right now', description = 'Start a car meet, DJ night, or hangout above!', icon = 'calendar', readOnly = true }
    else
        for i = 1, #events do
            local ev = events[i]
            options[#options + 1] = {
                title = ('[%s] %s (%d RSVP)'):format(ev.categoryLabel, ev.title, ev.rsvpCount),
                description = ('Host: %s — %s'):format(ev.hostName, ev.description),
                icon = ev.isRsvped and 'calendar-check' or 'calendar-day',
                iconColor = ev.isRsvped and '#40c057' or nil,
                arrow = true,
                onSelect = function()
                    local sub = {
                        {
                            title = ev.isRsvped and 'Cancel RSVP' or 'RSVP to Event',
                            icon = ev.isRsvped and 'xmark' or 'check',
                            onSelect = function()
                                local res = lib.callback.await('srp_leisure:toggleRsvp', false, ev.id)
                                lib.notify({ title = ev.title, description = res and res.message or 'Done', type = 'inform' })
                                openEventsMenu()
                            end,
                        },
                        {
                            title = 'Set GPS Waypoint',
                            icon = 'location-dot',
                            onSelect = function()
                                SetNewWaypoint(ev.coords.x + 0.0, ev.coords.y + 0.0)
                                lib.notify({ title = 'GPS Set', description = ev.title, type = 'inform' })
                            end,
                        },
                    }
                    if ev.category == 'city_cup' and SRPLeisureConfig.cityCupTemplate then
                        for _, stg in ipairs(SRPLeisureConfig.cityCupTemplate.stages or {}) do
                            sub[#sub + 1] = {
                                title = 'GPS -> ' .. stg.label,
                                icon = 'flag-checkered',
                                onSelect = function()
                                    SetNewWaypoint(stg.coords.x + 0.0, stg.coords.y + 0.0)
                                    lib.notify({ title = 'City Cup Stage', description = stg.label, type = 'inform' })
                                end,
                            }
                        end
                    end
                    if ev.hostCid == data.viewerCid or data.isAdmin then
                        sub[#sub + 1] = {
                            title = 'End Event & Clear Blip',
                            icon = 'trash',
                            iconColor = '#fa5252',
                            onSelect = function()
                                local res = lib.callback.await('srp_leisure:endEvent', false, ev.id)
                                lib.notify({ title = 'City Events', description = res and res.message or 'Done', type = 'inform' })
                                openEventsMenu()
                            end,
                        }
                    end
                    lib.registerContext({ id = 'srp_ev_' .. ev.id, title = ev.title, menu = 'srp_events_menu', options = sub })
                    lib.showContext('srp_ev_' .. ev.id)
                end,
            }
        end
    end

    lib.registerContext({ id = 'srp_events_menu', title = 'City Events & Car Meets', options = options })
    lib.showContext('srp_events_menu')
end

CreateThread(function()
    for i = 1, #SRPLeisureConfig.arcadeLocations do
        local loc = SRPLeisureConfig.arcadeLocations[i]
        local b = AddBlipForCoord(loc.coords.x, loc.coords.y, loc.coords.z)
        SetBlipSprite(b, 740)
        SetBlipColour(b, 48)
        SetBlipScale(b, 0.72)
        SetBlipAsShortRange(b, true)
        BeginTextCommandSetBlipName('STRING')
        AddTextComponentSubstringPlayerName(loc.label)
        EndTextCommandSetBlipName(b)
        arcadeBlips[#arcadeBlips + 1] = b

        local azid = exports.ox_target:addSphereZone({
            coords = loc.coords,
            radius = 2.6,
            options = {
                { name = 'srp_arc_' .. loc.id, icon = 'fa-solid fa-gamepad', label = 'Play Arcade Cabinets ($' .. SRPLeisureConfig.arcadeCoinFee .. ')', onSelect = openArcadeMenu },
            },
        })
        if azid then arcadeZones[#arcadeZones + 1] = azid end
    end

    local data = lib.callback.await('srp_leisure:getEvents', false)
    if data and data.events then rebuildEventBlips(data.events) end

    -- Physical Community Event Board interaction kiosk at Legion Square Plaza (zero polling loops)
    local bkid = exports.ox_target:addSphereZone({
        coords = vec3(198.4, -935.2, 30.7),
        radius = 2.6,
        options = {
            { name = 'srp_plaza_events', icon = 'fa-solid fa-bullhorn', label = 'Community Events & Car Meets', onSelect = openEventsMenu },
            {
                name = 'srp_plaza_calendar',
                icon = 'fa-solid fa-calendar-days',
                label = 'Upcoming City Calendar & City Cup',
                canInteract = function()
                    local ok, on = pcall(function()
                        return exports.srp_config and exports.srp_config:GetFeatureFlag(SRPLeisureConfig.scheduledEventsFlag or 'scheduledEventsEnabled')
                    end)
                    return ok and on == true
                end,
                onSelect = function() ExecuteCommand(SRPLeisureConfig.calendarCommand or 'calendar') end,
            },
        },
    })
    if bkid then arcadeZones[#arcadeZones + 1] = bkid end
end)

local function openSeasonalMenu()
    local st = lib.callback.await('srp_leisure:getSeasonalState', false)
    if not st then return end
    local options = {
        {
            title = ('Current Season: %s'):format(st.label or 'Standard'),
            description = st.active
                and ('Found %d / %d collectibles ($%d each + $%d bonus!)'):format(st.claimedCount, st.totalSpots, st.rewardPerSpot, st.completionBonus)
                or 'No seasonal scavenger hunt is active right now.',
            icon = 'snowflake',
            readOnly = true,
        },
    }
    if st.active then
        for _, sp in ipairs(SRPLeisureConfig.scavengerSpots or {}) do
            local done = st.claimed and st.claimed[sp.id] == true
            options[#options + 1] = {
                title = (done and '[FOUND] ' or '[OPEN] ') .. sp.label,
                description = done and 'Already collected!' or 'Click to claim here or set GPS.',
                icon = done and 'circle-check' or 'gift',
                iconColor = done and '#40c057' or '#fab005',
                onSelect = function()
                    if done then return end
                    local res = lib.callback.await('srp_leisure:claimSeasonalSpot', false, sp.id)
                    if res and res.ok then
                        lib.notify({ title = 'Scavenger Hunt', description = res.message, type = 'success', duration = 7000 })
                        openSeasonalMenu()
                    else
                        SetNewWaypoint(sp.coords.x + 0.0, sp.coords.y + 0.0)
                        lib.notify({ title = 'GPS Set -> ' .. sp.label, description = (res and res.message) or 'Head there to claim!', type = 'inform' })
                    end
                end,
            }
        end
    end
    if st.isAdmin then
        options[#options + 1] = {
            title = 'Admin: Switch Active Season',
            icon = 'wand-magic-sparkles',
            onSelect = function()
                local opts = {}
                for k, v in pairs(SRPLeisureConfig.seasons) do
                    opts[#opts + 1] = { value = k, label = v.label .. ' (' .. v.weather .. ')' }
                end
                local inp = lib.inputDialog('Toggle Seasonal Event Pack', {
                    { type = 'select', label = 'Season Preset', options = opts, default = st.season, required = true },
                })
                if not inp then return end
                local r = lib.callback.await('srp_leisure:setSeason', false, inp[1])
                lib.notify({ title = 'Season Control', description = r and r.message or 'Done', type = r and r.ok and 'success' or 'error' })
                openSeasonalMenu()
            end,
        }
    end
    lib.registerContext({ id = 'srp_seasonal_menu', title = 'Seasonal Event Pack & Hunt', options = options })
    lib.showContext('srp_seasonal_menu')
end

local function openCalendarMenu()
    local data = lib.callback.await('srp_leisure:getCalendar', false)
    if not data or not data.enabled then
        lib.notify({
            title = 'City Calendar',
            description = (data and data.message) or 'Scheduled city calendar is currently disabled.',
            type = 'inform',
        })
        return
    end
    local options = {
        {
            title = 'Schedule Upcoming Event Here',
            description = 'Adds an entry to the unified MariaDB city calendar at your position.',
            icon = 'calendar-plus',
            onSelect = function()
                local catOpts = {}
                for i = 1, #(SRPLeisureConfig.scheduledCategories or {}) do
                    local c = SRPLeisureConfig.scheduledCategories[i]
                    if not c.adminOnly or data.isAdmin then
                        catOpts[#catOpts + 1] = { value = c.value, label = c.label }
                    end
                end
                local fields = {
                    { type = 'input', label = 'Title (blank uses City Cup template)', max = 60, required = false },
                    { type = 'select', label = 'Category', options = catOpts, default = 'carmeet', required = true },
                    { type = 'input', label = 'Scheduled Time', placeholder = 'Saturday 8:00 PM EST', min = 3, max = 44, required = true },
                    { type = 'textarea', label = 'Details', placeholder = 'Route, rules, or gathering notes.', max = 210, required = false },
                }
                if data.isAdmin then
                    local wOpts = { { value = '', label = 'None (Keep live weather)' } }
                    for wk, wv in pairs(SRPLeisureConfig.drillWeatherPresets or {}) do
                        wOpts[#wOpts + 1] = { value = wk, label = wv.label }
                    end
                    fields[#fields + 1] = { type = 'select', label = 'Drill Weather Preset (optional)', options = wOpts, default = '' }
                end
                local inp = lib.inputDialog('Schedule City Event', fields)
                if not inp then return end
                local res = lib.callback.await('srp_leisure:scheduleEvent', false, inp[1], inp[4], inp[2], inp[3], inp[5])
                lib.notify({ title = 'City Calendar', description = (res and res.message) or 'Done.', type = (res and res.ok) and 'success' or 'error' })
                openCalendarMenu()
            end,
        },
    }
    local entries = data.entries or {}
    if #entries == 0 then
        options[#options + 1] = {
            title = 'No upcoming scheduled events',
            description = 'Check back soon or schedule a community meet above.',
            icon = 'calendar',
            readOnly = true,
        }
    else
        for i = 1, #entries do
            local ev = entries[i]
            local badge = ev.status == 'active' and '[LIVE] ' or ''
            options[#options + 1] = {
                title = ('%s[%s] %s (%d RSVP)'):format(badge, ev.categoryLabel, ev.title, ev.rsvpCount or 0),
                description = ('%s | Host: %s — %s'):format(ev.startsAt, ev.hostName, ev.description),
                icon = ev.status == 'active' and 'bolt' or (ev.isRsvped and 'calendar-check' or 'calendar-day'),
                arrow = true,
                onSelect = function()
                    local sub = {
                        {
                            title = ev.isRsvped and 'Cancel RSVP' or 'RSVP',
                            icon = ev.isRsvped and 'xmark' or 'check',
                            onSelect = function()
                                local r = lib.callback.await('srp_leisure:toggleCalendarRsvp', false, ev.id)
                                lib.notify({ title = ev.title, description = (r and r.message) or 'Done.', type = 'inform' })
                                openCalendarMenu()
                            end,
                        },
                        {
                            title = 'Set GPS Waypoint',
                            icon = 'location-dot',
                            onSelect = function()
                                SetNewWaypoint(ev.coords.x + 0.0, ev.coords.y + 0.0)
                                lib.notify({ title = 'GPS Set', description = ev.title, type = 'inform' })
                            end,
                        },
                    }
                    if ev.category == 'city_cup' and SRPLeisureConfig.cityCupTemplate then
                        for _, stg in ipairs(SRPLeisureConfig.cityCupTemplate.stages or {}) do
                            sub[#sub + 1] = {
                                title = 'GPS -> ' .. stg.label,
                                icon = 'flag-checkered',
                                onSelect = function()
                                    SetNewWaypoint(stg.coords.x + 0.0, stg.coords.y + 0.0)
                                    lib.notify({ title = 'City Cup Stage', description = stg.label, type = 'inform' })
                                end,
                            }
                        end
                    end
                    if data.isAdmin and ev.status == 'scheduled' then
                        sub[#sub + 1] = {
                            title = 'Admin: Launch Live Now',
                            icon = 'play',
                            iconColor = '#40c057',
                            onSelect = function()
                                local r = lib.callback.await('srp_leisure:activateScheduledEvent', false, ev.id)
                                lib.notify({ title = 'City Calendar', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                                openCalendarMenu()
                            end,
                        }
                    end
                    if ev.hostCid == data.viewerCid or data.isAdmin then
                        sub[#sub + 1] = {
                            title = ev.status == 'active' and 'End Event & Restore Weather' or 'Cancel Scheduled Event',
                            icon = 'trash',
                            iconColor = '#fa5252',
                            onSelect = function()
                                local r = lib.callback.await('srp_leisure:endScheduledEvent', false, ev.id)
                                lib.notify({ title = 'City Calendar', description = (r and r.message) or 'Done.', type = 'inform' })
                                openCalendarMenu()
                            end,
                        }
                    end
                    lib.registerContext({ id = 'srp_cal_ev_' .. ev.id, title = ev.title, menu = 'srp_calendar_menu', options = sub })
                    lib.showContext('srp_cal_ev_' .. ev.id)
                end,
            }
        end
    end
    lib.registerContext({ id = 'srp_calendar_menu', title = 'Unified City Event Calendar', options = options })
    lib.showContext('srp_calendar_menu')
end

RegisterCommand(SRPLeisureConfig.arcadeCommand, openArcadeMenu, false)
RegisterCommand(SRPLeisureConfig.eventsCommand, openEventsMenu, false)
RegisterCommand(SRPLeisureConfig.seasonalCommand or 'seasonal', openSeasonalMenu, false)
RegisterCommand(SRPLeisureConfig.calendarCommand or 'calendar', openCalendarMenu, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPLeisureConfig.arcadeCommand, 'Play retro arcade cabinets or set GPS to an arcade')
TriggerEvent('chat:addSuggestion', '/' .. SRPLeisureConfig.eventsCommand, 'View, RSVP, or host Car Meets & Community Events')
TriggerEvent('chat:addSuggestion', '/' .. (SRPLeisureConfig.seasonalCommand or 'seasonal'), 'Check active Seasonal Event Pack & Scavenger Hunt collectibles')
TriggerEvent('chat:addSuggestion', '/' .. (SRPLeisureConfig.calendarCommand or 'calendar'), 'Browse upcoming scheduled city events, City Cup, and safe drills')
TriggerEvent('chat:addSuggestion', '/' .. (SRPLeisureConfig.seasonAdminCommand or 'season'), 'Admin only: set active season', {
    { name = 'preset', help = 'none | winter | summer | halloween | holiday' },
})

AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    closeArcadeNui()
    if lib.getOpenContextMenu and lib.getOpenContextMenu() == 'srp_calendar_menu' then
        lib.hideContext(false)
    end
    for i = 1, #arcadeZones do pcall(function() exports.ox_target:removeZone(arcadeZones[i]) end) end
    for i = 1, #arcadeBlips do if DoesBlipExist(arcadeBlips[i]) then RemoveBlip(arcadeBlips[i]) end end
    for i = 1, #eventBlips do if DoesBlipExist(eventBlips[i]) then RemoveBlip(eventBlips[i]) end end
end)
