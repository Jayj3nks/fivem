-- SPDX-License-Identifier: GPL-3.0-or-later
-- Shared configuration for srp_crew (San Andreas-style street NPC crew recruitment).

SRPCrewConfig = {
    command = 'squad',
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
            label = 'Street Homie',
            description = 'Recruit right off the block — unarmed runner who follows & guards your corner.',
            cost = 150,
            minLevel = 1,
            health = 200,
            armor = 0,
            weapon = nil,
            icon = 'user-plus',
        },
        {
            id = 'muscle',
            label = 'Corner Muscle (Bat)',
            description = 'Hands them a non-droppable bat & extra grit to back you up if attacked.',
            cost = 400,
            minLevel = 1,
            health = 240,
            armor = 25,
            weapon = 'WEAPON_BAT',
            icon = 'hand-fist',
        },
        {
            id = 'enforcer',
            label = 'Heavy Enforcer (Pistol)',
            description = 'Equips a non-droppable sidearm & vest — defensive stance (backs you up in fights).',
            cost = 800,
            minLevel = 1,
            health = 260,
            armor = 50,
            weapon = 'WEAPON_PISTOL',
            icon = 'shield-halved',
        },
    },
}
