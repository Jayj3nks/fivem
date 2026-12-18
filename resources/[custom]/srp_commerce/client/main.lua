-- SPDX-License-Identifier: GPL-3.0-or-later
-- Immersive event- and lib.points-driven client UI for srp_commerce (0.00 ms idle — zero tick loops).
-- Lazily spawns ambient steward/broker NPCs & pallet props within 65m, attaches carry crates during
-- farm drop-offs and freight loading/unloading, and provides full roster/wage/branding management.

local createdBlips = {}
local streamPoints = {}
local spawnedEntities = {}
local freightRouteBlip = nil
local busy = false

local function isFlagOn()
    local ok, val = pcall(function()
        return exports.srp_config and exports.srp_config:GetFeatureFlag(SRPCommerceConfig.featureFlag or 'commerceSupplyChainEnabled')
    end)
    return ok and val == true
end

local function playSfx(name, set)
    pcall(PlaySoundFrontend, -1, name, set, false)
end

local function setGps(coords, label)
    if not coords then return end
    SetNewWaypoint(coords.x + 0.0, coords.y + 0.0)
    lib.notify({ title = 'GPS Set', description = label or 'Waypoint', type = 'inform' })
end

local function setFreightRoute(coords, label)
    if freightRouteBlip and DoesBlipExist(freightRouteBlip) then
        RemoveBlip(freightRouteBlip)
    end
    freightRouteBlip = nil
    if not coords then return end
    freightRouteBlip = AddBlipForCoord(coords.x + 0.0, coords.y + 0.0, coords.z + 0.0)
    SetBlipSprite(freightRouteBlip, 478)
    SetBlipColour(freightRouteBlip, 5)
    SetBlipScale(freightRouteBlip, 0.95)
    SetBlipRoute(freightRouteBlip, true)
    BeginTextCommandSetBlipName('STRING')
    AddTextComponentSubstringPlayerName('[FREIGHT] ' .. tostring(label or 'Drop-off'))
    EndTextCommandSetBlipName(freightRouteBlip)
end

local function runCrateAction(label, durationMs)
    if busy then return false end
    busy = true
    local ped = cache and cache.ped or PlayerPedId()
    local done = lib.progressBar({
        duration = durationMs or 3200,
        label = label,
        useWhileDead = false,
        canCancel = true,
        disable = { car = true, combat = true, move = false },
        anim = { dict = 'anim@heists@box_carry@', clip = 'idle' },
        prop = {
            model = joaat('prop_cs_cardbox_01'),
            bone = 60309,
            pos = vec3(0.025, 0.08, 0.255),
            rot = vec3(-145.0, 290.0, 0.0),
        },
    })
    ClearPedTasks(ped)
    busy = false
    return done == true
end

local function makeClientTxKey(prefix)
    return ('%s_%d_%d'):format(prefix, GetGameTimer(), math.random(10000, 99999))
end

local function openDistributorMenu(distStock, lowPopOk)
    local options = {
        {
            title = 'Set GPS -> Regional Distributor',
            description = SRPCommerceConfig.distributor.label .. ' (items <6 pay +15% demand bonus)',
            icon = 'location-dot',
            onSelect = function() setGps(SRPCommerceConfig.distributor.coords, SRPCommerceConfig.distributor.label) end,
        },
    }
    local rawKeys = {}
    for itemName in pairs(SRPCommerceConfig.rawItems) do rawKeys[#rawKeys + 1] = itemName end
    table.sort(rawKeys)
    for i = 1, #rawKeys do
        local itemName = rawKeys[i]
        local info = SRPCommerceConfig.rawItems[itemName]
        local qty = distStock[itemName] and distStock[itemName].quantity or 0
        local highDemand = qty < 6
        options[#options + 1] = {
            title = ('Supply %s (Pool: %d) — $%d ea%s'):format(info.label, qty, info.farmBuyPrice, highDemand and ' [HIGH DEMAND +15%]' or ''),
            description = 'Deliver gathered, refined, or salvaged crates into the regional distributor bay.',
            icon = 'wheat-awn',
            iconColor = highDemand and '#fab005' or '#40c057',
            onSelect = function()
                local inp = lib.inputDialog('Supply ' .. info.label, {
                    { type = 'number', label = 'Quantity', default = 5, min = 1, max = SRPCommerceConfig.maxOrderQty, required = true },
                })
                if not inp then return end
                if not runCrateAction(('Unloading %dx %s...'):format(inp[1], info.label), 3200) then return end
                local r = lib.callback.await('srp_commerce:supplyDistributor', false, itemName, inp[1])
                if r and r.ok then playSfx('LOCAL_PLYR_CASH_COUNTER_COMPLETE', 'DLC_HEISTS_GENERAL_FRONTEND_SOUNDS') end
                lib.notify({ title = 'Distributor', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
            end,
        }
        if lowPopOk and qty < (SRPCommerceConfig.fallbackTargetQty or 15) then
            options[#options + 1] = {
                title = ('Low-Pop Emergency Import: %s'):format(info.label),
                description = ('Tops pool to %d at %.2fx wholesale surcharge.'):format(SRPCommerceConfig.fallbackTargetQty, SRPCommerceConfig.fallbackSurchargeMult),
                icon = 'truck-ramp-box',
                onSelect = function()
                    local r = lib.callback.await('srp_commerce:restockFallback', false, itemName)
                    lib.notify({ title = 'Emergency Import', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                end,
            }
        end
    end
    lib.registerContext({ id = 'srp_commerce_dist', title = 'Regional Commodity Distributor', menu = 'srp_commerce_main', options = options })
    lib.showContext('srp_commerce_dist')
end

local function openRosterMenu(biz)
    local options = {
        {
            title = 'Hire / Update Employee Role',
            description = 'Assign a citizenid as manager or staff with a suggested shift wage.',
            icon = 'user-plus',
            onSelect = function()
                local inp = lib.inputDialog('Manage Roster — ' .. biz.label, {
                    { type = 'input', label = 'Citizen ID', placeholder = 'e.g. V1ME879S', min = 3, max = 50, required = true },
                    { type = 'select', label = 'Role', options = {
                        { value = 'staff', label = 'Staff (Kitchen Prep)' },
                        { value = 'manager', label = 'Manager (Orders, Prices, Payroll)' },
                        { value = 'remove', label = 'Remove Employee' },
                    }, default = 'staff', required = true },
                    { type = 'number', label = 'Suggested Wage ($)', default = 400, min = 0, max = SRPCommerceConfig.maxWagePayout or 5000, required = true },
                })
                if not inp then return end
                local r = lib.callback.await('srp_commerce:setEmployee', false, biz.id, inp[1], inp[2], inp[3])
                lib.notify({ title = 'Business Roster', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
            end,
        },
    }
    for i = 1, #(biz.employees or {}) do
        local e = biz.employees[i]
        options[#options + 1] = {
            title = ('%s [%s]'):format(e.employee_name or e.citizenid, tostring(e.role):upper()),
            description = ('CID: %s | Suggested wage: $%d — click to pay from %s treasury'):format(e.citizenid, tonumber(e.wage) or 0, biz.treasuryMode or 'internal'),
            icon = 'user-tie',
            onSelect = function()
                local inp = lib.inputDialog('Pay Wage to ' .. (e.employee_name or e.citizenid), {
                    { type = 'number', label = 'Amount ($)', default = math.max(100, tonumber(e.wage) or 250), min = 1, max = SRPCommerceConfig.maxWagePayout or 5000, required = true },
                })
                if not inp then return end
                local r = lib.callback.await('srp_commerce:payWage', false, biz.id, e.citizenid, inp[1], makeClientTxKey('wage'))
                if r and r.ok then playSfx('LOCAL_PLYR_CASH_COUNTER_COMPLETE', 'DLC_HEISTS_GENERAL_FRONTEND_SOUNDS') end
                lib.notify({ title = 'Payroll', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
            end,
        }
    end
    lib.registerContext({ id = 'srp_commerce_roster_' .. biz.id, title = biz.label .. ' — Staff & Payroll', menu = 'srp_commerce_biz_' .. biz.id, options = options })
    lib.showContext('srp_commerce_roster_' .. biz.id)
end

local function openOwnerFinanceMenu(biz)
    local tLabel = biz.treasuryMode == 'society' and 'Renewed-Banking Society' or 'Co-op Treasury'
    local tAvail = biz.treasuryAvailable ~= false
    local options = {
        {
            title = ('Deposit Operating Capital -> %s'):format(tLabel),
            description = 'Inject personal bank funds into your business treasury to fund wholesale or tier upgrades.',
            icon = 'money-bill-transfer',
            iconColor = '#40c057',
            disabled = not tAvail,
            onSelect = function()
                local inp = lib.inputDialog('Deposit Capital — ' .. biz.label, {
                    { type = 'number', label = 'Amount ($ bank)', default = 2500, min = 100, max = SRPCommerceConfig.maxCapitalDeposit or 250000, required = true },
                })
                if not inp then return end
                local r = lib.callback.await('srp_commerce:depositCapital', false, biz.id, inp[1], makeClientTxKey('cap'))
                if r and r.ok then playSfx('LOCAL_PLYR_CASH_COUNTER_COMPLETE', 'DLC_HEISTS_GENERAL_FRONTEND_SOUNDS') end
                lib.notify({ title = 'Owner Finance', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
            end,
        },
        {
            title = ('Withdraw Profit Dividend <- %s'):format(tLabel),
            description = 'Draw business profits to your personal bank (city corporate tax applies).',
            icon = 'hand-holding-dollar',
            iconColor = '#fab005',
            disabled = not tAvail,
            onSelect = function()
                local inp = lib.inputDialog('Withdraw Dividend — ' .. biz.label, {
                    { type = 'number', label = 'Gross Amount ($)', default = 1000, min = 100, max = SRPCommerceConfig.maxDividendWithdraw or 100000, required = true },
                })
                if not inp then return end
                local r = lib.callback.await('srp_commerce:withdrawDividend', false, biz.id, inp[1], makeClientTxKey('div'))
                if r and r.ok then playSfx('LOCAL_PLYR_CASH_COUNTER_COMPLETE', 'DLC_HEISTS_GENERAL_FRONTEND_SOUNDS') end
                lib.notify({ title = 'Owner Finance', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error', duration = 7000 })
            end,
        },
        {
            title = 'Transfer Business Deed to Another Player',
            description = 'Sell or gift ownership to an online citizen (optional bank buyout with deed transfer tax).',
            icon = 'file-signature',
            iconColor = '#fa5252',
            onSelect = function()
                local inp = lib.inputDialog('Transfer Deed — ' .. biz.label, {
                    { type = 'input', label = 'Buyer Citizen ID (online)', placeholder = 'e.g. V1ME879S', min = 3, max = 50, required = true },
                    { type = 'number', label = 'Buyout Price ($ bank, 0 = gift)', default = 0, min = 0, max = SRPCommerceConfig.maxTransferBuyout or 500000, required = true },
                })
                if not inp then return end
                local r = lib.callback.await('srp_commerce:transferBusiness', false, biz.id, inp[1], inp[2], makeClientTxKey('xfer'))
                lib.notify({ title = 'Deed Transfer', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error', duration = 8000 })
            end,
        },
    }
    lib.registerContext({ id = 'srp_commerce_fin_' .. biz.id, title = biz.label .. ' — Owner Finance', menu = 'srp_commerce_biz_' .. biz.id, options = options })
    lib.showContext('srp_commerce_fin_' .. biz.id)
end

local function openBusinessDetail(biz)
    local tLabel = biz.treasuryMode == 'society' and 'Renewed-Banking Society' or 'Co-op Treasury'
    local tAvail = biz.treasuryAvailable ~= false
    local balText = tAvail and ('$%d'):format(tonumber(biz.balance) or 0) or 'UNAVAILABLE (paused)'
    local rep = tonumber(biz.reputation) or 0
    local tierNum = tonumber(biz.tier) or 1
    local tierLabel = biz.tierLabel or 'Startup Co-op'
    local options = {
        {
            title = biz.ownerName and ('Owner: %s | Tier %d (%s) | %s: %s'):format(biz.ownerName, tierNum, tierLabel, tLabel, balText) or ('Unowned — Claim for $%d bank'):format(biz.claimPrice),
            description = ('"%s" | %d rep | Walk-in cap: %d/%d | Role: %s%s'):format(
                biz.tagline or '',
                rep,
                tonumber(biz.shiftSalesToday) or 0,
                tonumber(biz.dailyShiftCap) or 6,
                biz.role or 'customer',
                tAvail and '' or ' | Society banking offline — financial ops paused'
            ),
            icon = 'store',
            readOnly = biz.ownerName ~= nil,
            onSelect = (not biz.ownerName) and function()
                local r = lib.callback.await('srp_commerce:claimBusiness', false, biz.id, makeClientTxKey('claim'))
                lib.notify({ title = biz.label, description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
            end or nil,
        },
        {
            title = 'Set GPS -> Storefront Counter',
            icon = 'location-dot',
            onSelect = function() setGps(biz.coords, biz.label) end,
        },
    }

    if (biz.roleRank or 0) >= 3 and biz.nextTier then
        local nt = biz.nextTier
        options[#options + 1] = {
            title = ('Upgrade to Tier %d: %s ($%d + %dx Expansion Crate)'):format(nt.tier, nt.label, nt.cost, nt.kits),
            description = ('Requires %d rep (have %d) | Unlocks Tier %d products, %d staff & %d daily walk-ins (+%d prep bonus).'):format(
                nt.minRep, rep, nt.tier, nt.maxStaff, nt.dailyShiftCap, nt.prepBonus or 0
            ),
            icon = 'arrow-up-right-dots',
            iconColor = '#fab005',
            disabled = not tAvail,
            onSelect = function()
                local r = lib.callback.await('srp_commerce:upgradeBusiness', false, biz.id, makeClientTxKey('upg'))
                if r and r.ok then playSfx('LOCAL_PLYR_CASH_COUNTER_COMPLETE', 'DLC_HEISTS_GENERAL_FRONTEND_SOUNDS') end
                lib.notify({ title = 'Business Expansion', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error', duration = 8000 })
            end,
        }
    end

    for itemName, recipe in pairs(SRPCommerceConfig.recipes) do
        if recipe.business == biz.id then
            local st = biz.stock[itemName] or { quantity = 0, unitPrice = recipe.defaultPrice }
            local price = (st.unitPrice and st.unitPrice > 0) and st.unitPrice or recipe.defaultPrice
            local reqTier = recipe.minTier or 1
            local tierLocked = tierNum < reqTier
            options[#options + 1] = {
                title = ('Buy %s — $%d (%d ready)'):format(recipe.label, price, st.quantity or 0),
                description = tAvail and nil or 'Paused while society banking is offline.',
                icon = 'bag-shopping',
                disabled = (not tAvail) or (st.quantity or 0) <= 0,
                onSelect = function()
                    local inp = lib.inputDialog('Buy ' .. recipe.label, {
                        { type = 'number', label = 'Quantity', default = 1, min = 1, max = math.min(SRPCommerceConfig.maxPurchaseQty, st.quantity), required = true },
                    })
                    if not inp then return end
                    local r = lib.callback.await('srp_commerce:buyFromStorefront', false, biz.id, itemName, inp[1], makeClientTxKey('buy'))
                    if r and r.ok then playSfx('LOCAL_PLYR_CASH_COUNTER_COMPLETE', 'DLC_HEISTS_GENERAL_FRONTEND_SOUNDS') end
                    lib.notify({ title = biz.label, description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                end,
            }
            if (biz.roleRank or 0) >= 1 then
                options[#options + 1] = {
                    title = ('Prepare %s (+%d/batch)%s'):format(recipe.label, (recipe.outputQty or 1) + (biz.prepBonus or 0), tierLocked and (' [Tier ' .. reqTier .. ']') or ''),
                    description = tierLocked and ('Upgrade business to Tier ' .. reqTier .. ' to unlock on-site batch prep.') or 'Use raw business storage to craft fresh stock (+crafting XP).',
                    icon = 'kitchen-set',
                    disabled = tierLocked,
                    onSelect = function()
                        local inp = lib.inputDialog('Prepare ' .. recipe.label, {
                            { type = 'number', label = 'Batches', default = 1, min = 1, max = SRPCommerceConfig.maxBatchPrep, required = true },
                        })
                        if not inp or busy then return end
                        busy = true
                        local ped = cache and cache.ped or PlayerPedId()
                        TaskStartScenarioInPlace(ped, 'PROP_HUMAN_BBQ', 0, true)
                        local passed = lib.skillCheck({ 'easy', 'medium' }, { 'w', 'a', 's', 'd' })
                        local done = false
                        if passed then
                            done = lib.progressBar({
                                duration = math.min(9000, 2600 + (inp[1] * 800)),
                                label = ('Preparing %dx batch of %s...'):format(inp[1], recipe.label),
                                useWhileDead = false,
                                canCancel = true,
                                disable = { move = true, car = true, combat = true },
                            }) == true
                        else
                            playSfx('CHECKPOINT_MISSED', 'HUD_MINI_GAME_SOUNDSET')
                            lib.notify({ title = 'Storefront Prep', description = 'Missed the station timing — ingredients untouched.', type = 'error' })
                        end
                        ClearPedTasks(ped)
                        busy = false
                        if not done then return end
                        local r = lib.callback.await('srp_commerce:prepareProduct', false, biz.id, itemName, inp[1])
                        if r and r.ok then playSfx('CHECKPOINT_NORMAL', 'HUD_MINI_GAME_SOUNDSET') end
                        lib.notify({ title = 'Storefront Prep', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                    end,
                }
                options[#options + 1] = {
                    title = ('Stock Crafted %s from Pockets'):format(recipe.label),
                    description = 'Place items you crafted via /craft straight onto your storefront shelves (+rep & XP).',
                    icon = 'boxes-packing',
                    iconColor = '#40c057',
                    onSelect = function()
                        local inp = lib.inputDialog('Stock ' .. recipe.label, {
                            { type = 'number', label = 'Quantity from inventory', default = 1, min = 1, max = SRPCommerceConfig.maxDirectStockQty or 20, required = true },
                        })
                        if not inp then return end
                        local r = lib.callback.await('srp_commerce:stockFromInventory', false, biz.id, itemName, inp[1])
                        if r and r.ok then playSfx('CHECKPOINT_NORMAL', 'HUD_MINI_GAME_SOUNDSET') end
                        lib.notify({ title = 'Shelf Stocking', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                    end,
                }
                if (st.quantity or 0) > 0 then
                    options[#options + 1] = {
                        title = ('Run Counter Shift: Serve %s (%d/%d daily cap)'):format(recipe.label, tonumber(biz.shiftSalesToday) or 0, tonumber(biz.dailyShiftCap) or 6),
                        description = 'Sell stocked goods to walk-in customers during quiet hours (credits business treasury).',
                        icon = 'cash-register',
                        iconColor = '#339af0',
                        disabled = (not tAvail) or ((tonumber(biz.shiftSalesToday) or 0) >= (tonumber(biz.dailyShiftCap) or 6)),
                        onSelect = function()
                            local maxQ = math.min(SRPCommerceConfig.shiftMaxQtyPerServe or 3, st.quantity or 1)
                            local inp = lib.inputDialog('Counter Shift — ' .. recipe.label, {
                                { type = 'number', label = 'Walk-in units to serve', default = 1, min = 1, max = maxQ, required = true },
                            })
                            if not inp or busy then return end
                            busy = true
                            local done = lib.progressBar({
                                duration = 3200,
                                label = ('Serving walk-in order (%dx %s)...'):format(inp[1], recipe.label),
                                useWhileDead = false,
                                canCancel = true,
                                disable = { move = true, car = true, combat = true },
                                anim = { dict = 'mp_common', clip = 'givetake1_a' },
                            }) == true
                            busy = false
                            if not done then return end
                            local r = lib.callback.await('srp_commerce:runCounterShift', false, biz.id, itemName, inp[1], makeClientTxKey('shift'))
                            if r and r.ok then playSfx('LOCAL_PLYR_CASH_COUNTER_COMPLETE', 'DLC_HEISTS_GENERAL_FRONTEND_SOUNDS') end
                            lib.notify({ title = 'Counter Shift', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error', duration = 7000 })
                        end,
                    }
                end
            end
            if (biz.roleRank or 0) >= 2 then
                options[#options + 1] = {
                    title = ('Set Price: %s ($%d–$%d)'):format(recipe.label, recipe.minPrice, recipe.maxPrice),
                    icon = 'tags',
                    onSelect = function()
                        local inp = lib.inputDialog('Update Retail Price', {
                            { type = 'number', label = 'Unit Price ($)', default = price, min = recipe.minPrice, max = recipe.maxPrice, required = true },
                        })
                        if not inp then return end
                        local r = lib.callback.await('srp_commerce:setItemPrice', false, biz.id, itemName, inp[1])
                        lib.notify({ title = biz.label, description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                    end,
                }
            end
        end
    end

    if (biz.roleRank or 0) >= 2 then
        options[#options + 1] = {
            title = 'Order Wholesale Freight',
            description = tAvail and ('Debits persisted authoritative %s and posts a haul on /freight.'):format(tLabel) or 'Paused while society banking is offline (no silent fallback).',
            icon = 'truck',
            disabled = not tAvail,
            onSelect = function()
                local opts = {}
                local rawKeys = (biz.relevantRawItems and #biz.relevantRawItems > 0) and biz.relevantRawItems or nil
                if rawKeys then
                    for i = 1, #rawKeys do
                        local k = rawKeys[i]
                        local v = SRPCommerceConfig.rawItems[k]
                        if v then
                            local cur = biz.stock[k] and biz.stock[k].quantity or 0
                            opts[#opts + 1] = { value = k, label = ('%s ($%d wholesale | in store: %d)'):format(v.label, v.wholesalePrice, cur) }
                        end
                    end
                else
                    for k, v in pairs(SRPCommerceConfig.rawItems) do
                        local cur = biz.stock[k] and biz.stock[k].quantity or 0
                        opts[#opts + 1] = { value = k, label = ('%s ($%d wholesale | in store: %d)'):format(v.label, v.wholesalePrice, cur) }
                    end
                end
                local inp = lib.inputDialog('Wholesale Freight Order', {
                    { type = 'select', label = 'Commodity', options = opts, required = true },
                    { type = 'number', label = 'Quantity', default = 6, min = 1, max = SRPCommerceConfig.maxOrderQty, required = true },
                })
                if not inp then return end
                local r = lib.callback.await('srp_commerce:createWholesaleOrder', false, biz.id, inp[1], inp[2], makeClientTxKey('ord'))
                lib.notify({ title = 'Wholesale Order', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
            end,
        }
        options[#options + 1] = {
            title = ('Staff Roster & Payroll (Max %d staff)'):format(tonumber(biz.maxStaff) or 4),
            description = 'Hire, promote, remove staff, and issue wages.',
            icon = 'users-gear',
            arrow = true,
            onSelect = function() openRosterMenu(biz) end,
        }
        if (biz.roleRank or 0) >= 3 then
            options[#options + 1] = {
                title = 'Owner Finance (Capital / Dividend / Deed Transfer)',
                description = 'Deposit operating funds, draw taxed profit dividends, or sell your business deed.',
                icon = 'building-columns',
                arrow = true,
                onSelect = function() openOwnerFinanceMenu(biz) end,
            }
        end
        options[#options + 1] = {
            title = 'Edit Storefront Tagline',
            description = biz.tagline or 'Customize branding displayed to shoppers.',
            icon = 'pen-nib',
            onSelect = function()
                local inp = lib.inputDialog('Business Branding', {
                    { type = 'input', label = 'Tagline (3–90 chars)', default = biz.tagline or '', min = 3, max = 90, required = true },
                })
                if not inp then return end
                local r = lib.callback.await('srp_commerce:setBranding', false, biz.id, inp[1])
                lib.notify({ title = biz.label, description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
            end,
        }
        options[#options + 1] = {
            title = 'View Accounting Mirror (P&L)',
            description = 'Non-spendable ledger summary synced to your single authoritative treasury.',
            icon = 'chart-pie',
            onSelect = function()
                local pl = lib.callback.await('srp_commerce:getProfitLoss', false, biz.id)
                if not pl or not pl.ok then return end
                local plBal = pl.treasuryAvailable == false and 'UNAVAILABLE' or ('$%d'):format(tonumber(pl.authoritativeBalance) or 0)
                lib.notify({
                    title = ('%s — P&L [%s: %s]'):format(biz.label, pl.treasuryMode, plBal),
                    description = ('Rev: $%d | Wholesale/Exp: $%d | Wages: $%d | Net: $%d'):format(pl.revenue, pl.expenses, pl.wages, pl.net),
                    type = 'inform',
                    duration = 9000,
                })
            end,
        }
    end

    lib.registerContext({ id = 'srp_commerce_biz_' .. biz.id, title = biz.label, menu = 'srp_commerce_main', options = options })
    lib.showContext('srp_commerce_biz_' .. biz.id)
end

local function openCommerceMenu(focusBizId)
    local data = lib.callback.await('srp_commerce:getOverview', false)
    if not data or not data.enabled then
        lib.notify({ title = 'Commerce', description = (data and data.message) or 'Supply-chain commerce is currently disabled.', type = 'inform' })
        return
    end
    if focusBizId then
        for i = 1, #(data.businesses or {}) do
            if data.businesses[i].id == focusBizId then
                openBusinessDetail(data.businesses[i])
                return
            end
        end
    end
    local options = {}
    if (tonumber(data.pendingRefundTotal) or 0) > 0 then
        options[#options + 1] = {
            title = ('Claim Queued Refunds / Payouts — $%d'):format(data.pendingRefundTotal),
            description = 'Safely held from interrupted or offline commerce transactions.',
            icon = 'rotate-left',
            iconColor = '#40c057',
            onSelect = function()
                local r = lib.callback.await('srp_commerce:claimPendingRefunds', false)
                lib.notify({ title = 'Commerce Refund', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                openCommerceMenu()
            end,
        }
    end
    options[#options + 1] = {
        title = 'Regional Commodity Distributor (Gatherer Supply)',
        description = 'Deliver crops, fish, game, ore, construction mats, salvage & parts into the wholesale network.',
        icon = 'warehouse',
        arrow = true,
        onSelect = function() openDistributorMenu(data.distributorStock or {}, data.lowPopFallbackEligible == true) end,
    }
    options[#options + 1] = {
        title = 'Open Freight Exchange (/freight)',
        description = 'Haul active wholesale crates between distributor and storefronts.',
        icon = 'truck-fast',
        arrow = true,
        onSelect = function() ExecuteCommand(SRPCommerceConfig.freightCommand) end,
    }
    for i = 1, #(data.businesses or {}) do
        local b = data.businesses[i]
        local shortageText = (#(b.shortages or {}) > 0) and (' | ' .. #b.shortages .. ' low raw item(s)') or ' | Stock healthy'
        options[#options + 1] = {
            title = ('%s [Tier %d]'):format(b.label, tonumber(b.tier) or 1),
            description = (b.ownerName and ('Owner: ' .. b.ownerName) or 'Available to claim') .. shortageText,
            icon = 'store',
            arrow = true,
            onSelect = function() openBusinessDetail(b) end,
        }
    end
    if data.isAdmin then
        options[#options + 1] = {
            title = 'Admin: Run WAL Transaction Recovery',
            description = 'Reconciles unambiguous checkpoints & escalates ambiguous in-flight calls to needs_review.',
            icon = 'shield-halved',
            onSelect = function()
                local r = lib.callback.await('srp_commerce:reconcileJournal', false)
                lib.notify({
                    title = 'WAL Reconciliation',
                    description = r and r.ok and ('Scanned %d (committed=%d comp=%d queued=%d deferred=%d review=%d)'):format(r.scanned, r.committed, r.compensated, r.refundsQueued, r.deferred or 0, r.needsReview) or ((r and r.message) or 'Failed.'),
                    type = 'inform',
                    duration = 8000,
                })
            end,
        }
    end
    lib.registerContext({ id = 'srp_commerce_main', title = 'City Supply Chain & Businesses', options = options })
    lib.showContext('srp_commerce_main')
end

local function openFreightMenu()
    local data = lib.callback.await('srp_commerce:getFreightBoard', false)
    if not data or not data.enabled then
        lib.notify({ title = 'Freight Exchange', description = (data and data.message) or 'Freight exchange is currently disabled.', type = 'inform' })
        return
    end
    local d = data.driver or { runs = 0, reputation = 0, tierLabel = 'Independent Hauler', tierMult = 1.0 }
    local options = {
        {
            title = ('Tier: %s (%.2fx) | Runs: %d'):format(d.tierLabel, d.tierMult, d.runs),
            description = ('Rep: %d | Cert: %s | Convoy: %s'):format(
                d.reputation,
                data.certified and 'Verified (+15%)' or 'None (/certs)',
                data.inConvoy and 'Active (/crew 1.25x)' or 'Solo'
            ),
            icon = 'id-card',
            readOnly = true,
        },
        {
            title = 'Set GPS -> Port Freight Exchange',
            icon = 'location-dot',
            onSelect = function() setGps(SRPCommerceConfig.freightDepot.coords, SRPCommerceConfig.freightDepot.label) end,
        },
    }
    local contracts = data.contracts or {}
    if #contracts == 0 then
        options[#options + 1] = { title = 'No open freight contracts', description = 'Businesses post wholesale delivery orders via /commerce.', icon = 'box-open', readOnly = true }
    else
        for i = 1, #contracts do
            local c = contracts[i]
            local mine = c.status == 'accepted' and c.driverCid == data.viewerCid
            options[#options + 1] = {
                title = ('#%d: %dx %s -> %s ($%d)'):format(c.id, c.quantity, c.itemLabel, c.businessLabel, c.deliveryFee),
                description = mine and 'ACTIVE — drive to storefront & unload crate manifest.' or (c.status == 'open' and (c.requiresCert and 'Open | Requires Commercial Freight cert' or 'Open — load crate at Depot or Distributor') or ('Assigned to ' .. tostring(c.driverName or 'driver'))),
                icon = mine and 'truck-arrow-right' or 'box',
                iconColor = mine and '#fab005' or nil,
                disabled = c.status == 'accepted' and not mine,
                arrow = mine,
                onSelect = function()
                    if c.status == 'open' then
                        if not runCrateAction(('Loading freight #%d (%dx %s)...'):format(c.id, c.quantity, c.itemLabel), 3000) then return end
                        local r = lib.callback.await('srp_commerce:acceptContract', false, c.id)
                        lib.notify({ title = 'Freight', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                        if r and r.ok and r.destCoords then
                            playSfx('CHECKPOINT_NORMAL', 'HUD_MINI_GAME_SOUNDSET')
                            setFreightRoute(r.destCoords, c.businessLabel)
                        end
                    elseif mine then
                        lib.registerContext({
                            id = 'srp_freight_act_' .. c.id,
                            title = ('Freight #%d — %s'):format(c.id, c.businessLabel),
                            menu = 'srp_commerce_freight',
                            options = {
                                {
                                    title = 'Unload & Sign Off Delivery Here',
                                    icon = 'box-check',
                                    onSelect = function()
                                        if not runCrateAction(('Unloading freight #%d...'):format(c.id), 3200) then return end
                                        local r = lib.callback.await('srp_commerce:completeContract', false, c.id)
                                        lib.notify({ title = 'Freight', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error', duration = 8000 })
                                        if r and r.ok then
                                            playSfx('LOCAL_PLYR_CASH_COUNTER_COMPLETE', 'DLC_HEISTS_GENERAL_FRONTEND_SOUNDS')
                                            setFreightRoute(nil)
                                        elseif c.destCoords then
                                            setFreightRoute(c.destCoords, c.businessLabel)
                                        end
                                    end,
                                },
                                {
                                    title = 'Refresh GPS Route to Storefront',
                                    icon = 'location-dot',
                                    onSelect = function() setFreightRoute(c.destCoords, c.businessLabel) end,
                                },
                                {
                                    title = 'Release Contract Back to Board',
                                    icon = 'xmark',
                                    iconColor = '#fa5252',
                                    onSelect = function()
                                        local r = lib.callback.await('srp_commerce:cancelContract', false, c.id)
                                        setFreightRoute(nil)
                                        lib.notify({ title = 'Freight', description = (r and r.message) or 'Released.', type = 'inform' })
                                    end,
                                },
                            },
                        })
                        lib.showContext('srp_freight_act_' .. c.id)
                    end
                end,
            }
        end
    end
    lib.registerContext({ id = 'srp_commerce_freight', title = 'Supply-Chain Freight Exchange', options = options })
    lib.showContext('srp_commerce_freight')
end

local function cleanupStreamGroup(key)
    local group = spawnedEntities[key]
    if not group then return end
    if group.ped and DoesEntityExist(group.ped) then
        pcall(function() exports.ox_target:removeLocalEntity(group.ped) end)
        DeleteEntity(group.ped)
    end
    if group.prop and DoesEntityExist(group.prop) then
        DeleteEntity(group.prop)
    end
    spawnedEntities[key] = nil
end

local activeHubPrompt = nil

local function hideHubPrompt(key)
    if key == nil or activeHubPrompt == key then
        if activeHubPrompt ~= nil then
            lib.hideTextUI()
            activeHubPrompt = nil
        end
    end
end

local function registerAmbientHub(key, coords, heading, pedModel, scenario, propModel, blipCfg, label, targetOptions, onPrimary)
    local b = AddBlipForCoord(coords.x, coords.y, coords.z)
    SetBlipSprite(b, blipCfg.sprite)
    SetBlipColour(b, blipCfg.color)
    SetBlipScale(b, blipCfg.scale or 0.70)
    SetBlipAsShortRange(b, true)
    BeginTextCommandSetBlipName('STRING')
    AddTextComponentSubstringPlayerName(label)
    EndTextCommandSetBlipName(b)
    createdBlips[#createdBlips + 1] = b

    local pt = lib.points.new({
        coords = vec3(coords.x, coords.y, coords.z),
        distance = 65.0,
        onEnter = function()
            if spawnedEntities[key] then return end
            local group = {}
            local phash = joaat(pedModel or 'a_m_m_business_01')
            if lib.requestModel(phash, 5000) then
                local ped = CreatePed(4, phash, coords.x, coords.y, coords.z - 1.0, heading or 0.0, false, true)
                SetEntityAsMissionEntity(ped, true, false)
                FreezeEntityPosition(ped, true)
                SetEntityInvincible(ped, true)
                SetBlockingOfNonTemporaryEvents(ped, true)
                if scenario then TaskStartScenarioInPlace(ped, scenario, 0, true) end
                SetModelAsNoLongerNeeded(phash)
                exports.ox_target:addLocalEntity(ped, targetOptions)
                group.ped = ped
            end
            if propModel then
                local ohash = joaat(propModel)
                if lib.requestModel(ohash, 3000) then
                    local rad = math.rad((heading or 0.0) + 90.0)
                    local obj = CreateObject(ohash, coords.x + math.cos(rad) * 1.9, coords.y + math.sin(rad) * 1.9, coords.z - 1.0, false, false, false)
                    FreezeEntityPosition(obj, true)
                    SetModelAsNoLongerNeeded(ohash)
                    group.prop = obj
                end
            end
            spawnedEntities[key] = group
        end,
        nearby = function(self)
            if self.currentDistance > 12.0 then
                hideHubPrompt(key)
                return
            end
            DrawMarker(2, coords.x, coords.y, coords.z + 0.15, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.25, 0.25, 0.2, 64, 192, 87, 200, false, true, 2, false, nil, nil, false)
            if self.currentDistance <= 2.6 and not busy and not IsNuiFocused() and not IsPauseMenuActive() and not IsPedInAnyVehicle(PlayerPedId(), false) then
                if activeHubPrompt ~= key then
                    activeHubPrompt = key
                    lib.showTextUI(('[E] - %s'):format(label), { icon = 'store' })
                end
                if onPrimary and IsControlJustReleased(0, 38) then
                    hideHubPrompt(key)
                    onPrimary()
                end
            else
                hideHubPrompt(key)
            end
        end,
        onExit = function()
            hideHubPrompt(key)
            cleanupStreamGroup(key)
        end,
    })
    streamPoints[#streamPoints + 1] = pt
end

CreateThread(function()
    if not isFlagOn() then return end
    local d = SRPCommerceConfig.distributor
    registerAmbientHub('dist', d.coords, d.heading, d.pedModel, d.scenario, d.propModel, d.blip, d.label, {
        { name = 'srp_comm_dist_open', icon = 'fa-solid fa-wheat-awn', label = 'Deliver Farm Crops / Wholesale Pool', onSelect = function() openCommerceMenu() end },
        { name = 'srp_comm_dist_freight', icon = 'fa-solid fa-truck-fast', label = 'Pick Up Freight Contract', onSelect = openFreightMenu },
    }, function() openCommerceMenu() end)
    local f = SRPCommerceConfig.freightDepot
    registerAmbientHub('depot', f.coords, f.heading, f.pedModel, f.scenario, f.propModel, f.blip, f.label, {
        { name = 'srp_comm_depot_open', icon = 'fa-solid fa-truck', label = 'Open Freight Dispatch Board', onSelect = openFreightMenu },
    }, openFreightMenu)
    for bizId, def in pairs(SRPCommerceConfig.businesses) do
        registerAmbientHub('biz_' .. bizId, def.coords, def.heading, def.pedModel, def.scenario, nil, def.blip, def.label, {
            { name = 'srp_comm_' .. bizId .. '_open', icon = 'fa-solid fa-store', label = 'Interact: ' .. def.label, onSelect = function() openCommerceMenu(bizId) end },
            { name = 'srp_comm_' .. bizId .. '_drop', icon = 'fa-solid fa-box', label = 'Sign Off Freight Delivery', onSelect = openFreightMenu },
        }, function() openCommerceMenu(bizId) end)
    end
end)

RegisterCommand(SRPCommerceConfig.command, function() openCommerceMenu() end, false)
RegisterCommand('biz', function() openCommerceMenu() end, false)
RegisterCommand('business', function() openCommerceMenu() end, false)
RegisterCommand(SRPCommerceConfig.freightCommand, openFreightMenu, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPCommerceConfig.command, 'Open City Supply Chain & player-owned co-op businesses')
TriggerEvent('chat:addSuggestion', '/biz', 'Browse, claim & manage player-owned businesses')
TriggerEvent('chat:addSuggestion', '/business', 'Browse, claim & manage player-owned businesses')
TriggerEvent('chat:addSuggestion', '/' .. SRPCommerceConfig.freightCommand, 'Open supply-chain freight delivery exchange')

RegisterNetEvent('QBCore:Client:OnPlayerUnload', function() hideHubPrompt(nil); setFreightRoute(nil) end)
AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    hideHubPrompt(nil)
    setFreightRoute(nil)
    for key in pairs(spawnedEntities) do cleanupStreamGroup(key) end
    for i = 1, #streamPoints do pcall(function() streamPoints[i]:remove() end) end
    for i = 1, #createdBlips do if DoesBlipExist(createdBlips[i]) then RemoveBlip(createdBlips[i]) end end
end)
