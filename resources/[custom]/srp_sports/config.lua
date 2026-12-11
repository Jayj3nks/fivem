-- Shared config for srp_sports (Bowling, 8-Ball Pool, Golf, Basketball, Tennis).
-- 100% original GPL-3.0-or-later code with offline NUI Canvas (zero external CDNs).

SRPSportsConfig = {
    command = 'sports',
    tournamentCommand = 'tourney',
    tournamentFlag = 'competitiveTournamentsEnabled',
    paidTournamentFlag = 'paidTournamentsEnabled', -- Separate hard lock for buy_in > 0 competitions
    tournamentMaxDurationSec = 3600,
    replaySupportedSports = { bowling = true, golf = true },
    golfPars = { 3, 4, 3, 5, 4, 3, 4, 5, 4 },
    maxBuyIn = 5000,
    minPlayers = 2,
    maxPlayers = 8,

    sports = {
        bowling = {
            label = 'Bowling (10 Frames)',
            fee = 50,
            maxScore = 300, -- Perfect game cap
            minDurationMs = 4000,
            maxScorePerSec = 25,
            unit = 'pts',
            icon = 'bowling-ball',
            blip = { sprite = 106, color = 26, scale = 0.72 },
            venues = {
                { id = 'bowl_pier',   label = 'Del Perro Lanes Bowling', coords = vec3(-1642.5, -1085.2, 13.0), radius = 18.0 },
                { id = 'bowl_mirror', label = 'Mirror Park Bowling Alley', coords = vec3(754.8, -777.4, 26.3), radius = 18.0 },
            },
        },
        pool = {
            label = '8-Ball Pool / Billiards',
            fee = 35,
            maxScore = 1500,
            minDurationMs = 4000,
            maxScorePerSec = 90,
            unit = 'pts',
            icon = 'circle-dot',
            blip = { sprite = 93, color = 2, scale = 0.68 },
            venues = {
                { id = 'pool_yellowjack', label = 'Yellow Jack Inn Pool Table', coords = vec3(1986.2, 3051.4, 47.2), radius = 16.0 },
                { id = 'pool_tequilala',  label = 'Tequi-la-la Billiards Lounge', coords = vec3(-560.4, 279.6, 82.2), radius = 16.0 },
                { id = 'pool_bahama',     label = 'Bahama Mamas Pool Corner', coords = vec3(-1393.5, -604.2, 30.3), radius = 18.0 },
            },
        },
        golf = {
            label = 'Los Santos Golf (9 Holes)',
            fee = 75,
            maxScore = 54, -- Stableford points max (6 per hole x 9)
            minDurationMs = 5000,
            maxScorePerSec = 8,
            unit = 'pts',
            icon = 'golf-ball-tee',
            blip = { sprite = 109, color = 2, scale = 0.78 },
            venues = {
                { id = 'golf_club', label = 'Los Santos Golf Club Tee', coords = vec3(-1367.8, 56.4, 54.1), radius = 26.0 },
            },
        },
        basketball = {
            label = 'Basketball 3-Point Shootout',
            fee = 20,
            maxScore = 120,
            minDurationMs = 4000,
            maxScorePerSec = 15,
            unit = 'pts',
            icon = 'basketball',
            blip = { sprite = 311, color = 47, scale = 0.72 },
            venues = {
                { id = 'bball_vespucci',    label = 'Vespucci Beach Courts', coords = vec3(-1275.4, -1529.2, 4.3), radius = 22.0 },
                { id = 'bball_chamberlain', label = 'Chamberlain Hills Court', coords = vec3(-218.2, -1610.5, 34.8), radius = 22.0 },
            },
        },
        tennis = {
            label = 'Tennis Rally Match',
            fee = 25,
            maxScore = 2500,
            minDurationMs = 4000,
            maxScorePerSec = 140,
            unit = 'pts',
            icon = 'table-tennis-paddle-ball',
            blip = { sprite = 122, color = 5, scale = 0.72 },
            venues = {
                { id = 'tennis_vespucci', label = 'Vespucci Tennis Courts', coords = vec3(-1173.4, -1622.8, 4.4), radius = 24.0 },
                { id = 'tennis_richman',  label = 'Richman Hotel Tennis Court', coords = vec3(-1236.2, 332.5, 71.2), radius = 24.0 },
            },
        },
    },
}
