-- Shared configuration for srp_civic_rep (feature-gated by srp_config 'civicReputation').
SRPCivicRepConfig = {
    command = 'civic',
    commendCommand = 'commend',
    certsCommand = 'certs',
    opportunitiesFlag = 'civicOpportunitiesEnabled',
    maxPointsPerAction = 25,
    maxDailyBonus = 3,
    minBonusBank = 150,
    maxBonusBank = 375,
    actionCooldownMs = 30000,

    -- Professional certifications gated by standing points AND distinct verified action diversity (Workstream L)
    certifications = {
        commercial_freight = {
            label = 'Commercial Freight License',
            description = 'Unlocks heavy freight contracts (>20 units) and +15% delivery bonus in /freight.',
            minPoints = 50,
            minDistinctActions = 2,
            fee = 500,
        },
        event_promoter = {
            label = 'Licensed Event Promoter',
            description = 'Raises maximum concert venue capacity from 100 to 200 guests in /concert.',
            minPoints = 60,
            minDistinctActions = 2,
            fee = 600,
        },
        dive_salvage = {
            label = 'Certified Deep-Salvage Diver',
            description = 'Grants +20% deep-shipwreck survey stipend in /explore.',
            minPoints = 40,
            minDistinctActions = 2,
            fee = 450,
        },
        civic_safety = {
            label = 'Civic Safety Coordinator',
            description = 'Verified community standing credential unlocking trusted weekly city stipends.',
            minPoints = 100,
            minDistinctActions = 3,
            fee = 400,
        },
        master_artisan = {
            label = 'Master Artisan License',
            description = 'Grants +10% masterwork bonus-yield chance across all /craft stations & Home Benches.',
            minPoints = 55,
            minDistinctActions = 2,
            fee = 550,
        },
    },

    -- Weekly verified professional contract grant (deduped once/week; requires earned cert)
    weeklyOffers = {
        freight_grant = { label = 'DOT Clean-Logistics Stipend', requiredCert = 'commercial_freight', minPoints = 60, rewardBank = 750 },
        arts_grant = { label = 'City Arts & Culture Grant', requiredCert = 'event_promoter', minPoints = 75, rewardBank = 850 },
        marine_grant = { label = 'Coastal Heritage Survey Grant', requiredCert = 'dive_salvage', minPoints = 55, rewardBank = 700 },
        safety_grant = { label = 'Neighborhood Readiness Grant', requiredCert = 'civic_safety', minPoints = 120, rewardBank = 1000 },
        artisan_grant = { label = 'Municipal Trade Guild Grant', requiredCert = 'master_artisan', minPoints = 70, rewardBank = 800 },
    },

    tiers = {
        { minPoints = 0,   label = 'New Resident' },
        { minPoints = 50,  label = 'Helpful Neighbor' },
        { minPoints = 150, label = 'Community Contributor' },
        { minPoints = 350, label = 'Trusted Citizen' },
        { minPoints = 700, label = 'Pillar of Los Santos' },
    },
}
