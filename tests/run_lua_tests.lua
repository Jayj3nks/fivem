-- Executable Lua 5.3 unit test suite covering all 17 srp_* custom modules.
-- Executed via Node + fengari (.local/tools/fengari) or standard lua5.3/5.4 binary.

local passed = 0
local failed = 0

local function assertEq(actual, expected, label)
    if actual == expected then
        passed = passed + 1
    else
        failed = failed + 1
        print(string.format('  FAIL [%s]: expected=%s, actual=%s', label, tostring(expected), tostring(actual)))
    end
end

local function assertTrue(cond, label)
    assertEq(cond == true, true, label)
end

-- ============================================================================
-- FiveM / Qbox / ox_lib / oxmysql minimal deterministic mocks
-- ============================================================================
local mockConvars = {}
local mockGameTimer = 1000
local mockResourceStates = {
    qbx_core = 'started',
    ox_inventory = 'started',
    qbx_vehiclekeys = 'started',
    ['Renewed-Banking'] = 'started',
    knb_cad = 'missing',
    KNB_CAD = 'missing',
}
GlobalState = {}
local mockVehicles = {}
local nextMockVehId = 9000
local mockEntityStates = {}
local mockKeysGiven = {}
local mockSocietyAccounts = { mechanic = 1000 }
local mockSocietyTx = {}
local mockCadCalls = {}
local mockFailAddItemName = nil
local mockCanCarry = true
local mockCurrentResource = 'srp_config'
local mockInvokingResource = nil
local mockExports = {}
local mockEvents = {}
local mockCommands = {}
local mockCallbacks = {}
local mockClientEventsSent = {}
local mockDroppedPlayers = {}
local mockPeds = {}
local mockPlayers = {}
local mockInventory = {}
local mockAce = {}

-- In-memory onboarding table mimicking MariaDB atomic conditional UPDATE
local mockDb = {
    onboarding = {},
    audit = {},
    reports = {},
    skills = {},
    tracks = {},
    arcade = {},
    telemetry = {},
    seasonal = {},
    civic = {},
    turfs = {},
    dockets = {},
    sports = {},
    families = {},
    familyMembers = {},
}

-- Minimal vector3 support (supports #(a - b) magnitude operator via metatable)
local vec3mt
vec3mt = {
    __sub = function(a, b)
        return setmetatable({ x = a.x - b.x, y = a.y - b.y, z = a.z - b.z }, vec3mt)
    end,
    __len = function(a)
        return math.sqrt(a.x * a.x + a.y * a.y + a.z * a.z)
    end,
}
function vector3(x, y, z)
    return setmetatable({ x = x, y = y, z = z }, vec3mt)
end
vec3 = vector3
function vector4(x, y, z, w)
    return setmetatable({ x = x, y = y, z = z, w = w or 0.0 }, vec3mt)
end
vec4 = vector4

-- Tiny JSON encode/decode sufficient for test assertions (flat/nested maps & arrays)
json = {}
local function escapeJsonStr(s)
    return s:gsub('\\', '\\\\'):gsub('"', '\\"'):gsub('\n', '\\n'):gsub('\r', '\\r')
end
function json.encode(v)
    local t = type(v)
    if v == nil then return 'null' end
    if t == 'boolean' then return v and 'true' or 'false' end
    if t == 'number' then return tostring(v) end
    if t == 'string' then return '"' .. escapeJsonStr(v) .. '"' end
    if t == 'table' then
        local isArr = (#v > 0)
        local parts = {}
        if isArr then
            for i = 1, #v do parts[#parts + 1] = json.encode(v[i]) end
            return '[' .. table.concat(parts, ',') .. ']'
        else
            for k, val in pairs(v) do
                parts[#parts + 1] = '"' .. escapeJsonStr(tostring(k)) .. '":' .. json.encode(val)
            end
            return '{' .. table.concat(parts, ',') .. '}'
        end
    end
    return 'null'
end
function json.decode(str)
    if type(str) ~= 'string' or str == '' or str == '{}' then return {} end
    local res = {}
    for k, v in str:gmatch('"([^"]+)"%s*:%s*(true|false|[%d%.%-]+|"[^"]*")') do
        res[k] = (v == 'true')
    end
    -- Lua patterns don't support | alternation; handle booleans explicitly:
    for k in str:gmatch('"([^"]+)"%s*:%s*true') do res[k] = true end
    for k in str:gmatch('"([^"]+)"%s*:%s*false') do res[k] = false end
    return res
end

function GetConvar(name, defaultVal)
    if mockConvars[name] ~= nil then return tostring(mockConvars[name]) end
    return defaultVal
end
function GetConvarInt(name, defaultVal)
    local v = tonumber(mockConvars[name])
    return v and math.floor(v) or defaultVal
end
function GetGameTimer() return mockGameTimer end
function GetResourceState(name) return mockResourceStates[name] or 'missing' end
function GetCurrentResourceName() return mockCurrentResource end
function GetInvokingResource() return mockInvokingResource end
function GetNumPlayerIndices()
    local c = 0
    for _ in pairs(mockPlayers) do c = c + 1 end
    return c
end
function GetPlayerName(src) return 'Player_' .. tostring(src) end
function GetPlayerIdentifierByType(src, idType)
    if idType == 'license2' then return 'license2:player_' .. tostring(src) end
    return nil
end
function GetPlayerPed(src) return mockPeds[src] and src or 0 end
function DoesEntityExist(ent) return mockPeds[ent] ~= nil or mockVehicles[ent] ~= nil end
function GetEntityCoords(ent) return mockPeds[ent] or (mockVehicles[ent] and mockVehicles[ent].coords) end
function CreateVehicleServerSetter(model, vtype, x, y, z, w)
    nextMockVehId = nextMockVehId + 1
    local id = nextMockVehId
    mockVehicles[id] = { id = id, model = model, vtype = vtype, coords = vector3(x, y, z), heading = w or 0.0, plate = 'MOCK0001' }
    mockEntityStates[id] = {}
    return id
end
function SetVehicleNumberPlateText(ent, plate)
    if mockVehicles[ent] then mockVehicles[ent].plate = plate end
end
function NetworkGetNetworkIdFromEntity(ent) return ent end
function DeleteEntity(ent) mockVehicles[ent] = nil end
function Entity(ent)
    mockEntityStates[ent] = mockEntityStates[ent] or {}
    return {
        state = {
            set = function(_, k, v)
                mockEntityStates[ent][k] = v
            end,
        },
    }
end
function IsPlayerAceAllowed(src, perm) return mockAce[src .. ':' .. perm] == true end
function DropPlayer(src, reason) mockDroppedPlayers[#mockDroppedPlayers + 1] = { src = src, reason = reason } end
function CreateThread(fn) fn() end
function AddEventHandler(name, fn)
    mockEvents[name] = mockEvents[name] or {}
    mockEvents[name][#mockEvents[name] + 1] = fn
end
function RegisterCommand(name, fn, restricted)
    mockCommands[name] = { fn = fn, restricted = restricted }
end
function TriggerClientEvent(name, target, payload)
    mockClientEventsSent[#mockClientEventsSent + 1] = { name = name, target = target, payload = payload }
end

local function makeExportProxy(resName)
    return setmetatable({}, {
        __index = function(_, fnName)
            return function(_, ...)
                local fn = mockExports[resName] and mockExports[resName][fnName]
                assert(fn, 'Missing export ' .. resName .. ':' .. fnName)
                return fn(...)
            end
        end,
    })
end

exports = setmetatable({}, {
    __call = function(_, fnName, fn)
        mockExports[mockCurrentResource] = mockExports[mockCurrentResource] or {}
        mockExports[mockCurrentResource][fnName] = fn
    end,
    __index = function(_, resName)
        return makeExportProxy(resName)
    end,
})

mockExports.qbx_core = {
    GetPlayer = function(src) return mockPlayers[src] end,
    GetQBPlayers = function() return mockPlayers end,
    GetPlayerByCitizenId = function(cid)
        for _, p in pairs(mockPlayers) do
            if p.PlayerData and p.PlayerData.citizenid == cid then return p end
        end
        return nil
    end,
}
mockExports.qbx_vehiclekeys = {
    GiveKeys = function(src, veh, skipNotif)
        mockKeysGiven[#mockKeysGiven + 1] = { src = src, veh = veh, skip = skipNotif }
        return true
    end,
}
mockExports['Renewed-Banking'] = {
    GetJobAccount = function(job) return mockSocietyAccounts[job] ~= nil end,
    addAccountMoney = function(job, amt)
        if mockSocietyAccounts[job] == nil then return false end
        mockSocietyAccounts[job] = mockSocietyAccounts[job] + amt
        return true
    end,
    handleTransaction = function(acct, title, amt, reason, payer, issuer, ttype)
        mockSocietyTx[#mockSocietyTx + 1] = { acct = acct, amt = amt, reason = reason, ttype = ttype }
        return true
    end,
}
mockExports.knb_cad = {
    CreateCall = function(d)
        mockCadCalls[#mockCadCalls + 1] = d
        return #mockCadCalls
    end,
}
mockExports.ox_inventory = {
    Search = function(src, mode, item)
        if mode == 'count' then
            return (mockInventory[src] and mockInventory[src][item]) or 0
        end
        return 0
    end,
    CanCarryItem = function() return mockCanCarry end,
    AddItem = function(src, item, qty)
        if mockFailAddItemName and item == mockFailAddItemName then return false end
        mockInventory[src] = mockInventory[src] or {}
        mockInventory[src][item] = (mockInventory[src][item] or 0) + (qty or 1)
        return true
    end,
    RemoveItem = function(src, item, qty)
        local cur = (mockInventory[src] and mockInventory[src][item]) or 0
        if cur < qty then return false end
        mockInventory[src][item] = cur - qty
        return true
    end,
}

lib = {
    callback = {
        register = function(name, fn) mockCallbacks[name] = fn end,
    },
}

MySQL = {
    -- Match real oxmysql v2.14.4 behavior: MySQL.ready is a callable table (__call metatable)!
    ready = setmetatable({}, {
        __call = function(_, fn) fn() end,
    }),
    query = {
        await = function(sql, params)
            if sql:find('INSERT IGNORE INTO `srp_onboarding_progress`', 1, true) then
                local cid = params[1]
                if not mockDb.onboarding[cid] then
                    mockDb.onboarding[cid] = {
                        citizenid = cid,
                        completed_steps = params[2] or '{}',
                        skipped = 0,
                        reward_claimed = 0,
                        reward_amount = 0,
                        completed_at = nil,
                    }
                end
            elseif sql:find('INSERT INTO `srp_player_skills`', 1, true) then
                local cid, sk, xp, lvl = params[1], params[2], params[3], params[4]
                mockDb.skills[cid .. ':' .. sk] = { citizenid = cid, skill = sk, xp = xp, level = lvl }
            elseif sql:find('FROM `srp_player_skills`', 1, true) then
                local cid = params[1]
                local out = {}
                for _, row in pairs(mockDb.skills) do
                    if row.citizenid == cid then out[#out + 1] = row end
                end
                return out
            elseif sql:find('SELECT `id`, `pending_royalties` FROM `srp_music_tracks`', 1, true) then
                local cid = params[1]
                local out = {}
                for _, t in ipairs(mockDb.tracks) do
                    if t.artist_cid == cid and (t.pending_royalties or 0) > 0 then
                        out[#out + 1] = { id = t.id, pending_royalties = t.pending_royalties }
                    end
                end
                return out
            elseif sql:find('FROM `srp_music_tracks`', 1, true) then
                return mockDb.tracks
            elseif sql:find('INSERT IGNORE INTO `srp_seasonal_claims`', 1, true) then
                local k = params[1] .. ':' .. params[2] .. ':' .. params[3]
                mockDb.seasonal[k] = { season_key = params[1], spot_id = params[2], citizenid = params[3] }
            elseif sql:find('FROM `srp_seasonal_claims`', 1, true) then
                local out = {}
                for _, r in pairs(mockDb.seasonal) do
                    if r.season_key == params[1] and r.citizenid == params[2] then out[#out + 1] = r end
                end
                return out
            elseif sql:find('INSERT IGNORE INTO `srp_civic_reputation`', 1, true) then
                if not mockDb.civic[params[1]] then
                    mockDb.civic[params[1]] = { citizenid = params[1], points = 0, positive_actions = 0, bonus_day_key = params[2], bonus_count_today = 0, total_bonuses_earned = 0 }
                end
            elseif sql:find('INSERT INTO `srp_civic_reputation`', 1, true) then
                mockDb.civic[params[1]] = {
                    citizenid = params[1], points = params[2], positive_actions = params[3],
                    bonus_day_key = params[4], bonus_count_today = params[5], total_bonuses_earned = params[6],
                }
            elseif sql:find('INSERT IGNORE INTO `srp_turf_zones`', 1, true) then
                if not mockDb.turfs[params[1]] then
                    mockDb.turfs[params[1]] = { zone_id = params[1], label = params[2], owner_gang = params[3], owner_label = params[4], captures_count = 0, cooldown_until_unix = 0 }
                end
            elseif sql:find('FROM `srp_turf_zones`', 1, true) then
                local out = {}
                for _, r in pairs(mockDb.turfs) do out[#out + 1] = r end
                return out
            elseif sql:find('FROM `srp_court_dockets`', 1, true) then
                return mockDb.dockets
            elseif sql:find('FROM `srp_sports_stats`', 1, true) then
                local sid = params[1]
                local out = {}
                for _, r in ipairs(mockDb.sports) do if r.sport_id == sid then out[#out + 1] = r end end
                return out
            elseif sql:find('INSERT INTO `srp_family_members`', 1, true) then
                mockDb.familyMembers[params[1]] = {
                    citizenid = params[1], family_id = params[2], member_name = params[3], relation_tag = params[4],
                    is_owner = sql:find(', 1)', 1, true) and 1 or 0,
                }
            elseif sql:find('FROM `srp_family_members` WHERE `family_id`', 1, true) then
                local fid = params[1]
                local out = {}
                for _, m in pairs(mockDb.familyMembers) do if m.family_id == fid then out[#out + 1] = m end end
                return out
            elseif sql:find('FROM `srp_arcade_scores`', 1, true) then
                local gid = params[1]
                local out = {}
                for _, r in ipairs(mockDb.arcade) do
                    if r.game_id == gid then out[#out + 1] = r end
                end
                return out
            elseif sql:find('FROM `srp_player_reports`', 1, true) then
                local out = {}
                for i = #mockDb.reports, 1, -1 do
                    local r = mockDb.reports[i]
                    if r.status == 'open' or r.status == 'claimed' then
                        out[#out + 1] = r
                    end
                end
                return out
            end
            return {}
        end,
    },
    single = {
        await = function(sql, params)
            if sql:find('FROM `srp_onboarding_progress`', 1, true) then
                return mockDb.onboarding[params[1]]
            elseif sql:find('FROM `srp_player_skills`', 1, true) then
                return mockDb.skills[params[1] .. ':' .. params[2]]
            elseif sql:find('SUM(`pending_royalties`)', 1, true) then
                local cid = params[1]
                local sum = 0
                for _, t in ipairs(mockDb.tracks) do
                    if t.artist_cid == cid then sum = sum + (t.pending_royalties or 0) end
                end
                return { total_pending = sum }
            elseif sql:find('FROM `srp_music_tracks`', 1, true) then
                return mockDb.tracks[params[1]]
            elseif sql:find('SELECT COUNT(*) AS cnt FROM `srp_seasonal_claims`', 1, true) then
                local cnt = 0
                for _, r in pairs(mockDb.seasonal) do
                    if r.season_key == params[1] and r.citizenid == params[2] then cnt = cnt + 1 end
                end
                return { cnt = cnt }
            elseif sql:find('FROM `srp_seasonal_claims`', 1, true) then
                return mockDb.seasonal[params[1] .. ':' .. params[2] .. ':' .. params[3]]
            elseif sql:find('FROM `srp_civic_reputation`', 1, true) then
                return mockDb.civic[params[1]]
            elseif sql:find('FROM `srp_turf_zones`', 1, true) then
                return mockDb.turfs[params[1]]
            elseif sql:find('SELECT COUNT(*) AS cnt FROM `srp_family_members`', 1, true) then
                local cnt = 0
                for _, m in pairs(mockDb.familyMembers) do if m.family_id == params[1] then cnt = cnt + 1 end end
                return { cnt = cnt }
            elseif sql:find('FROM `srp_family_members` WHERE `citizenid`', 1, true) then
                return mockDb.familyMembers[params[1]]
            elseif sql:find('FROM `srp_families` WHERE LOWER(`name`)', 1, true) then
                local needle = string.lower(params[1])
                for _, f in pairs(mockDb.families) do if string.lower(f.name) == needle then return f end end
                return nil
            elseif sql:find('FROM `srp_families` WHERE `owner_cid`', 1, true) then
                for _, f in pairs(mockDb.families) do if f.owner_cid == params[1] then return f end end
                return nil
            elseif sql:find('FROM `srp_families` WHERE `id`', 1, true) then
                return mockDb.families[params[1]]
            end
            return nil
        end,
    },
    update = {
        await = function(sql, params)
            if sql:find('SET `reward_claimed` = 1', 1, true) then
                local reward, cid = params[1], params[2]
                local row = mockDb.onboarding[cid]
                if row and row.reward_claimed == 0 and row.skipped == 0 then
                    row.reward_claimed = 1
                    row.reward_amount = reward
                    row.completed_at = '2026-12-06'
                    return 1
                end
                return 0
            elseif sql:find('SET `reward_claimed` = 0', 1, true) then
                local cid = params[1]
                local row = mockDb.onboarding[cid]
                if row then
                    row.reward_claimed = 0
                    row.reward_amount = 0
                    return 1
                end
                return 0
            elseif sql:find('SET `skipped` = 1', 1, true) then
                local cid = params[1]
                local row = mockDb.onboarding[cid]
                if row and row.reward_claimed == 0 then
                    row.skipped = 1
                    return 1
                end
                return 0
            elseif sql:find('SET `completed_steps` = ?', 1, true) then
                local encoded, cid = params[1], params[2]
                local row = mockDb.onboarding[cid]
                if row then
                    row.completed_steps = encoded
                    if sql:find('completed_at', 1, true) then row.completed_at = '2026-12-06' end
                    return 1
                end
                return 0
            elseif sql:find('UPDATE `srp_player_reports` SET `status` = ?, `claimed_by_cid` = ?, `claimed_by_name` = ?', 1, true) then
                local st, scid, sname, id = params[1], params[2], params[3], params[4]
                local r = mockDb.reports[id]
                if r and r.status == 'open' then
                    r.status = st; r.claimed_by_cid = scid; r.claimed_by_name = sname
                    return 1
                end
                return 0
            elseif sql:find('`pending_royalties` = `pending_royalties` + ?', 1, true) and sql:find('`streams`', 1, true) then
                local amt, pend, tid = params[1], params[2], params[3]
                local t = mockDb.tracks[tid]
                if t then t.streams = t.streams + 1; t.royalties_earned = t.royalties_earned + amt; t.pending_royalties = (t.pending_royalties or 0) + pend; return 1 end
                return 0
            elseif sql:find('`pending_royalties` = `pending_royalties` - ?', 1, true) then
                local amt, tid, cid = params[1], params[2], params[3]
                local t = mockDb.tracks[tid]
                if t and t.artist_cid == cid and (t.pending_royalties or 0) >= amt then
                    t.pending_royalties = t.pending_royalties - amt
                    return 1
                end
                return 0
            elseif sql:find('`pending_royalties` = `pending_royalties` + ?', 1, true) then
                local amt, tid = params[1], params[2]
                local t = mockDb.tracks[tid]
                if t then t.pending_royalties = (t.pending_royalties or 0) + amt; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_music_tracks` SET `streams`', 1, true) then
                local amt, tid = params[1], params[2]
                local t = mockDb.tracks[tid]
                if t then t.streams = t.streams + 1; t.royalties_earned = t.royalties_earned + amt; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_turf_zones`', 1, true) then
                local gang, glabel, nextCd, zid, now = params[1], params[2], params[3], params[4], params[5]
                local z = mockDb.turfs[zid]
                if z and (z.cooldown_until_unix or 0) <= now then
                    z.owner_gang = gang; z.owner_label = glabel; z.captures_count = z.captures_count + 1; z.cooldown_until_unix = nextCd
                    return 1
                end
                return 0
            elseif sql:find('UPDATE `srp_court_dockets`', 1, true) then
                local st, hearing, verdict, jname, id = params[1], params[2], params[3], params[4], params[5]
                local d = mockDb.dockets[id]
                if d then
                    d.status = st
                    if hearing then d.hearing_at = hearing end
                    if verdict then d.verdict = verdict end
                    d.judge_name = jname
                    return 1
                end
                return 0
            elseif sql:find('UPDATE `srp_families` SET `notice`', 1, true) then
                local f = mockDb.families[params[2]]
                if f then f.notice = params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_family_members` SET `relation_tag`', 1, true) then
                local m = mockDb.familyMembers[params[3]]
                if m and m.family_id == params[2] then m.relation_tag = params[1]; return 1 end
                return 0
            elseif sql:find('DELETE FROM `srp_family_members` WHERE `family_id` = ? AND `citizenid` = ?', 1, true) then
                local m = mockDb.familyMembers[params[2]]
                if m and m.family_id == params[1] then mockDb.familyMembers[params[2]] = nil; return 1 end
                return 0
            elseif sql:find('DELETE FROM `srp_family_members` WHERE `family_id` = ?', 1, true) then
                local c = 0
                for k, m in pairs(mockDb.familyMembers) do if m.family_id == params[1] then mockDb.familyMembers[k] = nil; c = c + 1 end end
                return c
            elseif sql:find('DELETE FROM `srp_family_members` WHERE `citizenid` = ?', 1, true) then
                if mockDb.familyMembers[params[1]] then mockDb.familyMembers[params[1]] = nil; return 1 end
                return 0
            elseif sql:find('DELETE FROM `srp_families` WHERE `id` = ?', 1, true) then
                if mockDb.families[params[1]] then mockDb.families[params[1]] = nil; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_player_reports` SET `status` = ?, `claimed_by_cid` = COALESCE', 1, true) then
                local st, scid, sname, note, id = params[1], params[2], params[3], params[4], params[5]
                local r = mockDb.reports[id]
                if r and (r.status == 'open' or r.status == 'claimed') then
                    r.status = st; r.claimed_by_cid = r.claimed_by_cid or scid; r.claimed_by_name = r.claimed_by_name or sname; r.resolution_note = note
                    return 1
                end
                return 0
            end
            return 0
        end,
    },
    insert = setmetatable({
        await = function(sql, params)
            if sql:find('INTO `srp_player_reports`', 1, true) then
                local id = #mockDb.reports + 1
                mockDb.reports[id] = {
                    id = id,
                    status = params[1],
                    category = params[2],
                    reporter_source = params[3],
                    reporter_cid = params[4],
                    reporter_name = params[5],
                    reporter_license = params[6],
                    message = params[7],
                }
                return id
            elseif sql:find('INTO `srp_music_tracks`', 1, true) then
                local id = #mockDb.tracks + 1
                mockDb.tracks[id] = {
                    id = id, artist_cid = params[1], artist_name = params[2], label_name = params[3],
                    title = params[4], genre = params[5], quality_score = params[6], streams = 1, royalties_earned = 0, pending_royalties = 0,
                }
                return id
            elseif sql:find('INTO `srp_court_dockets`', 1, true) then
                local id = #mockDb.dockets + 1
                mockDb.dockets[id] = {
                    id = id, case_number = params[1], case_type = params[2], status = params[3], title = params[4],
                    filer_cid = params[5], filer_name = params[6], filer_role = params[7], defendant_name = params[8],
                    defendant_cid = params[9], summary = params[10], judge_name = params[11], verdict = params[12],
                }
                return id
            elseif sql:find('INTO `srp_sports_stats`', 1, true) then
                local id = #mockDb.sports + 1
                mockDb.sports[id] = { id = id, sport_id = params[1], citizenid = params[2], player_name = params[3], score = params[4], summary = params[5] }
                return id
            elseif sql:find('INTO `srp_families`', 1, true) then
                local id = #mockDb.families + 1
                mockDb.families[id] = { id = id, name = params[1], motto = params[2], owner_cid = params[3], notice = nil }
                return id
            elseif sql:find('INTO `srp_arcade_scores`', 1, true) then
                local id = #mockDb.arcade + 1
                mockDb.arcade[id] = { id = id, game_id = params[1], citizenid = params[2], player_name = params[3], score = params[4] }
                return id
            end
            return 1
        end,
    }, {
        __call = function(_, sql, params)
            if sql:find('INTO `srp_telemetry_economy`', 1, true) then
                mockDb.telemetry[#mockDb.telemetry + 1] = { cid = params[1], dir = params[2], key = params[3], amt = params[4], coop = params[5] }
                return #mockDb.telemetry
            end
            mockDb.audit[#mockDb.audit + 1] = {
                severity = params[1],
                category = params[2],
                rule = params[3],
                source_id = params[4],
                citizenid = params[5],
                license = params[6],
                resource = params[7],
                details = params[8],
            }
            return #mockDb.audit
        end,
    }),
}

-- Silence routine startup prints during tests? Keep minimal output.
local origPrint = print
local capturedPrints = {}
local function loadResource(name, files)
    mockCurrentResource = name
    for _, f in ipairs(files) do
        local chunk, err = loadfile(f)
        assert(chunk, 'Failed loading ' .. f .. ': ' .. tostring(err))
        chunk()
    end
end

-- ============================================================================
-- Load REAL production Lua modules
-- ============================================================================
loadResource('srp_config', {
    'resources/[custom]/srp_config/config/profiles.lua',
    'resources/[custom]/srp_config/shared/main.lua',
    'resources/[custom]/srp_config/server/main.lua',
})
loadResource('srp_security', {
    'resources/[custom]/srp_security/config.lua',
    'resources/[custom]/srp_security/server/audit.lua',
    'resources/[custom]/srp_security/server/ratelimit.lua',
    'resources/[custom]/srp_security/server/validators.lua',
    'resources/[custom]/srp_security/server/main.lua',
})
loadResource('srp_onboarding', {
    'resources/[custom]/srp_onboarding/config.lua',
    'resources/[custom]/srp_onboarding/server/main.lua',
})
loadResource('srp_dispatch_lite', {
    'resources/[custom]/srp_dispatch_lite/config.lua',
    'resources/[custom]/srp_dispatch_lite/server/main.lua',
})
loadResource('srp_reports', {
    'resources/[custom]/srp_reports/config.lua',
    'resources/[custom]/srp_reports/server/main.lua',
})
loadResource('srp_telemetry', {
    'resources/[custom]/srp_telemetry/server/main.lua',
})
mockResourceStates['srp_telemetry'] = 'started'
loadResource('srp_skills', {
    'resources/[custom]/srp_skills/config.lua',
    'resources/[custom]/srp_skills/server/main.lua',
})
loadResource('srp_groups', {
    'resources/[custom]/srp_groups/config.lua',
    'resources/[custom]/srp_groups/server/main.lua',
})
loadResource('srp_activities', {
    'resources/[custom]/srp_activities/config.lua',
    'resources/[custom]/srp_activities/server/main.lua',
})
loadResource('srp_venues', {
    'resources/[custom]/srp_venues/config.lua',
    'resources/[custom]/srp_venues/server/main.lua',
})
loadResource('srp_leisure', {
    'resources/[custom]/srp_leisure/config.lua',
    'resources/[custom]/srp_leisure/server/main.lua',
})
loadResource('srp_civic_rep', {
    'resources/[custom]/srp_civic_rep/config.lua',
    'resources/[custom]/srp_civic_rep/server/main.lua',
})
mockResourceStates['srp_civic_rep'] = 'started'
loadResource('srp_rentals', {
    'resources/[custom]/srp_rentals/config.lua',
    'resources/[custom]/srp_rentals/server/main.lua',
})
loadResource('srp_underworld', {
    'resources/[custom]/srp_underworld/config.lua',
    'resources/[custom]/srp_underworld/server/main.lua',
})
loadResource('srp_doj', {
    'resources/[custom]/srp_doj/config.lua',
    'resources/[custom]/srp_doj/server/main.lua',
})
loadResource('srp_sports', {
    'resources/[custom]/srp_sports/config.lua',
    'resources/[custom]/srp_sports/server/main.lua',
})
loadResource('srp_families', {
    'resources/[custom]/srp_families/config.lua',
    'resources/[custom]/srp_families/server/main.lua',
})

-- ============================================================================
-- 1. srp_config tests
-- ============================================================================
origPrint('\n--- Suite 1: srp_config ---')
assertEq(exports.srp_config:GetActiveProfileName(), 'balanced_community', 'default profile is balanced_community')
assertEq(exports.srp_config:GetJobMultiplier(false), 1.00, 'solo job mult = 1.00x')
assertEq(exports.srp_config:GetJobMultiplier(true), 1.25, 'eligible coop job mult = 1.25x')

mockConvars['srp_flag_coopTrialEnabled'] = 'false'
assertEq(exports.srp_config:GetJobMultiplier(true), 1.00, 'coop mult reverts to 1.00x when coopTrialEnabled=false')
mockConvars['srp_flag_coopTrialEnabled'] = nil

mockConvars['srp_economy_profile'] = 'nonexistent_profile'
assertEq(exports.srp_config:GetActiveProfileName(), 'balanced_community', 'unknown profile falls back safely')
mockConvars['srp_economy_profile'] = 'pressure_economy'
assertEq(exports.srp_config:GetActiveProfileName(), 'pressure_economy', 'valid ConVar switches to pressure_economy')
assertEq(exports.srp_config:GetJobMultiplier(false), 0.75, 'pressure_economy solo mult = 0.75x')
assertEq(exports.srp_config:GetHeistMinPolice('bank'), 5, 'pressure_economy bank minPolice = 5')
assertEq(exports.srp_config:GetHeistMinPolice('unknown_tier'), 4, 'unknown heist tier uses safe default 4')
mockConvars['srp_economy_profile'] = nil

local pCopy = exports.srp_config:GetProfile()
pCopy.economy.starterCash = 9999999
assertEq(exports.srp_config:Get('economy.starterCash'), 2500, 'GetProfile returns deep copy (immutable)')

-- ============================================================================
-- 2. srp_security tests
-- ============================================================================
origPrint('--- Suite 2: srp_security ---')
local okNum, _, errNan = exports.srp_security:AssertFiniteNumber(0 / 0)
assertEq(okNum, false, 'AssertFiniteNumber rejects NaN')
assertEq(errNan, 'expected_finite_number', 'NaN error code')
local okInf = exports.srp_security:AssertFiniteNumber(math.huge)
assertEq(okInf, false, 'AssertFiniteNumber rejects +inf')
local okNInf = exports.srp_security:AssertFiniteNumber(-math.huge)
assertEq(okNInf, false, 'AssertFiniteNumber rejects -inf')
local okRange = exports.srp_security:AssertFiniteNumber(15, 0, 10)
assertEq(okRange, false, 'AssertFiniteNumber enforces maxVal')
local okGood, valGood = exports.srp_security:AssertFiniteNumber(7.5, 0, 10)
assertTrue(okGood and valGood == 7.5, 'AssertFiniteNumber accepts valid value')

local okInt0 = exports.srp_security:AssertPositiveInt(0)
assertEq(okInt0, false, 'AssertPositiveInt rejects 0')
local okIntFloat = exports.srp_security:AssertPositiveInt(2.5)
assertEq(okIntFloat, false, 'AssertPositiveInt rejects float')
local okIntGood, intVal = exports.srp_security:AssertPositiveInt(5, 10)
assertTrue(okIntGood and intVal == 5, 'AssertPositiveInt accepts positive integer')

assertEq(exports.srp_security:SanitizeText('  hi\n\t\rthere\0!  ', 20), 'hi   there !', 'SanitizeText strips control chars and trims')
assertEq(#exports.srp_security:SanitizeText('abcdefghij', 5), 5, 'SanitizeText caps maxLen')

-- Sliding-window rate limit
mockGameTimer = 10000
local a1 = exports.srp_security:CheckRateLimit(10, 'test:rl', { maxHits = 2, windowMs = 5000 })
local a2 = exports.srp_security:CheckRateLimit(10, 'test:rl', { maxHits = 2, windowMs = 5000 })
local a3, retry3 = exports.srp_security:CheckRateLimit(10, 'test:rl', { maxHits = 2, windowMs = 5000 })
assertTrue(a1 and a2 and (not a3) and retry3 > 0, 'rate limit allows 2, rejects 3rd with retryAfterMs')
mockGameTimer = 15001
local a4 = exports.srp_security:CheckRateLimit(10, 'test:rl', { maxHits = 2, windowMs = 5000 })
assertTrue(a4, 'rate limit resets after window expires')

-- OOM bucket cap (64 keys max per player)
local cappedBlocked = false
for i = 1, 70 do
    local ok = exports.srp_security:CheckRateLimit(11, 'dyn_key_' .. i)
    if not ok then cappedBlocked = true; break end
end
assertTrue(cappedBlocked, 'rate limit enforces maxActionKeysPerPlayer = 64 OOM cap')

-- Clear on playerDropped
source = 11
for _, fn in ipairs(mockEvents['playerDropped'] or {}) do fn() end
local afterDrop = exports.srp_security:CheckRateLimit(11, 'dyn_key_after_drop')
assertTrue(afterDrop, 'playerDropped clears player rate-limit buckets')

-- Distance validation
mockPeds[20] = vector3(100.0, 200.0, 30.0)
local nearOk = exports.srp_security:AssertNearCoords(20, vector3(103.0, 204.0, 30.0), 6.0)
assertTrue(nearOk, 'AssertNearCoords accepts 5m <= 6m')
local farOk, _, farErr = exports.srp_security:AssertNearCoords(20, vector3(500.0, 500.0, 30.0), 10.0)
assertEq(farOk, false, 'AssertNearCoords rejects far coords')
assertEq(farErr, 'out_of_range', 'AssertNearCoords returns out_of_range')

-- Job duty check
mockPlayers[20] = { PlayerData = { source = 20, citizenid = 'CID20', job = { name = 'police', onduty = false } } }
local dutyOff, _, dutyErr = exports.srp_security:AssertJobDuty(20, { 'police' }, true)
assertEq(dutyOff, false, 'AssertJobDuty rejects off-duty officer')
assertEq(dutyErr, 'off_duty', 'off_duty reason')
mockPlayers[20].PlayerData.job.onduty = true
local dutyOn = exports.srp_security:AssertJobDuty(20, { 'police' }, true)
assertTrue(dutyOn, 'AssertJobDuty allows on-duty officer')

-- Violation strikes without auto-kick in P0
local strikes = exports.srp_security:RecordViolation(20, 'test_crit', { x = 1 }, 'critical')
assertEq(strikes, 5, 'critical violation adds 5 strikes')
assertEq(#mockDroppedPlayers, 0, 'autoKickOnCritical is OFF in P0')

-- ============================================================================
-- 3. srp_onboarding tests
-- ============================================================================
origPrint('--- Suite 3: srp_onboarding ---')
local bankDeposits = 0
local shouldFailAddMoney = false
mockPlayers[30] = {
    PlayerData = {
        source = 30,
        citizenid = 'CID30',
        job = { name = 'unemployed', onduty = false },
    },
    Functions = {
        AddMoney = function(acct, amount, reason)
            if shouldFailAddMoney then return false end
            if acct == 'bank' then bankDeposits = bankDeposits + amount end
            return true
        end,
    },
}
mockPeds[30] = vector3(0.0, 0.0, 0.0)
mockGameTimer = 50000

-- Invalid step ID
local badStep = mockCallbacks['srp_onboarding:completeStep'](30, 'hack_step;DROP TABLE')
assertEq(badStep.ok, false, 'rejects invalid step id')

-- Premature reward claim logs high violation
local auditBefore = #mockDb.audit
local prem = mockCallbacks['srp_onboarding:claimReward'](30)
assertEq(prem.ok, false, 'rejects premature reward claim')
assertEq(mockDb.audit[#mockDb.audit].severity, 'high', 'premature claim logged as high severity')
assertTrue(#mockDb.audit > auditBefore, 'audit row appended')

-- Step far away rejected
local farBank = mockCallbacks['srp_onboarding:completeStep'](30, 'check_bank')
assertEq(farBank.ok, false, 'rejects check_bank when far from bank')

-- Complete all 5 steps legitimately (coords at City Hall, acknowledge, coords, coords, job)
assertEq(mockCallbacks['srp_onboarding:completeStep'](30, 'get_id').ok, false, 'get_id requires visiting City Services coords')
mockPeds[30] = SRPOnboardingConfig.steps[1].locations[1].coords
assertTrue(mockCallbacks['srp_onboarding:completeStep'](30, 'get_id').ok, 'get_id verified near City Services')
assertTrue(mockCallbacks['srp_onboarding:completeStep'](30, 'open_phone').ok, 'open_phone acknowledged')
mockPeds[30] = SRPOnboardingConfig.steps[3].locations[1].coords
assertTrue(mockCallbacks['srp_onboarding:completeStep'](30, 'check_bank').ok, 'check_bank verified near bank')
mockPeds[30] = SRPOnboardingConfig.steps[4].locations[1].coords
assertTrue(mockCallbacks['srp_onboarding:completeStep'](30, 'visit_garage').ok, 'visit_garage verified near garage')
mockPlayers[30].PlayerData.job.name = 'trucker'
assertTrue(mockCallbacks['srp_onboarding:completeStep'](30, 'try_starter_job').ok, 'try_starter_job verified by trucker job')

-- Rollback when AddMoney fails
mockGameTimer = 90000
shouldFailAddMoney = true
local failClaim = mockCallbacks['srp_onboarding:claimReward'](30)
assertEq(failClaim.ok, false, 'claim fails when AddMoney returns false')
assertEq(mockDb.onboarding['CID30'].reward_claimed, 0, 'reward_claimed rolled back to 0 on payout error')

-- Successful claim once, duplicate blocked
shouldFailAddMoney = false
local goodClaim = mockCallbacks['srp_onboarding:claimReward'](30)
assertTrue(goodClaim.ok and bankDeposits == 1000, 'legitimate claim deposits $1000')
local dupClaim = mockCallbacks['srp_onboarding:claimReward'](30)
assertEq(dupClaim.ok, false, 'duplicate claim rejected')
assertEq(bankDeposits, 1000, 'bank total still $1000 (zero double-claim)')

-- Skip forfeits reward on separate character
mockPlayers[31] = {
    PlayerData = { source = 31, citizenid = 'CID31', job = { name = 'trucker', onduty = true } },
    Functions = { AddMoney = function() return true end },
}
mockCallbacks['srp_onboarding:skip'](31)
local afterSkip = mockCallbacks['srp_onboarding:claimReward'](31)
assertEq(afterSkip.ok, false, 'skipped character cannot claim reward')

-- ============================================================================
-- 4. srp_dispatch_lite tests
-- ============================================================================
origPrint('--- Suite 4: srp_dispatch_lite ---')
mockPlayers = {
    [40] = { PlayerData = { source = 40, citizenid = 'CIV40', charinfo = { firstname = 'Alex', lastname = 'Rivera', phone = '555-0140' }, job = { name = 'trucker', onduty = true } } },
    [41] = { PlayerData = { source = 41, citizenid = 'COP41', job = { name = 'police', onduty = true } } },
    [42] = { PlayerData = { source = 42, citizenid = 'COP42', job = { name = 'police', onduty = false } } },
    [43] = { PlayerData = { source = 43, citizenid = 'EMS43', job = { name = 'ambulance', onduty = true } } },
}
mockPeds[40] = vector3(210.5, -805.2, 30.8)
mockGameTimer = 200000
mockClientEventsSent = {}

-- Short message rejected
local shortCall = exports.srp_dispatch_lite:SubmitCall(40, { 'hi' }, '911')
assertEq(shortCall.ok, false, 'rejects /911 shorter than 4 chars')

-- Valid /911 reaches ONLY on-duty police (41) & EMS (43), never civilian (40) or off-duty cop (42)
mockClientEventsSent = {}
local call1 = exports.srp_dispatch_lite:SubmitCall(40, { 'Car', 'crash\nnear', 'Legion!' }, '911')
assertTrue(call1.ok and call1.respondersNotified == 2, '/911 delivered to exactly 2 on-duty responders')
local alertedTargets = {}
for _, ev in ipairs(mockClientEventsSent) do
    if ev.name == 'srp_dispatch_lite:client:alert' then
        alertedTargets[ev.target] = ev.payload
    end
end
assertTrue(alertedTargets[41] ~= nil and alertedTargets[43] ~= nil, 'on-duty cop & EMS received alert')
assertEq(alertedTargets[40], nil, 'civilian did NOT receive dispatch alert')
assertEq(alertedTargets[42], nil, 'off-duty officer did NOT receive dispatch alert')
assertEq(alertedTargets[41].message, 'Car crash near Legion!', 'dispatch alert sanitized newline')

-- Rate limit: shortCall + call1 consumed the 2 hits per 30s preset, so 3rd attempt is blocked!
local call2 = exports.srp_dispatch_lite:SubmitCall(40, { 'Second', 'valid', 'report' }, '311')
assertEq(call2.ok, false, 'rate limit blocks 3rd call inside 30s window')
assertEq(call2.reason, 'rate_limited', 'returns rate_limited reason')

-- Advance past 30s cooldown & test auto-yield when KNB_CAD is enabled
mockGameTimer = 240000
mockConvars['srp_flag_knbCadTrialEnabled'] = 'true'
local activeFlag, reasonFlag = exports.srp_dispatch_lite:IsActive()
assertEq(activeFlag, false, 'auto-disables when knbCadTrialEnabled=true')
assertEq(reasonFlag, 'knbCadTrialEnabled_flag', 'reports knbCadTrialEnabled_flag reason')
mockConvars['srp_flag_knbCadTrialEnabled'] = nil

mockResourceStates['KNB_CAD'] = 'started'
local activeRes, reasonRes = exports.srp_dispatch_lite:IsActive()
assertEq(activeRes, false, 'auto-disables when KNB_CAD resource is started')
assertEq(reasonRes, 'KNB_CAD', 'reports KNB_CAD reason')
mockResourceStates['KNB_CAD'] = 'missing'

-- ============================================================================
-- 5. srp_reports tests
-- ============================================================================
origPrint('--- Suite 5: srp_reports ---')
mockGameTimer = 350000
mockAce['41:admin'] = true

local shortRep = mockCallbacks['srp_reports:create'](40, 'bug', 'short')
assertEq(shortRep.ok, false, 'rejects report shorter than 8 chars')

local goodRep = mockCallbacks['srp_reports:create'](40, 'invalid_cat', 'Stuck inside garage door after spawning car')
assertTrue(goodRep.ok and goodRep.id == 1, 'creates report #1 successfully')
assertEq(mockDb.reports[1].category, 'general', 'unknown report category safely falls back to general')

-- Rate limit (2 per 60s preset; shortRep + goodRep = 2 hits)
local rlRep = mockCallbacks['srp_reports:create'](40, 'bug', 'Another rapid spam report attempt')
assertEq(rlRep.ok, false, 'report creation rate-limited after 2 attempts in 60s')

-- Non-staff blocked from listing/claiming/closing
assertEq(mockCallbacks['srp_reports:list'](40).ok, false, 'non-staff blocked from listing reports')
assertEq(mockCallbacks['srp_reports:claim'](40, 1).ok, false, 'non-staff blocked from claiming report')
assertEq(mockCallbacks['srp_reports:close'](40, 1, 'fake').ok, false, 'non-staff blocked from closing report')

-- Staff can list, claim once, and close with resolution note
local listRes = mockCallbacks['srp_reports:list'](41)
assertTrue(listRes.ok and #listRes.rows == 1, 'admin sees 1 open report')
assertTrue(mockCallbacks['srp_reports:claim'](41, 1).ok, 'admin claims report #1')
assertEq(mockCallbacks['srp_reports:claim'](41, 1).ok, false, 'duplicate claim rejected')
assertEq(mockCallbacks['srp_reports:close'](41, 1, 'x').ok, false, 'close requires >=3 char resolution note')
assertTrue(mockCallbacks['srp_reports:close'](41, 1, 'Teleported player out of garage door').ok, 'admin closes report #1 with audit note')
assertEq(mockDb.reports[1].status, 'closed', 'report status updated to closed')

-- ============================================================================
-- 6. srp_skills, srp_groups & srp_telemetry tests
-- ============================================================================
origPrint('--- Suite 6: srp_skills / srp_groups / srp_telemetry ---')
local wCash = { [50] = 5000, [51] = 5000 }
local wBank = { [50] = 5000, [51] = 5000 }
local function makeRichPlayer(src, cid, fname)
    return {
        PlayerData = { source = src, citizenid = cid, charinfo = { firstname = fname, lastname = 'Tester' }, job = { name = 'unemployed', onduty = false } },
        Functions = {
            AddMoney = function(acct, amt)
                if acct == 'bank' then wBank[src] = wBank[src] + amt else wCash[src] = wCash[src] + amt end
                return true
            end,
            RemoveMoney = function(acct, amt)
                if acct == 'bank' then
                    if wBank[src] < amt then return false end
                    wBank[src] = wBank[src] - amt; return true
                else
                    if wCash[src] < amt then return false end
                    wCash[src] = wCash[src] - amt; return true
                end
            end,
        },
    }
end
mockPlayers[50] = makeRichPlayer(50, 'CID50', 'Maya')
mockPlayers[51] = makeRichPlayer(51, 'CID51', 'Leo')
mockPeds[50] = vector3(0, 0, 0)
mockPeds[51] = vector3(5, 0, 0)
mockGameTimer = 500000

local xp1 = exports.srp_skills:AddXP(50, 'fishing', 120)
assertTrue(xp1 ~= nil and xp1.level == 2 and xp1.leveledUp, 'fishing leveled up to 2 at 120 XP')
assertEq(exports.srp_skills:GetBonusMultiplier(50, 'fishing'), 1.025, 'level 2 gives 1.025x bonus')
assertEq(exports.srp_skills:AddXP(50, 'fake_skill', 10), nil, 'invalid skill rejected')
assertEq(exports.srp_skills:AddXP(50, 'fishing', 9999), nil, 'oversized XP grant rejected')

-- Co-op crew: solo = 1.00x, 2 nearby crewmates = 1.25x, far crewmate = 1.00x
local mSolo, cSolo = exports.srp_groups:GetEffectiveJobMultiplier(50)
assertTrue(mSolo == 1.00 and not cSolo, 'solo gets 1.00x')
assertTrue(mockCallbacks['srp_groups:create'](50, 'Pier Crew').ok, 'crew created')
assertTrue(mockCallbacks['srp_groups:invite'](50, 51).ok, 'invite sent')
assertTrue(mockCallbacks['srp_groups:respondInvite'](51, true).ok, 'invite accepted')
local mCoop, cCoop = exports.srp_groups:GetEffectiveJobMultiplier(50)
assertTrue(mCoop == 1.25 and cCoop, 'nearby crewmate unlocks 1.25x coop bonus')
mockPeds[51] = vector3(5000, 5000, 0)
local mFar, cFar = exports.srp_groups:GetEffectiveJobMultiplier(50)
assertTrue(mFar == 1.00 and not cFar, 'far-away crewmate reverts to 1.00x')
mockPeds[51] = vector3(5, 0, 0)

-- ============================================================================
-- 7. srp_activities (fishing, mining, farming, hunting)
-- ============================================================================
origPrint('--- Suite 7: srp_activities ---')
-- Buying rod far away rejected
assertEq(mockCallbacks['srp_activities:buyTool'](50, 'srp_fishingrod').ok, false, 'buyTool blocked far from outfitter')
mockPeds[50] = SRPActivitiesConfig.toolShops[1].coords
assertTrue(mockCallbacks['srp_activities:buyTool'](50, 'srp_fishingrod').ok, 'bought fishing rod at outfitter')
-- Fishing far from pier rejected
assertEq(mockCallbacks['srp_activities:completeGather'](50, 'fishing').ok, false, 'fishing blocked outside zone')
-- Move to Del Perro Pier + gather + cooldown check
mockPeds[50] = SRPActivitiesConfig.activities.fishing.zones[1].coords
local catch1 = mockCallbacks['srp_activities:completeGather'](50, 'fishing')
assertTrue(catch1.ok and catch1.qty >= 1, 'gathered fish at Del Perro Pier')
local catchFast = mockCallbacks['srp_activities:completeGather'](50, 'fishing')
assertEq(catchFast.ok, false, 'anti-macro cooldown blocks instant re-gather')
-- Sell at Fish Market with nearby crewmate -> 1.25x coop bonus + telemetry faucet!
mockPeds[50] = SRPActivitiesConfig.activities.fishing.buyer.coords
mockPeds[51] = SRPActivitiesConfig.activities.fishing.buyer.coords
local telBefore = #mockDb.telemetry
local sold = mockCallbacks['srp_activities:sellAll'](50, 'fishing')
assertTrue(sold.ok and sold.totalPay > 0 and sold.isCoop, 'sold fish w/ 1.25x coop bonus')
assertTrue(#mockDb.telemetry > telBefore, 'telemetry recorded faucet row')

-- ============================================================================
-- 8. srp_venues (food hubs, DJ URL safety, music studio & anti-self-tip charts)
-- ============================================================================
origPrint('--- Suite 8: srp_venues ---')
mockPeds[50] = SRPVenuesConfig.venues[1].coords
assertTrue(mockCallbacks['srp_venues:orderItem'](50, 'burgershot', 'srp_gourmet_burger', 2).ok, 'ordered 2 burgers at Burger Shot')
mockPeds[50] = SRPVenuesConfig.venues[3].djBooth.coords
assertEq(mockCallbacks['srp_venues:djControl'](50, 'tequilala', 'play', 'javascript:alert(1)', 0.5).ok, false, 'rejects unsafe non-https DJ URL')
assertTrue(mockCallbacks['srp_venues:djControl'](50, 'tequilala', 'play', 'https://cdn.example.com/set.mp3', 0.99).ok, 'accepts https DJ URL (clamps volume)')
assertTrue(mockCallbacks['srp_venues:djControl'](50, 'tequilala', 'stop').ok, 'stops DJ deck')

mockPeds[50] = SRPVenuesConfig.studios[1].coords
local rec = mockCallbacks['srp_venues:recordTrack'](50, 'record_a', 'LS Nights', 'Hip-Hop', 'Sunset Records')
assertTrue(rec.ok and rec.trackId == 1, 'recorded track #1 onto city charts')
assertEq(mockCallbacks['srp_venues:supportTrack'](50, 1, 100).ok, false, 'blocks self-tipping own track')
local bankBeforeTip = wBank[50]
assertTrue(mockCallbacks['srp_venues:supportTrack'](51, 1, 100).ok, 'fan tipped artist $100 royalty')
assertEq(wBank[50], bankBeforeTip + 100, 'online artist received $100 bank royalty')

-- ============================================================================
-- 9. srp_leisure (arcade session guard & community events)
-- ============================================================================
origPrint('--- Suite 9: srp_leisure ---')
-- Cannot submit score without paid active session!
assertEq(mockCallbacks['srp_leisure:submitScore'](50, 'snake', 500).ok, false, 'rejects spoofed arcade score without session')
mockPeds[50] = SRPLeisureConfig.arcadeLocations[1].coords
assertTrue(mockCallbacks['srp_leisure:startArcade'](50, 'snake').ok, 'started paid Neon Snake session ($25)')
assertEq(mockCallbacks['srp_leisure:submitScore'](50, 'snake', 999999).ok, false, 'rejects out-of-bounds score (>5000)')
assertTrue(mockCallbacks['srp_leisure:startArcade'](50, 'snake').ok, 'started 2nd Neon Snake session')
assertTrue(mockCallbacks['srp_leisure:submitScore'](50, 'snake', 350).ok, 'saved valid arcade score 350')
assertEq(#mockCallbacks['srp_leisure:getLeaderboard'](50, 'snake'), 1, 'leaderboard returns 1 saved score')

local evRes = mockCallbacks['srp_leisure:createEvent'](50, 'Pier Car Meet', 'Bring clean imports!', 'carmeet')
assertTrue(evRes.ok and evRes.id == 1, 'created community event #1')
assertTrue(mockCallbacks['srp_leisure:toggleRsvp'](51, 1).rsvped, 'player 51 RSVPed to event')
assertEq(mockCallbacks['srp_leisure:endEvent'](51, 1).ok, false, 'non-host non-admin cannot end event')
assertTrue(mockCallbacks['srp_leisure:endEvent'](50, 1).ok, 'host ended event cleanly')

-- Seasonal Event Pack (/season + /seasonal scavenger hunt)
assertEq(mockCallbacks['srp_leisure:setSeason'](50, 'winter').ok, false, 'non-admin blocked from switching season')
mockAce['50:admin'] = true
local winRes = mockCallbacks['srp_leisure:setSeason'](50, 'winter')
assertTrue(winRes.ok and GlobalState.weather and GlobalState.weather.hasSnow == true and GlobalState.weather.weather == 'XMAS', 'admin activated winter season with snow GlobalState')
assertEq(mockCallbacks['srp_leisure:claimSeasonalSpot'](51, 'legion_fountain').ok, false, 'cannot claim scavenger spot from far away')
mockGameTimer = 550000
for idx, sp in ipairs(SRPLeisureConfig.scavengerSpots) do
    mockPeds[51] = sp.coords
    local cl = mockCallbacks['srp_leisure:claimSeasonalSpot'](51, sp.id)
    assertTrue(cl.ok, 'claimed seasonal spot #' .. idx)
    if idx == #SRPLeisureConfig.scavengerSpots then
        assertTrue(cl.completedAll and cl.reward == 1000, 'final seasonal spot includes $750 completion bonus ($1000 total)')
    end
end
assertEq(mockCallbacks['srp_leisure:claimSeasonalSpot'](51, 'legion_fountain').ok, false, 'duplicate seasonal spot claim rejected')
assertTrue(mockCallbacks['srp_leisure:setSeason'](50, 'none').ok and GlobalState.weather.hasSnow == false, 'admin reset season to none (snow off)')
mockAce['50:admin'] = false

-- ============================================================================
-- 9b. Bug-fix regression checks (reports /ticket, dispatch_lite standby, venues offline royalties & /invoice, construction)
-- ============================================================================
origPrint('--- Suite 9b: Regression Checks ---')
assertEq(SRPReportsConfig.reportCommand, 'ticket', 'srp_reports renamed from /report to /ticket (no qbx_adminmenu collision)')
assertEq(SRPReportsConfig.adminCommand, 'tickets', 'srp_reports admin command is /tickets')

-- Verify dispatch_lite includes bcso, sasp, fire and skips binding /911 when knb_cad is started
mockResourceStates['knb_cad'] = 'started'
mockCommands['911'] = nil
mockCommands['311'] = nil
loadResource('srp_dispatch_lite', {
    'resources/[custom]/srp_dispatch_lite/config.lua',
    'resources/[custom]/srp_dispatch_lite/server/main.lua',
})
assertEq(exports.srp_dispatch_lite:AreCommandsBound(), false, 'srp_dispatch_lite skips binding /911 & /311 when knb_cad is started')
assertEq(mockCommands['911'], nil, '/911 command not registered in standby mode')
mockResourceStates['knb_cad'] = 'missing'

-- Offline artist royalty accumulation & atomic claim
local savedArtist = mockPlayers[50]
mockPlayers[50] = nil -- artist logs offline
mockGameTimer = 600000
local offTip = mockCallbacks['srp_venues:supportTrack'](51, 1, 250)
assertTrue(offTip.ok and offTip.offlineQueued == true, 'tip to offline artist queued in pending_royalties')
assertEq(mockDb.tracks[1].pending_royalties, 250, 'pending_royalties incremented by $250')
mockPlayers[50] = savedArtist -- artist returns online
local chartsView = mockCallbacks['srp_venues:getCharts'](50)
assertEq(chartsView.pendingRoyalties, 250, '/charts reports $250 pending royalties to returning artist')
local bankBeforeClaim = wBank[50]
local claimRes = mockCallbacks['srp_venues:claimRoyalties'](50)
assertTrue(claimRes.ok and claimRes.amount == 250 and wBank[50] == bankBeforeClaim + 250, 'atomic claim deposits $250 to artist bank')
assertEq(mockCallbacks['srp_venues:claimRoyalties'](50).ok, false, 'second claim rejected (zero double-claim)')

-- Mutual-consent P2P business invoice routed to Renewed-Banking society account
mockPlayers[50].PlayerData.job = { name = 'mechanic', onduty = true }
mockPeds[50] = vector3(10, 10, 30)
mockPeds[51] = vector3(12, 10, 30)
local invSend = mockCallbacks['srp_venues:sendInvoice'](50, 51, 400, 'Engine rebuild', true)
assertTrue(invSend.ok and invSend.id == 1, 'sent $400 mechanic invoice to nearby player')
local socBefore = mockSocietyAccounts.mechanic
local invPay = mockCallbacks['srp_venues:respondInvoice'](51, 1, true)
assertTrue(invPay.ok and invPay.paid and invPay.society == true, 'paid invoice routed to mechanic society account')
assertEq(mockSocietyAccounts.mechanic, socBefore + 400, 'Renewed-Banking society account credited +$400')
mockPlayers[50].PlayerData.job = { name = 'unemployed', onduty = false }

-- Construction 5th activity (/build) + full inventory does NOT consume cooldown
mockPeds[50] = SRPActivitiesConfig.activities.construction.zones[1].coords
mockCanCarry = false
assertEq(mockCallbacks['srp_activities:completeGather'](50, 'construction').ok, false, 'full inventory rejects construction gather')
mockCanCarry = true
local bld = mockCallbacks['srp_activities:completeGather'](50, 'construction')
assertTrue(bld.ok and bld.qty >= 1, 'immediate retry succeeds because full inventory did NOT consume cooldown')

-- Character unload removes crew membership
for _, fn in ipairs(mockEvents['QBCore:Server:OnPlayerUnload'] or {}) do fn(51) end
assertEq(exports.srp_groups:GetGroup(51), nil, 'OnPlayerUnload cleans up player crew membership')
mockResourceStates['qbx_busjob'] = 'started'
exports.qbx_busjob = { EndShift = function() return true end }
local esKeep = mockCallbacks['srp_groups:endShift'](50, false)
assertTrue(esKeep.ok and esKeep.message:find('bus', 1, true) ~= nil, 'endShift clears active starter job without error')
exports.qbx_busjob = nil
mockResourceStates['qbx_busjob'] = nil
local esIdle = mockCallbacks['srp_groups:endShift'](50, false)
assertTrue(esIdle.ok, 'endShift succeeds cleanly with no active work vehicle')

-- ============================================================================
-- 10. srp_civic_rep tests
-- ============================================================================
origPrint('--- Suite 10: srp_civic_rep ---')
mockGameTimer = 700000
local cBankBefore = wBank[50]
local r1 = exports.srp_civic_rep:RecordPositiveAction(50, 'help', 15, { bypassCooldown = true, rollValue = 0.01 })
local r2 = exports.srp_civic_rep:RecordPositiveAction(50, 'help', 15, { bypassCooldown = true, rollValue = 0.01 })
local r3 = exports.srp_civic_rep:RecordPositiveAction(50, 'help', 25, { bypassCooldown = true, rollValue = 0.01 })
local r4 = exports.srp_civic_rep:RecordPositiveAction(50, 'help', 10, { bypassCooldown = true, rollValue = 0.01 })
assertTrue(r1.bonusAwarded > 0 and r2.bonusAwarded > 0 and r3.bonusAwarded > 0, 'first 3 winning civic rolls award Good Samaritan rebate')
assertEq(r4.bonusAwarded, 0, '4th daily rebate strictly capped at maxDailyBonus = 3')
assertTrue(wBank[50] > cBankBefore, 'civic rebates deposited to bank')
assertEq(exports.srp_civic_rep:GetStanding(50).tier, 'Helpful Neighbor', '65+ points advances tier to Helpful Neighbor')
assertEq(mockCallbacks['srp_civic_rep:commend'](51, 50, 'nice').ok, false, 'non-staff blocked from /commend')
mockAce['51:mod'] = true
assertTrue(mockCallbacks['srp_civic_rep:commend'](51, 50, 'Helped new resident').ok, 'moderator can commend player')
mockAce['51:mod'] = false

-- ============================================================================
-- 11. srp_rentals tests
-- ============================================================================
origPrint('--- Suite 11: srp_rentals ---')
mockGameTimer = 800000
mockPeds[50] = vector3(0, 0, 0)
assertEq(mockCallbacks['srp_rentals:rent'](50, 'legion', 'blista').ok, false, 'rental blocked far from kiosk')
mockPeds[50] = SRPRentalsConfig.kiosks[1].coords
local keysBefore = #mockKeysGiven
local rnt = mockCallbacks['srp_rentals:rent'](50, 'legion', 'blista')
assertTrue(rnt.ok and rnt.netId ~= nil, 'rented Dinka Blista at Legion kiosk ($600)')
assertEq(#mockKeysGiven, keysBefore + 1, 'qbx_vehiclekeys:GiveKeys invoked for rental')
assertEq(mockEntityStates[rnt.netId]['srp:rental'], true, 'srp:rental state bag set on spawned vehicle')
assertEq(mockCallbacks['srp_rentals:rent'](50, 'legion', 'bmx').ok, false, 'blocks 2nd simultaneous rental per player')
local rBankBefore = wBank[50]
local ret = mockCallbacks['srp_rentals:returnVehicle'](50)
assertTrue(ret.ok and ret.refunded == 240 and wBank[50] == rBankBefore + 240, 'returning rental refunds 40% ($240) deposit')
assertEq(mockEntityStates[rnt.netId]['srp:rental'], nil, 'srp:rental state bag cleared to nil before DeleteEntity')

-- ============================================================================
-- 12. srp_underworld tests (black market, crafting rollback, boosting, turfs)
-- ============================================================================
origPrint('--- Suite 12: srp_underworld ---')
mockGameTimer = 900000
local mspot = mockCallbacks['srp_underworld:getMarketSpot'](50)
mockPeds[50] = vector3(0, 0, 0)
assertEq(mockCallbacks['srp_underworld:buyMarketItem'](50, 'lockpick', 1).ok, false, 'black market blocks remote purchase')
mockPeds[50] = vector3(mspot.coords.x, mspot.coords.y, mspot.coords.z)
-- High scarcity hides tier-2 items like advancedlockpick
mockConvars['srp_economy_profile'] = 'pressure_economy'
assertEq(mockCallbacks['srp_underworld:buyMarketItem'](50, 'advancedlockpick', 1).ok, false, 'high scarcity hides tier-2 black market items')
mockConvars['srp_economy_profile'] = nil
local bmBuy = mockCallbacks['srp_underworld:buyMarketItem'](50, 'lockpick', 1)
assertTrue(bmBuy.ok, 'bought lockpick at hidden black market with cash')

-- Illegal crafting bench + atomic rollback on AddItem failure
mockPeds[50] = SRPUnderworldConfig.craftingBenches[1].coords
mockInventory[50] = { srp_iron_ore = 2, srp_copper_ore = 1 }
mockFailAddItemName = 'lockpick'
assertEq(mockCallbacks['srp_underworld:craft'](50, 'craft_lockpick').ok, false, 'craft fails gracefully if output AddItem errors')
mockFailAddItemName = nil
assertEq(mockInventory[50].srp_iron_ore, 2, 'rollback restored srp_iron_ore on failed craft')
assertEq(mockInventory[50].srp_copper_ore, 1, 'rollback restored srp_copper_ore on failed craft')
assertTrue(mockCallbacks['srp_underworld:craft'](50, 'craft_lockpick').ok, 'crafted 2x lockpick consuming ore')
assertEq(mockInventory[50].lockpick, 2, 'received 2x crafted lockpick')

-- Vehicle boosting contract + knb_cad dispatch ping + delivery
mockResourceStates['knb_cad'] = 'started'
mockPlayers[41] = { PlayerData = { source = 41, citizenid = 'COP41', job = { name = 'police', type = 'leo', onduty = true } } }
assertEq(mockCallbacks['srp_underworld:startBoost'](50, 'A').ok, false, 'Class A boost blocked below Underworld lvl 7')
local bst = mockCallbacks['srp_underworld:startBoost'](50, 'D')
assertTrue(bst.ok and bst.contract ~= nil, 'started Class D vehicle boost contract')
local c = bst.contract
mockPeds[50] = vector3(c.pickup.x, c.pickup.y, c.pickup.z)
local cadBefore = #mockCadCalls
assertTrue(mockCallbacks['srp_underworld:hackBoostVehicle'](50).ok, 'bypassed boost vehicle ignition')
assertEq(#mockCadCalls, cadBefore + 1, 'knb_cad:CreateCall dispatch alert emitted for online LEO')
mockPeds[50] = vector3(c.dropoff.x, c.dropoff.y, c.dropoff.z)
mockVehicles[c.entity].coords = vector3(c.dropoff.x, c.dropoff.y, c.dropoff.z)
local deliv = mockCallbacks['srp_underworld:deliverBoost'](50)
assertTrue(deliv.ok and deliv.payout > 0, 'delivered boosted vehicle for scaled cash payout + parts + XP')
mockResourceStates['knb_cad'] = 'missing'

-- Gang territory / turf contestation
mockPeds[50] = SRPUnderworldConfig.turfZones[1].coords
mockPlayers[50].PlayerData.gang = { name = 'none', label = 'No Gang' }
assertEq(mockCallbacks['srp_underworld:startTurfCapture'](50, 'grove').ok, false, 'non-gang citizen blocked from turf capture')
mockPlayers[50].PlayerData.gang = { name = 'families', label = 'The Families' }
assertTrue(mockCallbacks['srp_underworld:startTurfCapture'](50, 'grove').ok, 'gang member started Grove Street capture')
assertTrue(mockCallbacks['srp_underworld:finishTurfCapture'](50, 'grove').ok, 'completed Grove Street turf capture')
mockPlayers[51].PlayerData.gang = { name = 'ballas', label = 'Ballas' }
mockPeds[51] = SRPUnderworldConfig.turfZones[1].coords
assertEq(mockCallbacks['srp_underworld:startTurfCapture'](51, 'grove').ok, false, '30-min cooldown blocks instant offline turf wipe')

-- ============================================================================
-- 13. srp_doj tests
-- ============================================================================
origPrint('--- Suite 13: srp_doj ---')
mockGameTimer = 1000000
mockPlayers[50].PlayerData.job = { name = 'unemployed', onduty = false }
assertEq(mockCallbacks['srp_doj:fileCase'](50, 'civil', 'Bad Test Case', 'John Doe', '', 'Not authorized to file').ok, false, 'civilian blocked from filing docket case')
mockPlayers[50].PlayerData.job = { name = 'lawyer', onduty = true }
local filed = mockCallbacks['srp_doj:fileCase'](50, 'criminal', 'State v. Vance', 'Victor Vance', 'CID99', 'Motion for bail reduction hearing')
assertTrue(filed.ok and filed.id == 1, 'lawyer filed docket case #1')
assertEq(mockCallbacks['srp_doj:updateCase'](50, 1, 'scheduled', 'Fri 8PM', '').ok, false, 'lawyer blocked from judicial ruling')
mockPlayers[51].PlayerData.job = { name = 'judge', onduty = true }
assertTrue(mockCallbacks['srp_doj:updateCase'](51, 1, 'scheduled', 'Fri 8PM EST', 'Bail set at $5000').ok, 'judge scheduled & ruled on case #1')
assertTrue(mockCallbacks['srp_doj:logExpungement'](51, 'CID99', 'Completed rehabilitation & 30 days clean record').ok, 'judge logged audited record expungement')

-- ============================================================================
-- 14. srp_sports tests
-- ============================================================================
origPrint('--- Suite 14: srp_sports ---')
mockGameTimer = 1100000
assertEq(mockCallbacks['srp_sports:submitScore'](50, 'bowling', 200, '10 frames').ok, false, 'blocks spoofed bowling score without active session')
mockPeds[50] = SRPSportsConfig.sports.bowling.venues[1].coords
assertTrue(mockCallbacks['srp_sports:startSession'](50, 'bowling').ok, 'started paid bowling session ($50)')
assertEq(mockCallbacks['srp_sports:submitScore'](50, 'bowling', 301, 'hack').ok, false, 'rejects bowling score > 300 perfect game cap')
assertTrue(mockCallbacks['srp_sports:startSession'](50, 'bowling').ok, 'started 2nd bowling session')
assertTrue(mockCallbacks['srp_sports:submitScore'](50, 'bowling', 245, '10 frames').ok, 'recorded valid bowling score 245')
assertEq(#mockCallbacks['srp_sports:getLeaderboard'](50, 'bowling'), 1, 'bowling leaderboard returns 1 entry')
mockPeds[50] = SRPSportsConfig.sports.pool.venues[1].coords
assertTrue(mockCallbacks['srp_sports:startSession'](50, 'pool').ok, 'started paid 8-Ball Pool session ($35)')
assertTrue(mockCallbacks['srp_sports:submitScore'](50, 'pool', 920, '8/9 potted').ok, 'recorded valid pool score 920')

-- ============================================================================
-- 15. srp_families tests
-- ============================================================================
origPrint('--- Suite 15: srp_families ---')
mockGameTimer = 1200000
wBank[50] = 5000
wBank[51] = 5000
local fam = mockCallbacks['srp_families:create'](50, 'Jenkins Household', 'Always loyal')
assertTrue(fam.ok and fam.id == 1, 'created family household ($500 fee)')
assertEq(mockCallbacks['srp_families:create'](51, 'jenkins household', 'dupe').ok, false, 'blocks case-insensitive duplicate family name')
assertTrue(mockCallbacks['srp_families:invite'](50, 51, 'Sibling').ok, 'founder sent mutual-consent invite')
assertTrue(mockCallbacks['srp_families:respondInvite'](51, true).ok, 'player 51 accepted invite as Sibling')
assertTrue(mockCallbacks['srp_families:setNotice'](51, 'Sunday BBQ at Del Perro!').ok, 'member updated family noticeboard')
assertEq(mockCallbacks['srp_families:removeMember'](51, 'CID50').ok, false, 'non-owner blocked from kicking founder')
assertTrue(mockCallbacks['srp_families:setRelation'](50, 'CID51', 'Spouse').ok, 'founder updated relationship tag to Spouse')
assertTrue(mockCallbacks['srp_families:removeMember'](50, 'CID51').ok, 'founder removed member cleanly')
assertTrue(mockCallbacks['srp_families:leaveOrDisband'](50).ok, 'founder disbanded household cleanly')
assertEq(mockCallbacks['srp_families:getState'](50).inFamily, false, 'family state clean after disband')

origPrint(string.format('\n=== SUMMARY: %d passed, %d failed ===', passed, failed))
if failed > 0 then os.exit(1) end
