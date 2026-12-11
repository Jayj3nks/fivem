-- SPDX-License-Identifier: GPL-3.0-or-later
-- Server-authoritative fitness & metabolism persistence stored inside qbx_core player metadata.

local stationsById = {}
for i = 1, #SRPFitnessConfig.stations do
    stationsById[SRPFitnessConfig.stations[i].id] = SRPFitnessConfig.stations[i]
end

local lastWorkoutAt = {}
local lastCardioAt = {}
local lastHunger = {}
local lastBuild = {}

local function getOrInitStats(player)
    local meta = player.PlayerData.metadata.srp_fitness
    local d = SRPFitnessConfig.defaults
    if type(meta) ~= 'table' then
        meta = { bodyMass = d.bodyMass, strength = d.strength, stamina = d.stamina, lung = d.lung }
        player.Functions.SetMetaData('srp_fitness', meta)
    else
        meta.bodyMass = SRPFitnessClamp(tonumber(meta.bodyMass) or d.bodyMass, 0, 100)
        meta.strength = SRPFitnessClamp(tonumber(meta.strength) or d.strength, 0, 100)
        meta.stamina = SRPFitnessClamp(tonumber(meta.stamina) or d.stamina, 0, 100)
        meta.lung = SRPFitnessClamp(tonumber(meta.lung) or d.lung, 0, 100)
    end
    return meta
end

local function saveAndSync(src, player, stats, announceBuild)
    stats.bodyMass = SRPFitnessRound1(SRPFitnessClamp(stats.bodyMass, 0, 100))
    stats.strength = SRPFitnessRound1(SRPFitnessClamp(stats.strength, 0, 100))
    stats.stamina = SRPFitnessRound1(SRPFitnessClamp(stats.stamina, 0, 100))
    stats.lung = SRPFitnessRound1(SRPFitnessClamp(stats.lung, 0, 100))
    player.Functions.SetMetaData('srp_fitness', stats)

    local build = SRPFitnessBuildLabel(stats)
    if announceBuild and lastBuild[src] and lastBuild[src] ~= build then
        exports.qbx_core:Notify(src, ('Your physique shifted to: %s'):format(build), 'inform')
    end
    lastBuild[src] = build
    TriggerClientEvent('srp_fitness:client:sync', src, stats)
end

local function burnNeeds(src, player, hungerCost, thirstCost)
    local hunger = SRPFitnessClamp((tonumber(player.PlayerData.metadata.hunger) or 100) - hungerCost, 0, 100)
    local thirst = SRPFitnessClamp((tonumber(player.PlayerData.metadata.thirst) or 100) - thirstCost, 0, 100)
    player.Functions.SetMetaData('hunger', hunger)
    player.Functions.SetMetaData('thirst', thirst)
    lastHunger[src] = hunger
    TriggerClientEvent('hud:client:UpdateNeeds', src, hunger, thirst)
end

lib.callback.register('srp_fitness:getStats', function(source)
    local player = exports.qbx_core:GetPlayer(source)
    if not player then return nil end
    local stats = getOrInitStats(player)
    lastBuild[source] = SRPFitnessBuildLabel(stats)
    lastHunger[source] = tonumber(player.PlayerData.metadata.hunger) or 100
    return stats
end)

lib.callback.register('srp_fitness:completeWorkout', function(source, kind, id, bonusPassed)
    local player = exports.qbx_core:GetPlayer(source)
    if not player then return { ok = false, message = 'Player unavailable.' } end

    local now = GetGameTimer()
    local cfg, cooldownMs
    if kind == 'station' then
        cfg = type(id) == 'string' and stationsById[id]
        cooldownMs = SRPFitnessConfig.gymCooldownMs
        if not cfg then return { ok = false, message = 'Invalid gym station.' } end
        local ped = GetPlayerPed(source)
        if ped == 0 or #(GetEntityCoords(ped) - cfg.coords) > SRPFitnessConfig.stationRadius then
            return { ok = false, message = 'Move closer to the workout station.' }
        end
    elseif kind == 'anywhere' then
        cfg = type(id) == 'string' and SRPFitnessConfig.anywhereExercises[id]
        cooldownMs = SRPFitnessConfig.anywhereCooldownMs
        if not cfg then return { ok = false, message = 'Invalid exercise.' } end
    else
        return { ok = false, message = 'Invalid workout mode.' }
    end

    if lastWorkoutAt[source] and (now - lastWorkoutAt[source]) < cooldownMs then
        local left = math.ceil((cooldownMs - (now - lastWorkoutAt[source])) / 1000)
        return { ok = false, message = ('Catch your breath (%ds).'):format(left) }
    end

    local hunger = tonumber(player.PlayerData.metadata.hunger) or 0
    local thirst = tonumber(player.PlayerData.metadata.thirst) or 0
    if hunger < 12 or thirst < 12 then
        return { ok = false, message = 'Too hungry or dehydrated to work out.' }
    end

    lastWorkoutAt[source] = now
    local mult = bonusPassed == true and 1.25 or 0.75
    local stats = getOrInitStats(player)
    local strGain = (cfg.strength or 0) * mult
    local stamGain = (cfg.stamina or 0) * mult
    local massDelta = (cfg.bodyMass or 0) * mult

    stats.strength = stats.strength + strGain
    stats.stamina = stats.stamina + stamGain
    -- Only burn mass down toward an athletic lean floor (34) from working out.
    if massDelta < 0 and stats.bodyMass > 34 then
        stats.bodyMass = math.max(34, stats.bodyMass + massDelta)
    end

    burnNeeds(source, player, cfg.hungerCost or 2, cfg.thirstCost or 3)
    saveAndSync(source, player, stats, true)

    return {
        ok = true,
        stats = stats,
        message = ('Set done! +%.1f Strength, +%.1f Stamina (%s).'):format(strGain, stamGain, SRPFitnessBuildLabel(stats)),
    }
end)

lib.callback.register('srp_fitness:recordCardio', function(source, mode)
    if mode ~= 'sprint' and mode ~= 'swim' then return false end
    local now = GetGameTimer()
    if lastCardioAt[source] and (now - lastCardioAt[source]) < SRPFitnessConfig.cardioCooldownMs then
        return false
    end

    local ped = GetPlayerPed(source)
    if ped == 0 or GetVehiclePedIsIn(ped, false) ~= 0 then return false end
    local state = Player(source).state
    if state.isDead then return false end

    local player = exports.qbx_core:GetPlayer(source)
    if not player then return false end

    lastCardioAt[source] = now
    local stats = getOrInitStats(player)
    if mode == 'sprint' then
        stats.stamina = stats.stamina + 1.2
        if stats.bodyMass > 30 then
            stats.bodyMass = math.max(30, stats.bodyMass - 0.6)
        end
    else
        stats.lung = stats.lung + 1.5
        stats.stamina = stats.stamina + 0.8
        if stats.bodyMass > 30 then
            stats.bodyMass = math.max(30, stats.bodyMass - 0.8)
        end
    end

    saveAndSync(source, player, stats, true)
    return true
end)

-- Track real eating (overeating gains body mass) and skipping meals (hunger < 20 trims mass/strength).
CreateThread(function()
    while true do
        Wait(SRPFitnessConfig.metabolismIntervalMs)
        for src, player in pairs(exports.qbx_core:GetQBPlayers()) do
            local meta = player.PlayerData and player.PlayerData.metadata
            if meta and not meta.isdead and not meta.inlaststand then
                local hunger = tonumber(meta.hunger) or 50
                local prev = lastHunger[src]
                lastHunger[src] = hunger
                local stats = getOrInitStats(player)
                local changed = false

                if prev ~= nil and hunger > prev then
                    local eaten = hunger - prev
                    if prev >= 80 or (hunger >= 98 and eaten >= 12) then
                        local gain = math.min(6.5, math.max(2.0, eaten * 0.22))
                        stats.bodyMass = stats.bodyMass + gain
                        changed = true
                        exports.qbx_core:Notify(src, 'You overate — body mass increased.', 'inform')
                    elseif stats.bodyMass < 48 and eaten >= 10 then
                        stats.bodyMass = math.min(48, stats.bodyMass + 1.5)
                        changed = true
                    end
                elseif hunger < 20 then
                    stats.bodyMass = stats.bodyMass - (hunger < 10 and 2.0 or 1.2)
                    if hunger < 10 then
                        stats.strength = stats.strength - 0.6
                    end
                    changed = true
                end

                if changed then
                    saveAndSync(src, player, stats, true)
                end
            end
        end
    end
end)

exports('GetFitness', function(src)
    local player = exports.qbx_core:GetPlayer(src)
    if not player then return nil end
    return getOrInitStats(player)
end)

AddEventHandler('QBCore:Server:OnPlayerUnload', function(src)
    lastWorkoutAt[src] = nil
    lastCardioAt[src] = nil
    lastHunger[src] = nil
    lastBuild[src] = nil
end)

AddEventHandler('playerDropped', function()
    lastWorkoutAt[source] = nil
    lastCardioAt[source] = nil
    lastHunger[source] = nil
    lastBuild[source] = nil
end)

lib.print.info(('srp_fitness ready (%d gym stations, /body, /fitness).'):format(#SRPFitnessConfig.stations))
