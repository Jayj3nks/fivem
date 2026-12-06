-- Centralized, data-driven gameplay & economy tuning template.
-- Principle: No economy/design hypothesis (such as "pressure economy" or weapon scarcity)
-- is hardcoded into business logic. All levers are adjustable via preset profiles and
-- validated with playtesting + retention telemetry.

return {
    activeProfile = 'balanced_community', -- 'balanced_community' | 'pressure_economy' | 'casual_social'

    profiles = {
        -- Evidence-backed starting default: rewarding progression without excessive grind
        -- or instant hyperinflation. Addresses recurring Reddit complaints.
        balanced_community = {
            starterCash = 2500,
            starterBank = 12500,
            legalPayMultiplier = 1.0,
            groupJobBonusMultiplier = 1.25, -- Encourages social cooperation over solo grind
            essentialCostMultiplier = 1.0,  -- Food, fuel, rent, vehicle repair
            vehiclePriceMultiplier = 1.0,
            housingRentMultiplier = 1.0,
            crimeRewardMultiplier = 1.35,
            crimeRiskCooldownMinutes = 20,
            policeMinForHeists = {
                store = 1,
                house = 1,
                jewelry = 3,
                bank = 4,
            },
            weaponScarcity = 'moderate', -- 'low' | 'moderate' | 'high'
            ammoCraftCostMultiplier = 1.0,
            civicReputationEnabled = true,
            civicHiddenBonusChance = 0.08,
            taxRatePercent = 6.0,
            paycheckIntervalMinutes = 15,
            skillXpMultiplier = 1.0,
        },

        -- Original design hypothesis: tighter living costs, higher crime delta, scarce guns.
        -- Available to A/B test or toggle cleanly if playtesters prefer harder tension.
        pressure_economy = {
            starterCash = 1000,
            starterBank = 4000,
            legalPayMultiplier = 0.75,
            groupJobBonusMultiplier = 1.20,
            essentialCostMultiplier = 1.25,
            vehiclePriceMultiplier = 1.35,
            housingRentMultiplier = 1.30,
            crimeRewardMultiplier = 1.80,
            crimeRiskCooldownMinutes = 35,
            policeMinForHeists = {
                store = 2,
                house = 2,
                jewelry = 4,
                bank = 5,
            },
            weaponScarcity = 'high',
            ammoCraftCostMultiplier = 2.0,
            civicReputationEnabled = true,
            civicHiddenBonusChance = 0.12,
            taxRatePercent = 10.0,
            paycheckIntervalMinutes = 20,
            skillXpMultiplier = 0.85,
        },

        -- Low-friction social/event-oriented profile for community playtests.
        casual_social = {
            starterCash = 5000,
            starterBank = 25000,
            legalPayMultiplier = 1.35,
            groupJobBonusMultiplier = 1.35,
            essentialCostMultiplier = 0.80,
            vehiclePriceMultiplier = 0.85,
            housingRentMultiplier = 0.85,
            crimeRewardMultiplier = 1.25,
            crimeRiskCooldownMinutes = 15,
            policeMinForHeists = {
                store = 0,
                house = 1,
                jewelry = 2,
                bank = 3,
            },
            weaponScarcity = 'low',
            ammoCraftCostMultiplier = 0.75,
            civicReputationEnabled = true,
            civicHiddenBonusChance = 0.10,
            taxRatePercent = 4.0,
            paycheckIntervalMinutes = 15,
            skillXpMultiplier = 1.25,
        },
    },
}
