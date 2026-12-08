-- Event/zone-driven client for srp_doj (0.00 ms idle — zero tick loops).

local courtBlip = nil
local courtZone = nil

local function openDocketMenu()
    local data = lib.callback.await('srp_doj:list', false)
    if not data or not data.ok then
        lib.notify({ title = 'DOJ Docket', description = (data and data.message) or 'Could not load docket.', type = 'error' })
        return
    end

    local options = {
        {
            title = 'Set GPS -> San Andreas Courthouse',
            icon = 'location-dot',
            onSelect = function()
                local c = SRPDojConfig.courthouse.coords
                SetNewWaypoint(c.x + 0.0, c.y + 0.0)
                lib.notify({ title = 'GPS Set', description = SRPDojConfig.courthouse.label, type = 'inform' })
            end,
        },
    }

    if data.canFile then
        options[#options + 1] = {
            title = 'File New Case / Motion',
            description = 'Lawyers, Judges & LEO: add a filing to the public court docket.',
            icon = 'file-signature',
            iconColor = '#339af0',
            onSelect = function()
                local inp = lib.inputDialog('File Court Case / Motion', {
                    { type = 'select', label = 'Case Type', options = SRPDojConfig.caseTypes, default = 'criminal', required = true },
                    { type = 'input', label = 'Case Title', placeholder = 'State v. Doe — Bail Review', required = true, min = 4, max = 76 },
                    { type = 'input', label = 'Defendant / Party Name', required = true, min = 2, max = 72 },
                    { type = 'input', label = 'Defendant Citizen ID (optional)', max = 50, required = false },
                    { type = 'textarea', label = 'Summary / Charges / Relief Requested', required = true, min = 8, max = 380 },
                })
                if not inp then return end
                local res = lib.callback.await('srp_doj:fileCase', false, inp[1], inp[2], inp[3], inp[4], inp[5])
                lib.notify({ title = 'DOJ Filing', description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error' })
                openDocketMenu()
            end,
        }
    end

    if data.isJudge then
        options[#options + 1] = {
            title = 'Issue Audited Record Expungement',
            description = 'Presiding Judge: enter a formal sealed-record court order.',
            icon = 'gavel',
            iconColor = '#fab005',
            onSelect = function()
                local inp = lib.inputDialog('Approve Record Expungement', {
                    { type = 'input', label = 'Citizen ID', required = true, min = 3, max = 50 },
                    { type = 'textarea', label = 'Court Order Rationale (permanently audited)', required = true, min = 6, max = 240 },
                })
                if not inp then return end
                local res = lib.callback.await('srp_doj:logExpungement', false, inp[1], inp[2])
                lib.notify({ title = 'Expungement Order', description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error' })
                openDocketMenu()
            end,
        }
    end

    local rows = data.rows or {}
    if #rows == 0 then
        options[#options + 1] = { title = 'Court docket is clear', description = 'No filed or scheduled hearings yet.', icon = 'scale-balanced', readOnly = true }
    else
        for i = 1, #rows do
            local r = rows[i]
            local desc = ('Party: %s | Filed by: %s (%s)%s%s'):format(
                tostring(r.defendant_name),
                tostring(r.filer_name),
                tostring(r.filer_role),
                r.hearing_at and (' | Hearing: ' .. r.hearing_at) or '',
                r.verdict and (' | Ruling: ' .. r.verdict) or ''
            )
            options[#options + 1] = {
                title = ('[%s] %s — %s'):format(string.upper(tostring(r.status)), tostring(r.case_number), tostring(r.title)),
                description = desc,
                icon = 'scale-balanced',
                arrow = true,
                onSelect = function()
                    local sub = {
                        { title = 'Summary', description = tostring(r.summary or ''), icon = 'align-left', readOnly = true },
                    }
                    if r.judge_name then
                        sub[#sub + 1] = { title = 'Presiding Judge: ' .. tostring(r.judge_name), description = tostring(r.verdict or 'Pending verdict'), icon = 'gavel', readOnly = true }
                    end
                    if data.isJudge then
                        sub[#sub + 1] = {
                            title = 'Schedule Hearing / Enter Ruling',
                            icon = 'pen-to-square',
                            onSelect = function()
                                local inp = lib.inputDialog('Rule on ' .. tostring(r.case_number), {
                                    { type = 'select', label = 'Status', options = SRPDojConfig.statuses, default = r.status, required = true },
                                    { type = 'input', label = 'Hearing Date/Time (e.g. Fri 8PM EST)', default = r.hearing_at or '', max = 60 },
                                    { type = 'textarea', label = 'Verdict / Judicial Note', default = r.verdict or '', max = 280 },
                                })
                                if not inp then return end
                                local res = lib.callback.await('srp_doj:updateCase', false, r.id, inp[1], inp[2], inp[3])
                                lib.notify({ title = 'DOJ Docket', description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error' })
                                openDocketMenu()
                            end,
                        }
                    end
                    lib.registerContext({ id = 'srp_doj_case_' .. r.id, title = tostring(r.case_number), menu = 'srp_doj_menu', options = sub })
                    lib.showContext('srp_doj_case_' .. r.id)
                end,
            }
        end
    end

    lib.registerContext({ id = 'srp_doj_menu', title = 'Department of Justice — Court Docket', options = options })
    lib.showContext('srp_doj_menu')
end

CreateThread(function()
    local ch = SRPDojConfig.courthouse
    courtBlip = AddBlipForCoord(ch.coords.x, ch.coords.y, ch.coords.z)
    SetBlipSprite(courtBlip, ch.blip.sprite)
    SetBlipColour(courtBlip, ch.blip.color)
    SetBlipScale(courtBlip, ch.blip.scale)
    SetBlipAsShortRange(courtBlip, true)
    BeginTextCommandSetBlipName('STRING')
    AddTextComponentSubstringPlayerName(ch.label)
    EndTextCommandSetBlipName(courtBlip)

    courtZone = exports.ox_target:addSphereZone({
        coords = ch.coords,
        radius = 2.6,
        options = {
            { name = 'srp_doj_podium', icon = 'fa-solid fa-scale-balanced', label = 'Inspect Court Docket', onSelect = openDocketMenu },
        },
    })
end)

RegisterCommand(SRPDojConfig.command, openDocketMenu, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPDojConfig.command, 'View public DOJ court docket (lawyers/judges can file & rule)')

AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    if courtZone then pcall(function() exports.ox_target:removeZone(courtZone) end) end
    if courtBlip and DoesBlipExist(courtBlip) then RemoveBlip(courtBlip) end
end)
