-- Event/command-driven client for srp_civic_rep (0.00 ms idle — zero tick loops).

local cityHallZone = nil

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

local function openCertsMenu()
    local data = lib.callback.await('srp_civic_rep:getOpportunities', false)
    if not data or not data.enabled then
        lib.notify({ title = 'Certifications', description = (data and data.message) or 'Currently disabled.', type = 'inform' })
        return
    end
    local options = {
        {
            title = ('Standing: %d pts | Distinct Activities: %d'):format(data.points or 0, data.distinctActions or 0),
            description = 'Certifications require varied verified community contributions (anti-farming).',
            icon = 'shield-check',
            readOnly = true,
        },
    }
    for i = 1, #(data.certs or {}) do
        local c = data.certs[i]
        local tag = c.owned and '[CERTIFIED] ' or (c.eligible and '[ELIGIBLE] ' or '[LOCKED] ')
        options[#options + 1] = {
            title = ('%s%s ($%d fee)'):format(tag, c.label, c.fee or 0),
            description = ('%s (Req: %d pts, %d activity types)'):format(c.description, c.minPoints, c.minDistinctActions),
            progress = c.minPoints > 0 and math.min(100, math.floor(((data.points or 0) / c.minPoints) * 100)) or 100,
            colorScheme = c.owned and 'green' or (c.eligible and 'yellow' or 'blue'),
            icon = c.owned and 'certificate' or 'graduation-cap',
            iconColor = c.owned and '#40c057' or (c.eligible and '#fab005' or nil),
            readOnly = not c.eligible,
            onSelect = c.eligible and function()
                local r = lib.callback.await('srp_civic_rep:earnCertification', false, c.id)
                lib.notify({ title = 'Certifications', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                openCertsMenu()
            end or nil,
        }
    end
    for i = 1, #(data.offers or {}) do
        local o = data.offers[i]
        local tag = o.claimed and '[CLAIMED] ' or (o.eligible and '[CLAIM] ' or '[LOCKED] ')
        options[#options + 1] = {
            title = ('%sGrant: %s ($%d)'):format(tag, o.label, o.rewardBank or 0),
            description = ('Weekly grant | Req: %s + %d pts'):format(o.requiredCert, o.minPoints),
            icon = 'briefcase',
            readOnly = not o.eligible,
            onSelect = o.eligible and function()
                local r = lib.callback.await('srp_civic_rep:claimOffer', false, o.id)
                lib.notify({ title = 'Career Grant', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                openCertsMenu()
            end or nil,
        }
    end
    lib.registerContext({ id = 'srp_civic_certs_menu', title = 'Civic Certifications & Grants', options = options })
    lib.showContext('srp_civic_certs_menu')
end

RegisterCommand(SRPCivicRepConfig.certsCommand or 'certs', openCertsMenu, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPCivicRepConfig.command, 'View your Los Santos civic reputation standing')
TriggerEvent('chat:addSuggestion', '/' .. SRPCivicRepConfig.commendCommand, 'Staff only: commend a player for positive RP')
TriggerEvent('chat:addSuggestion', '/' .. (SRPCivicRepConfig.certsCommand or 'certs'), 'View & earn civic certifications and weekly career grants')

CreateThread(function()
    if GetResourceState('ox_target') ~= 'started' then return end
    local ok, on = pcall(function()
        return exports.srp_config and exports.srp_config:GetFeatureFlag(SRPCivicRepConfig.opportunitiesFlag or 'civicOpportunitiesEnabled')
    end)
    if not ok or on ~= true then return end
    local zOk, zid = pcall(function()
        return exports.ox_target:addSphereZone({
            coords = vec3(-265.0, -963.6, 31.2),
            radius = 2.6,
            options = {
                {
                    name = 'srp_cityhall_certs',
                    icon = 'fa-solid fa-graduation-cap',
                    label = 'City Hall Training & Certifications Desk',
                    onSelect = openCertsMenu,
                },
            },
        })
    end)
    if zOk and zid then cityHallZone = zid end
end)

AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    if cityHallZone then
        pcall(function() exports.ox_target:removeZone(cityHallZone) end)
        cityHallZone = nil
    end
end)
