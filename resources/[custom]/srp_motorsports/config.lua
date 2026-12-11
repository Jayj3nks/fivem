-- SPDX-License-Identifier: GPL-3.0-or-later
-- Shared configuration for srp_motorsports (Workstream A).
-- Preserves qbx_lapraces & qbx_streetraces intact.
-- Uses existing qbx_core bank accounts only — NO alternative racing currency.
-- Vehicle class is ALWAYS derived server-side from GetEntityModel + qbx_core:GetVehiclesByHash.

SRPMotorsportsConfig = {
    featureFlag = 'motorsportLeaguesEnabled',
    command = 'league',
    clubCreationFee = 4000,
    minSponsorship = 500,
    maxSponsorship = 25000,
    pointsPerTrial = 15,
    checkpointRadius = 30.0,
    trialCooldownSec = 90,        -- Cooldown between started trials per character + track
    maxScoredTrialsPerDay = 3,    -- Caps standings point farming per character + track per UTC day (PB runs stay unlimited)
    maxTrialDurationSec = 900,    -- 15-min hard timeout per trial run
    minSegmentSeconds = 2.0,
    sponsorJobs = { mechanic = true, cardealer = true },

    vehicleClasses = { 'S', 'A', 'B', 'C', 'D' },
    allowedVehicleTypes = { automobile = true, bike = true },

    -- Authoritative server-side mapping from qbx_core/shared/vehicles.lua `category` -> league class.
    -- Categories omitted here (helicopters, planes, boats, trains, emergency, military, cycles, etc.) are ineligible.
    categoryToClass = {
        super = 'S',
        openwheel = 'S',
        sports = 'A',
        motorcycles = 'A',
        sportsclassics = 'B',
        muscle = 'B',
        coupes = 'B',
        sedans = 'C',
        suvs = 'C',
        offroad = 'C',
        compacts = 'D',
        vans = 'D',
    },

    -- Maximum plausible straight-line average segment speed (m/s) per server-derived class.
    classMaxSpeedMps = {
        S = 78.0, -- ~174 mph average
        A = 70.0, -- ~156 mph average
        B = 62.0, -- ~139 mph average
        C = 54.0, -- ~121 mph average
        D = 46.0, -- ~103 mph average
    },

    marshal = {
        model = 's_m_y_xmech_01',
        label = 'LS Motorsport Race Marshal',
        coords = vec4(-1655.6, -1066.3, 12.2, 52.0),
    },

    tracks = {
        pier_sprint = {
            id = 'pier_sprint',
            label = 'Del Perro Coastal Sprint',
            checkpoints = {
                vec3(-1655.6, -1066.3, 12.2),
                vec3(-1355.4, -1580.2, 4.2),
                vec3(-812.4, -1211.6, 6.9),
            },
        },
        vinewood_climb = {
            id = 'vinewood_climb',
            label = 'Vinewood Observatory Hillclimb',
            checkpoints = {
                vec3(372.4, 268.2, 103.0),
                vec3(722.5, 1196.4, 326.0),
                vec3(-425.2, 1122.4, 325.9),
            },
        },
        elysian_circuit = {
            id = 'elysian_circuit',
            label = 'Elysian Docklands Technical Run',
            checkpoints = {
                vec3(1208.6, -3115.2, 5.5),
                vec3(846.4, -2362.1, 30.3),
                vec3(164.2, -2520.4, 6.0),
            },
        },
    },
}
