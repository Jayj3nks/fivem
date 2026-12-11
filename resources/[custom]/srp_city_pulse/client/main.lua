-- SPDX-License-Identifier: GPL-3.0-or-later
-- Event- and command-driven client menu for srp_city_pulse (0.00 ms idle — zero tick loops).

local pending = false
local radialAdded = false
local MENU_ID = 'srp_city_pulse_board'
local ALL_MENU_ID = 'srp_city_pulse_all'
local RADIAL_ID = 'srp_city_pulse'

local CATEGORY_META = {
    earn = { label = 'Earn', icon = 'briefcase' },
    explore = { label = 'Explore', icon = 'compass' },
    social = { label = 'Social', icon = 'users' },
}

local function runAllowedCommand(command)
    if type(command) ~= 'string' or SRPCityPulseConfig.allowedCommands[command] ~= true then
        return
    end
    ExecuteCommand(command)
end

local function openAllMenu(entries)
    local options = {}
    for i = 1, #entries do
        local entry = entries[i]
        local cmd = entry.command
        if SRPCityPulseConfig.allowedCommands[cmd] == true then
            local meta = CATEGORY_META[entry.category] or { label = 'City', icon = 'circle' }
            options[#options + 1] = {
                title = entry.title,
                description = ('[%s] %s (/%s)'):format(meta.label, entry.description, cmd),
                icon = meta.icon,
                onSelect = function()
                    runAllowedCommand(cmd)
                end,
            }
        end
    end
    if #options == 0 then
        options[1] = {
            title = 'No eligible activities found',
            description = 'Use /guide for starter waypoints.',
            readOnly = true,
        }
    end
    lib.registerContext({
        id = ALL_MENU_ID,
        title = 'City Pulse — All Eligible',
        menu = MENU_ID,
        options = options,
    })
    lib.showContext(ALL_MENU_ID)
end

local function openPulseBoard()
    if pending then
        return
    end
    pending = true
    local ok, data = pcall(lib.callback.await, 'srp_city_pulse:get', false, true)
    pending = false

    if not ok or type(data) ~= 'table' or not data.enabled then
        lib.notify({
            title = 'City Pulse',
            description = (type(data) == 'table' and data.message) or 'City Pulse is currently unavailable.',
            type = 'inform',
        })
        return
    end

    if data.throttled then
        lib.notify({
            title = 'City Pulse',
            description = data.message or 'Please wait before refreshing.',
            type = 'inform',
        })
        return
    end

    local players = tonumber(data.activePlayers) or 0
    local eventsCount = tonumber(data.activeEvents) or 0
    local schedCount = tonumber(data.scheduledEvents) or 0
    local summaryDesc = eventsCount > 0
        and ('%d live %s, %d upcoming on /calendar. Browsing grants no rewards.'):format(eventsCount, eventsCount == 1 and 'event' or 'events', schedCount)
        or (schedCount > 0
            and ('No live events right now; %d upcoming posted on /calendar. Browsing grants no rewards.'):format(schedCount)
            or 'No live community events posted right now. Browsing grants no rewards.')

    local options = {
        {
            title = ('Citizens Online: %d | Live: %d | Scheduled: %d'):format(players, eventsCount, schedCount),
            description = summaryDesc,
            icon = 'signal',
            readOnly = true,
        },
    }

    if type(data.nextSkillGoal) == 'table' then
        options[#options + 1] = {
            title = ('Closest Skill Level: %s (Lv.%d)'):format(data.nextSkillGoal.label, data.nextSkillGoal.level),
            description = ('%d XP to next level — select to view /skills.'):format(data.nextSkillGoal.xpToNext),
            icon = 'chart-line',
            onSelect = function()
                runAllowedCommand('skills')
            end,
        }
    end

    for i = 1, #(data.activities or {}) do
        local entry = data.activities[i]
        local cmd = entry.command
        if SRPCityPulseConfig.allowedCommands[cmd] == true then
            local meta = CATEGORY_META[entry.category] or { label = 'Highlight', icon = 'star' }
            local gearTag = entry.readyNow == false and ' [Needs Tool]' or ' [Ready Now]'
            options[#options + 1] = {
                title = ('[%s] %s%s'):format(meta.label, entry.title, gearTag),
                description = ('%s (/%s)'):format(entry.description, cmd),
                icon = meta.icon,
                arrow = true,
                onSelect = function()
                    if entry.coords then
                        SetNewWaypoint(entry.coords.x + 0.0, entry.coords.y + 0.0)
                    end
                    runAllowedCommand(cmd)
                end,
            }
        end
    end

    if type(data.allEligible) == 'table' and #data.allEligible > #(data.activities or {}) then
        options[#options + 1] = {
            title = ('Browse All Eligible Activities (%d)'):format(#data.allEligible),
            description = 'View every currently available solo or group option.',
            icon = 'list',
            arrow = true,
            onSelect = function()
                openAllMenu(data.allEligible)
            end,
        }
    end

    if #options <= 1 then
        options[#options + 1] = {
            title = 'No highlights available',
            description = 'Use the starter city guide (/guide).',
            readOnly = true,
        }
    end

    lib.registerContext({
        id = MENU_ID,
        title = ('City Pulse (%d online)'):format(players),
        options = options,
    })
    lib.showContext(MENU_ID)
end

AddEventHandler('srp_city_pulse:client:open', openPulseBoard)

CreateThread(function()
    if GetResourceState('qbx_radialmenu') ~= 'started' then return end
    local ok, enabled = pcall(function()
        return exports.srp_config and exports.srp_config:GetFeatureFlag(SRPCityPulseConfig.featureFlag)
    end)
    if not ok or enabled ~= true then return end
    local addOk = pcall(function()
        exports.qbx_radialmenu:AddOption({
            id = RADIAL_ID,
            label = 'City Pulse',
            icon = 'signal',
            event = 'srp_city_pulse:client:open',
        })
    end)
    if addOk then radialAdded = true end
end)

RegisterCommand(SRPCityPulseConfig.command, openPulseBoard, false)
RegisterCommand(SRPCityPulseConfig.aliasCommand, openPulseBoard, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPCityPulseConfig.command, 'Open the live City Pulse activity discovery board')
TriggerEvent('chat:addSuggestion', '/' .. SRPCityPulseConfig.aliasCommand, 'Alias for /' .. SRPCityPulseConfig.command)

AddEventHandler('onResourceStop', function(resource)
    if resource ~= GetCurrentResourceName() then
        return
    end
    if radialAdded then
        pcall(function() exports.qbx_radialmenu:RemoveOption(RADIAL_ID) end)
        radialAdded = false
    end
    local openId = lib.getOpenContextMenu and lib.getOpenContextMenu() or nil
    if openId == MENU_ID or openId == ALL_MENU_ID then
        lib.hideContext(false)
    end
end)
