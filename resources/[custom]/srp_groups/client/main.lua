-- Command-driven /crew UI via ox_lib (0.00 ms idle — zero tick loops).

local function openCrewMenu()
    local st = lib.callback.await('srp_groups:getState', false)
    if not st then return end

    local options = {}
    if not st.inGroup then
        if st.pendingInvite then
            options[#options + 1] = {
                title = ('Accept Invite: %s'):format(st.pendingInvite.groupName),
                description = ('Invited by %s'):format(st.pendingInvite.fromName),
                icon = 'check',
                iconColor = '#40c057',
                onSelect = function()
                    local res = lib.callback.await('srp_groups:respondInvite', false, true)
                    lib.notify({ title = 'Crew', description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error' })
                    openCrewMenu()
                end,
            }
            options[#options + 1] = {
                title = 'Decline Invite',
                icon = 'xmark',
                onSelect = function()
                    lib.callback.await('srp_groups:respondInvite', false, false)
                    openCrewMenu()
                end,
            }
        end

        options[#options + 1] = {
            title = 'Create a Co-op Crew',
            description = st.coopTrialEnabled
                and ('Team up with friends nearby for a %.2fx co-op payout bonus (vs %.2fx solo)!'):format(st.coopMultiplier, st.soloMultiplier)
                or 'Group up with friends for jobs and activities.',
            icon = 'users',
            onSelect = function()
                local inp = lib.inputDialog('Create Crew', {
                    { type = 'input', label = 'Crew Name', placeholder = 'East Side Runners', min = 2, max = 28, required = true },
                })
                if not inp then return end
                local res = lib.callback.await('srp_groups:create', false, inp[1])
                lib.notify({ title = 'Crew', description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error' })
                openCrewMenu()
            end,
        }
    else
        options[#options + 1] = {
            title = ('%s (%d / %d)'):format(st.name, #st.members, st.maxMembers),
            description = (st.coopTrialEnabled and st.coopEligibleCount)
                and ('Co-op Bonus Active when near crewmates: %.2fx payouts!'):format(st.coopMultiplier)
                or ('Invite a friend nearby to unlock the %.2fx co-op bonus.'):format(st.coopMultiplier),
            icon = 'shield-halved',
            readOnly = true,
        }
        for i = 1, #st.members do
            local m = st.members[i]
            options[#options + 1] = {
                title = (m.isLeader and '[Leader] ' or '') .. m.name .. (' (ID %d)'):format(m.source),
                icon = m.isLeader and 'crown' or 'user',
                readOnly = not (st.isLeader and not m.isLeader),
                description = (st.isLeader and not m.isLeader) and 'Click to remove from crew' or nil,
                onSelect = (st.isLeader and not m.isLeader) and function()
                    local res = lib.callback.await('srp_groups:kick', false, m.source)
                    lib.notify({ title = 'Crew', description = res and res.message or 'Done', type = 'inform' })
                    openCrewMenu()
                end or nil,
            }
        end
        if st.isLeader and #st.members < st.maxMembers then
            options[#options + 1] = {
                title = 'Invite Player by Server ID',
                icon = 'user-plus',
                onSelect = function()
                    local inp = lib.inputDialog('Invite to Crew', {
                        { type = 'number', label = 'Player Server ID', min = 1, required = true },
                    })
                    if not inp then return end
                    local res = lib.callback.await('srp_groups:invite', false, inp[1])
                    lib.notify({ title = 'Crew', description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error' })
                end,
            }
        end
        options[#options + 1] = {
            title = 'Leave Crew',
            icon = 'right-from-bracket',
            iconColor = '#fa5252',
            onSelect = function()
                lib.callback.await('srp_groups:leave', false)
                lib.notify({ title = 'Crew', description = 'You left the crew.', type = 'inform' })
            end,
        }
    end

    lib.registerContext({
        id = 'srp_groups_menu',
        title = 'Co-op Crew',
        options = options,
    })
    lib.showContext('srp_groups_menu')
end

local function openEndShiftMenu()
    lib.registerContext({
        id = 'srp_groups_endshift_menu',
        title = 'End Work Shift',
        options = {
            {
                title = 'Cancel Route & Return Work Vehicle',
                description = 'Clears active starter-job route/waypoints and despawns your spawned work vehicle while keeping your job. Return at the depot first to claim pending paychecks or deposits.',
                icon = 'truck-arrow-right',
                iconColor = '#fcc419',
                onSelect = function()
                    local res = lib.callback.await('srp_groups:endShift', false, false)
                    lib.notify({
                        title = 'End Shift',
                        description = res and res.message or 'Shift cleared.',
                        type = res and res.ok and 'success' or 'error',
                    })
                end,
            },
            {
                title = 'End Shift & Go Unemployed',
                description = 'Cancels your active route, despawns your starter work vehicle, and resets your job to Unemployed.',
                icon = 'right-from-bracket',
                iconColor = '#fa5252',
                onSelect = function()
                    local res = lib.callback.await('srp_groups:endShift', false, true)
                    lib.notify({
                        title = 'End Shift',
                        description = res and res.message or 'Shift ended.',
                        type = res and res.ok and 'success' or 'error',
                    })
                end,
            },
        },
    })
    lib.showContext('srp_groups_endshift_menu')
end

RegisterCommand(SRPGroupsConfig.command, openCrewMenu, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPGroupsConfig.command, 'Create or manage a co-op crew (1.25x payout bonus near crewmates)')
RegisterCommand('endshift', openEndShiftMenu, false)
TriggerEvent('chat:addSuggestion', '/endshift', 'Cancel an active starter job route, despawn your work vehicle, or leave your job')
