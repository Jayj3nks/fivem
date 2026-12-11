-- SPDX-License-Identifier: GPL-3.0-or-later
-- Shared configuration for srp_arenas (Workstream I).
-- MUST remain disabled (arenasEnabled = false) until full 2-player OneSync routing-bucket,
-- weapon/inventory, voice, damage, dispatch, disconnect, and resource-restart isolation pass.

SRPArenasConfig = {
    featureFlag = 'arenasEnabled',
    command = 'arena',
    bucketBase = 4100,
    maxLobbies = 16,
    maxPlayersPerLobby = 12,
    defaultReturnCoords = { x = 198.4, y = -935.2, z = 30.7 },

    modes = {
        dm = { label = 'Deathmatch (FFA)', spawn = vec3(-262.0, -2016.2, 30.1) },
        tdm = { label = 'Team Deathmatch', spawn = vec3(2446.5, 4976.8, 46.8) },
        ctf = { label = 'Capture the Flag', spawn = vec3(1062.4, -2396.5, 30.2) },
        pursuit = { label = 'Pursuit Challenge', spawn = vec3(-1640.0, -2980.0, 13.9) },
    },
}
