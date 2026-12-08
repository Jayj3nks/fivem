-- Event/command-driven client UI for srp_reports (0.00 ms idle — zero tick loops).

local function openReportDialog(prefillText)
    local catOptions = {}
    for i = 1, #SRPReportsConfig.categories do
        catOptions[#catOptions + 1] = SRPReportsConfig.categories[i]
    end
    local input = lib.inputDialog('Submit Support Ticket', {
        { type = 'select', label = 'Category', options = catOptions, default = 'general', required = true },
        {
            type = 'textarea',
            label = 'Describe what happened (include player ID if relevant)',
            default = prefillText or '',
            required = true,
            min = SRPReportsConfig.minMessageLength or 8,
            max = SRPReportsConfig.maxMessageLength or 350,
        },
    })
    if not input then return end

    local res = lib.callback.await('srp_reports:create', false, input[1], input[2])
    lib.notify({
        title = (res and res.ok) and 'Ticket Sent' or 'Ticket Failed',
        description = (res and res.message) or 'Could not send ticket.',
        type = (res and res.ok) and 'success' or 'error',
    })
end

local function openStaffReportsMenu()
    local res = lib.callback.await('srp_reports:list', false)
    if not res or not res.ok then
        lib.notify({
            title = 'Staff Reports',
            description = (res and res.message) or 'Unable to load reports.',
            type = 'error',
        })
        return
    end

    local options = {}
    local rows = res.rows or {}
    if #rows == 0 then
        options[1] = { title = 'No open reports', description = 'Queue is clear.', icon = 'circle-check', readOnly = true }
    else
        for i = 1, #rows do
            local r = rows[i]
            local statusTag = r.status == 'claimed' and ('[Claimed: ' .. tostring(r.claimed_by_name or 'Staff') .. ']') or '[OPEN]'
            options[#options + 1] = {
                title = ('#%d %s [%s] — %s (ID %s)'):format(r.id, statusTag, tostring(r.category), tostring(r.reporter_name), tostring(r.reporter_source)),
                description = tostring(r.message or ''),
                icon = r.status == 'open' and 'flag' or 'user-check',
                iconColor = r.status == 'open' and '#fa5252' or '#fab005',
                arrow = true,
                onSelect = function()
                    local actions = {}
                    if r.status == 'open' then
                        actions[#actions + 1] = {
                            title = 'Claim Report',
                            icon = 'hand',
                            onSelect = function()
                                local cr = lib.callback.await('srp_reports:claim', false, r.id)
                                lib.notify({ title = 'Report #' .. r.id, description = (cr and cr.message) or 'Done', type = (cr and cr.ok) and 'success' or 'error' })
                                openStaffReportsMenu()
                            end,
                        }
                    end
                    actions[#actions + 1] = {
                        title = 'Close Report (with reason)',
                        icon = 'check',
                        onSelect = function()
                            local note = lib.inputDialog('Close Report #' .. r.id, {
                                { type = 'input', label = 'Resolution note (logged for audit)', required = true, min = 3, max = SRPReportsConfig.maxResolutionLength or 250 },
                            })
                            if not note then return end
                            local clr = lib.callback.await('srp_reports:close', false, r.id, note[1])
                            lib.notify({ title = 'Report #' .. r.id, description = (clr and clr.message) or 'Done', type = (clr and clr.ok) and 'success' or 'error' })
                            openStaffReportsMenu()
                        end,
                    }
                    lib.registerContext({
                        id = 'srp_report_detail_' .. r.id,
                        title = 'Report #' .. r.id,
                        menu = 'srp_reports_queue',
                        options = actions,
                    })
                    lib.showContext('srp_report_detail_' .. r.id)
                end,
            }
        end
    end

    lib.registerContext({
        id = 'srp_reports_queue',
        title = ('Active Support Tickets (%d)'):format(#rows),
        options = options,
    })
    lib.showContext('srp_reports_queue')
end

RegisterCommand(SRPReportsConfig.reportCommand, function(_, args)
    local joined = type(args) == 'table' and table.concat(args, ' ') or ''
    if #joined >= (SRPReportsConfig.minMessageLength or 8) then
        local res = lib.callback.await('srp_reports:create', false, 'general', joined)
        lib.notify({
            title = (res and res.ok) and 'Ticket Sent' or 'Ticket Failed',
            description = (res and res.message) or 'Could not send ticket.',
            type = (res and res.ok) and 'success' or 'error',
        })
    else
        openReportDialog(joined)
    end
end, false)

RegisterCommand(SRPReportsConfig.adminCommand, function()
    openStaffReportsMenu()
end, false)

TriggerEvent('chat:addSuggestion', '/' .. SRPReportsConfig.reportCommand, 'Submit a support ticket to server staff (logged)', {
    { name = 'details', help = 'Optional quick description (leave blank for dialog)' },
})
TriggerEvent('chat:addSuggestion', '/' .. SRPReportsConfig.adminCommand, 'Staff only: view, claim, and close player support tickets')
