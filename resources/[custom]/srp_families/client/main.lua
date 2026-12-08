-- Event/command-driven client for srp_families (0.00 ms idle — zero tick loops).

local function openFamilyMenu()
    local data = lib.callback.await('srp_families:getState', false)
    if not data then
        lib.notify({ title = 'Family', description = 'Could not load family status.', type = 'error' })
        return
    end

    if not data.inFamily then
        local options = {}
        if data.pendingInvite then
            local inv = data.pendingInvite
            options[#options + 1] = {
                title = ('Accept Invite -> "%s" (%s)'):format(inv.familyName, inv.relation),
                description = ('Invited by %s'):format(inv.fromName),
                icon = 'check',
                iconColor = '#40c057',
                onSelect = function()
                    local res = lib.callback.await('srp_families:respondInvite', false, true)
                    lib.notify({ title = 'Family', description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error' })
                    openFamilyMenu()
                end,
            }
            options[#options + 1] = {
                title = 'Decline Pending Invite',
                icon = 'xmark',
                iconColor = '#fa5252',
                onSelect = function()
                    local res = lib.callback.await('srp_families:respondInvite', false, false)
                    lib.notify({ title = 'Family', description = res and res.message or 'Done', type = 'inform' })
                    openFamilyMenu()
                end,
            }
        end
        options[#options + 1] = {
            title = ('Register New Family / Household ($%d)'):format(data.registryFee or 500),
            description = 'Invite spouse, siblings, or household members with mutual consent.',
            icon = 'house-user',
            onSelect = function()
                local inp = lib.inputDialog('Register Family Household', {
                    { type = 'input', label = 'Family / Household Name', placeholder = 'The Jenkins Family', required = true, min = 2, max = 42 },
                    { type = 'input', label = 'Motto (optional)', placeholder = 'Loyalty above all', max = 110 },
                })
                if not inp then return end
                local res = lib.callback.await('srp_families:create', false, inp[1], inp[2])
                lib.notify({ title = 'Family', description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error' })
                openFamilyMenu()
            end,
        }
        lib.registerContext({ id = 'srp_family_menu', title = 'Family & Household Registry', options = options })
        lib.showContext('srp_family_menu')
        return
    end

    local options = {
        {
            title = 'Household Noticeboard',
            description = data.notice and data.notice ~= '' and data.notice or 'No note pinned yet — click to post one!',
            icon = 'thumbtack',
            onSelect = function()
                local inp = lib.inputDialog('Update Family Noticeboard', {
                    { type = 'textarea', label = 'Pinned Note', default = data.notice or '', required = true, min = 1, max = 240 },
                })
                if not inp then return end
                local res = lib.callback.await('srp_families:setNotice', false, inp[1])
                lib.notify({ title = 'Family', description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error' })
                openFamilyMenu()
            end,
        },
    }

    if data.motto and data.motto ~= '' then
        options[#options + 1] = { title = 'Motto', description = data.motto, icon = 'quote-left', readOnly = true }
    end

    if data.isOwner then
        options[#options + 1] = {
            title = ('Invite Member (%d/%d)'):format(#(data.members or {}), data.maxMembers or 12),
            icon = 'user-plus',
            iconColor = '#339af0',
            onSelect = function()
                local inp = lib.inputDialog('Invite to ' .. data.name, {
                    { type = 'number', label = 'Target Player Server ID', required = true, min = 1 },
                    { type = 'select', label = 'Relationship Tag', options = SRPFamiliesConfig.relations, default = 'Member', required = true },
                })
                if not inp then return end
                local res = lib.callback.await('srp_families:invite', false, inp[1], inp[2])
                lib.notify({ title = 'Family', description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error' })
            end,
        }
    end

    for _, m in ipairs(data.members or {}) do
        local canEdit = data.isOwner and m.citizenid ~= data.myCid
        options[#options + 1] = {
            title = ('%s — [%s]'):format(m.member_name, m.relation_tag),
            icon = (m.is_owner == 1 or m.is_owner == true) and 'crown' or 'user',
            arrow = canEdit,
            readOnly = not canEdit,
            onSelect = canEdit and function()
                lib.registerContext({
                    id = 'srp_fam_mem_' .. m.citizenid,
                    title = m.member_name,
                    menu = 'srp_family_menu',
                    options = {
                        {
                            title = 'Change Relationship Tag',
                            icon = 'tag',
                            onSelect = function()
                                local inp = lib.inputDialog('Relationship Tag', {
                                    { type = 'select', label = 'Tag', options = SRPFamiliesConfig.relations, default = m.relation_tag, required = true },
                                })
                                if not inp then return end
                                local res = lib.callback.await('srp_families:setRelation', false, m.citizenid, inp[1])
                                lib.notify({ title = 'Family', description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error' })
                                openFamilyMenu()
                            end,
                        },
                        {
                            title = 'Remove from Household',
                            icon = 'user-minus',
                            iconColor = '#fa5252',
                            onSelect = function()
                                local res = lib.callback.await('srp_families:removeMember', false, m.citizenid)
                                lib.notify({ title = 'Family', description = res and res.message or 'Done', type = 'inform' })
                                openFamilyMenu()
                            end,
                        },
                    },
                })
                lib.showContext('srp_fam_mem_' .. m.citizenid)
            end or nil,
        }
    end

    options[#options + 1] = {
        title = data.isOwner and 'Disband Family Household' or 'Leave Family Household',
        icon = 'right-from-bracket',
        iconColor = '#fa5252',
        onSelect = function()
            local confirm = lib.alertDialog({
                header = data.isOwner and 'Disband Household?' or 'Leave Household?',
                content = data.isOwner and ('Disbanding **%s** removes all members permanently.'):format(data.name) or ('Leave **%s**?'):format(data.name),
                centered = true,
                cancel = true,
            })
            if confirm ~= 'confirm' then return end
            local res = lib.callback.await('srp_families:leaveOrDisband', false)
            lib.notify({ title = 'Family', description = res and res.message or 'Done', type = 'inform' })
        end,
    }

    lib.registerContext({ id = 'srp_family_menu', title = data.name, options = options })
    lib.showContext('srp_family_menu')
end

RegisterCommand(SRPFamiliesConfig.command, openFamilyMenu, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPFamiliesConfig.command, 'Manage your family / household registry, relationships & noticeboard')
