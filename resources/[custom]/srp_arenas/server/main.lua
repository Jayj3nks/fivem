-- SPDX-License-Identifier: GPL-3.0-or-later
-- Server-authoritative isolated routing-bucket lobby scaffold (Workstream I).
-- Hard-gated OFF by srp_config 'arenasEnabled'. Zero mutations to RP wallet or ox_inventory.
-- Restores original routing bucket and pre-entry coordinates on leave, unload, drop, stop, and relog crash recovery.

local lobbies = {}       -- [lobbyId] = { id, mode, title, hostSrc, hostCid, bucket, joinCode, maxPlayers, members = { [src] = 'player'|'spectator' } }
local playerLobby = {}   -- [src] = lobbyId
local playerCidMap = {}  -- [src] = citizenid (retained until disconnect cleanup even if qbx_core drops player first)
local nextLobbyId = 1

local function isEnabled()
    local ok, val = pcall(function()
        return exports.srp_config and exports.srp_config:GetFeatureFlag(SRPArenasConfig.featureFlag or 'arenasEnabled')
    end)
    return ok and val == true
end

local function setArenaStateBag(src, inArena, mode, role)
    if type(Player) ~= 'function' then return end
    pcall(function()
        local st = Player(src).state
        if st and st.set then
            st:set('srp:inArena', inArena == true, true)
            st:set('srp:arenaMode', inArena and mode or nil, true)
            st:set('srp:arenaRole', inArena and role or nil, true)
        end
    end)
end

local function setBucketSafe(src, bucket)
    if type(SetPlayerRoutingBucket) == 'function' then
        pcall(SetPlayerRoutingBucket, src, bucket)
    end
end

local function getBucketSafe(src)
    if type(GetPlayerRoutingBucket) == 'function' then
        local ok, b = pcall(GetPlayerRoutingBucket, src)
        if ok and type(b) == 'number' then return b end
    end
    return 0
end

local function allocateBucket()
    local used = {}
    for _, l in pairs(lobbies) do used[l.bucket] = true end
    local base = SRPArenasConfig.bucketBase or 4100
    for offset = 0, (SRPArenasConfig.maxLobbies or 16) - 1 do
        local candidate = base + offset
        if not used[candidate] then return candidate end
    end
    return nil
end

local function countMembers(lobby)
    local n = 0
    for _ in pairs(lobby.members) do n = n + 1 end
    return n
end

local function saveSnapshot(src, cid, lobbyId)
    local origBucket = getBucketSafe(src)
    local def = SRPArenasConfig.defaultReturnCoords
    local px, py, pz = def.x, def.y, def.z
    local ped = GetPlayerPed(src)
    if ped and ped ~= 0 and DoesEntityExist(ped) then
        local c = GetEntityCoords(ped)
        px, py, pz = c.x, c.y, c.z
    end
    MySQL.query.await(
        'INSERT INTO `srp_arena_snapshots` (`citizenid`, `orig_bucket`, `pos_x`, `pos_y`, `pos_z`, `lobby_id`) VALUES (?, ?, ?, ?, ?, ?) ON DUPLICATE KEY UPDATE `orig_bucket` = VALUES(`orig_bucket`), `pos_x` = VALUES(`pos_x`), `pos_y` = VALUES(`pos_y`), `pos_z` = VALUES(`pos_z`), `lobby_id` = VALUES(`lobby_id`)',
        { cid, origBucket, px, py, pz, lobbyId }
    )
    return { orig_bucket = origBucket, pos_x = px, pos_y = py, pos_z = pz }
end

local function restorePlayerFromSnapshot(src, cidOverride, notifyReason, preserveSnapshotForRelog)
    local s = tonumber(src)
    local lobbyId = s and playerLobby[s] or nil
    local mappedCid = s and playerCidMap[s] or nil
    if s then
        playerLobby[s] = nil
        playerCidMap[s] = nil
        if lobbyId and lobbies[lobbyId] then
            lobbies[lobbyId].members[s] = nil
            if countMembers(lobbies[lobbyId]) == 0 then
                lobbies[lobbyId] = nil
            end
        end
    end
    local cid = cidOverride or mappedCid
    if not cid and s then
        local p = exports.qbx_core and exports.qbx_core:GetPlayer(s) or nil
        cid = p and p.PlayerData and p.PlayerData.citizenid or nil
    end
    local snap = cid and MySQL.single.await(
        'SELECT `orig_bucket`, `pos_x`, `pos_y`, `pos_z` FROM `srp_arena_snapshots` WHERE `citizenid` = ?',
        { cid }
    ) or nil
    if s then
        setBucketSafe(s, snap and tonumber(snap.orig_bucket) or 0)
        setArenaStateBag(s, false, nil, nil)
        if snap and not preserveSnapshotForRelog then
            TriggerClientEvent('srp_arenas:client:exitRestore', s, {
                coords = { x = tonumber(snap.pos_x) or 198.4, y = tonumber(snap.pos_y) or -935.2, z = tonumber(snap.pos_z) or 30.7 },
                reason = notifyReason,
            })
        end
    end
    if cid and snap and not preserveSnapshotForRelog then
        MySQL.update.await('DELETE FROM `srp_arena_snapshots` WHERE `citizenid` = ?', { cid })
        return true, snap
    end
    return snap ~= nil, snap
end

local function enterLobby(src, lobby, role)
    local p = exports.qbx_core:GetPlayer(src)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end
    if playerLobby[src] then return { ok = false, message = 'Leave your current arena lobby first.' } end
    if countMembers(lobby) >= lobby.maxPlayers then return { ok = false, message = 'Arena lobby is full.' } end

    local snap = saveSnapshot(src, cid, lobby.id)
    if not snap then return { ok = false, message = 'Could not save pre-entry state snapshot.' } end

    lobby.members[src] = role
    playerLobby[src] = lobby.id
    playerCidMap[src] = cid
    setBucketSafe(src, lobby.bucket)
    setArenaStateBag(src, true, lobby.mode, role)
    local mdef = SRPArenasConfig.modes[lobby.mode]
    TriggerClientEvent('srp_arenas:client:enterIsolated', src, {
        lobbyId = lobby.id,
        mode = lobby.mode,
        role = role,
        bucket = lobby.bucket,
        spawn = { x = mdef.spawn.x, y = mdef.spawn.y, z = mdef.spawn.z },
    })
    return {
        ok = true,
        lobbyId = lobby.id,
        bucket = lobby.bucket,
        role = role,
        message = ('Entered isolated %s lobby #%d (bucket %d, %s). RP inventory/wallet untouched.'):format(mdef.label, lobby.id, lobby.bucket, role),
    }
end

MySQL.ready(function()
    local ok, err = pcall(function()
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_arena_snapshots` (
                `citizenid` VARCHAR(50) NOT NULL,
                `orig_bucket` INT NOT NULL DEFAULT 0,
                `pos_x` DOUBLE NOT NULL DEFAULT 198.4,
                `pos_y` DOUBLE NOT NULL DEFAULT -935.2,
                `pos_z` DOUBLE NOT NULL DEFAULT 30.7,
                `lobby_id` INT UNSIGNED NOT NULL DEFAULT 0,
                `entered_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (`citizenid`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_arena_stats` (
                `citizenid` VARCHAR(50) NOT NULL,
                `player_name` VARCHAR(80) NOT NULL,
                `elo` INT NOT NULL DEFAULT 1000,
                `wins` INT UNSIGNED NOT NULL DEFAULT 0,
                `losses` INT UNSIGNED NOT NULL DEFAULT 0,
                `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (`citizenid`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
    end)
    if ok then
        print('[srp_arenas] Ready (LOCKED OFF by default via arenasEnabled until 2-player isolation test passes).')
    else
        print('[srp_arenas] WARNING: Schema init failed: ' .. tostring(err))
    end
end)

lib.callback.register('srp_arenas:getLobbies', function(source)
    if not isEnabled() then
        return { enabled = false, message = 'Competitive arenas are disabled pending 2-player isolation testing.' }
    end
    local list = {}
    for _, l in pairs(lobbies) do
        list[#list + 1] = {
            id = l.id,
            mode = l.mode,
            title = l.title,
            isPrivate = l.joinCode ~= nil,
            players = countMembers(l),
            maxPlayers = l.maxPlayers,
        }
    end
    table.sort(list, function(a, b) return a.id < b.id end)
    return {
        enabled = true,
        inLobbyId = playerLobby[source],
        lobbies = list,
    }
end)

lib.callback.register('srp_arenas:createLobby', function(source, rawMode, rawTitle, rawMaxPlayers, rawJoinCode)
    if not isEnabled() then
        return { ok = false, message = 'Competitive arenas are disabled pending 2-player isolation testing.' }
    end
    if not exports.srp_security:CheckRateLimit(source, 'arena:action') then
        return { ok = false, message = 'Slow down.' }
    end
    if type(rawMode) ~= 'string' or not SRPArenasConfig.modes[rawMode] then
        return { ok = false, message = 'Mode must be dm, tdm, ctf, or pursuit.' }
    end
    local okT, title = exports.srp_security:AssertString(rawTitle, 3, 48)
    if not okT then return { ok = false, message = 'Lobby title must be 3–48 characters.' } end
    local bucket = allocateBucket()
    if not bucket then return { ok = false, message = 'Maximum active arena buckets reached.' } end
    local p = exports.qbx_core:GetPlayer(source)
    local cid = p and p.PlayerData and p.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end
    local joinCode = nil
    if type(rawJoinCode) == 'string' and rawJoinCode ~= '' then
        local clean = rawJoinCode:gsub('[^%w]', ''):upper():sub(1, 12)
        if #clean >= 4 then joinCode = clean end
    end
    local maxP = math.max(2, math.min(SRPArenasConfig.maxPlayersPerLobby or 12, math.floor(tonumber(rawMaxPlayers) or 8)))
    local id = nextLobbyId
    nextLobbyId = nextLobbyId + 1
    lobbies[id] = {
        id = id,
        mode = rawMode,
        title = title,
        hostSrc = source,
        hostCid = cid,
        bucket = bucket,
        joinCode = joinCode,
        maxPlayers = maxP,
        members = {},
    }
    local res = enterLobby(source, lobbies[id], 'player')
    if not res.ok then lobbies[id] = nil end
    return res
end)

lib.callback.register('srp_arenas:joinLobby', function(source, rawLobbyId, rawJoinCode, spectate)
    if not isEnabled() then
        return { ok = false, message = 'Competitive arenas are disabled pending 2-player isolation testing.' }
    end
    if not exports.srp_security:CheckRateLimit(source, 'arena:action') then
        return { ok = false, message = 'Slow down.' }
    end
    local okId, id = exports.srp_security:AssertPositiveInt(tonumber(rawLobbyId))
    local lobby = okId and lobbies[id] or nil
    if not lobby then return { ok = false, message = 'Arena lobby not found.' } end
    if lobby.joinCode and tostring(rawJoinCode or ''):upper() ~= lobby.joinCode then
        return { ok = false, message = 'Invalid private lobby code.' }
    end
    return enterLobby(source, lobby, spectate == true and 'spectator' or 'player')
end)

lib.callback.register('srp_arenas:leaveLobby', function(source)
    if not playerLobby[source] then
        return { ok = false, message = 'You are not in an arena lobby.' }
    end
    restorePlayerFromSnapshot(source, nil, 'Exited arena cleanly.')
    return { ok = true, bucket = getBucketSafe(source), message = 'Returned to main city state cleanly.' }
end)

-- Crash / reconnect recovery: ALWAYS runs even if arenasEnabled was later toggled OFF
AddEventHandler('QBCore:Server:PlayerLoaded', function(player)
    local src = type(player) == 'table' and player.PlayerData and player.PlayerData.source or tonumber(player)
    local cid = type(player) == 'table' and player.PlayerData and player.PlayerData.citizenid or nil
    if src and cid then
        restorePlayerFromSnapshot(src, cid, 'Recovered pre-arena position after reconnect.')
    end
end)

AddEventHandler('QBCore:Server:OnPlayerUnload', function(src)
    restorePlayerFromSnapshot(src, nil, 'Character unloaded — arena state restored.')
end)

AddEventHandler('playerDropped', function()
    -- Reset routing bucket & lobby slot immediately, but retain DB snapshot so next PlayerLoaded restores pre-arena coords
    restorePlayerFromSnapshot(source, nil, nil, true)
end)

AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    local sources = {}
    for src in pairs(playerLobby) do sources[#sources + 1] = src end
    for i = 1, #sources do
        restorePlayerFromSnapshot(sources[i], nil, 'Arena stopped — restored to main city.', false)
    end
    lobbies = {}
    playerLobby = {}
    playerCidMap = {}
end)

exports('IsInArena', function(src)
    return playerLobby[tonumber(src)] ~= nil
end)
