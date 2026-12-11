-- SPDX-License-Identifier: GPL-3.0-or-later
-- Event- and target-driven client UI for srp_commerce (0.00 ms idle — zero tick loops).

local createdBlips = {}
local createdZones = {}

local function isFlagOn()
    local ok, val = pcall(function()
        return exports.srp_config and exports.srp_config:GetFeatureFlag(SRPCommerceConfig.featureFlag or 'commerceSupplyChainEnabled')
    end)
    return ok and val == true
end

local function setGps(coords, label)
    if not coords then return end
    SetNewWaypoint(coords.x + 0.0, coords.y + 0.0)
    lib.notify({ title = 'GPS Set', description = label or 'Waypoint', type = 'inform' })
end

local function openDistributorMenu(distStock, lowPopOk)
    local options = {
        {
            title = 'Set GPS -> Regional Distributor',
            description = SRPCommerceConfig.distributor.label,
            icon = 'location-dot',
            onSelect = function() setGps(SRPCommerceConfig.distributor.coords, SRPCommerceConfig.distributor.label) end,
        },
    }
    for itemName, info in pairs(SRPCommerceConfig.rawItems) do
        local qty = distStock[itemName] and distStock[itemName].quantity or 0
        options[#options + 1] = {
            title = ('Supply %s (In Pool: %d) — $%d ea'):format(info.label, qty, info.farmBuyPrice),
            description = 'Deliver crops from your inventory into the city wholesale distributor.',
            icon = 'wheat-awn',
            onSelect = function()
                local inp = lib.inputDialog('Supply ' .. info.label, {
                    { type = 'number', label = 'Quantity', default = 5, min = 1, max = SRPCommerceConfig.maxOrderQty, required = true },
                })
                if not inp then return end
                local r = lib.callback.await('srp_commerce:supplyDistributor', false, itemName, inp[1])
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
    lib.registerContext({ id = 'srp_commerce_dist', title = 'Regional Food Distributor', menu = 'srp_commerce_main', options = options })
    lib.showContext('srp_commerce_dist')
end

local function openBusinessDetail(biz)
    local options = {
        {
            title = biz.ownerName and ('Owner: %s | Balance: $%d'):format(biz.ownerName, biz.balance) or ('Unowned — Claim for $%d bank'):format(biz.claimPrice),
            description = biz.role and ('Your role: ' .. biz.role) or 'Customer view',
            icon = 'store',
            readOnly = biz.ownerName ~= nil,
            onSelect = (not biz.ownerName) and function()
                local r = lib.callback.await('srp_commerce:claimBusiness', false, biz.id)
                lib.notify({ title = biz.label, description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
            end or nil,
        },
        {
            title = 'Set GPS -> Storefront',
            icon = 'location-dot',
            onSelect = function() setGps(biz.coords, biz.label) end,
        },
    }

    for itemName, recipe in pairs(SRPCommerceConfig.recipes) do
        if recipe.business == biz.id then
            local st = biz.stock[itemName] or { quantity = 0, unitPrice = recipe.defaultPrice }
            local price = (st.unitPrice and st.unitPrice > 0) and st.unitPrice or recipe.defaultPrice
            options[#options + 1] = {
                title = ('Buy %s — $%d (%d in stock)'):format(recipe.label, price, st.quantity or 0),
                icon = 'bag-shopping',
                disabled = (st.quantity or 0) <= 0,
                onSelect = function()
                    local inp = lib.inputDialog('Buy ' .. recipe.label, {
                        { type = 'number', label = 'Quantity', default = 1, min = 1, max = math.min(SRPCommerceConfig.maxPurchaseQty, st.quantity), required = true },
                    })
                    if not inp then return end
                    local r = lib.callback.await('srp_commerce:buyFromStorefront', false, biz.id, itemName, inp[1])
                    lib.notify({ title = biz.label, description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                end,
            }
            if (biz.roleRank or 0) >= 1 then
                options[#options + 1] = {
                    title = ('Prepare %s (+%d/batch)'):format(recipe.label, recipe.outputQty),
                    icon = 'kitchen-set',
                    onSelect = function()
                        local inp = lib.inputDialog('Prepare ' .. recipe.label, {
                            { type = 'number', label = 'Batches', default = 1, min = 1, max = SRPCommerceConfig.maxBatchPrep, required = true },
                        })
                        if not inp then return end
                        local r = lib.callback.await('srp_commerce:prepareProduct', false, biz.id, itemName, inp[1])
                        lib.notify({ title = 'Kitchen Prep', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                    end,
                }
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
            description = 'Buy raw crops from distributor and post a driver contract on /freight.',
            icon = 'truck',
            onSelect = function()
                local opts = {}
                for k, v in pairs(SRPCommerceConfig.rawItems) do
                    opts[#opts + 1] = { value = k, label = ('%s ($%d wholesale)'):format(v.label, v.wholesalePrice) }
                end
                local inp = lib.inputDialog('Wholesale Freight Order', {
                    { type = 'select', label = 'Commodity', options = opts, required = true },
                    { type = 'number', label = 'Quantity', default = 6, min = 1, max = SRPCommerceConfig.maxOrderQty, required = true },
                })
                if not inp then return end
                local r = lib.callback.await('srp_commerce:createWholesaleOrder', false, biz.id, inp[1], inp[2])
                lib.notify({ title = 'Wholesale Order', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
            end,
        }
        options[#options + 1] = {
            title = 'View Profit & Loss Summary',
            icon = 'chart-pie',
            onSelect = function()
                local pl = lib.callback.await('srp_commerce:getProfitLoss', false, biz.id)
                if not pl or not pl.ok then return end
                lib.notify({
                    title = biz.label .. ' — P&L (last 25)',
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

local function openCommerceMenu()
    local data = lib.callback.await('srp_commerce:getOverview', false)
    if not data or not data.enabled then
        lib.notify({ title = 'Commerce', description = (data and data.message) or 'Supply-chain commerce is currently disabled.', type = 'inform' })
        return
    end
    local options = {
        {
            title = 'Regional Food Distributor (Farmer Supply)',
            description = 'Deliver harvested wheat, tomatoes, or corn into the wholesale network.',
            icon = 'warehouse',
            arrow = true,
            onSelect = function() openDistributorMenu(data.distributorStock or {}, data.lowPopFallbackEligible == true) end,
        },
        {
            title = 'Open Freight Exchange (/freight)',
            description = 'Haul active wholesale contracts between distributor and storefronts.',
            icon = 'truck-fast',
            arrow = true,
            onSelect = function() ExecuteCommand(SRPCommerceConfig.freightCommand) end,
        },
    }
    for i = 1, #(data.businesses or {}) do
        local b = data.businesses[i]
        local shortageText = (#(b.shortages or {}) > 0) and (' | ' .. #b.shortages .. ' low raw item(s)') or ' | Stock healthy'
        options[#options + 1] = {
            title = b.label,
            description = (b.ownerName and ('Owner: ' .. b.ownerName) or 'Available to claim') .. shortageText,
            icon = 'store',
            arrow = true,
            onSelect = function() openBusinessDetail(b) end,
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
            description = ('Reputation: %d | Commercial Freight Cert: %s'):format(d.reputation, data.certified and 'Verified (+15%)' or 'Not held (/certs)'),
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
                description = mine and 'ACTIVE (yours) — drive to storefront & click to complete.' or (c.status == 'open' and (c.requiresCert and 'Open | Requires Commercial Freight cert' or 'Open — pick up at Depot or Distributor') or ('Assigned to ' .. tostring(c.driverName or 'driver'))),
                icon = mine and 'truck-arrow-right' or 'box',
                disabled = c.status == 'accepted' and not mine,
                onSelect = function()
                    if c.status == 'open' then
                        local r = lib.callback.await('srp_commerce:acceptContract', false, c.id)
                        lib.notify({ title = 'Freight', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                        if r and r.ok and r.destCoords then setGps(r.destCoords, c.businessLabel) end
                    elseif mine then
                        local r = lib.callback.await('srp_commerce:completeContract', false, c.id)
                        lib.notify({ title = 'Freight', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                        if r and not r.ok and c.destCoords then setGps(c.destCoords, c.businessLabel) end
                    end
                    openFreightMenu()
                end,
            }
        end
    end
    lib.registerContext({ id = 'srp_commerce_freight', title = 'Supply-Chain Freight Exchange', options = options })
    lib.showContext('srp_commerce_freight')
end

CreateThread(function()
    if not isFlagOn() then return end
    local function addPoint(id, coords, blipCfg, label, icon, cb)
        local b = AddBlipForCoord(coords.x, coords.y, coords.z)
        SetBlipSprite(b, blipCfg.sprite)
        SetBlipColour(b, blipCfg.color)
        SetBlipScale(b, blipCfg.scale or 0.70)
        SetBlipAsShortRange(b, true)
        BeginTextCommandSetBlipName('STRING')
        AddTextComponentSubstringPlayerName(label)
        EndTextCommandSetBlipName(b)
        createdBlips[#createdBlips + 1] = b
        local zid = exports.ox_target:addSphereZone({
            coords = coords,
            radius = 2.6,
            options = { { name = id, icon = icon, label = label, onSelect = cb } },
        })
        if zid then createdZones[#createdZones + 1] = zid end
    end
    addPoint('srp_comm_dist', SRPCommerceConfig.distributor.coords, SRPCommerceConfig.distributor.blip, SRPCommerceConfig.distributor.label, 'fa-solid fa-warehouse', openCommerceMenu)
    addPoint('srp_comm_depot', SRPCommerceConfig.freightDepot.coords, SRPCommerceConfig.freightDepot.blip, SRPCommerceConfig.freightDepot.label, 'fa-solid fa-truck', openFreightMenu)
    for bizId, def in pairs(SRPCommerceConfig.businesses) do
        addPoint('srp_comm_' .. bizId, def.coords, def.blip, def.label, 'fa-solid fa-store', openCommerceMenu)
    end
end)

RegisterCommand(SRPCommerceConfig.command, openCommerceMenu, false)
RegisterCommand(SRPCommerceConfig.freightCommand, openFreightMenu, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPCommerceConfig.command, 'Open City Supply Chain & player-owned co-op businesses')
TriggerEvent('chat:addSuggestion', '/' .. SRPCommerceConfig.freightCommand, 'Open supply-chain freight delivery exchange')

AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    for i = 1, #createdZones do pcall(function() exports.ox_target:removeZone(createdZones[i]) end) end
    for i = 1, #createdBlips do if DoesBlipExist(createdBlips[i]) then RemoveBlip(createdBlips[i]) end end
end)
