-- SPDX-License-Identifier: GPL-3.0-or-later
-- Client menu for PRIVATE STAGING playtest helpers (/stage, /stagekit).
-- Event-driven only (zero background threads / 0.00 ms idle).

local function doTeleport(x, y, z, w)
    local ped = cache and cache.ped or PlayerPedId()
    local ent = ped
    local veh = GetVehiclePedIsIn(ped, false)
    if veh ~= 0 and GetPedInVehicleSeat(veh, -1) == ped then
        ent = veh
    end
    RequestCollisionAtCoord(x, y, z)
    SetEntityCoords(ent, x, y, z, false, false, false, false)
    if w then SetEntityHeading(ent, w) end
    local deadline = GetGameTimer() + 2000
    while not HasCollisionLoadedAroundEntity(ent) and GetGameTimer() < deadline do
        Wait(50)
    end
end

local function notifyResult(title, res)
    lib.notify({
        title = title,
        description = (res and res.message) or 'Done.',
        type = (res and res.ok) and 'success' or 'error',
        duration = 6000,
    })
end

local function openTeleportGroups()
    local groupOrder = {}
    local grouped = {}
    for i = 1, #SRPStagingToolsConfig.stops do
        local st = SRPStagingToolsConfig.stops[i]
        if not grouped[st.group] then
            grouped[st.group] = {}
            groupOrder[#groupOrder + 1] = st.group
        end
        grouped[st.group][#grouped[st.group] + 1] = st
    end
    local opts = {}
    for i = 1, #groupOrder do
        local g = groupOrder[i]
        local subId = 'srp_stage_tp_' .. i
        local subOpts = {}
        for j = 1, #grouped[g] do
            local st = grouped[g][j]
            subOpts[#subOpts + 1] = {
                title = st.label,
                description = ('%.1f, %.1f, %.1f'):format(st.coords.x, st.coords.y, st.coords.z),
                icon = 'location-crosshairs',
                onSelect = function()
                    local r = lib.callback.await('srp_staging_tools:getTeleportStop', false, st.id)
                    if r and r.ok then
                        doTeleport(r.x, r.y, r.z, r.w)
                        lib.notify({ title = 'Staging Teleport', description = 'Moved to ' .. r.label, type = 'inform' })
                    else
                        notifyResult('Staging Teleport', r)
                    end
                end,
            }
        end
        lib.registerContext({ id = subId, title = g, menu = 'srp_stage_tp_groups', options = subOpts })
        opts[#opts + 1] = { title = g, description = ('%d walkthrough stops'):format(#subOpts), icon = 'map-location-dot', menu = subId }
    end
    lib.registerContext({ id = 'srp_stage_tp_groups', title = 'Teleport to Walkthrough Stop', menu = 'srp_stage_main', options = opts })
    lib.showContext('srp_stage_tp_groups')
end

local function openStageMenu()
    local state = lib.callback.await('srp_staging_tools:getState', false)
    if not state or not state.ok then
        notifyResult('Staging Tools', state or { ok = false, message = 'Unavailable.' })
        return
    end

    -- Item packs submenu
    local packOpts = {}
    for packId, pack in pairs(SRPStagingToolsConfig.itemPacks) do
        packOpts[#packOpts + 1] = {
            title = pack.label,
            description = pack.description,
            icon = 'box-open',
            onSelect = function()
                notifyResult('Test Pack', lib.callback.await('srp_staging_tools:grantPack', false, packId))
            end,
        }
    end
    lib.registerContext({ id = 'srp_stage_packs', title = 'Grant Test Equipment Packs', menu = 'srp_stage_main', options = packOpts })

    -- Vehicles submenu
    local vehOpts = {}
    for model, def in pairs(SRPStagingToolsConfig.vehicles) do
        vehOpts[#vehOpts + 1] = {
            title = def.label,
            description = 'Model: ' .. model .. ' (spawned via qbx.spawnVehicle + keys)',
            icon = 'car',
            onSelect = function()
                notifyResult('Test Vehicle', lib.callback.await('srp_staging_tools:spawnVehicle', false, model))
            end,
        }
    end
    lib.registerContext({ id = 'srp_stage_vehicles', title = 'Spawn Catalog Test Vehicle', menu = 'srp_stage_main', options = vehOpts })

    -- Jobs submenu
    local jobOpts = {}
    for i = 1, #SRPStagingToolsConfig.jobs do
        local j = SRPStagingToolsConfig.jobs[i]
        jobOpts[#jobOpts + 1] = {
            title = j.label,
            icon = 'briefcase',
            onSelect = function()
                notifyResult('Set Job', lib.callback.await('srp_staging_tools:setJob', false, j.value))
            end,
        }
    end
    lib.registerContext({ id = 'srp_stage_jobs', title = 'Switch Staging Job', menu = 'srp_stage_main', options = jobOpts })

    -- Gangs submenu
    local gangOpts = {}
    for i = 1, #SRPStagingToolsConfig.gangs do
        local g = SRPStagingToolsConfig.gangs[i]
        gangOpts[#gangOpts + 1] = {
            title = g.label,
            icon = 'people-group',
            onSelect = function()
                notifyResult('Set Gang', lib.callback.await('srp_staging_tools:setGang', false, g.value))
            end,
        }
    end
    lib.registerContext({ id = 'srp_stage_gangs', title = 'Switch Staging Gang', menu = 'srp_stage_main', options = gangOpts })

    -- Commerce treasury inspector / audited migration submenu
    local bizOpts = {}
    for i = 1, #SRPStagingToolsConfig.businesses do
        local bizId = SRPStagingToolsConfig.businesses[i]
        local info = state.treasuries and state.treasuries[bizId] or { mode = 'unknown', available = false }
        local nextMode = info.mode == 'society' and 'internal' or 'society'
        bizOpts[#bizOpts + 1] = {
            title = ('%s — mode: %s (%s)'):format(bizId, info.mode, info.available and 'ONLINE' or 'PAUSED'),
            description = ('Click to run audited MigrateBusinessTreasury -> %s'):format(nextMode),
            icon = 'building-columns',
            onSelect = function()
                notifyResult('Treasury Migration', lib.callback.await('srp_staging_tools:migrateBizTreasury', false, bizId, nextMode))
                openStageMenu()
            end,
        }
        bizOpts[#bizOpts + 1] = {
            title = ('Create $0 Renewed-Banking account: %s'):format(bizId),
            description = 'Optional helper to test internal -> society migration and banking outage fail-closed behavior.',
            icon = 'plus',
            onSelect = function()
                notifyResult('Society Account', lib.callback.await('srp_staging_tools:migrateBizTreasury', false, bizId, 'create_society'))
            end,
        }
    end
    lib.registerContext({ id = 'srp_stage_biz', title = 'Commerce Persistent Treasury Tools', menu = 'srp_stage_main', options = bizOpts })

    local mainOpts = {
        {
            title = ('PRIVATE STAGING | CID: %s'):format(tostring(state.citizenid)),
            description = 'Admin-only provisioning helpers (all actions audited; gameplay validations remain enforced).' .. (state.cwRacingStarted and ' | cw-racingapp ACTIVE' or ''),
            icon = 'flask',
            readOnly = true,
        },
    }
    if state.cwRacingStarted then
        mainOpts[#mainOpts + 1] = {
            title = 'Open CW Racing App Tablet (G1 Eval)',
            description = 'Launches cw-racingapp v6.2.11 (crypto OFF, bank payouts, isolated DB).',
            icon = 'flag-checkered',
            iconColor = '#fab005',
            onSelect = function()
                lib.hideContext(false)
                notifyResult('CW Racing App', lib.callback.await('srp_staging_tools:openCwRacingApp', false))
            end,
        }
    end
    local restOpts = {
        { title = 'Teleport to Walkthrough Stop', description = 'Jump straight to any Loop 1–5 stop (brings your driven car).', icon = 'map-location-dot', arrow = true, onSelect = openTeleportGroups },
        { title = 'Grant Test Equipment Pack', description = 'Tools, diving gear, crops, ores, or non-weapon underworld kit.', icon = 'box-open', menu = 'srp_stage_packs' },
        { title = 'Spawn Catalog Test Vehicle', description = 'Spawn verified Qbox vehicles with keys for trials & freight.', icon = 'car', menu = 'srp_stage_vehicles' },
        {
            title = 'Add Test Bank Funds',
            description = 'Up to $50,000 per grant via qbx_core AddMoney.',
            icon = 'money-bill-wave',
            onSelect = function()
                local inp = lib.inputDialog('Add Staging Bank Funds', {
                    { type = 'number', label = 'Amount ($)', default = 25000, min = 1, max = SRPStagingToolsConfig.maxFundsPerGrant, required = true },
                })
                if not inp then return end
                notifyResult('Test Funds', lib.callback.await('srp_staging_tools:addFunds', false, inp[1]))
            end,
        },
        {
            title = 'Boost Skill XP (srp_skills)',
            description = 'Add XP through the real AddXP export (test Lv.3/6/9 tiers).',
            icon = 'chart-line',
            onSelect = function()
                local inp = lib.inputDialog('Boost Skill XP', {
                    { type = 'select', label = 'Skill', options = SRPStagingToolsConfig.skills, default = 'farming', required = true },
                    { type = 'number', label = 'XP Amount', default = 500, min = 1, max = SRPStagingToolsConfig.maxXpPerGrant, required = true },
                })
                if not inp then return end
                notifyResult('Skill XP', lib.callback.await('srp_staging_tools:addSkillXp', false, inp[1], inp[2]))
            end,
        },
        {
            title = 'Seed Diverse Civic Standing (+140 pts)',
            description = 'Logs 4 distinct positive actions so /certs unlocks cleanly for purchase.',
            icon = 'award',
            onSelect = function()
                notifyResult('Civic Standing', lib.callback.await('srp_staging_tools:seedCivicStanding', false))
            end,
        },
        { title = 'Switch Staging Job', description = 'Police, EMS, Fire, Mechanic, Judge, Lawyer, Trucker, etc.', icon = 'briefcase', menu = 'srp_stage_jobs' },
        { title = 'Switch Staging Gang', description = 'Ballas, Families, Vagos, Lost MC, or None (for /turfs).', icon = 'people-group', menu = 'srp_stage_gangs' },
        { title = 'Commerce Treasury & Migration Tools', description = 'Inspect persisted treasury_mode or run audited migration.', icon = 'building-columns', menu = 'srp_stage_biz' },
        {
            title = 'Revive & Refill Needs',
            description = 'Calls qbx_medical Revive + ResetHungerAndThirst.',
            icon = 'heart-pulse',
            onSelect = function()
                notifyResult('Heal', lib.callback.await('srp_staging_tools:healSelf', false))
            end,
        },
    }
    for i = 1, #restOpts do
        mainOpts[#mainOpts + 1] = restOpts[i]
    end

    lib.registerContext({ id = 'srp_stage_main', title = 'Staging Playtest Toolkit (/stage)', options = mainOpts })
    lib.showContext('srp_stage_main')
end

RegisterCommand(SRPStagingToolsConfig.command, openStageMenu, false)
RegisterCommand(SRPStagingToolsConfig.aliasCommand, openStageMenu, false)

CreateThread(function()
    TriggerEvent('chat:addSuggestion', '/' .. SRPStagingToolsConfig.command, 'Open private-staging admin playtest toolkit')
end)

AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    pcall(function() lib.hideContext(false) end)
end)
