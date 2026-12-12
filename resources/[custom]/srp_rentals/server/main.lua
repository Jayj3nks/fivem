-- Server-authoritative vehicle & bike rental kiosks.
-- Uses qbx.spawnVehicle (CreateVehicleServerSetter under the hood) + qbx_vehiclekeys:GiveKeys,
-- clears flat entity state bags before DeleteEntity, and caps 1 active rental per player.

local vehicleByModel = {}
for i = 1, #SRPRentalsConfig.vehicles do
    vehicleByModel[SRPRentalsConfig.vehicles[i].model] = SRPRentalsConfig.vehicles[i]
end

local kioskById = {}
for i = 1, #SRPRentalsConfig.kiosks do
    kioskById[SRPRentalsConfig.kiosks[i].id] = SRPRentalsConfig.kiosks[i]
end

-- [src] = { entity, netId, model, label, plate, paidPrice, citizenid }
local activeRentals = {}

local function safeDeleteVehicle(entity)
    if not entity or entity == 0 then return end
    if type(DoesEntityExist) == 'function' and DoesEntityExist(entity) then
        -- Clear custom state bag keys before delete to prevent recycled netId state leakage
        if type(Entity) == 'function' then
            pcall(function()
                local st = Entity(entity).state
                st:set('srp:rental', nil, true)
                st:set('srp:rentalOwner', nil, true)
            end)
        end
        pcall(DeleteEntity, entity)
    end
end

local function clearRental(src)
    local r = activeRentals[src]
    activeRentals[src] = nil
    if r and r.entity then
        safeDeleteVehicle(r.entity)
    end
end

local function nearAnyKiosk(src)
    local rad = SRPRentalsConfig.kioskInteractRadius or 14.0
    for i = 1, #SRPRentalsConfig.kiosks do
        local k = SRPRentalsConfig.kiosks[i]
        if exports.srp_security:AssertNearCoords(src, k.coords, rad) then
            return k
        end
    end
    return nil
end

local function computePrice(basePrice)
    local mult = exports.srp_config:Get('economy.essentialCostMultiplier', 1.0)
    if type(mult) ~= 'number' or mult ~= mult or mult <= 0 then mult = 1.0 end
    return math.max(1, math.floor((basePrice * mult) + 0.5))
end

local function computeRefund(paidPrice)
    local ratio = SRPRentalsConfig.refundRatio or 0.40
    if type(ratio) ~= 'number' or ratio ~= ratio or ratio < 0 then ratio = 0.40 end
    return math.max(0, math.floor((paidPrice * ratio) + 0.5))
end

local function generatePlate()
    return ('RNT%05d'):format(math.random(10000, 99999))
end

local function spawnRentalVehicle(model, vehType, spawnVec4, plate, src)
    local ped = GetPlayerPed(src)
    if type(qbx) == 'table' and type(qbx.spawnVehicle) == 'function' then
        local ok, netId, veh = pcall(qbx.spawnVehicle, {
            model = model,
            spawnSource = spawnVec4,
            warp = (ped and ped ~= 0) and ped or nil,
            props = { plate = plate },
        })
        if ok and veh and veh ~= 0 then
            return netId, veh
        end
    end
    if type(CreateVehicleServerSetter) == 'function' then
        local veh = CreateVehicleServerSetter(model, vehType or 'automobile', spawnVec4.x, spawnVec4.y, spawnVec4.z, spawnVec4.w or 0.0)
        if veh and veh ~= 0 then
            if type(SetVehicleNumberPlateText) == 'function' then
                pcall(SetVehicleNumberPlateText, veh, plate)
            end
            local netId = type(NetworkGetNetworkIdFromEntity) == 'function' and NetworkGetNetworkIdFromEntity(veh) or veh
            return netId, veh
        end
    end
    return nil, nil
end

lib.callback.register('srp_rentals:getState', function(source)
    local r = activeRentals[source]
    local exists = r and r.entity and DoesEntityExist(r.entity) or false
    if r and not exists then
        activeRentals[source] = nil
        r = nil
    end
    local catalog = {}
    for i = 1, #SRPRentalsConfig.vehicles do
        local v = SRPRentalsConfig.vehicles[i]
        local price = computePrice(v.price)
        catalog[#catalog + 1] = {
            model = v.model,
            label = v.label,
            price = price,
            refund = computeRefund(price),
            icon = v.icon,
            desc = v.desc,
        }
    end
    return {
        hasRental = r ~= nil,
        rental = r and { model = r.model, label = r.label, plate = r.plate, refund = computeRefund(r.paidPrice) } or nil,
        catalog = catalog,
    }
end)

lib.callback.register('srp_rentals:rent', function(source, kioskId, model)
    if not exports.srp_security:CheckRateLimit(source, 'rentals:rent') then
        return { ok = false, message = 'Please wait a moment before renting again.' }
    end
    local okM, cleanModel = exports.srp_security:AssertString(model, 1, 24)
    local vdef = okM and vehicleByModel[cleanModel] or nil
    if not vdef then
        exports.srp_security:RecordViolation(source, 'rentals_invalid_model', { model = tostring(model) }, 'warn')
        return { ok = false, message = 'Invalid rental vehicle.' }
    end

    local kiosk = kioskId and kioskById[kioskId] or nearAnyKiosk(source)
    if not kiosk or not exports.srp_security:AssertNearCoords(source, kiosk.coords, SRPRentalsConfig.kioskInteractRadius or 14.0) then
        exports.srp_security:RecordViolation(source, 'rentals_distance', { kiosk = tostring(kioskId) }, 'high')
        return { ok = false, message = 'Move closer to a Rental Kiosk first (/rentals for GPS).' }
    end

    local existing = activeRentals[source]
    if existing and existing.entity and DoesEntityExist(existing.entity) then
        return { ok = false, message = ('You already have an active rental (%s — %s). Return it first!'):format(existing.label, existing.plate) }
    end
    activeRentals[source] = nil

    local player = exports.qbx_core:GetPlayer(source)
    if not player or not player.PlayerData then
        return { ok = false, message = 'Character not loaded.' }
    end
    local cid = player.PlayerData.citizenid
    local price = computePrice(vdef.price)

    local bankBal = (player.Functions and player.Functions.GetMoney and player.Functions.GetMoney('bank'))
        or (player.PlayerData and player.PlayerData.money and player.PlayerData.money.bank)
    local paid = player.Functions.RemoveMoney('cash', price, 'srp-rental-' .. cleanModel)
        or (type(bankBal) == 'number' and bankBal >= price and player.Functions.RemoveMoney('bank', price, 'srp-rental-' .. cleanModel))
    if not paid then
        return { ok = false, message = ('Need $%d (cash or bank) to rent %s.'):format(price, vdef.label) }
    end

    local plate = generatePlate()
    local netId, veh = spawnRentalVehicle(cleanModel, vdef.vehType, kiosk.spawn, plate, source)
    if not veh or veh == 0 then
        player.Functions.AddMoney('bank', price, 'srp-rental-refund')
        return { ok = false, message = 'Could not spawn rental vehicle — refunded.' }
    end

    if type(Entity) == 'function' then
        pcall(function()
            local st = Entity(veh).state
            st:set('srp:rental', true, true)
            st:set('srp:rentalOwner', cid, true)
        end)
    end

    if GetResourceState('qbx_vehiclekeys') == 'started' then
        pcall(function()
            exports.qbx_vehiclekeys:GiveKeys(source, veh, false)
        end)
    end

    activeRentals[source] = {
        entity = veh,
        netId = netId,
        model = cleanModel,
        label = vdef.label,
        plate = plate,
        paidPrice = price,
        citizenid = cid,
    }

    if GetResourceState('srp_telemetry') == 'started' then
        pcall(function() exports.srp_telemetry:LogSink('rental_' .. cleanModel, price, cid) end)
    end

    local refundEst = computeRefund(price)
    return {
        ok = true,
        plate = plate,
        netId = netId,
        message = ('Rented %s (plate %s) for $%d. Return at any kiosk for $%d back!'):format(vdef.label, plate, price, refundEst),
    }
end)

lib.callback.register('srp_rentals:returnVehicle', function(source)
    if not exports.srp_security:CheckRateLimit(source, 'rentals:return') then
        return { ok = false, message = 'Slow down a moment.' }
    end
    local r = activeRentals[source]
    if not r then
        return { ok = false, message = 'You have no active rental vehicle.' }
    end

    local kiosk = nearAnyKiosk(source)
    if not kiosk then
        return { ok = false, message = 'Bring your rental to any Rental Kiosk to claim your deposit refund.' }
    end

    local refunded = 0
    if r.entity and DoesEntityExist(r.entity) then
        local vCoords = GetEntityCoords(r.entity)
        local dist = #(vCoords - kiosk.coords)
        if dist > (SRPRentalsConfig.returnVehicleMaxDist or 28.0) then
            return { ok = false, message = 'Park your rental closer to the kiosk to return it.' }
        end
        refunded = computeRefund(r.paidPrice)
        safeDeleteVehicle(r.entity)
    end

    activeRentals[source] = nil
    local player = exports.qbx_core:GetPlayer(source)
    if refunded > 0 and player and player.PlayerData then
        player.Functions.AddMoney('bank', refunded, 'srp-rental-deposit-refund')
        if GetResourceState('srp_telemetry') == 'started' then
            pcall(function() exports.srp_telemetry:LogFaucet('rental_refund', refunded, player.PlayerData.citizenid, false) end)
        end
        return { ok = true, refunded = refunded, message = ('Returned %s — $%d deposit refunded to bank!'):format(r.label, refunded) }
    end

    return { ok = true, refunded = 0, message = 'Rental cleared (vehicle was destroyed or missing — no deposit refund).' }
end)

AddEventHandler('QBCore:Server:OnPlayerUnload', function(src)
    local s = tonumber(src)
    if s then clearRental(s) end
end)

AddEventHandler('playerDropped', function()
    clearRental(source)
end)

AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    for src in pairs(activeRentals) do
        clearRental(src)
    end
end)

AddEventHandler('onResourceStart', function(res)
    if res ~= GetCurrentResourceName() then return end
    print(('[srp_rentals] Ready (%d kiosks, %d starter vehicles, /%s).'):format(
        #SRPRentalsConfig.kiosks,
        #SRPRentalsConfig.vehicles,
        SRPRentalsConfig.command
    ))
end)
