-- SPDX-License-Identifier: GPL-3.0-or-later
-- Shared configuration for srp_fitness.
-- Note: Vanilla GTA V freemode ped meshes do not morph fat/skinny/muscle geometry dynamically
-- without custom EUP replacement bodies; stats drive real GTA V gameplay modifiers & physique rank.

SRPFitnessConfig = {
    defaults = {
        bodyMass = 50.0, -- 0 = starved/skinny, 50 = balanced, 100 = heavy/overweight
        strength = 20.0, -- 0..100 (melee damage, max HP)
        stamina  = 25.0, -- 0..100 (sprint speed, swim speed, stamina bar)
        lung     = 20.0, -- 0..100 (underwater breath capacity)
    },

    gymCooldownMs = 10000,
    anywhereCooldownMs = 20000,
    cardioCooldownMs = 12000,
    metabolismIntervalMs = 30000,
    stationRadius = 6.0,

    gymBlips = {
        { label = 'Muscle Sands Outdoor Gym', coords = vec3(-1202.0, -1566.5, 4.6), sprite = 311, color = 46, scale = 0.80 },
    },

    stations = {
        {
            id = 'weights_1',
            label = 'Lift Free Weights',
            coords = vec3(-1202.9, -1565.3, 4.6),
            heading = 125.0,
            scenario = 'WORLD_HUMAN_MUSCLE_FREE_WEIGHTS',
            durationMs = 5500,
            strength = 4.0,
            stamina = 1.0,
            bodyMass = -2.0,
            hungerCost = 3,
            thirstCost = 4,
            icon = 'dumbbell',
        },
        {
            id = 'weights_2',
            label = 'Heavy Curl Station',
            coords = vec3(-1196.9, -1572.9, 4.6),
            heading = 215.0,
            scenario = 'WORLD_HUMAN_MUSCLE_FREE_WEIGHTS',
            durationMs = 6000,
            strength = 4.5,
            stamina = 0.8,
            bodyMass = -2.2,
            hungerCost = 3,
            thirstCost = 4,
            icon = 'dumbbell',
        },
        {
            id = 'chinups_1',
            label = 'Pull-Up Bar',
            coords = vec3(-1200.0, -1571.1, 4.6),
            heading = 215.0,
            scenario = 'PROP_HUMAN_MUSCLE_CHIN_UPS',
            durationMs = 5500,
            strength = 4.5,
            stamina = 1.2,
            bodyMass = -2.0,
            hungerCost = 3,
            thirstCost = 4,
            icon = 'person-arrow-up-from-line',
        },
        {
            id = 'pushups_1',
            label = 'Push-Up Mat',
            coords = vec3(-1204.6, -1560.8, 4.6),
            heading = 35.0,
            scenario = 'WORLD_HUMAN_PUSH_UPS',
            durationMs = 5000,
            strength = 3.2,
            stamina = 1.6,
            bodyMass = -2.2,
            hungerCost = 2,
            thirstCost = 3,
            icon = 'hand-fist',
        },
        {
            id = 'situps_1',
            label = 'Core / Sit-Up Mat',
            coords = vec3(-1197.4, -1567.8, 4.6),
            heading = 35.0,
            scenario = 'WORLD_HUMAN_SIT_UPS',
            durationMs = 5000,
            strength = 2.0,
            stamina = 2.2,
            bodyMass = -3.0,
            hungerCost = 2,
            thirstCost = 3,
            icon = 'heart-pulse',
        },
        {
            id = 'cardio_1',
            label = 'Beach Sprint Warmup',
            coords = vec3(-1207.8, -1566.5, 4.6),
            heading = 125.0,
            scenario = 'WORLD_HUMAN_JOG_STANDING',
            durationMs = 5000,
            strength = 0.5,
            stamina = 4.2,
            bodyMass = -3.5,
            hungerCost = 3,
            thirstCost = 5,
            icon = 'person-running',
        },
    },

    anywhereExercises = {
        pushups = { label = 'Push-Ups', scenario = 'WORLD_HUMAN_PUSH_UPS', durationMs = 5000, strength = 1.8, stamina = 0.9, bodyMass = -1.2, hungerCost = 2, thirstCost = 2 },
        situps  = { label = 'Sit-Ups',  scenario = 'WORLD_HUMAN_SIT_UPS',  durationMs = 5000, strength = 1.1, stamina = 1.2, bodyMass = -1.6, hungerCost = 2, thirstCost = 2 },
        jog     = { label = 'Jog in Place', scenario = 'WORLD_HUMAN_JOG_STANDING', durationMs = 5000, strength = 0.2, stamina = 2.2, bodyMass = -2.0, hungerCost = 2, thirstCost = 3 },
    },
}

function SRPFitnessClamp(val, lo, hi)
    if val < lo then return lo end
    if val > hi then return hi end
    return val
end

function SRPFitnessRound1(val)
    return math.floor((val * 10.0) + 0.5) / 10.0
end

function SRPFitnessBuildLabel(stats)
    local mass = stats.bodyMass or 50
    local str = stats.strength or 20
    local stam = stats.stamina or 25

    if mass < 22 then return 'Undernourished' end
    if mass < 38 then
        return stam >= 60 and 'Lean Sprinter' or 'Skinny'
    end
    if mass >= 80 then
        return str >= 70 and 'Heavy Powerlifter' or 'Overweight'
    end
    if mass >= 65 then
        return str >= 65 and 'Stocky Tank' or 'Heavy'
    end
    if str >= 70 then return 'Brolic' end
    if str >= 45 or stam >= 60 then return 'Athletic' end
    return 'Balanced'
end

function SRPFitnessComputeModifiers(stats)
    local mass = SRPFitnessClamp(stats.bodyMass or 50, 0, 100)
    local str = SRPFitnessClamp(stats.strength or 20, 0, 100)
    local stam = SRPFitnessClamp(stats.stamina or 25, 0, 100)
    local lung = SRPFitnessClamp(stats.lung or 20, 0, 100)

    local massDrag = mass > 65 and (((mass - 65) / 35) * 0.14) or (mass < 25 and 0.08 or 0.0)
    local sprintMult = SRPFitnessClamp(1.00 + (stam / 100) * 0.22 - massDrag, 0.88, 1.25)
    local swimMult = SRPFitnessClamp(1.00 + (stam / 100) * 0.18 + (lung / 100) * 0.10 - (massDrag * 0.5), 0.92, 1.28)
    local massPower = mass > 65 and 0.10 or (mass < 28 and -0.15 or 0.0)
    local meleeMult = SRPFitnessClamp(0.85 + (str / 100) * 0.75 + massPower, 0.75, 1.65)
    local hpBonus = math.floor((str / 100) * 20) + (mass >= 65 and 10 or 0) - (mass < 25 and 18 or 0)
    local maxHealth = SRPFitnessClamp(200 + hpBonus, 180, 225)

    return {
        build = SRPFitnessBuildLabel(stats),
        sprintMult = sprintMult,
        swimMult = swimMult,
        meleeMult = meleeMult,
        maxHealth = maxHealth,
    }
end
