-- Centralized, data-driven gameplay & economy profiles.
-- Design hypotheses (pressure economy, music industry, civic reputation) are kept
-- strictly configurable so live tuning never requires rewriting business logic.
-- Approved Phase 1 default: 'balanced_community' (1.00x solo, 1.25x trial on eligible co-op).

SRPProfiles = {
    defaultProfile = 'balanced_community',

    -- Free Cfx.re OneSync tier ceiling (48 slots; stock GTA V outfits at launch)
    serverDefaults = {
        maxSlotsFreeTier = 48,
        currencySymbol = '$',
        starterJobs = { 'trucker', 'garbage', 'taxi' },
    },

    -- Global feature flags (override cleanly via ConVar srp_flag_<name> = "true"|"false")
    featureFlags = {
        coopTrialEnabled = true,       -- Apply 1.25x bonus ONLY on eligible co-op completions
        onboardingEnabled = true,      -- Enable srp_onboarding guided beginner checklist
        simple911Enabled = true,       -- P0 staffed 911/radio interim flow
        knbCadTrialEnabled = false,    -- P1 ONLY (disposable DB trial first!)
        customEupStreaming = false,    -- Outside free launch scope (requires Element Club Argentum+)
        musicIndustry = true,          -- Recording studios, track catalog, royalty charts (toggle via ConVar)
        civicReputation = true,        -- Positive civic actions + subtle capped Good Samaritan rebates (srp_civic_rep)
        telemetryEnabled = true,       -- srp_telemetry faucet/sink & retention logging
        craftingEnabled = true,        -- srp_crafting multi-discipline stations & owned property home workbenches
        -- Ultimate City Expansion flags (ALL disabled by default until staged gameplay verification passes)
        cityPulseEnabled = false,             -- Workstream J: srp_city_pulse unified read-only activity discovery
        scheduledEventsEnabled = false,       -- Workstream K: srp_leisure unified calendar, City Cup & safe drills
        civilianExpansionEnabled = false,     -- Workstream C: srp_activities daily/weekly challenges & gear milestones
        commerceSupplyChainEnabled = false,   -- Workstreams B+D: srp_commerce player business supply chain & freight
        explorationEnabled = false,           -- Workstream E: srp_exploration salvage, clue trails, metal detecting & codex
        musicIndustryExpansionEnabled = false,-- Workstream F: srp_venues profiles, labels, immutable royalty splits & concerts
        competitiveTournamentsEnabled = false,-- Workstream G: srp_sports friendly (free $0) bound-session tournaments
        paidTournamentsEnabled = false,       -- Workstream G: financial buy-in tournaments (keep OFF; see trust-boundary audit)
        underworldExpansionEnabled = false,   -- Workstream H: srp_underworld 3-stage co-op contracts & gang objectives
        civicOpportunitiesEnabled = false,    -- Workstream L: srp_civic_rep earned certifications & rotating offers
        motorsportLeaguesEnabled = false,     -- Workstream A: srp_motorsports clubs, sponsorships & timed trials
    },

    profiles = {
        -- Evidence-backed starting default: rewarding progression without excessive grind.
        balanced_community = {
            economy = {
                -- Synced into upstream qbx_core/config/server.lua & qbx_truckerjob via deploy/apply-vps-tuning.py:
                starterCash = 2500,
                starterBank = 12500,
                taxRatePercent = 6.0,
                paycheckIntervalMinutes = 15,
                -- Read live at runtime by custom srp_* modules:
                legalPayMultiplier = 1.00,
                coopBonusMultiplier = 1.25, -- Trial ONLY on eligible co-op job completions
                essentialCostMultiplier = 1.00,
                vehiclePriceMultiplier = 1.00,
                housingRentMultiplier = 1.00,
                crimeRewardMultiplier = 1.35,
                skillXpMultiplier = 1.00,
            },
            crime = {
                cooldownMinutes = 20,
                weaponScarcity = 'moderate', -- 'low' | 'moderate' | 'high'
                ammoCraftCostMultiplier = 1.00,
                minPolice = {
                    boostLow = 0,  -- D/C starter boosting contracts playable even during low-pop hours
                    boostHigh = 1, -- B/A high-tier boosting contracts
                    store = 1,
                    house = 1,
                    truck = 2,
                    jewelry = 3,
                    bank = 4,
                },
            },
            onboarding = {
                completionRewardBank = 1000,
                showOnFirstSpawn = true,
                allowSkip = true,
            },
            civic = {
                hiddenBonusChance = 0.08,
            },
        },

        -- Original hypothesis: tighter living costs, sharper crime risk/reward, scarce weapons.
        pressure_economy = {
            economy = {
                starterCash = 1000,
                starterBank = 4000,
                legalPayMultiplier = 0.75,
                coopBonusMultiplier = 1.20,
                essentialCostMultiplier = 1.25,
                vehiclePriceMultiplier = 1.35,
                housingRentMultiplier = 1.30,
                crimeRewardMultiplier = 1.80,
                taxRatePercent = 10.0,
                paycheckIntervalMinutes = 20,
                skillXpMultiplier = 0.85,
            },
            crime = {
                cooldownMinutes = 35,
                weaponScarcity = 'high',
                ammoCraftCostMultiplier = 2.00,
                minPolice = {
                    boostLow = 1,
                    boostHigh = 2,
                    store = 2,
                    house = 2,
                    truck = 3,
                    jewelry = 4,
                    bank = 5,
                },
            },
            onboarding = {
                completionRewardBank = 500,
                showOnFirstSpawn = true,
                allowSkip = true,
            },
            civic = {
                hiddenBonusChance = 0.12,
            },
        },

        -- Low-friction social/event-oriented profile for community playtests.
        casual_social = {
            economy = {
                starterCash = 5000,
                starterBank = 25000,
                legalPayMultiplier = 1.35,
                coopBonusMultiplier = 1.35,
                essentialCostMultiplier = 0.80,
                vehiclePriceMultiplier = 0.85,
                housingRentMultiplier = 0.85,
                crimeRewardMultiplier = 1.25,
                taxRatePercent = 4.0,
                paycheckIntervalMinutes = 15,
                skillXpMultiplier = 1.25,
            },
            crime = {
                cooldownMinutes = 15,
                weaponScarcity = 'low',
                ammoCraftCostMultiplier = 0.75,
                minPolice = {
                    boostLow = 0,
                    boostHigh = 0,
                    store = 0,
                    house = 1,
                    truck = 1,
                    jewelry = 2,
                    bank = 3,
                },
            },
            onboarding = {
                completionRewardBank = 2000,
                showOnFirstSpawn = true,
                allowSkip = true,
            },
            civic = {
                hiddenBonusChance = 0.10,
            },
        },
    },
}
