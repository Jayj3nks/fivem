-- SPDX-License-Identifier: GPL-3.0-or-later
-- Shared configuration for srp_crew:
-- Supports BOTH dedicated Gang Crew Recruiters (map blips, [E] + ox_target, gang-attire spawns)
-- AND San Andreas-style walk-up street NPC recruitment ([E] / Left Alt near any street NPC).

SRPCrewConfig = {
    command = 'squad',
    recruitRadius = 10.0,
    recruitCooldownMs = 3000,
    streetPromptDistance = 2.4,

    -- Max simultaneous NPC members scaled by srp_skills 'criminal' level
    maxSlotsByLevel = {
        { minLevel = 6, slots = 4 },
        { minLevel = 3, slots = 3 },
        { minLevel = 1, slots = 2 },
    },

    roles = {
        {
            id = 'homie',
            label = 'Street Homie / Lookout',
            description = 'Unarmed runner who follows & watches your back on the block.',
            cost = 150,
            minLevel = 1,
            health = 200,
            armor = 0,
            weapon = nil,
            models = { 'g_m_y_famca_01', 'g_m_y_famdnf_01', 'a_m_y_stlat_01' },
            icon = 'user-plus',
        },
        {
            id = 'muscle',
            label = 'Corner Muscle (Bat)',
            description = 'Tougher gang backup carrying a non-droppable bat (defends you if attacked).',
            cost = 400,
            minLevel = 1,
            health = 240,
            armor = 25,
            weapon = 'WEAPON_BAT',
            models = { 'g_m_y_famfor_01', 'g_m_y_mexgoon_01', 'g_m_y_ballaeast_01' },
            icon = 'hand-fist',
        },
        {
            id = 'enforcer',
            label = 'Heavy Enforcer (Pistol)',
            description = 'Seasoned gang bodyguard with a non-droppable sidearm & vest (defensive stance).',
            cost = 800,
            minLevel = 1,
            health = 260,
            armor = 50,
            weapon = 'WEAPON_PISTOL',
            models = { 'g_m_y_ballasout_01', 'g_m_y_mexgoon_03', 'g_m_y_salvagoon_01' },
            icon = 'shield-halved',
        },
    },

    -- Dedicated Gang Crew Recruiters near turf/plug blocks (map blip + [E] + ox_target)
    recruiters = {
        {
            id = 'grove',
            label = 'Grove Street Gang Recruiter',
            coords = vec3(96.2, -1932.5, 20.8),
            heading = 320.0,
            model = 'g_m_y_famfor_01',
            scenario = 'WORLD_HUMAN_DRUG_DEALER',
            blip = { sprite = 487, color = 2, scale = 0.78 },
        },
        {
            id = 'vespucci',
            label = 'Vespucci Canals Gang Recruiter',
            coords = vec3(-1101.8, -1263.4, 5.2),
            heading = 30.0,
            model = 'g_m_y_mexgoon_02',
            scenario = 'WORLD_HUMAN_SMOKING',
            blip = { sprite = 487, color = 1, scale = 0.78 },
        },
        {
            id = 'sandy',
            label = 'Sandy Shores Gang Recruiter',
            coords = vec3(1734.6, 3709.1, 34.1),
            heading = 200.0,
            model = 'g_m_y_lost_02',
            scenario = 'WORLD_HUMAN_LEANING',
            blip = { sprite = 487, color = 47, scale = 0.78 },
        },
    },
}
