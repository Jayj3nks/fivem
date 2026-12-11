-- SPDX-License-Identifier: GPL-3.0-or-later
-- Shared configuration for srp_motorsports (Workstream A).
-- Preserves qbx_lapraces & qbx_streetraces intact (cw-racingapp stays behind owner approval gate).
-- Uses existing qbx_core bank / Renewed-Banking only — NO alternative racing currency.

SRPMotorsportsConfig = {
    featureFlag = 'motorsportLeaguesEnabled',
    command = 'league',
    clubCreationFee = 4000,
    minSponsorship = 500,
    maxSponsorship = 25000,
    pointsPerTrial = 15,
    checkpointRadius = 32.0,
    sponsorJobs = { mechanic = true, cardealer = true },

    vehicleClasses = { 'S', 'A', 'B', 'C', 'D' },

    tracks = {
        pier_sprint = {
            id = 'pier_sprint',
            label = 'Del Perro Coastal Sprint',
            distanceMeters = 1450,
            minElapsedMs = 14500, -- Rejects impossible >100 m/s average teleports
            checkpoints = {
                vec3(-1655.6, -1066.3, 12.2),
                vec3(-1355.4, -1580.2, 4.2),
                vec3(-812.4, -1211.6, 6.9),
            },
        },
        vinewood_climb = {
            id = 'vinewood_climb',
            label = 'Vinewood Observatory Hillclimb',
            distanceMeters = 2100,
            minElapsedMs = 21000,
            checkpoints = {
                vec3(372.4, 268.2, 103.0),
                vec3(722.5, 1196.4, 326.0),
                vec3(-425.2, 1122.4, 325.9),
            },
        },
    },
}
