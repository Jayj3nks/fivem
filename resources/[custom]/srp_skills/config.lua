-- Shared configuration for srp_skills (capped progression to prevent runaway inflation).

SRPSkillsConfig = {
    command = 'skills',
    maxLevel = 10,
    -- Total cumulative XP required for each level (1..10)
    levelThresholds = { 0, 100, 250, 450, 700, 1000, 1400, 1900, 2500, 3200 },
    -- +2.5% bonus per level above 1 (max +22.5% at level 10 — rewarding, never broken)
    bonusPerLevel = 0.025,
    maxXpGrantPerCall = 250,

    skills = {
        { id = 'fishing', label = 'Fishing', icon = 'fish', desc = 'Improves catch sale value and rare catch luck.' },
        { id = 'mining', label = 'Mining', icon = 'gem', desc = 'Improves ore yield payouts and gem discovery.' },
        { id = 'farming', label = 'Farming', icon = 'wheat-awn', desc = 'Improves harvest value at the Farmers Market.' },
        { id = 'hunting', label = 'Hunting', icon = 'paw', desc = 'Improves pelt & prime meat payout values.' },
        { id = 'crafting', label = 'Crafting & Trades', icon = 'hammer', desc = 'Unlocks recipes & masterwork bonus yields across Outfitter, Culinary & venue crafts.' },
        { id = 'music', label = 'Music & Studio', icon = 'music', desc = 'Boosts recording studio reputation and track quality.' },
        { id = 'construction', label = 'Construction', icon = 'helmet-safety', desc = 'Increases site shift payouts and salvage recovery bonuses.' },
        { id = 'criminal', label = 'Underworld', icon = 'mask', desc = 'Unlocks higher-tier vehicle boosting contracts (D -> A).' },
    },
}
