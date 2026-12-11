local config = require 'config.client'
local sharedConfig = require 'config.shared'
local currentDealer = nil
local dealerIsHome = false
local waitingDelivery = nil
local activeDelivery = nil
local deliveryTimeout = 0
local waitingKeyPress = false
local dealerCombo = false
local drugDeliveryZone
local dealerPoints, dealerPeds, dealerBlips = {}, {}, {}
local requestDelivery

---@diagnostic disable-next-line: param-type-mismatch
AddStateBagChangeHandler('isLoggedIn', nil, function(_, _, value)
    if value then
        sharedConfig.dealers = lib.callback.await('qb-drugs:server:RequestConfig', false)
        InitZones()
    else
        if not config.useTarget and dealerCombo then dealerCombo:destroy() end
    end
end)

local function getClosestDealer()
    local pCoords = GetEntityCoords(cache.ped)
    currentDealer = nil
    for k, v in pairs(sharedConfig.dealers) do
        local dealerCoords = vector3(v.coords.x, v.coords.y, v.coords.z)
        if #(pCoords - dealerCoords) < 2 then
            currentDealer = k
            break
        end
    end
end

local function openDealerShop(dealerKey)
    local name = dealerKey or currentDealer
    if not name then
        getClosestDealer()
        name = currentDealer
    end
    local dealer = name and sharedConfig.dealers[name]
    if not dealer then return end

    local rep = tonumber(QBX.PlayerData and QBX.PlayerData.metadata and QBX.PlayerData.metadata.dealerrep) or 0
    local options = {}
    for slot, p in pairs(dealer.products or {}) do
        if rep >= (p.minrep or 0) then
            local itemDef = exports.ox_inventory:Items(p.name)
            local label = (itemDef and itemDef.label) or p.name
            options[#options + 1] = {
                slot = slot,
                title = ('%s — $%d cash'):format(label, p.price),
                description = ('Stock: %d | Min Rep: %d'):format(p.amount or 0, p.minrep or 0),
                icon = 'cannabis',
                disabled = (p.amount or 0) <= 0,
                onSelect = function()
                    local inp = lib.inputDialog('Buy ' .. label, {
                        { type = 'number', label = 'Quantity (cash)', default = 5, min = 1, max = math.min(50, p.amount or 1), required = true },
                    })
                    if not inp then return end
                    local res = lib.callback.await('qb-drugs:server:buyDealerItem', false, name, slot, inp[1])
                    exports.qbx_core:Notify((res and res.message) or 'Done.', (res and res.ok) and 'success' or 'error')
                end,
            }
        end
    end
    table.sort(options, function(a, b) return a.slot < b.slot end)
    lib.registerContext({ id = 'qbx_drugs_dealer_shop', title = 'Plug: ' .. dealer.name, options = options })
    lib.showContext('qbx_drugs_dealer_shop')
end

local function openDealerMenu(dealerKey)
    currentDealer = dealerKey
    local dealer = sharedConfig.dealers[dealerKey]
    if not dealer then return end
    lib.registerContext({
        id = 'qbx_drugs_dealer_menu',
        title = dealer.name,
        options = {
            {
                title = 'Buy Supplies / Product (Cash)',
                description = 'Seeds, bags, papers, nutrition, starter product & bricks.',
                icon = 'bag-shopping',
                onSelect = function() openDealerShop(dealerKey) end,
            },
            {
                title = 'Request Bulk Delivery Drop',
                description = 'Run a drop-off mission to build dealer reputation.',
                icon = 'truck-fast',
                onSelect = function()
                    currentDealer = dealerKey
                    requestDelivery()
                end,
            },
        },
    })
    lib.showContext('qbx_drugs_dealer_menu')
end

local function knockDoorAnim(home)
    local knockAnimLib = 'timetable@jimmy@doorknock@'
    local knockAnim = 'knockdoor_idle'

    if home then
        TriggerServerEvent('InteractSound_SV:PlayOnSource', 'knock_door', 0.2)
        Wait(100)
        lib.playAnim(cache.ped, knockAnimLib, knockAnim, 3.0, 3.0, -1, 1, 0, false, false, false )
        Wait(3500)
        lib.playAnim(cache.ped, knockAnimLib, 'exit', 3.0, 3.0, -1, 1, 0, false, false, false)
        Wait(1000)
        dealerIsHome = true
        TriggerEvent('chat:addMessage', {
            color = { 255, 0, 0 },
            multiline = true,
            args = {
                locale('info.dealer_name', sharedConfig.dealers[currentDealer].name),
                locale('info.fred_knock_message', QBX.PlayerData.charinfo.firstname)
            }
        })
        lib.showTextUI(locale('info.other_dealers_button'), { position = 'left-center' })
        AwaitingInput()
    else
        TriggerServerEvent('InteractSound_SV:PlayOnSource', 'knock_door', 0.2)
        Wait(100)
        lib.playAnim(cache.ped, knockAnimLib, knockAnim, 3.0, 3.0, -1, 1, 0, false, false, false )
        Wait(3500)
        lib.playAnim(cache.ped, knockAnimLib, 'exit', 3.0, 3.0, -1, 1, 0, false, false, false)
        Wait(1000)
        exports.qbx_core:Notify(locale('info.no_one_home'), 'error')
    end
end

local function knockDealerDoor()
    getClosestDealer()
    local hours = GetClockHours()
    local min = sharedConfig.dealers[currentDealer].time.min
    local max = sharedConfig.dealers[currentDealer].time.max
    if max < min then
        if hours <= max then
            knockDoorAnim(true)
        elseif hours >= min then
            knockDoorAnim(true)
        else
            knockDoorAnim(false)
        end
    else
        if hours >= min and hours <= max then
            knockDoorAnim(true)
        else
            knockDoorAnim(false)
        end
    end
end

requestDelivery = function()
    if not waitingDelivery then
        getClosestDealer()
        if not currentDealer then return end

        waitingDelivery = lib.callback.await('qb-drugs:server:requestDelivery', false, currentDealer)
        if not waitingDelivery then
            return exports.qbx_core:Notify(locale('error.pending_delivery'), 'error')
        end

        exports.qbx_core:Notify(locale('info.sending_delivery_email'), 'success')
        SetTimeout(2000, function()
            TriggerServerEvent('qb-phone:server:sendNewMail', {
                sender = sharedConfig.dealers[currentDealer].name,
                subject = 'Delivery Location',
                message = locale('info.delivery_info_email', waitingDelivery.amount, exports.ox_inventory:Items()[waitingDelivery.itemData.item].label),
                button = {
                    enabled = true,
                    buttonEvent = 'qb-drugs:client:setLocation',
                    buttonData = waitingDelivery
                }
            })
        end)
    else
        exports.qbx_core:Notify(locale('error.pending_delivery'), 'error')
    end
end

local function deliveryTimer()
    CreateThread(function()
        while deliveryTimeout - 1 > 0 do
            deliveryTimeout -= 1
            Wait(1000)
        end
        deliveryTimeout = 0
    end)
end

local function deliverStuff()
    if deliveryTimeout > 0 then
        Wait(500)
        TriggerEvent('animations:client:EmoteCommandStart', {'bumbin'})
        TriggerServerEvent('qb-drugs:server:randomPoliceAlert')
        if lib.progressCircle({
            label = locale('info.delivering_products'),
            duration = 3500,
            position = 'bottom',
            useWhileDead = false,
            canCancel = true,
            disable = { car = true, move = true, combat = true }
        }) then
            TriggerServerEvent('qb-drugs:server:successDelivery')
            activeDelivery = nil
            if config.useTarget then
                exports.ox_target:removeZone('drugDeliveryZone')
            else
                drugDeliveryZone:destroy()
            end
        else
            ClearPedTasks(cache.ped)
        end
    else
        TriggerServerEvent('qb-drugs:server:successDelivery')
    end
    deliveryTimeout = 0
end

local function setMapBlip(x, y)
    SetNewWaypoint(x, y)
    exports.qbx_core:Notify(locale('success.route_has_been_set'), 'success');
end

-- PolyZone specific functions

function AwaitingInput()
    CreateThread(function()
        waitingKeyPress = true
        while waitingKeyPress do
            if not dealerIsHome then
                if IsControlPressed(0, 38) then
                    knockDealerDoor()
                end
            elseif dealerIsHome then
                if IsControlJustPressed(0, 38) then
                    openDealerShop()
                    waitingKeyPress = false
                end
                if IsControlJustPressed(0, 47) then
                    if waitingDelivery then
                        waitingKeyPress = false
                    end
                    requestDelivery()
                    dealerIsHome = false
                    waitingKeyPress = false
                end
            end
            Wait(0)
        end
    end)
end

function InitZones()
    if config.useTarget then
        for k, v in pairs(sharedConfig.dealers) do
            ---@todo Move to ox_target

            exports['qb-target']:AddBoxZone('dealer_'..k, vector3(v.coords.x, v.coords.y, v.coords.z), 1.5, 1.5, {
                name = 'dealer_'..k,
                heading = v.heading,
                minZ = v.coords.z - 1,
                maxZ = v.coords.z + 1,
                debugPoly = false,
            }, {
                options = {
                    {
                        icon = 'fas fa-user-secret',
                        label = locale('info.target_request'),
                        action = function()
                            requestDelivery()
                        end,
                        canInteract = function()
                            getClosestDealer()
                            local hours = GetClockHours()
                            local min = sharedConfig.dealers[currentDealer].time.min
                            local max = sharedConfig.dealers[currentDealer].time.max
                            if max < min then
                                if hours <= max then
                                    if not waitingDelivery then
                                        return true
                                    end
                                elseif hours >= min then
                                    if not waitingDelivery then
                                        return true
                                    end
                                end
                            else
                                if hours >= min and hours <= max then
                                    if not waitingDelivery then
                                        return true
                                    end
                                end
                            end
                        end
                    },
                    {
                        icon = 'fas fa-user-secret',
                        label = locale('info.target_openshop'),
                        action = function()
                            openDealerShop()
                        end,
                        canInteract = function()
                            getClosestDealer()
                            local hours = GetClockHours()
                            local min = sharedConfig.dealers[currentDealer].time.min
                            local max = sharedConfig.dealers[currentDealer].time.max
                            if max < min then
                                if hours <= max then
                                    return true
                                elseif hours >= min then
                                    return true
                                end
                            else
                                if hours >= min and hours <= max then
                                    return true
                                end
                            end
                        end
                    }
                },
                distance = 1.5
            })
        end
    else
        if dealerPoints then
            for i = 1, #dealerPoints do pcall(function() dealerPoints[i]:remove() end) end
        end
        if dealerPeds then
            for _, ped in pairs(dealerPeds) do
                if DoesEntityExist(ped) then DeleteEntity(ped) end
            end
        end
        if dealerBlips then
            for i = 1, #dealerBlips do
                if DoesBlipExist(dealerBlips[i]) then RemoveBlip(dealerBlips[i]) end
            end
        end
        dealerPoints, dealerPeds, dealerBlips = {}, {}, {}

        for k, v in pairs(sharedConfig.dealers or {}) do
            local dCoords = vec3(v.coords.x, v.coords.y, v.coords.z)
            local blip = AddBlipForCoord(dCoords.x, dCoords.y, dCoords.z)
            SetBlipSprite(blip, 140)
            SetBlipColour(blip, 2)
            SetBlipScale(blip, 0.72)
            SetBlipAsShortRange(blip, true)
            BeginTextCommandSetBlipName('STRING')
            AddTextComponentString('Street Plug: ' .. tostring(v.name or k))
            EndTextCommandSetBlipName(blip)
            dealerBlips[#dealerBlips + 1] = blip

            local shown = false
            dealerPoints[#dealerPoints + 1] = lib.points.new({
                coords = dCoords,
                distance = 55.0,
                onEnter = function()
                    if dealerPeds[k] and DoesEntityExist(dealerPeds[k]) then return end
                    local model = joaat('s_m_y_dealer_01')
                    if not lib.requestModel(model, 5000) then return end
                    local ped = CreatePed(4, model, dCoords.x, dCoords.y, dCoords.z - 1.0, 0.0, false, true)
                    SetModelAsNoLongerNeeded(model)
                    FreezeEntityPosition(ped, true)
                    SetEntityInvincible(ped, true)
                    SetBlockingOfNonTemporaryEvents(ped, true)
                    TaskStartScenarioInPlace(ped, 'WORLD_HUMAN_SMOKING', 0, true)
                    dealerPeds[k] = ped
                end,
                nearby = function(self)
                    if self.currentDistance > 12.0 then
                        if shown then lib.hideTextUI(); shown = false end
                        return
                    end
                    DrawMarker(2, dCoords.x, dCoords.y, dCoords.z + 0.15, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.22, 0.22, 0.18, 64, 192, 87, 200, false, true, 2, false, nil, nil, false)
                    if self.currentDistance <= 2.6 and not IsNuiFocused() and not IsPauseMenuActive() and not IsPedInAnyVehicle(cache.ped, false) then
                        if not shown then
                            lib.showTextUI(('[E] - Speak to %s'):format(v.name or k), { icon = 'cannabis' })
                            shown = true
                        end
                        if IsControlJustReleased(0, 38) then
                            lib.hideTextUI()
                            shown = false
                            openDealerMenu(k)
                        end
                    elseif shown then
                        lib.hideTextUI()
                        shown = false
                    end
                end,
                onExit = function()
                    if shown then lib.hideTextUI(); shown = false end
                    if dealerPeds[k] and DoesEntityExist(dealerPeds[k]) then
                        DeleteEntity(dealerPeds[k])
                    end
                    dealerPeds[k] = nil
                end,
            })
        end
        return
    end
end

CreateThread(function()
    Wait(800)
    if LocalPlayer.state.isLoggedIn then
        sharedConfig.dealers = lib.callback.await('qb-drugs:server:RequestConfig', false) or {}
        InitZones()
    end
end)

AddEventHandler('onResourceStop', function(res)
    if res ~= cache.resource then return end
    if dealerPoints then
        for i = 1, #dealerPoints do pcall(function() dealerPoints[i]:remove() end) end
    end
    if dealerPeds then
        for _, ped in pairs(dealerPeds) do
            if DoesEntityExist(ped) then DeleteEntity(ped) end
        end
    end
    if dealerBlips then
        for i = 1, #dealerBlips do
            if DoesBlipExist(dealerBlips[i]) then RemoveBlip(dealerBlips[i]) end
        end
    end
end)

-- Events

RegisterNetEvent('qb-drugs:client:RefreshDealers', function(DealerData)
    if not config.useTarget and dealerCombo then dealerCombo:destroy() end
    sharedConfig.dealers = DealerData
    Wait(1000)
    InitZones()
end)

RegisterNetEvent('qb-drugs:client:updateDealerItems', function(itemData, amount)
    TriggerServerEvent('qb-drugs:server:updateDealerItems', itemData, amount, currentDealer)
end)

RegisterNetEvent('qb-drugs:client:setDealerItems', function(itemData, amount, dealer)
    sharedConfig.dealers[dealer].products[itemData.slot].amount = sharedConfig.dealers[dealer].products[itemData.slot].amount - amount
end)

RegisterNetEvent('qb-drugs:client:setLocation', function()
    if activeDelivery then
        setMapBlip(activeDelivery.coords.x, activeDelivery.coords.y)
        exports.qbx_core:Notify(locale('error.pending_delivery'), 'error')
        return
    end
    local delivery, remainingTime = lib.callback.await('qb-drugs:server:startDelivery', false)
    if not delivery then return end
    activeDelivery = delivery
    deliveryTimeout = remainingTime
    deliveryTimer()
    setMapBlip(activeDelivery.coords.x, activeDelivery.coords.y)
    if config.useTarget then
        exports.ox_target:addBoxZone({
            name = 'drugDeliveryZone',
            coords = vec3(activeDelivery.coords.x, activeDelivery.coords.y, activeDelivery.coords.z),
            size = vec3(1.5, 1.5, 2.0),
            rotation = 0.0,
            debug = true,
            options = {
                {
                    icon = 'fas fa-user-secret',
                    label = locale('info.target_deliver'),
                    onSelect = function()
                        deliverStuff()
                        waitingDelivery = nil
                    end,
                    canInteract = function(_, distance)
                        return waitingDelivery and distance <= 2.5
                    end
                }
            }
        })
    else
        local inDeliveryZone = false
        drugDeliveryZone = lib.zones.box({
            coords = vec3(activeDelivery.coords.xyz),
            size = vec3(1.5, 1.5, 2.0),
            rotation = 0.0,
            debug = false,
            onEnter = function()
                inDeliveryZone = true
                lib.showTextUI(locale('info.deliver_items_button', activeDelivery.amount, exports.ox_inventory:Items()[activeDelivery.itemData.item].label), {
                    position = 'left-center'
                })
                CreateThread(function()
                    while inDeliveryZone do
                        if IsControlJustPressed(0, 38) then
                            deliverStuff()
                            waitingDelivery = nil
                            break
                        end
                        Wait(0)
                    end
                end)
            end,
            onExit = function()
                inDeliveryZone = false
                lib.hideTextUI()
            end
        })
    end
end)

RegisterNetEvent('qb-drugs:client:sendDeliveryMail', function(type, deliveryData)
    if type == 'perfect' then
        TriggerServerEvent('qb-phone:server:sendNewMail', {
            sender = sharedConfig.dealers[deliveryData.dealer].name,
            subject = 'Delivery',
            message = locale('info.perfect_delivery', sharedConfig.dealers[deliveryData.dealer].name)
        })
    elseif type == 'bad' then
        TriggerServerEvent('qb-phone:server:sendNewMail', {
            sender = sharedConfig.dealers[deliveryData.dealer].name,
            subject = 'Delivery',
            message = locale('info.bad_delivery')
        })
    elseif type == 'late' then
        TriggerServerEvent('qb-phone:server:sendNewMail', {
            sender = sharedConfig.dealers[deliveryData.dealer].name,
            subject = 'Delivery',
            message = locale('info.late_delivery')
        })
    end
end)
