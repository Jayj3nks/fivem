-- Event- and command-driven client UI for srp_onboarding (0.00 ms idle — zero tick loops).

local promptedThisSession = false

local function setWaypoint(loc)
    if not loc or not loc.coords then
        return
    end
    SetNewWaypoint(loc.coords.x + 0.0, loc.coords.y + 0.0)
    lib.notify({
        title = 'Waypoint Set',
        description = ('GPS marked for %s.'):format(loc.label or 'destination'),
        type = 'inform',
    })
end

local function openStepDetailMenu(step, isDone, onReturn)
    local options = {}

    if not isDone then
        options[#options + 1] = {
            title = step.verifyMode == 'acknowledge' and 'Mark Step Complete' or 'Verify & Complete Step',
            description = step.verifyMode == 'acknowledge'
                and 'Confirm after opening your phone.'
                or 'Stand near a marked waypoint (or meet the requirement) and select this.',
            icon = 'check',
            onSelect = function()
                local res = lib.callback.await('srp_onboarding:completeStep', false, step.id)
                if res and res.ok then
                    lib.notify({
                        title = 'Step Complete',
                        description = step.title,
                        type = 'success',
                    })
                else
                    lib.notify({
                        title = 'Not Verified Yet',
                        description = (res and res.message) or 'Could not verify step.',
                        type = 'error',
                    })
                end
                if onReturn then onReturn() end
            end,
        }
    end

    if type(step.locations) == 'table' then
        for i = 1, #step.locations do
            local loc = step.locations[i]
            options[#options + 1] = {
                title = ('Set GPS: %s'):format(loc.label),
                icon = 'location-dot',
                onSelect = function()
                    setWaypoint(loc)
                end,
            }
        end
    end

    lib.registerContext({
        id = 'srp_onboarding_step_' .. step.id,
        title = step.title,
        menu = 'srp_onboarding_main',
        options = options,
    })
    lib.showContext('srp_onboarding_step_' .. step.id)
end

local function openKeysMenu()
    local options = {}
    for i = 1, #SRPOnboardingConfig.keybinds do
        local kb = SRPOnboardingConfig.keybinds[i]
        options[#options + 1] = {
            title = kb.key,
            description = kb.action,
            icon = 'keyboard',
            readOnly = true,
        }
    end
    lib.registerContext({
        id = 'srp_onboarding_keys',
        title = 'Quick Keybinds',
        options = options,
    })
    lib.showContext('srp_onboarding_keys')
end

local function openGuideMenu()
    local state = lib.callback.await('srp_onboarding:getState', false)
    if not state or not state.enabled then
        lib.notify({
            title = 'City Guide',
            description = 'Onboarding guide is currently unavailable.',
            type = 'inform',
        })
        return
    end

    local options = {
        {
            title = ('Progress: %d / %d steps'):format(state.doneCount or 0, state.totalRequired or 0),
            description = state.rewardClaimed
                and 'Starter bonus claimed. Use this menu anytime for GPS waypoints.'
                or (state.skipped
                    and 'Guide skipped. You can still use the GPS waypoints below anytime.'
                    or (state.rewardAmount > 0
                        and ('Finish all steps to claim a $%d bank starter bonus.'):format(state.rewardAmount)
                        or 'Complete the steps below to get oriented in the city.')),
            icon = 'compass',
            readOnly = true,
        },
    }

    for i = 1, #SRPOnboardingConfig.steps do
        local step = SRPOnboardingConfig.steps[i]
        local isDone = state.completedSteps and state.completedSteps[step.id] == true
        options[#options + 1] = {
            title = (isDone and '[Done] ' or '') .. step.title,
            description = step.description,
            icon = isDone and 'circle-check' or (step.icon or 'circle'),
            iconColor = isDone and '#40c057' or nil,
            arrow = true,
            onSelect = function()
                openStepDetailMenu(step, isDone, openGuideMenu)
            end,
        }
    end

    if state.allComplete and not state.rewardClaimed and not state.skipped then
        options[#options + 1] = {
            title = state.rewardAmount > 0
                and ('Claim $%d Starter Bonus'):format(state.rewardAmount)
                or 'Finish Onboarding',
            description = 'Deposits directly into your bank account (one-time per character).',
            icon = 'gift',
            iconColor = '#fab005',
            onSelect = function()
                local res = lib.callback.await('srp_onboarding:claimReward', false)
                lib.notify({
                    title = (res and res.ok) and 'Welcome to the City!' or 'Claim Failed',
                    description = (res and res.message) or 'Unable to claim reward right now.',
                    type = (res and res.ok) and 'success' or 'error',
                })
                openGuideMenu()
            end,
        }
    end

    if GetResourceState('srp_city_pulse') == 'started' then
        local flagOk, pulseOn = pcall(function()
            return exports.srp_config and exports.srp_config:GetFeatureFlag('cityPulseEnabled')
        end)
        if flagOk and pulseOn == true then
            options[#options + 1] = {
                title = 'Open City Pulse',
                description = 'Discover solo & group activities tailored to current population (/citypulse).',
                icon = 'signal',
                arrow = true,
                onSelect = function()
                    ExecuteCommand('citypulse')
                end,
            }
        end
    end

    options[#options + 1] = {
        title = 'View Keybind Quick-Reference',
        description = ('Also available anytime via /%s'):format(SRPOnboardingConfig.keysCommand),
        icon = 'keyboard',
        arrow = true,
        onSelect = openKeysMenu,
    }

    if state.allowSkip and not state.skipped and not state.rewardClaimed and not state.allComplete then
        options[#options + 1] = {
            title = 'Skip Beginner Guide',
            description = 'Hides startup prompt (forfeits starter bonus; waypoints stay accessible).',
            icon = 'forward',
            onSelect = function()
                local confirm = lib.alertDialog({
                    header = 'Skip Beginner Guide?',
                    content = 'You can still open /guide for GPS waypoints anytime, but skipping forfeits the one-time starter bonus on this character.',
                    centered = true,
                    cancel = true,
                })
                if confirm == 'confirm' then
                    lib.callback.await('srp_onboarding:skip', false)
                    lib.notify({
                        title = 'Guide Skipped',
                        description = ('Type /%s anytime for city waypoints or /%s for controls.'):format(
                            SRPOnboardingConfig.guideCommand,
                            SRPOnboardingConfig.keysCommand
                        ),
                        type = 'inform',
                    })
                end
            end,
        }
    end

    lib.registerContext({
        id = 'srp_onboarding_main',
        title = 'Starter City Guide',
        options = options,
    })
    lib.showContext('srp_onboarding_main')
end

RegisterCommand(SRPOnboardingConfig.guideCommand, function()
    openGuideMenu()
end, false)

RegisterCommand(SRPOnboardingConfig.keysCommand, function()
    openKeysMenu()
end, false)

TriggerEvent('chat:addSuggestion', '/' .. SRPOnboardingConfig.guideCommand, 'Open the starter city guide and waypoints')
TriggerEvent('chat:addSuggestion', '/' .. SRPOnboardingConfig.keysCommand, 'View common server keybinds')

-- Sync Qbox cash/bank balances into GTA's pause-menu header stats (0.00 ms idle, event-driven).
local function syncPauseMenuMoney(money)
    if type(money) ~= 'table' then
        local ok, pd = pcall(function()
            return exports.qbx_core:GetPlayerData()
        end)
        money = (ok and type(pd) == 'table') and pd.money or nil
    end
    local cash = math.floor(tonumber(money and money.cash) or 0)
    local bank = math.floor(tonumber(money and money.bank) or 0)
    if cash < 0 then cash = 0 elseif cash > 2147483647 then cash = 2147483647 end
    if bank < 0 then bank = 0 elseif bank > 2147483647 then bank = 2147483647 end
    if type(StatSetInt) == 'function' then
        StatSetInt(joaat('MPPLY_LAST_MP_CHAR'), 0, true)
        StatSetInt(joaat('MP0_WALLET_BALANCE'), cash, true)
        StatSetInt(joaat('MP1_WALLET_BALANCE'), cash, true)
        StatSetInt(joaat('BANK_BALANCE'), bank, true)
    end
end

RegisterNetEvent('QBCore:Player:SetPlayerData', function(playerData)
    if type(playerData) == 'table' and type(playerData.money) == 'table' then
        syncPauseMenuMoney(playerData.money)
    end
end)

RegisterNetEvent('QBCore:Client:OnMoneyChange', function()
    syncPauseMenuMoney(nil)
end)

AddEventHandler('onClientResourceStart', function(res)
    if res ~= GetCurrentResourceName() then return end
    SetTimeout(1000, function()
        syncPauseMenuMoney(nil)
    end)
end)

RegisterNetEvent('QBCore:Client:OnPlayerLoaded', function()
    syncPauseMenuMoney(nil)
    if promptedThisSession then
        return
    end
    promptedThisSession = true

    SetTimeout(SRPOnboardingConfig.firstSpawnDelayMs or 2500, function()
        local state = lib.callback.await('srp_onboarding:getState', false)
        if not state or not state.enabled or not state.showOnFirstSpawn then
            return
        end
        if state.skipped or state.rewardClaimed then
            return
        end
        if (state.doneCount or 0) > 0 then
            lib.notify({
                title = 'Starter Guide',
                description = ('%d/%d steps done — use /%s to continue.'):format(
                    state.doneCount,
                    state.totalRequired,
                    SRPOnboardingConfig.guideCommand
                ),
                type = 'inform',
            })
            return
        end

        local rewardNote = state.rewardAmount > 0
            and ('Complete 5 quick steps to earn a **$%d** bank bonus, or skip anytime.'):format(state.rewardAmount)
            or 'Complete 5 quick steps to learn the city, or skip anytime.'

        local choice = lib.alertDialog({
            header = 'Welcome to the City!',
            content = rewardNote .. ('\n\nUse `/%s` for GPS waypoints and `/%s` for controls.'):format(
                SRPOnboardingConfig.guideCommand,
                SRPOnboardingConfig.keysCommand
            ),
            centered = true,
            cancel = true,
            labels = {
                confirm = 'Open Guide',
                cancel = 'Later',
            },
        })
        if choice == 'confirm' then
            openGuideMenu()
        end
    end)
end)

RegisterNetEvent('QBCore:Client:OnPlayerUnload', function()
    promptedThisSession = false
    syncPauseMenuMoney({ cash = 0, bank = 0 })
end)
