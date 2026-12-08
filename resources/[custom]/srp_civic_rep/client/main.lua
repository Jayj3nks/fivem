-- Event/command-driven client for srp_civic_rep (0.00 ms idle — zero tick loops).

RegisterCommand(SRPCivicRepConfig.command, function()
    local data = lib.callback.await('srp_civic_rep:getStanding', false)
    if not data or data.enabled == false then
        lib.notify({ title = 'Civic Standing', description = 'Civic reputation is currently disabled.', type = 'inform' })
        return
    end
    if not data.loaded then
        lib.notify({ title = 'Civic Standing', description = 'Load a character first.', type = 'error' })
        return
    end
    lib.registerContext({
        id = 'srp_civic_standing',
        title = 'Los Santos Civic Standing',
        options = {
            {
                title = data.tier or 'New Resident',
                description = 'Legal work, community events, music releases, and commendations quietly build good standing.',
                icon = 'award',
                iconColor = '#40c057',
                readOnly = true,
            },
            {
                title = ('Community Contributions: %d'):format(data.positiveActions or 0),
                description = ('Standing Score: %d pts'):format(data.points or 0),
                icon = 'handshake',
                readOnly = true,
            },
            {
                title = ('Civic Tax Rebates Today: %d / %d'):format(data.bonusesToday or 0, data.maxDailyBonus or 3),
                description = ('Lifetime Rebates Received: $%d'):format(data.totalBonusesEarned or 0),
                icon = 'landmark',
                readOnly = true,
            },
        },
    })
    lib.showContext('srp_civic_standing')
end, false)

RegisterCommand(SRPCivicRepConfig.commendCommand, function()
    local inp = lib.inputDialog('Staff Civic Commendation', {
        { type = 'number', label = 'Target Player Server ID', required = true, min = 1 },
        { type = 'input', label = 'Reason', placeholder = 'Great roleplay / helped new citizen', required = true, min = 3, max = 120 },
    })
    if not inp then return end
    local res = lib.callback.await('srp_civic_rep:commend', false, inp[1], inp[2])
    lib.notify({ title = 'Commendation', description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error' })
end, false)

TriggerEvent('chat:addSuggestion', '/' .. SRPCivicRepConfig.command, 'View your Los Santos civic reputation standing')
TriggerEvent('chat:addSuggestion', '/' .. SRPCivicRepConfig.commendCommand, 'Staff only: commend a player for positive RP')
