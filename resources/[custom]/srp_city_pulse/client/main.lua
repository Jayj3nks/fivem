-- SPDX-License-Identifier: GPL-3.0-or-later
-- Event- and command-driven client menu for srp_city_pulse (0.00 ms idle — zero tick loops).

local pending = false
local MENU_ID = 'srp_city_pulse_board'
local ALL_MENU_ID = 'srp_city_pulse_all'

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
    local summaryDesc = eventsCount > 0
        and ('%d active %s posted on the board. Browsing grants no rewards.'):format(eventsCount, eventsCount == 1 and 'event' or 'events')
        or 'No live community events posted right now. Browsing grants no rewards.'

    local options = {
        {
            title = ('Citizens Online: %d | Live Events: %d'):format(players, eventsCount),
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
            options[#options + 1] = {
                title = ('[%s] %s'):format(meta.label, entry.title),
                description = ('%s (/%s)'):format(entry.description, cmd),
                icon = meta.icon,
                arrow = true,
                onSelect = function()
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

RegisterCommand(SRPCityPulseConfig.command, openPulseBoard, false)
RegisterCommand(SRPCityPulseConfig.aliasCommand, openPulseBoard, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPCityPulseConfig.command, 'Open the live City Pulse activity discovery board')
TriggerEvent('chat:addSuggestion', '/' .. SRPCityPulseConfig.aliasCommand, 'Alias for /' .. SRPCityPulseConfig.command)

AddEventHandler('onResourceStop', function(resource)
    if resource ~= GetCurrentResourceName() then
        return
    end
    local openId = lib.getOpenContextMenu and lib.getOpenContextMenu() or nil
    if openId == MENU_ID or openId == ALL_MENU_ID then
        lib.hideContext(false)
    end
end)
