-- SPDX-License-Identifier: GPL-3.0-or-later
-- Shared configuration for srp_crew (NPC street crew recruitment).

SRPCrewConfig = {
    command = 'squad',
    recruitRadius = 8.0,
    recruitCooldownMs = 4000,

    -- Max simultaneous NPC members scaled by srp_skills 'criminal' level
    maxSlotsByLevel = {
        { minLevel = 6, slots = 4 },
        { minLevel = 3, slots = 3 },
        { minLevel = 1, slots = 2 },
    },

    roles = {
        {
            id = 'lookout',
            label = 'Street Lookout',
            description = 'Unarmed runner who follows you and keeps watch on your corner.',
            cost = 350,
            minLevel = 1,
            health = 200,
            armor = 0,
            weapon = nil,
            models = { 'g_m_y_famca_01', 'g_m_y_famdnf_01', 'a_m_y_stlat_01' },
            icon = 'eye',
        },
        {
            id = 'muscle',
            label = 'Corner Muscle',
            description = 'Tougher backup carrying a non-droppable bat (defends you if attacked).',
            cost = 650,
            minLevel = 1,
            health = 240,
            armor = 25,
            weapon = 'WEAPON_BAT',
            models = { 'g_m_y_famfor_01', 'g_m_y_mexgoon_01', 'g_m_y_ballaeast_01' },
            icon = 'hand-fist',
        },
        {
            id = 'enforcer',
            label = 'Heavy Enforcer',
            description = 'Seasoned bodyguard carrying a non-droppable sidearm (defensive stance only).',
            cost = 1200,
            minLevel = 1,
            health = 260,
            armor = 50,
            weapon = 'WEAPON_PISTOL',
            models = { 'g_m_y_ballasout_01', 'g_m_y_mexgoon_03', 'g_m_y_salvagoon_01' },
            icon = 'shield-halved',
        },
    },

    recruiters = {
        { id = 'grove', label = 'Grove Street Crew Contact', coords = vec3(96.2, -1932.5, 20.8), heading = 320.0, model = 'g_m_y_famfor_01' },
        { id = 'vespucci', label = 'Vespucci Canals Crew Contact', coords = vec3(-1101.8, -1263.4, 5.2), heading = 30.0, model = 'g_m_y_mexgoon_02' },
        { id = 'sandy', label = 'Sandy Shores Crew Contact', coords = vec3(1734.6, 3709.1, 34.1), heading = 200.0, model = 'g_m_y_lost_02' },
    },
}
