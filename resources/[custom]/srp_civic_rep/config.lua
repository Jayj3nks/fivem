-- Shared configuration for srp_civic_rep (feature-gated by srp_config 'civicReputation').
SRPCivicRepConfig = {
    command = 'civic',
    commendCommand = 'commend',
    maxPointsPerAction = 25,
    maxDailyBonus = 3,
    minBonusBank = 150,
    maxBonusBank = 375,
    actionCooldownMs = 30000,

    tiers = {
        { minPoints = 0,   label = 'New Resident' },
        { minPoints = 50,  label = 'Helpful Neighbor' },
        { minPoints = 150, label = 'Community Contributor' },
        { minPoints = 350, label = 'Trusted Citizen' },
        { minPoints = 700, label = 'Pillar of Los Santos' },
    },
}
