-- SPDX-License-Identifier: GPL-3.0-or-later
-- Client gym stations ([E] + ox_target), passive sprint/swim telemetry, GTA native stat application, and /body menu.

local currentStats = {
    bodyMass = SRPFitnessConfig.defaults.bodyMass,
    strength = SRPFitnessConfig.defaults.strength,
    stamina = SRPFitnessConfig.defaults.stamina,
    lung = SRPFitnessConfig.defaults.lung,
}

local workingOut = false
local createdBlips = {}
local createdZones = {}
local createdPoints = {}
local activePrompt = nil

local function hidePrompt(key)
    if key == nil or activePrompt == key then
        if activePrompt ~= nil then
            lib.hideTextUI()
            activePrompt = nil
        end
    end
end

local function applyModifiers(stats)
    if type(stats) ~= 'table' then return end
    currentStats = stats
    local mods = SRPFitnessComputeModifiers(stats)
    local playerId = cache.playerId
    local ped = cache.ped

    SetRunSprintMultiplierForPlayer(playerId, mods.sprintMult)
    SetSwimMultiplierForPlayer(playerId, mods.swimMult)
    SetWeaponDamageModifier(`WEAPON_UNARMED`, mods.meleeMult)
    StatSetInt(`MP0_STAMINA`, math.floor(stats.stamina or 25), true)
    StatSetInt(`MP0_STRENGTH`, math.floor(stats.strength or 20), true)
    StatSetInt(`MP0_LUNG_CAPACITY`, math.floor(stats.lung or 20), true)

    if ped and ped ~= 0 and DoesEntityExist(ped) and not LocalPlayer.state.isDead then
        local prevMax = GetEntityMaxHealth(ped)
        local curHp = GetEntityHealth(ped)
        if prevMax ~= mods.maxHealth and curHp > 100 then
            local ratio = math.min(1.0, (curHp - 100) / math.max(1, prevMax - 100))
            SetEntityMaxHealth(ped, mods.maxHealth)
            SetPedMaxHealth(ped, mods.maxHealth)
            SetEntityHealth(ped, math.floor(100 + ratio * (mods.maxHealth - 100)))
        end
    end
end

local function loadStats()
    local stats = lib.callback.await('srp_fitness:getStats', false)
    if stats then applyModifiers(stats) end
end

local function runWorkout(kind, id, cfg)
    if workingOut or IsPedInAnyVehicle(cache.ped, false) or LocalPlayer.state.isDead then return end
    workingOut = true
    hidePrompt(nil)

    local ped = cache.ped
    if cfg.heading then
        SetEntityHeading(ped, cfg.heading)
    end
    TaskStartScenarioInPlace(ped, cfg.scenario, 0, true)

    local passed = lib.skillCheck({ 'easy', 'medium' }, { 'w', 'a', 's', 'd' })
    local finished = lib.progressBar({
        duration = cfg.durationMs or 5000,
        label = cfg.label .. '...',
        useWhileDead = false,
        canCancel = true,
        disable = { move = true, car = true, combat = true },
    }) == true

    ClearPedTasks(ped)
    workingOut = false
    if not finished then
        lib.notify({ title = 'Fitness', description = 'Workout canceled.', type = 'error' })
        return
    end

    local res = lib.callback.await('srp_fitness:completeWorkout', false, kind, id, passed == true)
    if res and res.stats then
        applyModifiers(res.stats)
    end
    lib.notify({
        title = 'Fitness',
        description = (res and res.message) or 'Done.',
        type = (res and res.ok) and 'success' or 'error',
    })
end

local function openFitnessMenu()
    local mods = SRPFitnessComputeModifiers(currentStats)
    local gym = SRPFitnessConfig.gymBlips[1]
    local options = {
        {
            title = ('Physique: %s'):format(mods.build),
            description = ('Sprint %.2fx | Swim %.2fx | Melee %.2fx | Max HP %d'):format(mods.sprintMult, mods.swimMult, mods.meleeMult, mods.maxHealth),
            icon = 'person',
            readOnly = true,
        },
        {
            title = ('Body Mass: %.1f / 100'):format(currentStats.bodyMass or 50),
            description = 'Overeat while full (80%+) to gain mass; skip meals (<20%) or do cardio to lean out.',
            icon = 'weight-scale',
            progress = math.floor(currentStats.bodyMass or 50),
            colorScheme = (currentStats.bodyMass or 50) >= 75 and 'orange' or ((currentStats.bodyMass or 50) < 25 and 'red' or 'teal'),
            readOnly = true,
        },
        {
            title = ('Strength: %.1f / 100'):format(currentStats.strength or 20),
            description = 'Boosts unarmed melee damage and max HP. Lift weights / pull-ups to get brolic.',
            icon = 'dumbbell',
            progress = math.floor(currentStats.strength or 20),
            colorScheme = 'red',
            readOnly = true,
        },
        {
            title = ('Stamina: %.1f / 100'):format(currentStats.stamina or 25),
            description = 'Sprint, swim, or do gym cardio to run noticeably faster and longer.',
            icon = 'person-running',
            progress = math.floor(currentStats.stamina or 25),
            colorScheme = 'green',
            readOnly = true,
        },
        {
            title = ('Lung Capacity: %.1f / 100'):format(currentStats.lung or 20),
            description = 'Swim underwater to build longer breath hold.',
            icon = 'lungs',
            progress = math.floor(currentStats.lung or 20),
            colorScheme = 'blue',
            readOnly = true,
        },
        {
            title = 'Set GPS -> ' .. gym.label,
            description = 'Full gym stations grant roughly 2x gains vs bodyweight sets.',
            icon = 'location-dot',
            onSelect = function()
                SetNewWaypoint(gym.coords.x, gym.coords.y)
                lib.notify({ title = 'GPS Set', description = gym.label, type = 'inform' })
            end,
        },
    }

    for exId, cfg in pairs(SRPFitnessConfig.anywhereExercises) do
        options[#options + 1] = {
            title = 'Do ' .. cfg.label .. ' (Here)',
            description = ('+%.1f STR | +%.1f STAM | %.1f Mass (20s cooldown)'):format(cfg.strength, cfg.stamina, cfg.bodyMass),
            icon = 'fire',
            onSelect = function()
                runWorkout('anywhere', exId, cfg)
            end,
        }
    end

    lib.registerContext({ id = 'srp_fitness_menu', title = 'Body & Fitness Stats', options = options })
    lib.showContext('srp_fitness_menu')
end

RegisterCommand('body', openFitnessMenu, false)
RegisterCommand('fitness', openFitnessMenu, false)
TriggerEvent('chat:addSuggestion', '/body', 'Check physique, body mass, strength, stamina, and quick workouts')
TriggerEvent('chat:addSuggestion', '/fitness', 'Check physique, body mass, strength, stamina, and quick workouts')

RegisterNetEvent('srp_fitness:client:sync', applyModifiers)

AddEventHandler('QBCore:Client:OnPlayerLoaded', function()
    CreateThread(function()
        Wait(1200)
        loadStats()
    end)
end)

RegisterNetEvent('qbx_medical:client:playerRevived', function()
    SetTimeout(500, function() applyModifiers(currentStats) end)
end)

lib.onCache('ped', function()
    SetTimeout(300, function() applyModifiers(currentStats) end)
end)

-- Register gym blips and [E] + ox_target workout stations.
CreateThread(function()
    for i = 1, #SRPFitnessConfig.gymBlips do
        local g = SRPFitnessConfig.gymBlips[i]
        local b = AddBlipForCoord(g.coords.x, g.coords.y, g.coords.z)
        SetBlipSprite(b, g.sprite)
        SetBlipColour(b, g.color)
        SetBlipScale(b, g.scale)
        SetBlipAsShortRange(b, true)
        BeginTextCommandSetBlipName('STRING')
        AddTextComponentSubstringPlayerName(g.label)
        EndTextCommandSetBlipName(b)
        createdBlips[#createdBlips + 1] = b
    end

    for i = 1, #SRPFitnessConfig.stations do
        local st = SRPFitnessConfig.stations[i]
        local zId = exports.ox_target:addSphereZone({
            coords = st.coords,
            radius = 1.6,
            options = {
                {
                    name = 'srp_fit_' .. st.id,
                    icon = 'fa-solid fa-' .. (st.icon or 'dumbbell'),
                    label = st.label,
                    distance = 2.5,
                    onSelect = function() runWorkout('station', st.id, st) end,
                },
            },
        })
        if zId then createdZones[#createdZones + 1] = zId end

        createdPoints[#createdPoints + 1] = lib.points.new({
            coords = st.coords,
            distance = 14.0,
            nearby = function(self)
                DrawMarker(2, st.coords.x, st.coords.y, st.coords.z + 0.1, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.22, 0.22, 0.18, 255, 193, 7, 200, false, true, 2, false, nil, nil, false)
                if self.currentDistance <= 1.8 and not workingOut and not IsNuiFocused() and not IsPauseMenuActive() and not IsPedInAnyVehicle(cache.ped, false) then
                    if activePrompt ~= st.id then
                        activePrompt = st.id
                        lib.showTextUI('[E] - ' .. st.label, { icon = st.icon or 'dumbbell' })
                    end
                    if IsControlJustReleased(0, 38) then
                        runWorkout('station', st.id, st)
                    end
                else
                    hidePrompt(st.id)
                end
            end,
            onExit = function() hidePrompt(st.id) end,
        })
    end

    if LocalPlayer.state.isLoggedIn then
        loadStats()
    end
end)

-- Low-frequency cardio progression tracker (4s ticks -> negligible CPU).
CreateThread(function()
    local sprintTicks = 0
    local swimTicks = 0
    while true do
        Wait(4000)
        if LocalPlayer.state.isLoggedIn and not LocalPlayer.state.isDead and not workingOut then
            local ped = cache.ped
            if ped ~= 0 and not IsPedInAnyVehicle(ped, false) then
                if IsPedSwimmingUnderWater(ped) or IsPedSwimming(ped) then
                    swimTicks += 1
                    sprintTicks = 0
                    if swimTicks >= 3 then
                        swimTicks = 0
                        lib.callback.await('srp_fitness:recordCardio', false, 'swim')
                    end
                elseif IsPedSprinting(ped) or IsPedRunning(ped) then
                    sprintTicks += 1
                    swimTicks = 0
                    if sprintTicks >= 3 then
                        sprintTicks = 0
                        lib.callback.await('srp_fitness:recordCardio', false, 'sprint')
                    end
                else
                    sprintTicks = 0
                    swimTicks = 0
                end
            end
        end
    end
end)

RegisterNetEvent('QBCore:Client:OnPlayerUnload', function()
    hidePrompt(nil)
    SetRunSprintMultiplierForPlayer(cache.playerId, 1.0)
    SetSwimMultiplierForPlayer(cache.playerId, 1.0)
    SetWeaponDamageModifier(`WEAPON_UNARMED`, 1.0)
end)

AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    hidePrompt(nil)
    SetRunSprintMultiplierForPlayer(cache.playerId, 1.0)
    SetSwimMultiplierForPlayer(cache.playerId, 1.0)
    SetWeaponDamageModifier(`WEAPON_UNARMED`, 1.0)
    for i = 1, #createdZones do pcall(function() exports.ox_target:removeZone(createdZones[i]) end) end
    for i = 1, #createdPoints do pcall(function() createdPoints[i]:remove() end) end
    for i = 1, #createdBlips do if DoesBlipExist(createdBlips[i]) then RemoveBlip(createdBlips[i]) end end
end)
