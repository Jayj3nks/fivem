#!/usr/bin/env python3
"""
Idempotent VPS upstream configuration reconciliation script.
Reconciles upstream Qbox / knb_cad / pma-voice / server.cfg knobs with
srp_config's approved 'balanced_community' profile and verified FiveM OneSync
best practices so zero silent contradictions exist.

Safe to run repeatedly (strictly no-op when already applied).
Never modifies or prints license keys, database passwords, or sv_master1.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path


def patch_file(path: Path, fn, label: str) -> bool:
    if not path.is_file():
        print(f"SKIP ({label}): missing {path}")
        return False
    original = path.read_text(encoding="utf-8")
    updated = fn(original)
    if updated == original:
        print(f"OK   ({label}): already up to date")
        return False
    path.write_text(updated, encoding="utf-8")
    print(f"EDIT ({label}): updated {path}")
    return True


def patch_qbx_core_server(txt: str) -> str:
    txt = re.sub(
        r"moneyTypes\s*=\s*\{\s*cash\s*=\s*\d+\s*,\s*bank\s*=\s*\d+\s*,\s*crypto\s*=\s*\d+\s*\}",
        "moneyTypes = { cash = 2500, bank = 12500, crypto = 0 }",
        txt,
        count=1,
    )
    txt = re.sub(
        r"paycheckTimeout\s*=\s*\d+",
        "paycheckTimeout = 15",
        txt,
        count=1,
    )
    return txt


FIRE_JOB_BLOCK = """    ['fire'] = {
        label = 'San Andreas Fire Rescue',
        type = 'ems',
        defaultDuty = true,
        offDutyPay = false,
        grades = {
            [0] = {
                name = 'Probationary Firefighter',
                payment = 60
            },
            [1] = {
                name = 'Firefighter',
                payment = 85
            },
            [2] = {
                name = 'Captain',
                payment = 120
            },
            [3] = {
                name = 'Fire Chief',
                isboss = true,
                bankAuth = true,
                payment = 155
            },
        },
    },
"""


def patch_qbx_core_jobs(txt: str) -> str:
    if "['fire']" in txt or "fire = {" in txt:
        return txt
    anchor = "    ['realestate'] = {"
    if anchor not in txt:
        raise RuntimeError("Could not locate ['realestate'] anchor in qbx_core/shared/jobs.lua")
    return txt.replace(anchor, FIRE_JOB_BLOCK + anchor, 1)


def patch_knb_cad_config(txt: str) -> str:
    # Add sasp & fire to Config.Departments
    if "sasp      =" not in txt and "sasp =" not in txt:
        anchor = "    bcso      = {"
        idx = txt.find(anchor)
        if idx != -1:
            eol = txt.find("\n", idx)
            sasp_line = (
                "    sasp      = { name = 'SAN ANDREAS STATE POLICE',        short = 'SASP', "
                "color = '#243447', theme = 'sahp', motto = 'HONOR · INTEGRITY · DUTY',    "
                "pages = ALL_PAGES, reports = ALL_REPORTS },\n"
            )
            txt = txt[: eol + 1] + sasp_line + txt[eol + 1 :]

    if "fire      =" not in txt and "fire =" not in txt:
        anchor = "    ambulance = {"
        idx = txt.find(anchor)
        if idx != -1:
            eol = txt.find("\n", idx)
            fire_line = (
                "    fire      = { name = 'SAN ANDREAS FIRE RESCUE',         short = 'SAFR', "
                "color = '#a3320b', pages = { 'dash', 'map', 'units' }, reports = {} },\n"
            )
            txt = txt[: eol + 1] + fire_line + txt[eol + 1 :]

    # Add sasp & fire to Config.Jobs
    m = re.search(r"Config\.Jobs\s*=\s*\{([^\}]*)\}", txt)
    if m:
        body = m.group(1)
        if "sasp" not in body or "fire" not in body:
            new_line = (
                "Config.Jobs = { police = true, sheriff = true, highway = true, "
                "bcso = true, sasp = true, ambulance = true, fire = true }"
            )
            txt = txt[: m.start()] + new_line + txt[m.end() :]
    return txt


def patch_trucker_server(txt: str) -> str:
    return re.sub(r"paymentTax\s*=\s*\d+", "paymentTax = 6", txt, count=1)


def patch_garbage_server(txt: str) -> str:
    return re.sub(r"itemRewardChance\s*=\s*\d+", "itemRewardChance = 15", txt, count=1)


def patch_voice_cfg(txt: str) -> str:
    return re.sub(
        r'setr\s+voice_defaultRadio\s+"[^"]+"',
        'setr voice_defaultRadio "CAPITAL"',
        txt,
        count=1,
    )


SRP_ENSURE_BLOCK = """# Custom original modules (synced from repo resources/[custom])
setr srp_economy_profile "balanced_community"
set srp_security_enforce "true"
# Unified RP economy, crafting & city expansion feature flags (paidTournamentsEnabled stays OFF)
setr srp_flag_craftingEnabled "true"
setr srp_flag_cityPulseEnabled "true"
setr srp_flag_scheduledEventsEnabled "true"
setr srp_flag_civilianExpansionEnabled "true"
setr srp_flag_commerceSupplyChainEnabled "true"
setr srp_flag_explorationEnabled "true"
setr srp_flag_musicIndustryExpansionEnabled "true"
setr srp_flag_competitiveTournamentsEnabled "true"
setr srp_flag_paidTournamentsEnabled "false"
setr srp_flag_underworldExpansionEnabled "true"
setr srp_flag_civicOpportunitiesEnabled "true"
setr srp_flag_motorsportLeaguesEnabled "true"
ensure srp_config
ensure srp_security
ensure srp_telemetry
ensure srp_skills
ensure srp_groups
ensure srp_civic_rep
ensure srp_onboarding
ensure srp_dispatch_lite
ensure srp_reports
ensure srp_rentals
ensure srp_activities
ensure srp_crafting
ensure srp_venues
ensure srp_leisure
ensure srp_sports
ensure srp_underworld
ensure srp_doj
ensure srp_families
ensure srp_city_pulse
ensure srp_commerce
ensure srp_exploration
ensure srp_motorsports
ensure srp_fitness
ensure srp_crew
"""


def require_replace(txt: str, old: str, new: str, marker: str, label: str) -> str:
    if marker in txt:
        return txt
    if old not in txt:
        raise RuntimeError(f"[{label}] anchor not found for marker '{marker}'")
    return txt.replace(old, new, 1)


BUS_SERVER_TAIL_OLD = """RegisterNetEvent('qbx_busjob:server:NpcPay', function()
    local src = source
    local player = exports.qbx_core:GetPlayer(src)
    local ped = GetPlayerPed(src)
    if not player or player.PlayerData.job.name ~= 'bus' or ped == 0 then return end

    local vehicle = GetVehiclePedIsIn(ped, false)
    if vehicle == 0 or GetPedInVehicleSeat(vehicle, -1) ~= ped then return end

    local bus = activeBuses[src]
    if not bus or not DoesEntityExist(bus.entity) then
        local stopIndex = getNearbyStop(GetEntityCoords(ped))
        if not stopIndex or not isWorkBus(GetEntityModel(vehicle)) then return end

        bus = { entity = vehicle, routeIndex = stopIndex, nextPayment = 0 }
        activeBuses[src] = bus
    end
    if bus.entity ~= vehicle or os.time() < bus.nextPayment then return end

    local stop = sharedConfig.npcLocations.locations[bus.routeIndex]
    if not stop or #(GetEntityCoords(ped) - stop.xyz) > 20.0 then return end

    bus.nextPayment = os.time() + 15
    bus.routeIndex = (bus.routeIndex + 1) % #sharedConfig.npcLocations.locations + 1

    local payment = math.random(15, 25)
    if math.random(1, 100) < config.bonusChance then
        payment = payment + math.random(10, 20)
    end
    player.Functions.AddMoney('cash', payment)
end)

AddEventHandler('playerDropped', function()
    local bus = activeBuses[source]
    if bus and bus.spawned and DoesEntityExist(bus.entity) then DeleteEntity(bus.entity) end
    activeBuses[source] = nil
    busesSpawning[source] = nil
end)"""

BUS_SERVER_TAIL_NEW = """-- srp:busjob_v2 (nearby-stop payout sync, cash toast, server-side return & EndShift)
local function cleanupBus(src)
    if not src then return false end
    local bus = activeBuses[src]
    activeBuses[src] = nil
    busesSpawning[src] = nil
    if bus and bus.spawned and bus.entity and DoesEntityExist(bus.entity) then
        DeleteEntity(bus.entity)
        return true
    end
    return false
end

lib.callback.register('qbx_busjob:server:returnBus', function(source)
    local player = exports.qbx_core:GetPlayer(source)
    if not player then return false end
    if cleanupBus(source) then return true end
    local ped = GetPlayerPed(source)
    if player.PlayerData.job.name == 'bus' and ped ~= 0 and #(GetEntityCoords(ped) - sharedConfig.location.xyz) <= 20.0 then
        local veh = GetVehiclePedIsIn(ped, false)
        if veh ~= 0 and GetPedInVehicleSeat(veh, -1) == ped and isWorkBus(GetEntityModel(veh)) and DoesEntityExist(veh) then
            DeleteEntity(veh)
            return true
        end
    end
    return false
end)

RegisterNetEvent('qbx_busjob:server:NpcPay', function()
    local src = source
    local player = exports.qbx_core:GetPlayer(src)
    local ped = GetPlayerPed(src)
    if not player or player.PlayerData.job.name ~= 'bus' or ped == 0 then return end

    local vehicle = GetVehiclePedIsIn(ped, false)
    if vehicle == 0 or GetPedInVehicleSeat(vehicle, -1) ~= ped then return end

    local stopIndex = getNearbyStop(GetEntityCoords(ped))
    if not stopIndex then return end

    local bus = activeBuses[src]
    if not bus or not DoesEntityExist(bus.entity) then
        if not isWorkBus(GetEntityModel(vehicle)) then return end
        bus = { entity = vehicle, routeIndex = stopIndex, lastPaidStop = nil, nextPayment = 0 }
        activeBuses[src] = bus
    end
    if bus.entity ~= vehicle or os.time() < bus.nextPayment or bus.lastPaidStop == stopIndex then return end

    bus.nextPayment = os.time() + 15
    bus.lastPaidStop = stopIndex
    bus.routeIndex = (stopIndex % #sharedConfig.npcLocations.locations) + 1

    local payment = math.random(45, 85)
    if math.random(1, 100) < config.bonusChance then
        payment = payment + math.random(20, 40)
    end
    player.Functions.AddMoney('cash', payment, 'bus-route-fare')
    TriggerClientEvent('ox_lib:notify', src, {
        title = locale('info.bus_job'),
        description = ('Passenger boarded — earned $%d cash.'):format(payment),
        type = 'success',
    })
end)

exports('EndShift', function(src)
    local removed = cleanupBus(src)
    TriggerClientEvent('qbx_busjob:client:endShift', src)
    return removed
end)

AddEventHandler('QBCore:Server:OnPlayerUnload', function(src)
    cleanupBus(tonumber(src))
end)

AddEventHandler('playerDropped', function()
    cleanupBus(source)
end)"""


def patch_busjob_server(txt: str) -> str:
    txt = txt.replace(
        "if #(coords - sharedConfig.npcLocations.locations[i].xyz) <= 20.0 then return i end",
        "if #(coords - sharedConfig.npcLocations.locations[i].xyz) <= 35.0 then return i end",
    )
    return require_replace(txt, BUS_SERVER_TAIL_OLD, BUS_SERVER_TAIL_NEW, "srp:busjob_v2", "qbx_busjob/server/main.lua")


BUS_CLIENT_HELPER = """-- srp:busjob_client_v2 (server-side returnBus, zone/NPC cleanup, EndShift hook)
local function stopBusShiftClient(requestServerDelete)
    BusData.Active = false
    removeNPCBlip()
    if pickupZone then
        pickupZone:remove()
        pickupZone = nil
    end
    if deliverZone then
        deliverZone:remove()
        deliverZone = nil
    end
    if NpcData.Npc and DoesEntityExist(NpcData.Npc) then
        DeletePed(NpcData.Npc)
    end
    lib.hideTextUI()
    resetNpcTask()
    if requestServerDelete then
        return lib.callback.await('qbx_busjob:server:returnBus', false)
    end
    return true
end

local function updateZone()"""

BUS_CLIENT_RETURN_OLD = """                            if not NpcData.Active or NpcData.Active and not NpcData.NpcTaken then
                                if cache.vehicle then
                                    BusData.Active = false
                                    DeleteVehicle(cache.vehicle)
                                    removeNPCBlip()
                                    lib.hideTextUI()
                                    shownTextUI = false
                                    resetNpcTask()
                                    break
                                end
                            else
                                lib.notify({
                                    title = locale('info.bus_job'),
                                    description = locale('error.drop_off_passengers'),
                                    type = 'error'
                                })
                            end"""

BUS_CLIENT_RETURN_NEW = """                            if cache.vehicle then
                                shownTextUI = false
                                stopBusShiftClient(true)
                                lib.notify({
                                    title = locale('info.bus_job'),
                                    description = 'Bus returned and shift ended.',
                                    type = 'success'
                                })
                                break
                            end"""

BUS_CLIENT_PAY_OLD = """                            TaskEnterVehicle(NpcData.Npc, cache.vehicle, -1, freeSeat, 1.0, 0)
                            Wait(3000)
                            lib.notify({
                                title = locale('info.bus_job'),
                                description = locale('info.goto_busstop'),
                                type = 'info'
                            })
                            removeNPCBlip()
                            getDeliveryLocation()
                            NpcData.NpcTaken = true
                            TriggerServerEvent('qbx_busjob:server:NpcPay')"""

BUS_CLIENT_PAY_NEW = """                            TaskEnterVehicle(NpcData.Npc, cache.vehicle, -1, freeSeat, 1.0, 0)
                            TriggerServerEvent('qbx_busjob:server:NpcPay')
                            Wait(1500)
                            lib.notify({
                                title = locale('info.bus_job'),
                                description = locale('info.goto_busstop'),
                                type = 'info'
                            })
                            removeNPCBlip()
                            getDeliveryLocation()
                            NpcData.NpcTaken = true"""

BUS_CLIENT_EVENT = """
RegisterNetEvent('qbx_busjob:client:endShift', function()
    stopBusShiftClient(false)
end)
"""


def patch_busjob_client(txt: str) -> str:
    txt = require_replace(txt, "local function updateZone()", BUS_CLIENT_HELPER, "srp:busjob_client_v2", "qbx_busjob/client helper")
    txt = require_replace(txt, BUS_CLIENT_RETURN_OLD, BUS_CLIENT_RETURN_NEW, "stopBusShiftClient(true)", "qbx_busjob/client return")
    txt = require_replace(txt, BUS_CLIENT_PAY_OLD, BUS_CLIENT_PAY_NEW, "TaskEnterVehicle(NpcData.Npc, cache.vehicle, -1, freeSeat, 1.0, 0)\n                            TriggerServerEvent('qbx_busjob:server:NpcPay')", "qbx_busjob/client pay timing")
    if "qbx_busjob:client:endShift" not in txt:
        txt = txt.rstrip() + "\n" + BUS_CLIENT_EVENT
    return txt


TRUCKER_SERVER_ADDON = """
-- srp:trucker_v2 (cleanup on unload/drop/stop + EndShift export)
local function cleanupTrucker(src, refundNearDepot)
    local player = exports.qbx_core:GetPlayer(src)
    local citizenid = player and player.PlayerData and player.PlayerData.citizenid or nil
    if not citizenid then
        for cid, r in pairs(rentals) do
            if r and r.source == src then
                citizenid = cid
                break
            end
        end
    end
    locations[src] = nil
    if not citizenid then return false end
    local rental = rentals[citizenid]
    local hadBail = bail[citizenid]
    local removed = false
    if rental and rental.netId then
        local veh = NetworkGetEntityFromNetworkId(rental.netId)
        if veh and veh ~= 0 and DoesEntityExist(veh) then
            DeleteEntity(veh)
            removed = true
        end
    end
    rentals[citizenid] = nil
    if hadBail then
        bail[citizenid] = nil
        if refundNearDepot and isNear(src, sharedConfig.locations.vehicle.coords, 25.0) and player then
            player.Functions.AddMoney('cash', hadBail, 'trucker-bail-paid')
            notify(player, locale('success.refund_to_cash', hadBail), 'success')
        end
        removed = true
    end
    return removed
end

exports('EndShift', function(src)
    local removed = cleanupTrucker(src, true)
    TriggerClientEvent('qbx_truckerjob:client:endShift', src)
    return removed
end)

AddEventHandler('QBCore:Server:OnPlayerUnload', function(src)
    cleanupTrucker(tonumber(src), false)
end)

AddEventHandler('playerDropped', function()
    cleanupTrucker(source, false)
end)

AddEventHandler('onResourceStop', function(resName)
    if resName ~= GetCurrentResourceName() then return end
    for _, rental in pairs(rentals) do
        if rental and rental.netId then
            local veh = NetworkGetEntityFromNetworkId(rental.netId)
            if veh and veh ~= 0 and DoesEntityExist(veh) then DeleteEntity(veh) end
        end
    end
end)
"""


def patch_trucker_server_lua(txt: str) -> str:
    txt = txt.replace(
        "if not isNear(source, sharedConfig.locations.vehicle.coords, 8.0) then return end\n\n    if bail[citizenid] then",
        "if not isNear(source, sharedConfig.locations.vehicle.coords, 14.0) then return end\n\n    if bail[citizenid] then",
    )
    txt = txt.replace(
        "    rental.netId = netId\n",
        "    rental.netId = netId\n    rental.source = source\n",
    ) if "rental.source = source" not in txt else txt
    if "srp:trucker_v2" not in txt:
        txt = txt.rstrip() + "\n" + TRUCKER_SERVER_ADDON
    return txt


TRUCKER_CLIENT_EVENT = """
-- srp:trucker_client_v2
RegisterNetEvent('qbx_truckerjob:client:endShift', function()
    stopCarryingBox()
    currentLocation = {}
    returningToStation = false
    currentPlate = nil
    if DoesBlipExist(currentBlip) then
        RemoveBlip(currentBlip)
        currentBlip = 0
    end
    ClearAllBlipRoutes()
    lib.hideTextUI()
end)
"""


def patch_trucker_client_lua(txt: str) -> str:
    txt = require_replace(
        txt,
        "    DeleteVehicle(cache.vehicle)\n    TriggerServerEvent('qbx_truckerjob:server:returnVehicle')",
        "    TriggerServerEvent('qbx_truckerjob:server:returnVehicle') -- srp: server deletes protected vehicle",
        "srp: server deletes protected vehicle",
        "qbx_truckerjob/client returnVehicle",
    )
    if "srp:trucker_client_v2" not in txt:
        txt = txt.rstrip() + "\n" + TRUCKER_CLIENT_EVENT
    return txt


GARBAGE_SERVER_ADDON = """
-- srp:garbage_v2 (cleanup on unload/drop/stop + EndShift export)
local function cleanupGarbage(citizenId)
    if not citizenId then return false end
    local truck = activeTrucks[citizenId]
    local hadRoute = routes[citizenId] ~= nil
    activeTrucks[citizenId] = nil
    routes[citizenId] = nil
    vehicleSpawns[citizenId] = nil
    local removed = hadRoute
    if truck and truck.entity and DoesEntityExist(truck.entity) then
        DeleteEntity(truck.entity)
        removed = true
    end
    return removed
end

local function findGarbageCidBySource(src)
    local player = exports.qbx_core:GetPlayer(src)
    if player and player.PlayerData then return player.PlayerData.citizenid end
    for cid, truck in pairs(activeTrucks) do
        if truck and truck.source == src then return cid end
    end
    return nil
end

exports('EndShift', function(src)
    local removed = cleanupGarbage(findGarbageCidBySource(src))
    TriggerClientEvent('qb-garbagejob:client:endShift', src)
    return removed
end)

AddEventHandler('QBCore:Server:OnPlayerUnload', function(src)
    cleanupGarbage(findGarbageCidBySource(tonumber(src)))
end)

AddEventHandler('playerDropped', function()
    cleanupGarbage(findGarbageCidBySource(source))
end)

AddEventHandler('onResourceStop', function(resName)
    if resName ~= GetCurrentResourceName() then return end
    for _, truck in pairs(activeTrucks) do
        if truck and truck.entity and DoesEntityExist(truck.entity) then DeleteEntity(truck.entity) end
    end
end)
"""


def patch_garbage_server_lua(txt: str) -> str:
    if "source = source," not in txt:
        txt = require_replace(
            txt,
            "        deposit = sharedConfig.truckPrice,\n    }",
            "        deposit = sharedConfig.truckPrice,\n        source = source,\n    }",
            "source = source,",
            "qbx_garbagejob track owner source",
        )
    if "srp:garbage_v2" not in txt:
        txt = txt.rstrip() + "\n" + GARBAGE_SERVER_ADDON
    return txt


GARBAGE_CLIENT_EVENT = """
-- srp:garbage_client_v2
RegisterNetEvent('qb-garbagejob:client:endShift', function()
    if garbageObject and DoesEntityExist(garbageObject) then
        DeleteEntity(garbageObject)
        garbageObject = nil
    end
    ClearAllBlipRoutes()
    BringBackCar()
    lib.hideTextUI()
end)
"""


def patch_garbage_client_lua(txt: str) -> str:
    txt = require_replace(
        txt,
        "local function BringBackCar()\n    DeleteVehicle(garbageVehicle)",
        "local function BringBackCar()\n    -- srp: truck deleted server-side inside payShift / EndShift",
        "srp: truck deleted server-side",
        "qbx_garbagejob/client BringBackCar",
    )
    if "srp:garbage_client_v2" not in txt:
        txt = txt.rstrip() + "\n" + GARBAGE_CLIENT_EVENT
    return txt


TAXI_SERVER_TAIL_OLD = """AddEventHandler('playerDropped', function()
    local src = source
    lastPayTime[src] = nil
end)"""

TAXI_SERVER_TAIL_NEW = """-- srp:taxi_v2 (server-side tracking, returnTaxi callback & EndShift export)
local function cleanupTaxi(src)
    if not src then return false end
    lastPayTime[src] = nil
    local veh = activeTaxis[src]
    activeTaxis[src] = nil
    if veh and veh ~= 0 and DoesEntityExist(veh) then
        DeleteEntity(veh)
        return true
    end
    return false
end

lib.callback.register('qb-taxi:server:returnTaxi', function(source)
    local player = getPlayerWithTaxiJob(source)
    if not player then return false end
    if cleanupTaxi(source) then return true end
    local ped = GetPlayerPed(source)
    if ped ~= 0 and #(GetEntityCoords(ped) - vec3(909.5, -177.35, 74.22)) <= 20.0 then
        local veh = GetVehiclePedIsIn(ped, false)
        if veh ~= 0 and GetPedInVehicleSeat(veh, -1) == ped and DoesEntityExist(veh) then
            DeleteEntity(veh)
            return true
        end
    end
    return false
end)

exports('EndShift', function(src)
    local removed = cleanupTaxi(src)
    TriggerClientEvent('qb-taxi:client:endShift', src)
    return removed
end)

AddEventHandler('QBCore:Server:OnPlayerUnload', function(src)
    cleanupTaxi(tonumber(src))
end)

AddEventHandler('playerDropped', function()
    cleanupTaxi(source)
end)

AddEventHandler('onResourceStop', function(resName)
    if resName ~= GetCurrentResourceName() then return end
    for _, veh in pairs(activeTaxis) do
        if veh and veh ~= 0 and DoesEntityExist(veh) then DeleteEntity(veh) end
    end
end)"""


def patch_taxi_server_lua(txt: str) -> str:
    txt = require_replace(
        txt,
        "local lastPayTime = {}",
        "local lastPayTime = {}\nlocal activeTaxis = {}",
        "local activeTaxis = {}",
        "qbx_taxijob/server activeTaxis",
    )
    txt = require_replace(
        txt,
        "    if not veh or veh == 0 then return nil end\n\n    local plate = 'TAXI' .. math.random(1000, 9999)",
        "    if not veh or veh == 0 then return nil end\n    if activeTaxis[source] and activeTaxis[source] ~= veh and DoesEntityExist(activeTaxis[source]) then DeleteEntity(activeTaxis[source]) end\n    activeTaxis[source] = veh\n\n    local plate = 'TAXI' .. math.random(1000, 9999)",
        "activeTaxis[source] = veh",
        "qbx_taxijob/server track spawned cab",
    )
    return require_replace(txt, TAXI_SERVER_TAIL_OLD, TAXI_SERVER_TAIL_NEW, "srp:taxi_v2", "qbx_taxijob/server tail")


TAXI_CLIENT_EVENT = """
-- srp:taxi_client_v2
RegisterNetEvent('qb-taxi:client:endShift', function()
    if meterIsOpen then
        TriggerEvent('qb-taxi:client:toggleMeter')
        meterActive = false
    end
    resetMeter()
    if NpcData.NpcBlip then RemoveBlip(NpcData.NpcBlip) end
    if NpcData.DeliveryBlip then RemoveBlip(NpcData.DeliveryBlip) end
    if NpcData.Npc and DoesEntityExist(NpcData.Npc) then DeletePed(NpcData.Npc) end
    if zone then zone:remove(); zone = nil end
    if delieveryZone then delieveryZone:remove(); delieveryZone = nil end
    ClearAllBlipRoutes()
    resetNpcTask()
    lib.hideTextUI()
end)
"""


def patch_taxi_client_lua(txt: str) -> str:
    txt = require_replace(
        txt,
        "                    DeleteVehicle(cache.vehicle)\n                    exports.qbx_core:Notify(locale('info.taxi_returned'), 'success')",
        "                    if lib.callback.await('qb-taxi:server:returnTaxi', false) then\n                        exports.qbx_core:Notify(locale('info.taxi_returned'), 'success')\n                    end",
        "qb-taxi:server:returnTaxi",
        "qbx_taxijob/client returnTaxi",
    )
    if "srp:taxi_client_v2" not in txt:
        txt = txt.rstrip() + "\n" + TAXI_CLIENT_EVENT
    return txt


def patch_mechanicjob_client(txt: str) -> str:
    # Restrict Vinewood lift plate zone & garage onExit textUI clear to on-duty mechanics only
    old_plate = """        inside = function()
            if QBX.PlayerData.job.onduty then
                local veh = cache.vehicle"""
    new_plate = """        inside = function()
            if QBX.PlayerData.job.type == 'mechanic' and QBX.PlayerData.job.onduty then
                local veh = cache.vehicle"""
    txt = require_replace(txt, old_plate, new_plate, "job.type == 'mechanic' and QBX.PlayerData.job.onduty then\n                local veh = cache.vehicle", "qbx_mechanicjob plate inside")

    old_enter = """        onEnter = function()
            if not QBX.PlayerData.job.onduty then
                return
            end

            if plate.AttachedVehicle then"""
    new_enter = """        onEnter = function()
            if QBX.PlayerData.job.type ~= 'mechanic' or not QBX.PlayerData.job.onduty then
                return
            end

            if plate.AttachedVehicle then"""
    txt = require_replace(txt, old_enter, new_enter, "job.type ~= 'mechanic' or not QBX.PlayerData.job.onduty then\n                return\n            end\n\n            if plate.AttachedVehicle", "qbx_mechanicjob plate onEnter")

    old_exit_plate = """        onExit = function()
            lib.hideTextUI()
        end,
    })

    plateZones[id] = plateZone"""
    new_exit_plate = """        onExit = function()
            if QBX.PlayerData.job.type == 'mechanic' and QBX.PlayerData.job.onduty then
                lib.hideTextUI()
            end
        end,
    })

    plateZones[id] = plateZone"""
    txt = require_replace(txt, old_exit_plate, new_exit_plate, "if QBX.PlayerData.job.type == 'mechanic' and QBX.PlayerData.job.onduty then\n                lib.hideTextUI()\n            end\n        end,\n    })\n\n    plateZones[id]", "qbx_mechanicjob plate onExit")

    old_exit_garage = """        onExit = function()
            lib.hideTextUI()
        end,
    })
end

local closestPlate = nil"""
    new_exit_garage = """        onExit = function()
            if QBX.PlayerData.job.type == 'mechanic' and QBX.PlayerData.job.onduty then
                lib.hideTextUI()
            end
        end,
    })
end

local closestPlate = nil"""
    txt = require_replace(txt, old_exit_garage, new_exit_garage, "if QBX.PlayerData.job.type == 'mechanic' and QBX.PlayerData.job.onduty then\n                lib.hideTextUI()\n            end\n        end,\n    })\nend\n\nlocal closestPlate", "qbx_mechanicjob garage onExit")
    return txt


def patch_customs_server(txt: str) -> str:
    txt = txt.replace(
        "player.Functions.RemoveMoney('cash', amount, locale('general.payReason'))\n        exports.qbx_core:Notify(source, locale('notifications.success.paid', amount), 'success')",
        "player.Functions.RemoveMoney('cash', amount, locale('general.payReason'))\n        exports.qbx_core:Notify(source, ('You paid $%d in cash'):format(amount), 'success')",
    )
    old_cash = """    if cashBalance >= amount then
        player.Functions.RemoveMoney('cash', amount, locale('general.payReason'))
        return true"""
    new_cash = """    if cashBalance >= amount then
        player.Functions.RemoveMoney('cash', amount, locale('general.payReason'))
        exports.qbx_core:Notify(source, ('You paid $%d in cash'):format(amount), 'success')
        return true"""
    txt = require_replace(txt, old_cash, new_cash, "('You paid $%d in cash'):format(amount)", "qbx_customs cash notify")

    old_rep = """    local price = math.ceil(1000 - bodyHealth)
    return removeMoney(source, price)
end)"""
    new_rep = """    local price = math.ceil(1000 - bodyHealth)
    local paid = removeMoney(source, price)
    if paid and GetResourceState('vehiclehandler') == 'started' then
        local ped = GetPlayerPed(source)
        local veh = ped ~= 0 and GetVehiclePedIsIn(ped, false) or 0
        if veh ~= 0 and DoesEntityExist(veh) then
            pcall(function() exports.vehiclehandler:fixVehicle(veh, source) end)
        end
    end
    return paid
end)"""
    txt = require_replace(txt, old_rep, new_rep, "exports.vehiclehandler:fixVehicle", "qbx_customs vehiclehandler sync")
    return txt


def patch_ambulance_server_cfg(txt: str) -> str:
    return re.sub(r"wipeInvOnRespawn\s*=\s*true", "wipeInvOnRespawn = false", txt, count=1)


def patch_ambulance_shared_cfg(txt: str) -> str:
    return re.sub(r"checkInCost\s*=\s*\d+", "checkInCost = 350", txt, count=1)


def patch_ambulance_client_cfg(txt: str) -> str:
    return re.sub(r"laststandTimer\s*=\s*\d+", "laststandTimer = 180", txt, count=1)


def patch_medical_client_cfg(txt: str) -> str:
    return re.sub(r"deathTime\s*=\s*\d+", "deathTime = 180", txt, count=1)


def patch_ambulance_server_lua(txt: str) -> str:
    old = "\tlocal player = exports.qbx_core:GetPlayer(src)\n\tif player.PlayerData.job.type ~= 'ems' then"
    new = "\tlocal player = exports.qbx_core:GetPlayer(src)\n\tif not player then return end\n\tif player.PlayerData.job.type ~= 'ems' then"
    return require_replace(txt, old, new, "if not player then return end\n\tif player.PlayerData.job.type ~= 'ems'", "qbx_ambulancejob nil guard")


def patch_hud_shared_cfg(txt: str) -> str:
    txt = re.sub(r"isOutMapChecked\s*=\s*false", "isOutMapChecked = true", txt, count=1)
    txt = re.sub(r"isDynamicHealthChecked\s*=\s*true", "isDynamicHealthChecked = false", txt, count=1)
    txt = re.sub(r"isDynamicHungerChecked\s*=\s*true", "isDynamicHungerChecked = false", txt, count=1)
    txt = re.sub(r"isDynamicThirstChecked\s*=\s*true", "isDynamicThirstChecked = false", txt, count=1)
    return txt


def patch_crouch_client(txt: str) -> str:
    return re.sub(r"defaultKey\s*=\s*'K'", "defaultKey = ''", txt, count=1)


def patch_vehiclekeys_client(txt: str) -> str:
    return re.sub(r"defaultKey\s*=\s*config\.keySearchBind", "defaultKey = 'G'", txt, count=1)


def patch_scully_config(txt: str) -> str:
    return txt.replace(
        "ragdollKey = GetConvar('scully_emotemenu:ragdollKey', 'U')",
        "ragdollKey = GetConvar('scully_emotemenu:ragdollKey', '')",
    )


def patch_ox_cfg(txt: str) -> str:
    return txt.replace(
        'setr inventory:keys ["TAB", "K", "F1"]',
        'setr inventory:keys ["TAB", "K", "F6"]',
    )


def patch_ox_crafting_lua(txt: str) -> str:
    # Fix upstream ox_inventory sample crafting recipe referencing nonexistent 'scrapmetal' instead of 'metalscrap'
    return txt.replace("scrapmetal = ", "metalscrap = ")


def patch_npwd_bundle(txt: str) -> str:
    # Fix NPWD 3.15.1-beta.2/3.16.0 Vite federation loader injecting ESM remoteEntry.js as classic script
    old_loader = 'o.src=i,o.type="text/javascript",o.async=!0,document.head.appendChild(o),o.onload=()=>{t(!0)},o.onerror=s=>{o.parentElement.removeChild(o),n(s)}})},a=k6(async i=>{try{const t=`https://cfx-nui-${i}/web/dist/remoteEntry.js`'
    new_loader = 'o.src=i,o.type="module",o.async=!0,document.head.appendChild(o),o.onload=()=>{t(!0)},o.onerror=s=>{o.parentElement.removeChild(o),n(s)}})},a=k6(async i=>{try{const t=`https://cfx-nui-${i}/web/dist/remoteEntry.js`'
    txt = require_replace(txt, old_loader, new_loader, 'o.type="module",o.async=!0,document.head.appendChild(o)', "npwd external app ESM module type")

    old_map = "return{getConfigs:k6(async(i,t)=>{const n=o=>t.find(s=>s.id===o);return await Promise.all(i.map(async o=>n(o)??await a(o)))},[a])}}"
    new_map = "return{getConfigs:k6(async(i,t)=>{const n=o=>t.find(s=>s.id===o);return await Promise.all((i??[]).map(async o=>n(o)??await a(o)))},[a])}}"
    txt = require_replace(txt, old_map, new_map, "Promise.all((i??[]).map(async o=>n(o)??await a(o)))", "npwd external apps undefined guard")
    return txt


def patch_server_cfg(txt: str) -> str:
    # Mode 2 protects occupied/owned vehicles while allowing towing, lockpicking, boosting & key handshakes
    txt = re.sub(
        r"set\s+sv_filterRequestControl\s+\d+",
        "set sv_filterRequestControl 2",
        txt,
        count=1,
    )
    txt = re.sub(
        r"set\s+sv_requestParanoia\s+\d+",
        "set sv_requestParanoia 1",
        txt,
        count=1,
    )
    # Replace default Qbox MOTD with helpful onboarding welcome hint
    motd_new = (
        "setr qbx:motd \"<p style='padding: 1rem; background-color: #141517; border: 1px solid #373a40; "
        "border-radius: 0.5rem; text-align: center;'><span style='color: rgb(241, 229, 66); font-weight: bold;'>"
        "Welcome to the City!</span><br>Type <b>/guide</b> for your starter checklist &amp; bonus, "
        "<b>/keys</b> for controls, or <b>/rentals</b> for a starter ride.</p>\""
    )
    if "Welcome to Qbox!" in txt:
        txt = re.sub(r'^setr\s+qbx:motd\s+".*"$', motd_new, txt, flags=re.M)

    # Disable accidental 'U' ragdoll toggle via official Scully ConVar (players may still bind in FiveM settings)
    if "scully_emotemenu:ragdollKey" not in txt:
        txt = 'setr scully_emotemenu:ragdollKey ""\n' + txt

    # Update custom ensure block cleanly (never touch trailing ## Permissions ## section)
    block_pat = re.compile(
        r"# Custom original modules \(synced from repo resources/\[custom\]\)\n(?:(?:# (?:Ultimate|Unified)[^\n]*|setr?\s+srp_[^\n]*|ensure\s+srp_[^\n]*)\n)+",
        re.M,
    )
    if block_pat.search(txt):
        txt = block_pat.sub(SRP_ENSURE_BLOCK, txt, count=1)
    return txt


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--server-data",
        type=Path,
        default=Path("/opt/fivem/server-data"),
        help="Path to FXServer server-data directory",
    )
    args = parser.parse_args()
    sd = args.server_data
    res = sd / "resources"

    changed = 0
    changed += int(patch_file(res / "[qbx]" / "qbx_core" / "config" / "server.lua", patch_qbx_core_server, "qbx_core starter money & paycheck"))
    changed += int(patch_file(res / "[qbx]" / "qbx_core" / "shared" / "jobs.lua", patch_qbx_core_jobs, "qbx_core fire job"))
    changed += int(patch_file(res / "[standalone]" / "knb_cad" / "config.lua", patch_knb_cad_config, "knb_cad sasp & fire depts"))
    changed += int(patch_file(res / "[qbx]" / "qbx_truckerjob" / "config" / "server.lua", patch_trucker_server, "qbx_truckerjob 6% tax"))
    changed += int(patch_file(res / "[qbx]" / "qbx_garbagejob" / "config" / "server.lua", patch_garbage_server, "qbx_garbagejob 15% reward"))
    changed += int(patch_file(res / "[qbx]" / "qbx_busjob" / "server" / "main.lua", patch_busjob_server, "qbx_busjob payout sync & server return"))
    changed += int(patch_file(res / "[qbx]" / "qbx_busjob" / "client" / "main.lua", patch_busjob_client, "qbx_busjob client return & EndShift"))
    changed += int(patch_file(res / "[qbx]" / "qbx_truckerjob" / "server" / "main.lua", patch_trucker_server_lua, "qbx_truckerjob return radius & EndShift"))
    changed += int(patch_file(res / "[qbx]" / "qbx_truckerjob" / "client" / "main.lua", patch_trucker_client_lua, "qbx_truckerjob client EndShift"))
    changed += int(patch_file(res / "[qbx]" / "qbx_garbagejob" / "server" / "main.lua", patch_garbage_server_lua, "qbx_garbagejob cleanup & EndShift"))
    changed += int(patch_file(res / "[qbx]" / "qbx_garbagejob" / "client" / "main.lua", patch_garbage_client_lua, "qbx_garbagejob client EndShift"))
    changed += int(patch_file(res / "[qbx]" / "qbx_taxijob" / "server" / "main.lua", patch_taxi_server_lua, "qbx_taxijob server tracking & return"))
    changed += int(patch_file(res / "[qbx]" / "qbx_taxijob" / "client" / "main.lua", patch_taxi_client_lua, "qbx_taxijob client return & EndShift"))
    changed += int(patch_file(res / "[qbx]" / "qbx_mechanicjob" / "client" / "main.lua", patch_mechanicjob_client, "qbx_mechanicjob lift zone job guard"))
    changed += int(patch_file(res / "[qbx]" / "qbx_customs" / "server" / "main.lua", patch_customs_server, "qbx_customs cash toast & repair sync"))
    changed += int(patch_file(res / "[qbx]" / "qbx_ambulancejob" / "config" / "server.lua", patch_ambulance_server_cfg, "qbx_ambulancejob keep inventory on respawn"))
    changed += int(patch_file(res / "[qbx]" / "qbx_ambulancejob" / "config" / "shared.lua", patch_ambulance_shared_cfg, "qbx_ambulancejob $350 check-in"))
    changed += int(patch_file(res / "[qbx]" / "qbx_ambulancejob" / "config" / "client.lua", patch_ambulance_client_cfg, "qbx_ambulancejob 180s laststand"))
    changed += int(patch_file(res / "[qbx]" / "qbx_medical" / "config" / "client.lua", patch_medical_client_cfg, "qbx_medical 180s deathTime"))
    changed += int(patch_file(res / "[qbx]" / "qbx_ambulancejob" / "server" / "main.lua", patch_ambulance_server_lua, "qbx_ambulancejob nil player console guard"))
    changed += int(patch_file(res / "[qbx]" / "qbx_hud" / "config" / "shared.lua", patch_hud_shared_cfg, "qbx_hud always-visible bars & on-foot map"))
    changed += int(patch_file(res / "[qbx]" / "qbx_smallresources" / "qbx_crouch" / "client.lua", patch_crouch_client, "qbx_crouch unbind K"))
    changed += int(patch_file(res / "[qbx]" / "qbx_vehiclekeys" / "client" / "main.lua", patch_vehiclekeys_client, "qbx_vehiclekeys toggleengine default G"))
    changed += int(patch_file(res / "[standalone]" / "scully_emotemenu" / "shared" / "data" / "config.lua", patch_scully_config, "scully_emotemenu unbind default ragdoll U"))
    npwd_assets = res / "[npwd]" / "npwd" / "dist" / "html" / "assets"
    npwd_patched = False
    for bundle in sorted(npwd_assets.glob("index-*.js")) if npwd_assets.is_dir() else []:
        if "Loaded external app" in bundle.read_text(encoding="utf-8", errors="ignore"):
            changed += int(patch_file(bundle, patch_npwd_bundle, f"npwd ESM external app loader ({bundle.name})"))
            npwd_patched = True
    if npwd_assets.is_dir() and not npwd_patched:
        raise RuntimeError(f"Could not find NPWD index-*.js external app loader in {npwd_assets}")
    changed += int(patch_file(res / "[ox]" / "ox_inventory" / "data" / "crafting.lua", patch_ox_crafting_lua, "ox_inventory crafting scrapmetal -> metalscrap"))
    changed += int(patch_file(sd / "ox.cfg", patch_ox_cfg, "ox_inventory hotbar key F6"))
    changed += int(patch_file(sd / "voice.cfg", patch_voice_cfg, "pma-voice radio key"))
    changed += int(patch_file(sd / "server.cfg", patch_server_cfg, "server.cfg hardening & srp_* ensure order"))

    print(f"Done. {changed} file(s) modified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
