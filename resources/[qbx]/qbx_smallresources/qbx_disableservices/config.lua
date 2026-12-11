return {
    maxWantedLevel = 0,
    enabledServices = {
        [1] = false,    -- PoliceAutomobile
        [2] = false,    -- PoliceHelicopter
        [3] = false,    -- FireDepartment
        [4] = false,    -- SwatAutomobile
        [5] = false,    -- AmbulanceDepartment
        [6] = false,    -- PoliceRiders
        [7] = false,    -- PoliceVehicleRequest
        [8] = true,     -- PoliceRoadBlock
        [9] = false,    -- PoliceAutomobileWaitPulledOver
        [10] = false,   -- PoliceAutomobileWaitCruising
        [11] = false,   -- Gangs
        [12] = false,   -- SwatHelicopter
        [13] = false,   -- PoliceBoat
        [14] = false,   -- ArmyVehicle
        [15] = false    -- BikerBackup
    },
    -- Automatically enable GTA AI police patrols & wanted stars only when 0 player LEO ('leo' job type) are on duty.
    -- Weapon drops from dead NPCs remain disabled in qbx_ignore/client.lua.
    aiPoliceFallback = {
        enabled = true,
        maxWantedLevel = 5,
        enabledServices = {
            [1] = true,     -- PoliceAutomobile
            [2] = true,     -- PoliceHelicopter
            [4] = true,     -- SwatAutomobile
            [6] = true,     -- PoliceRiders
            [7] = true,     -- PoliceVehicleRequest
            [8] = true,     -- PoliceRoadBlock
            [9] = true,     -- PoliceAutomobileWaitPulledOver
            [10] = true,    -- PoliceAutomobileWaitCruising
            [12] = true,    -- SwatHelicopter
            [13] = true,    -- PoliceBoat
        },
        scenarioTypes = {
            'WORLD_VEHICLE_POLICE_BIKE',
            'WORLD_VEHICLE_POLICE_CAR',
            'WORLD_VEHICLE_POLICE',
            'WORLD_VEHICLE_POLICE_NEXT_TO_CAR',
        },
    },
}