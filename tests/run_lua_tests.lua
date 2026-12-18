-- Executable Lua 5.3 unit test suite covering all 21 srp_* custom modules (17 baseline + 4 expansion).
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
local mockFailSocietyAdd = false
local mockThrowSocietyAdd = false
local mockOnAddItemHook = nil
local mockThrowAddItem = false
local mockFailNextSqlTx = false
local mockCadCalls = {}
local mockFailAddItemName = nil
local mockCanCarry = true
local mockPedVehicles = {} -- [pedSrc] = { veh = id, seat = -1 }
local mockVehicleCatalog = {
    [1001] = { model = 'adder', name = 'Adder', category = 'super', type = 'automobile', hash = 1001 },
    [1002] = { model = 'sultan', name = 'Sultan', category = 'sports', type = 'automobile', hash = 1002 },
    [1003] = { model = 'blista', name = 'Blista', category = 'compacts', type = 'automobile', hash = 1003 },
    [1004] = { model = 'maverick', name = 'Maverick', category = 'helicopters', type = 'heli', hash = 1004 },
}
local realOsTime = os.time
local mockTimeOffset = 0
os.time = function(t)
    if t ~= nil then return realOsTime(t) end
    return realOsTime() + mockTimeOffset
end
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
    scheduled = {},
    challenges = {},
    commerceBiz = {},
    commerceEmp = {},
    commerceStock = {},
    commerceFreight = {},
    commerceLedger = {},
    commerceJournal = {},
    commerceRefunds = {},
    commerceMigrations = {},
    commerceDrivers = {},
    codex = {},
    musicLabels = {},
    musicProfiles = {},
    musicSplits = {},
    musicStreams = {},
    concerts = {},
    tickets = {},
    tournaments = {},
    tourneyEntries = {},
    gangObjectives = {},
    civicActions = {},
    civicCerts = {},
    civicOffers = {},
    msClubs = {},
    msStandings = {},
    msTrials = {},
    properties = {},
    craftingBenches = {},
    craftingStats = {},
}
local mockRoutingBuckets = {}
function GetPlayerRoutingBucket(src) return mockRoutingBuckets[src] or 0 end
function GetPlayers()
    local out = {}
    for s in pairs(mockPlayers) do out[#out + 1] = tostring(s) end
    return out
end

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
    if type(str) ~= 'string' or str == '' or str == '{}' or str == '[]' then return {} end
    if str:sub(1, 1) == '[' then
        local arr = {}
        for item in str:gmatch('"([^"]+)"') do arr[#arr + 1] = item end
        return arr
    end
    local res = {}
    for k, v in str:gmatch('"([^"]+)"%s*:%s*"([^"]*)"') do res[k] = v end
    for k, v in str:gmatch('"([^"]+)"%s*:%s*(%-?%d+%.?%d*)') do res[k] = tonumber(v) end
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
function GetVehicleNumberPlateText(ent)
    return mockVehicles[ent] and mockVehicles[ent].plate or ''
end
function GetVehiclePedIsIn(ped)
    local m = mockPedVehicles[ped]
    if m and mockVehicles[m.veh] then return m.veh end
    return 0
end
function GetPedInVehicleSeat(veh, seat)
    for ped, m in pairs(mockPedVehicles) do
        if m.veh == veh and m.seat == seat then return ped end
    end
    return 0
end
function GetEntityModel(ent)
    return mockVehicles[ent] and mockVehicles[ent].modelHash or 0
end
function GetVehicleType(ent)
    return mockVehicles[ent] and mockVehicles[ent].vtype or 'automobile'
end
function GetEntitySpeed(ent)
    return mockVehicles[ent] and (mockVehicles[ent].speed or 0.0) or 0.0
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
    GetVehiclesByHash = function(hash)
        return mockVehicleCatalog[hash]
    end,
}
mockExports.qbx_vehiclekeys = {
    GiveKeys = function(src, veh, skipNotif)
        mockKeysGiven[#mockKeysGiven + 1] = { src = src, veh = veh, skip = skipNotif }
        return true
    end,
}
mockExports['Renewed-Banking'] = {
    GetJobAccount = function(job) return mockSocietyAccounts[job] ~= nil and { id = job, amount = mockSocietyAccounts[job] } or nil end,
    getAccountMoney = function(job) return mockSocietyAccounts[job] ~= nil and mockSocietyAccounts[job] or false end,
    addAccountMoney = function(job, amt)
        if mockThrowSocietyAdd then error('simulated Renewed-Banking timeout') end
        if mockFailSocietyAdd or mockSocietyAccounts[job] == nil then return false end
        mockSocietyAccounts[job] = mockSocietyAccounts[job] + amt
        return true
    end,
    removeAccountMoney = function(job, amt)
        if mockSocietyAccounts[job] == nil or mockSocietyAccounts[job] < amt then return false end
        mockSocietyAccounts[job] = mockSocietyAccounts[job] - amt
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
        if mockOnAddItemHook then mockOnAddItemHook(src, item, qty) end
        if mockThrowAddItem then error('simulated ox_inventory exception') end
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
            -- Expansion tables (query.await)
            elseif sql:find('FROM `srp_scheduled_events` WHERE `status` = ?', 1, true) then
                local out = {}
                for _, r in ipairs(mockDb.scheduled) do
                    if r.status == params[1] then out[#out + 1] = r end
                end
                return out
            elseif sql:find('FROM `srp_scheduled_events`', 1, true) then
                local out = {}
                for _, r in ipairs(mockDb.scheduled) do
                    if r.status == 'scheduled' or r.status == 'active' then out[#out + 1] = r end
                end
                return out
            elseif sql:find('INSERT INTO `srp_activity_challenges`', 1, true) then
                local k = params[1] .. ':' .. params[2] .. ':' .. params[3]
                local cur = mockDb.challenges[k]
                if cur then
                    cur.progress = math.min(params[5], cur.progress + params[4])
                else
                    mockDb.challenges[k] = { period_key = params[1], challenge_id = params[2], citizenid = params[3], progress = params[4], target = params[5], claimed = 0 }
                end
            elseif sql:find('FROM `srp_activity_challenges`', 1, true) then
                local out = {}
                for _, r in pairs(mockDb.challenges) do
                    if r.citizenid == params[1] and (r.period_key == params[2] or r.period_key == params[3]) then out[#out + 1] = r end
                end
                return out
            elseif sql:find('INSERT IGNORE INTO `srp_commerce_businesses`', 1, true) then
                if not mockDb.commerceBiz[params[1]] then
                    mockDb.commerceBiz[params[1]] = { business_id = params[1], label = params[2], job_name = params[3], owner_cid = nil, owner_name = nil, balance = params[4], treasury_mode = params[5] or 'internal', tagline = params[6], reputation = 0, tier = 1, shift_sales_today = 0, shift_day_key = nil }
                end
            elseif sql:find('INSERT INTO `srp_commerce_tx_journal`', 1, true) then
                if mockDb.commerceJournal[params[1]] then error('duplicate idempotency_key') end
                mockDb.commerceJournal[params[1]] = { idempotency_key = params[1], tx_kind = params[2], citizenid = params[3], amount = params[4], status = params[5], payload_json = params[6], note = params[7] }
                return 1
            elseif sql:find('INSERT INTO `srp_commerce_treasury_migrations`', 1, true) then
                if mockDb.commerceMigrations[params[1]] then error('duplicate migration key') end
                mockDb.commerceMigrations[params[1]] = { idempotency_key = params[1], business_id = params[2], from_mode = params[3], to_mode = params[4], transferred_amount = params[5], actor_cid = params[6], reason = params[7], status = params[8] }
                return 1
            elseif sql:find('FROM `srp_commerce_businesses`', 1, true) then
                local out = {}
                for _, r in pairs(mockDb.commerceBiz) do out[#out + 1] = r end
                return out
            elseif sql:find('INSERT IGNORE INTO `srp_commerce_stock`', 1, true) then
                local k = params[1] .. ':' .. params[2]
                if not mockDb.commerceStock[k] then
                    mockDb.commerceStock[k] = { owner_id = params[1], item_name = params[2], quantity = params[3], unit_price = params[4] }
                end
            elseif sql:find('INSERT INTO `srp_commerce_stock`', 1, true) then
                local k = params[1] .. ':' .. params[2]
                local cur = mockDb.commerceStock[k]
                if sql:find('ON DUPLICATE KEY UPDATE `unit_price`', 1, true) then
                    if cur then cur.unit_price = params[3] else mockDb.commerceStock[k] = { owner_id = params[1], item_name = params[2], quantity = 0, unit_price = params[3] } end
                else
                    local up = params[4] or 0
                    if cur then cur.quantity = cur.quantity + params[3] else mockDb.commerceStock[k] = { owner_id = params[1], item_name = params[2], quantity = params[3], unit_price = up } end
                end
            elseif sql:find('FROM `srp_commerce_stock`', 1, true) then
                local out = {}
                for _, r in pairs(mockDb.commerceStock) do out[#out + 1] = r end
                return out
            elseif sql:find('INSERT INTO `srp_commerce_employees`', 1, true) then
                local k = params[1] .. ':' .. params[2]
                mockDb.commerceEmp[k] = { business_id = params[1], citizenid = params[2], employee_name = params[3], role = params[4], wage = params[5] or 0 }
            elseif sql:find('FROM `srp_commerce_freight`', 1, true) then
                local out = {}
                for _, r in ipairs(mockDb.commerceFreight) do
                    if r.status == 'open' or r.status == 'accepted' then out[#out + 1] = r end
                end
                return out
            elseif sql:find('INSERT INTO `srp_commerce_drivers`', 1, true) then
                local cur = mockDb.commerceDrivers[params[1]]
                if cur then
                    cur.completed_runs = cur.completed_runs + 1
                    cur.reputation = cur.reputation + params[2]
                    cur.total_earned = cur.total_earned + params[3]
                else
                    mockDb.commerceDrivers[params[1]] = { citizenid = params[1], completed_runs = 1, reputation = params[2], total_earned = params[3] }
                end
            elseif sql:find('FROM `srp_commerce_ledger`', 1, true) then
                local out = {}
                for _, r in ipairs(mockDb.commerceLedger) do if r.business_id == params[1] then out[#out + 1] = r end end
                return out
            elseif sql:find('FROM `srp_commerce_employees` WHERE `business_id`', 1, true) then
                local out = {}
                for _, r in pairs(mockDb.commerceEmp) do if r.business_id == params[1] then out[#out + 1] = r end end
                return out
            elseif sql:find('FROM `srp_commerce_tx_journal` WHERE `status` IN', 1, true) then
                local want = {}
                for i = 1, #params do want[params[i]] = true end
                local out = {}
                for _, r in pairs(mockDb.commerceJournal) do if want[r.status] then out[#out + 1] = r end end
                return out
            elseif sql:find('FROM `srp_commerce_pending_refunds` WHERE `citizenid`', 1, true) then
                local out = {}
                for _, r in ipairs(mockDb.commerceRefunds) do if r.citizenid == params[1] and r.status == params[2] then out[#out + 1] = r end end
                return out
            elseif sql:find('FROM `srp_exploration_codex`', 1, true) then
                local out = {}
                for _, r in pairs(mockDb.codex) do if r.citizenid == params[1] then out[#out + 1] = r end end
                return out
            elseif sql:find('INSERT INTO `srp_music_profiles`', 1, true) then
                mockDb.musicProfiles[params[1]] = { citizenid = params[1], stage_name = params[2], primary_genre = params[3], bio = params[4], label_id = nil }
            elseif sql:find('FROM `srp_music_labels`', 1, true) then
                return mockDb.musicLabels
            elseif sql:find('INSERT INTO `srp_music_splits`', 1, true) then
                local k = params[1] .. ':' .. params[2]
                mockDb.musicSplits[k] = { track_id = params[1], recipient_cid = params[2], role_label = params[3], share_bps = params[4], pending_payout = 0, locked = 1 }
            elseif sql:find('FROM `srp_music_splits` WHERE `recipient_cid`', 1, true) then
                local out = {}
                for _, r in pairs(mockDb.musicSplits) do if r.recipient_cid == params[1] and r.pending_payout > 0 then out[#out + 1] = r end end
                return out
            elseif sql:find('FROM `srp_music_splits` WHERE `track_id`', 1, true) then
                local out = {}
                for _, r in pairs(mockDb.musicSplits) do if r.track_id == params[1] then out[#out + 1] = r end end
                table.sort(out, function(a, b) if a.share_bps ~= b.share_bps then return a.share_bps > b.share_bps end return a.recipient_cid < b.recipient_cid end)
                return out
            elseif sql:find('FROM `srp_music_concerts`', 1, true) then
                local out = {}
                for _, r in ipairs(mockDb.concerts) do if r.status == 'scheduled' or r.status == 'live' then out[#out + 1] = r end end
                return out
            elseif sql:find('FROM `srp_tournaments`', 1, true) then
                local out = {}
                for _, r in ipairs(mockDb.tournaments) do if r.status == 'open' or r.status == 'active' then out[#out + 1] = r end end
                return out
            elseif sql:find('INSERT INTO `srp_tournament_entries`', 1, true) then
                local k = params[1] .. ':' .. params[2]
                mockDb.tourneyEntries[k] = { tournament_id = params[1], citizenid = params[2], player_name = params[3], best_score = 0, submitted = 0, refunded = 0 }
            elseif sql:find('FROM `srp_tournament_entries`', 1, true) then
                local out = {}
                for _, r in pairs(mockDb.tourneyEntries) do if r.tournament_id == params[1] then out[#out + 1] = r end end
                table.sort(out, function(a, b) if a.best_score ~= b.best_score then return a.best_score > b.best_score end return a.citizenid < b.citizenid end)
                return out
            elseif sql:find('INSERT INTO `srp_gang_objectives`', 1, true) then
                local k = params[1] .. ':' .. params[2] .. ':' .. params[3]
                local cur = mockDb.gangObjectives[k]
                if cur then cur.progress = math.min(params[4], cur.progress + 1)
                else mockDb.gangObjectives[k] = { week_key = params[1], gang_name = params[2], objective_id = params[3], progress = 1, target = params[4], claimed = 0 } end
            elseif sql:find('FROM `srp_gang_objectives`', 1, true) then
                local out = {}
                for _, r in pairs(mockDb.gangObjectives) do if r.week_key == params[1] and r.gang_name == params[2] then out[#out + 1] = r end end
                return out
            elseif sql:find('INSERT INTO `srp_civic_action_log`', 1, true) then
                local k = params[1] .. ':' .. params[2]
                local cur = mockDb.civicActions[k]
                if cur then cur.hits = cur.hits + 1 else mockDb.civicActions[k] = { citizenid = params[1], action_key = params[2], hits = 1 } end
            elseif sql:find('FROM `srp_civic_action_log`', 1, true) then
                local out = {}
                for _, r in pairs(mockDb.civicActions) do if r.citizenid == params[1] then out[#out + 1] = r end end
                return out
            elseif sql:find('FROM `srp_civic_certs`', 1, true) then
                local out = {}
                for _, r in pairs(mockDb.civicCerts) do if r.citizenid == params[1] then out[#out + 1] = r end end
                return out
            elseif sql:find('FROM `srp_civic_offer_claims`', 1, true) then
                local out = {}
                for _, r in pairs(mockDb.civicOffers) do if r.week_key == params[1] and r.citizenid == params[2] then out[#out + 1] = r end end
                return out
            elseif sql:find('INSERT INTO `srp_motorsport_standings`', 1, true) then
                local k = params[1] .. ':' .. params[2] .. ':' .. params[3]
                local cur = mockDb.msStandings[k]
                if cur then cur.points = cur.points + params[5]; cur.trials_completed = cur.trials_completed + 1
                else mockDb.msStandings[k] = { season_key = params[1], vehicle_class = params[2], citizenid = params[3], driver_name = params[4], points = params[5], trials_completed = 1 } end
            elseif sql:find('FROM `srp_motorsport_standings`', 1, true) then
                local out = {}
                for _, r in pairs(mockDb.msStandings) do if r.season_key == params[1] and r.vehicle_class == params[2] then out[#out + 1] = r end end
                return out
            elseif sql:find('FROM `srp_motorsport_clubs`', 1, true) then
                return mockDb.msClubs
            elseif sql:find('FROM `properties` WHERE `owner`', 1, true) then
                local out = {}
                local cid = params[1]
                for _, p in pairs(mockDb.properties) do
                    if p.owner == cid or (type(p.keyholders) == 'string' and p.keyholders:find(cid, 1, true)) then
                        out[#out + 1] = p
                    end
                end
                return out
            elseif sql:find('FROM `srp_crafting_benches` WHERE `owner_cid`', 1, true) then
                local out = {}
                for _, b in pairs(mockDb.craftingBenches) do
                    if b.owner_cid == params[1] then out[#out + 1] = b end
                end
                return out
            elseif sql:find('INSERT INTO `srp_crafting_stats`', 1, true) then
                local k = params[1] .. ':' .. params[2]
                local cur = mockDb.craftingStats[k]
                if cur then
                    cur.crafts_completed = cur.crafts_completed + params[3]
                    cur.bonus_yields = cur.bonus_yields + params[4]
                else
                    mockDb.craftingStats[k] = { citizenid = params[1], discipline = params[2], crafts_completed = params[3], bonus_yields = params[4] }
                end
            elseif sql:find('FROM `srp_crafting_stats` WHERE `citizenid`', 1, true) then
                local out = {}
                for _, s in pairs(mockDb.craftingStats) do
                    if s.citizenid == params[1] then out[#out + 1] = s end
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
            -- Expansion tables (single.await)
            elseif sql:find('FROM `srp_scheduled_events` WHERE `id`', 1, true) then
                return mockDb.scheduled[params[1]]
            elseif sql:find('FROM `srp_commerce_businesses` WHERE `business_id`', 1, true) then
                return mockDb.commerceBiz[params[1]]
            elseif sql:find('FROM `srp_commerce_employees` WHERE `business_id`', 1, true) then
                return mockDb.commerceEmp[params[1] .. ':' .. params[2]]
            elseif sql:find('FROM `srp_commerce_stock` WHERE `owner_id`', 1, true) then
                return mockDb.commerceStock[params[1] .. ':' .. params[2]]
            elseif sql:find('FROM `srp_commerce_freight` WHERE `journal_key`', 1, true) then
                for _, r in ipairs(mockDb.commerceFreight) do
                    if r.journal_key == params[1] then return r end
                end
                return nil
            elseif sql:find('FROM `srp_commerce_freight` WHERE `id`', 1, true) then
                return mockDb.commerceFreight[params[1]]
            elseif sql:find('FROM `srp_commerce_drivers` WHERE `citizenid`', 1, true) then
                return mockDb.commerceDrivers[params[1]]
            elseif sql:find('FROM `srp_music_profiles` WHERE `citizenid`', 1, true) then
                return mockDb.musicProfiles[params[1]]
            elseif sql:find('SUM(`pending_payout`)', 1, true) then
                local sum = 0
                for _, r in pairs(mockDb.musicSplits) do if r.recipient_cid == params[1] then sum = sum + r.pending_payout end end
                return { total_pending = sum }
            elseif sql:find('FROM `srp_music_labels` WHERE LOWER(`name`)', 1, true) then
                local n = string.lower(params[1])
                for _, l in ipairs(mockDb.musicLabels) do if string.lower(l.name) == n then return l end end
                return nil
            elseif sql:find('FROM `srp_music_concerts` WHERE `id`', 1, true) then
                return mockDb.concerts[params[1]]
            elseif sql:find('FROM `srp_tournaments` WHERE `id`', 1, true) then
                return mockDb.tournaments[params[1]]
            elseif sql:find('FROM `srp_tournament_entries` WHERE `tournament_id` = ? AND `citizenid` = ?', 1, true) then
                return mockDb.tourneyEntries[params[1] .. ':' .. params[2]]
            elseif sql:find('SELECT COUNT(*) AS cnt FROM `srp_motorsport_trials`', 1, true) then
                local cnt = 0
                for _, r in ipairs(mockDb.msTrials) do
                    if r.citizenid == params[1] and r.track_id == params[2] and r.day_key == params[3] then cnt = cnt + 1 end
                end
                return { cnt = cnt }
            elseif sql:find('FROM `srp_civic_certs` WHERE `citizenid`', 1, true) then
                return mockDb.civicCerts[params[1] .. ':' .. params[2]]
            elseif sql:find('FROM `srp_motorsport_clubs` WHERE LOWER(`name`)', 1, true) then
                local n = string.lower(params[1])
                for _, c in ipairs(mockDb.msClubs) do if string.lower(c.name) == n then return c end end
                return nil
            elseif sql:find('FROM `srp_motorsport_clubs` WHERE `id`', 1, true) then
                return mockDb.msClubs[params[1]]
            elseif sql:find('FROM `properties` WHERE `id`', 1, true) then
                return mockDb.properties[params[1]]
            elseif sql:find('FROM `srp_crafting_benches` WHERE `property_id`', 1, true) then
                return mockDb.craftingBenches[params[1]]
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
                local t
                if #params == 3 then
                    t = mockDb.tracks[params[3]]
                    if t then t.streams = t.streams + params[1]; t.royalties_earned = t.royalties_earned + params[2]; return 1 end
                else
                    t = mockDb.tracks[params[2]]
                    if t then t.streams = t.streams + 1; t.royalties_earned = t.royalties_earned + params[1]; return 1 end
                end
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
            -- Atomic seasonal claims & expansion tables (update.await)
            elseif sql:find('INSERT IGNORE INTO `srp_seasonal_claims`', 1, true) then
                local k = params[1] .. ':' .. params[2] .. ':' .. params[3]
                if mockDb.seasonal[k] then return 0 end
                mockDb.seasonal[k] = { season_key = params[1], spot_id = params[2], citizenid = params[3] }
                return 1
            elseif sql:find('DELETE FROM `srp_seasonal_claims`', 1, true) then
                local k = params[1] .. ':' .. params[2] .. ':' .. params[3]
                if mockDb.seasonal[k] then mockDb.seasonal[k] = nil; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_scheduled_events` SET `rsvp_cids`', 1, true) then
                local r = mockDb.scheduled[params[2]]
                if r then r.rsvp_cids = params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_scheduled_events` SET `status` = ? WHERE `id` = ? AND `status` = ?', 1, true) then
                local r = mockDb.scheduled[params[2]]
                if r and r.status == params[3] then r.status = params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_scheduled_events` SET `status` = ? WHERE `id` = ?', 1, true) then
                local r = mockDb.scheduled[params[2]]
                if r then r.status = params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_activity_challenges` SET `claimed` = 1', 1, true) then
                local r = mockDb.challenges[params[1] .. ':' .. params[2] .. ':' .. params[3]]
                if r and r.claimed == 0 and r.progress >= params[4] then r.claimed = 1; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_activity_challenges` SET `claimed` = 0', 1, true) then
                local r = mockDb.challenges[params[1] .. ':' .. params[2] .. ':' .. params[3]]
                if r then r.claimed = 0; return 1 end
                return 0
            elseif sql:find('INSERT IGNORE INTO `srp_commerce_tx_journal`', 1, true) then
                if mockDb.commerceJournal[params[1]] then return 0 end
                mockDb.commerceJournal[params[1]] = { idempotency_key = params[1], tx_kind = params[2], citizenid = params[3], amount = params[4], status = params[5], payload_json = params[6] }
                return 1
            elseif sql:find('UPDATE `srp_commerce_tx_journal` SET `status` = ?, `payload_json` = ?, `note` = ? WHERE `idempotency_key` = ? AND `status` = ?', 1, true) then
                local j = mockDb.commerceJournal[params[4]]
                if j and j.status == params[5] then j.status = params[1]; j.payload_json = params[2]; j.note = params[3]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_commerce_tx_journal` SET `status` = ?, `note` = ? WHERE `idempotency_key` = ? AND `status` = ?', 1, true) then
                local j = mockDb.commerceJournal[params[3]]
                if j and j.status == params[4] then j.status = params[1]; j.note = params[2]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_commerce_tx_journal` SET `status` = ?, `payload_json` = ?, `note` = ?', 1, true) then
                local j = mockDb.commerceJournal[params[4]]
                if j then j.status = params[1]; j.payload_json = params[2]; j.note = params[3]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_commerce_tx_journal`', 1, true) then
                local j = mockDb.commerceJournal[params[3]]
                if j then j.status = params[1]; j.note = params[2]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_commerce_treasury_migrations` SET `status` = ?, `note` = ?, `completed_at`', 1, true) then
                local m = mockDb.commerceMigrations[params[3]]
                if m then m.status = params[1]; m.note = params[2]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_commerce_treasury_migrations` SET `status` = ?, `note` = ? WHERE `idempotency_key` = ? AND `status` = ?', 1, true) then
                local m = mockDb.commerceMigrations[params[3]]
                if m and m.status == params[4] then m.status = params[1]; m.note = params[2]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_commerce_treasury_migrations` SET `status` = ?, `note` = ? WHERE `idempotency_key` = ?', 1, true) then
                local m = mockDb.commerceMigrations[params[3]]
                if m then m.status = params[1]; m.note = params[2]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_commerce_treasury_migrations` SET `status` = ?, `note` = ? WHERE `status` = ?', 1, true) then
                local n = 0
                for _, m in pairs(mockDb.commerceMigrations) do
                    if m.status == params[3] then m.status = params[1]; m.note = params[2]; n = n + 1 end
                end
                return n
            elseif sql:find('INSERT IGNORE INTO `srp_commerce_pending_refunds`', 1, true) then
                for _, r in ipairs(mockDb.commerceRefunds) do if r.idempotency_key == params[1] then return 0 end end
                local id = #mockDb.commerceRefunds + 1
                mockDb.commerceRefunds[id] = { id = id, idempotency_key = params[1], citizenid = params[2], account = params[3], amount = params[4], reason = params[5], status = params[6] }
                return 1
            elseif sql:find('UPDATE `srp_commerce_pending_refunds` SET `status` = ? WHERE `id` = ? AND `citizenid` = ? AND `status` = ?', 1, true) then
                local r = mockDb.commerceRefunds[params[2]]
                if r and r.citizenid == params[3] and r.status == params[4] then r.status = params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_commerce_pending_refunds` SET `status` = ?, `claimed_at` = CURRENT_TIMESTAMP WHERE `id` = ? AND `status` = ?', 1, true) then
                local r = mockDb.commerceRefunds[params[2]]
                if r and r.status == params[3] then r.status = params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_commerce_pending_refunds` SET `status` = ?, `claimed_at` = CURRENT_TIMESTAMP', 1, true) then
                local r = mockDb.commerceRefunds[params[2]]
                if r and r.citizenid == params[3] and r.status == params[4] then r.status = params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_commerce_pending_refunds` SET `status` = ?, `claimed_at` = NULL', 1, true) then
                local r = mockDb.commerceRefunds[params[2]]
                if r and (not params[3] or r.status == params[3]) then r.status = params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_commerce_pending_refunds` SET `status` = ? WHERE `id` = ? AND `status` = ?', 1, true) then
                local r = mockDb.commerceRefunds[params[2]]
                if r and r.status == params[3] then r.status = params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_commerce_pending_refunds` SET `status` = ? WHERE `status` = ?', 1, true) then
                local n = 0
                for _, r in ipairs(mockDb.commerceRefunds) do
                    if r.status == params[2] then r.status = params[1]; n = n + 1 end
                end
                return n
            elseif sql:find('UPDATE `srp_commerce_businesses` SET `balance` = `balance` + ?, `treasury_mode` = ?', 1, true) then
                local b = mockDb.commerceBiz[params[3]]
                if not b or b.treasury_mode ~= params[4] then error('treasury mode mismatch') end
                b.balance = b.balance + params[1]; b.treasury_mode = params[2]; return 1
            elseif sql:find('UPDATE `srp_commerce_businesses` SET `treasury_mode` = ?', 1, true) then
                local b = mockDb.commerceBiz[params[2]]
                if not b or b.treasury_mode ~= params[3] then error('treasury mode mismatch') end
                b.treasury_mode = params[1]; return 1
            elseif sql:find('UPDATE `srp_commerce_stock` SET `quantity` = IF(`quantity` >= ?, `quantity` - ?, NULL)', 1, true) then
                local s = mockDb.commerceStock[params[3] .. ':' .. params[4]]
                if not s or s.quantity < params[1] then error('Column quantity cannot be null') end
                s.quantity = s.quantity - params[2]; return 1
            elseif sql:find('UPDATE `srp_commerce_businesses` SET `balance` = IF(`balance` >= ?, `balance` - ?, NULL)', 1, true) then
                local b = mockDb.commerceBiz[params[3]]
                if not b or b.treasury_mode ~= params[4] or b.balance < params[1] then error('Column balance cannot be null') end
                b.balance = b.balance - params[2]; return 1
            elseif sql:find("UPDATE `srp_commerce_freight` SET `status` = IF(`status` = 'accepted'", 1, true) then
                local f = mockDb.commerceFreight[params[2]]
                if not f or f.status ~= 'accepted' or f.driver_cid ~= params[1] then error('Column status cannot be null') end
                f.status = 'completed'; return 1
            elseif sql:find('UPDATE `srp_commerce_businesses` SET `reputation` = `reputation` + ?, `shift_sales_today`', 1, true) then
                local b = mockDb.commerceBiz[params[4]]
                if b then
                    b.reputation = (b.reputation or 0) + params[1]
                    b.shift_sales_today = params[2]
                    b.shift_day_key = params[3]
                    return 1
                end
                return 0
            elseif sql:find('UPDATE `srp_commerce_businesses` SET `tier` = ? WHERE `business_id` = ? AND `tier` = ?', 1, true) then
                local b = mockDb.commerceBiz[params[2]]
                if b and (b.tier or 1) == params[3] then b.tier = params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_commerce_businesses` SET `reputation`', 1, true) then
                local b = mockDb.commerceBiz[params[2]]
                if b then b.reputation = (b.reputation or 0) + params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_commerce_businesses` SET `tagline`', 1, true) then
                local b = mockDb.commerceBiz[params[2]]
                if b then b.tagline = params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_commerce_stock` SET `quantity` = `quantity` - ?', 1, true) then
                local s = mockDb.commerceStock[params[2] .. ':' .. params[3]]
                if s and s.quantity >= params[4] then s.quantity = s.quantity - params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_commerce_stock` SET `quantity` = `quantity` + ?', 1, true) then
                local s = mockDb.commerceStock[params[2] .. ':' .. params[3]]
                if s then s.quantity = s.quantity + params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_commerce_businesses` SET `owner_cid`', 1, true) then
                local b = mockDb.commerceBiz[params[3]]
                if sql:find('IS NULL', 1, true) then
                    if b and b.owner_cid == nil then b.owner_cid = params[1]; b.owner_name = params[2]; return 1 end
                    return 0
                else
                    if b then b.owner_cid = params[1]; b.owner_name = params[2]; return 1 end
                    return 0
                end
            elseif sql:find('UPDATE `srp_commerce_businesses` SET `balance` = `balance` - ?', 1, true) then
                local b = mockDb.commerceBiz[params[2]]
                if b and b.balance >= params[3] then b.balance = b.balance - params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_commerce_businesses` SET `balance` = `balance` + ?', 1, true) then
                local b = mockDb.commerceBiz[params[2]]
                if b and (not params[3] or b.treasury_mode == params[3]) then b.balance = b.balance + params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_commerce_freight` SET `status` = ?, `driver_cid` = ?, `driver_name` = ?', 1, true) then
                local f = mockDb.commerceFreight[params[4]]
                if f and f.status == params[5] then f.status = params[1]; f.driver_cid = params[2]; f.driver_name = params[3]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_commerce_freight` SET `status` = ?, `completed_at` = CURRENT_TIMESTAMP', 1, true) then
                local f = mockDb.commerceFreight[params[2]]
                if f and f.status == params[3] and f.driver_cid == params[4] then f.status = params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_commerce_freight` SET `status` = ?, `completed_at` = NULL', 1, true) then
                local f = mockDb.commerceFreight[params[2]]
                if f then f.status = params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_commerce_freight` SET `status` = ?, `driver_cid` = NULL', 1, true) then
                local f = mockDb.commerceFreight[params[2]]
                if f and f.status == params[3] and f.driver_cid == params[4] then f.status = params[1]; f.driver_cid = nil; return 1 end
                return 0
            elseif sql:find('DELETE FROM `srp_commerce_employees`', 1, true) then
                local k = params[1] .. ':' .. params[2]
                if sql:find('<>', 1, true) then
                    if mockDb.commerceEmp[k] and mockDb.commerceEmp[k].role ~= 'owner' then mockDb.commerceEmp[k] = nil; return 1 end
                    return 0
                else
                    if mockDb.commerceEmp[k] then mockDb.commerceEmp[k] = nil; return 1 end
                    return 0
                end
            elseif sql:find('INSERT IGNORE INTO `srp_exploration_codex`', 1, true) then
                local k = params[1] .. ':' .. params[2]
                if mockDb.codex[k] then return 0 end
                mockDb.codex[k] = { citizenid = params[1], relic_id = params[2] }
                return 1
            elseif sql:find('INSERT IGNORE INTO `srp_music_streams`', 1, true) then
                local k = params[1] .. ':' .. params[2] .. ':' .. params[3]
                if mockDb.musicStreams[k] then return 0 end
                mockDb.musicStreams[k] = true
                return 1
            elseif sql:find('UPDATE `srp_music_splits` SET `pending_payout` = `pending_payout` + ?', 1, true) then
                local s = mockDb.musicSplits[params[2] .. ':' .. params[3]]
                if s then s.pending_payout = s.pending_payout + params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_music_splits` SET `pending_payout` = `pending_payout` - ?', 1, true) then
                local s = mockDb.musicSplits[params[2] .. ':' .. params[3]]
                if s and s.pending_payout >= params[4] then s.pending_payout = s.pending_payout - params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_music_concerts` SET `status` = ?', 1, true) then
                local c = mockDb.concerts[params[2]]
                if c then c.status = params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_music_concerts` SET `tickets_sold` = `tickets_sold` + 1', 1, true) then
                local c = mockDb.concerts[params[1]]
                if c and c.tickets_sold < c.capacity and (c.status == 'scheduled' or c.status == 'live') then c.tickets_sold = c.tickets_sold + 1; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_music_concerts` SET `tickets_sold` = `tickets_sold` - 1', 1, true) then
                local c = mockDb.concerts[params[1]]
                if c and c.tickets_sold > 0 then c.tickets_sold = c.tickets_sold - 1; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_music_concerts` SET `revenue_pending` = `revenue_pending` + ?', 1, true) then
                local c = mockDb.concerts[params[2]]
                if c then c.revenue_pending = c.revenue_pending + params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_music_concerts` SET `revenue_pending` = `revenue_pending` - ?', 1, true) then
                local c = mockDb.concerts[params[2]]
                if c and c.host_cid == params[3] and c.revenue_pending >= params[4] then c.revenue_pending = c.revenue_pending - params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_music_tickets` SET `redeemed` = 1', 1, true) then
                local tk = mockDb.tickets[params[1]]
                if tk and tk.concert_id == params[2] and tk.redeemed == 0 then tk.redeemed = 1; return 1 end
                return 0
            elseif sql:find('INSERT IGNORE INTO `srp_tournament_entries`', 1, true) then
                local k = params[1] .. ':' .. params[2]
                if mockDb.tourneyEntries[k] then return 0 end
                mockDb.tourneyEntries[k] = { tournament_id = params[1], citizenid = params[2], player_name = params[3], best_score = 0, submitted = 0, refunded = 0 }
                return 1
            elseif sql:find('UPDATE `srp_tournaments` SET `status` = ?, `started_at_unix` = ?', 1, true) then
                local t = mockDb.tournaments[params[3]]
                if t and t.status == params[4] then t.status = params[1]; t.started_at_unix = params[2]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_tournaments` SET `escrow_pot`', 1, true) then
                local t = mockDb.tournaments[params[2]]
                if t then t.escrow_pot = t.escrow_pot + params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_tournaments` SET `status` = ?, `winner_cid`', 1, true) then
                local t = mockDb.tournaments[params[4]]
                if t and t.status == params[5] then t.status = params[1]; t.winner_cid = params[2]; t.winner_name = params[3]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_tournaments` SET `status` = ? WHERE `id` = ? AND `status` IN', 1, true) then
                local t = mockDb.tournaments[params[2]]
                if t and (t.status == 'open' or t.status == 'active') then t.status = params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_tournaments` SET `status` = ? WHERE `id` = ? AND `status` = ?', 1, true) then
                local t = mockDb.tournaments[params[2]]
                if t and t.status == params[3] then t.status = params[1]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_tournaments` SET `payout_claimed` = 1', 1, true) then
                local tid = #params == 2 and params[1] or params[1]
                local t = mockDb.tournaments[tid]
                if t and t.payout_claimed == 0 then t.payout_claimed = 1; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_tournaments` SET `payout_claimed` = 0', 1, true) then
                local t = mockDb.tournaments[params[1]]
                if t then t.payout_claimed = 0; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_tournament_entries` SET `best_score` = ?, `submitted` = 1', 1, true) then
                local e = mockDb.tourneyEntries[params[4] .. ':' .. params[5]]
                if e and e.submitted == 0 then e.best_score = params[1]; e.submitted = 1; e.session_token = params[2]; e.validation_tier = params[3]; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_tournament_entries` SET `best_score`', 1, true) then
                local e = mockDb.tourneyEntries[params[2] .. ':' .. params[3]]
                if e then e.best_score = math.max(e.best_score, params[1]); return 1 end
                return 0
            elseif sql:find('UPDATE `srp_tournament_entries` SET `refunded` = 1', 1, true) then
                local e = mockDb.tourneyEntries[params[1] .. ':' .. params[2]]
                if e and e.refunded == 0 then e.refunded = 1; return 1 end
                return 0
            elseif sql:find('UPDATE `srp_gang_objectives` SET `claimed` = 1', 1, true) then
                local g = mockDb.gangObjectives[params[2] .. ':' .. params[3] .. ':' .. params[4]]
                if g and g.claimed == 0 and g.progress >= params[5] then g.claimed = 1; g.claimed_by_cid = params[1]; return 1 end
                return 0
            elseif sql:find('INSERT IGNORE INTO `srp_civic_certs`', 1, true) then
                local k = params[1] .. ':' .. params[2]
                if mockDb.civicCerts[k] then return 0 end
                mockDb.civicCerts[k] = { citizenid = params[1], cert_id = params[2] }
                return 1
            elseif sql:find('INSERT IGNORE INTO `srp_civic_offer_claims`', 1, true) then
                local k = params[1] .. ':' .. params[2] .. ':' .. params[3]
                if mockDb.civicOffers[k] then return 0 end
                mockDb.civicOffers[k] = { week_key = params[1], offer_id = params[2], citizenid = params[3] }
                return 1
            elseif sql:find('UPDATE `srp_motorsport_clubs` SET `sponsor_job`', 1, true) then
                local c = mockDb.msClubs[params[3]]
                if c then c.sponsor_job = params[1]; c.sponsor_pledge = c.sponsor_pledge + params[2]; return 1 end
                return 0
            elseif sql:find('INSERT IGNORE INTO `srp_crafting_benches`', 1, true) then
                if mockDb.craftingBenches[params[1]] then return 0 end
                mockDb.craftingBenches[params[1]] = { property_id = params[1], owner_cid = params[2], property_name = params[3], coords_x = params[4], coords_y = params[5], coords_z = params[6], bench_tier = 1 }
                return 1
            elseif sql:find('UPDATE `srp_crafting_benches` SET `bench_tier` = 2', 1, true) then
                local b = mockDb.craftingBenches[params[1]]
                if b and b.owner_cid == params[2] and b.bench_tier == 1 then b.bench_tier = 2; return 1 end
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
            elseif sql:find('INTO `srp_scheduled_events`', 1, true) then
                local id = #mockDb.scheduled + 1
                mockDb.scheduled[id] = { id = id, title = params[1], description = params[2], category = params[3], starts_at_label = params[4], coords_x = params[5], coords_y = params[6], coords_z = params[7], host_cid = params[8], host_name = params[9], rsvp_cids = params[10], status = params[11], weather_preset = params[12], meta_json = params[13] }
                return id
            elseif sql:find('INTO `srp_commerce_freight`', 1, true) then
                local id = #mockDb.commerceFreight + 1
                if sql:find('`journal_key`', 1, true) then
                    for _, existing in ipairs(mockDb.commerceFreight) do
                        if existing.journal_key == params[1] then return nil end
                    end
                    mockDb.commerceFreight[id] = { id = id, journal_key = params[1], business_id = params[2], item_name = params[3], quantity = params[4], delivery_fee = params[5], status = params[6], requires_cert = params[7], created_by_cid = params[8] }
                else
                    mockDb.commerceFreight[id] = { id = id, business_id = params[1], item_name = params[2], quantity = params[3], delivery_fee = params[4], status = params[5], requires_cert = params[6], created_by_cid = params[7] }
                end
                return id
            elseif sql:find('INTO `srp_commerce_ledger`', 1, true) then
                local id = #mockDb.commerceLedger + 1
                mockDb.commerceLedger[id] = { id = id, business_id = params[1], entry_type = params[2], amount = params[3], treasury_mode = params[4], actor_cid = params[5], note = params[6] }
                return id
            elseif sql:find('INTO `srp_music_labels`', 1, true) then
                local id = #mockDb.musicLabels + 1
                mockDb.musicLabels[id] = { id = id, name = params[1], owner_cid = params[2], owner_name = params[3], default_cut_bps = params[4] }
                return id
            elseif sql:find('INTO `srp_music_concerts`', 1, true) then
                local id = #mockDb.concerts + 1
                mockDb.concerts[id] = { id = id, venue_id = params[1], title = params[2], host_cid = params[3], host_name = params[4], starts_at_label = params[5], ticket_price = params[6], capacity = params[7], tickets_sold = 0, revenue_pending = 0, status = params[8], stream_url = params[9] }
                return id
            elseif sql:find('INTO `srp_music_tickets`', 1, true) then
                mockDb.tickets[params[1]] = { ticket_code = params[1], concert_id = params[2], buyer_cid = params[3], buyer_name = params[4], redeemed = 0 }
                return 1
            elseif sql:find('INTO `srp_tournaments`', 1, true) then
                local id = #mockDb.tournaments + 1
                mockDb.tournaments[id] = { id = id, sport_id = params[1], title = params[2], host_cid = params[3], host_name = params[4], buy_in = params[5], max_players = params[6], escrow_pot = params[7], status = params[8], payout_claimed = 0 }
                return id
            elseif sql:find('INTO `srp_motorsport_clubs`', 1, true) then
                local id = #mockDb.msClubs + 1
                mockDb.msClubs[id] = { id = id, name = params[1], tag = params[2], owner_cid = params[3], owner_name = params[4], sponsor_pledge = 0, points = 0 }
                return id
            elseif sql:find('INTO `srp_motorsport_trials`', 1, true) then
                local id = #mockDb.msTrials + 1
                mockDb.msTrials[id] = { id = id, track_id = params[1], vehicle_class = params[2], model_name = params[3], day_key = params[4], citizenid = params[5], driver_name = params[6], elapsed_ms = params[7] }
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
    transaction = {
        await = function(queries)
            if mockFailNextSqlTx then
                mockFailNextSqlTx = false
                return false
            end
            local function deepCopy(v)
                if type(v) ~= 'table' then return v end
                local out = {}
                for k, val in pairs(v) do out[k] = deepCopy(val) end
                return out
            end
            local snap = deepCopy(mockDb)
            local ok = pcall(function()
                for i = 1, #queries do
                    local q = queries[i]
                    local sql, vals = q.query, q.values or q.parameters or {}
                    if sql:find('INSERT INTO `srp_commerce_ledger`', 1, true) then
                        MySQL.insert.await(sql, vals)
                    elseif sql:find('INSERT INTO `srp_commerce_stock`', 1, true)
                        or sql:find('INSERT INTO `srp_commerce_drivers`', 1, true)
                        or sql:find('INSERT INTO `srp_commerce_employees`', 1, true)
                        or sql:find('INSERT INTO `srp_commerce_tx_journal`', 1, true)
                        or sql:find('INSERT INTO `srp_commerce_treasury_migrations`', 1, true) then
                        MySQL.query.await(sql, vals)
                    else
                        MySQL.update.await(sql, vals)
                    end
                end
            end)
            if not ok then
                mockDb = snap
                return false
            end
            return true
        end,
    },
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
            GetMoney = function(acct)
                return acct == 'bank' and wBank[src] or wCash[src]
            end,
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
local arc1 = mockCallbacks['srp_leisure:startArcade'](50, 'snake')
assertTrue(arc1.ok and type(arc1.sessionToken) == 'string', 'started paid Neon Snake session ($25) with session nonce')
mockGameTimer = mockGameTimer + 6000
assertEq(mockCallbacks['srp_leisure:submitScore'](50, 'snake', 999999, arc1.sessionToken).ok, false, 'rejects out-of-bounds score (>5000)')
local arc2 = mockCallbacks['srp_leisure:startArcade'](50, 'snake')
assertTrue(arc2.ok, 'started 2nd Neon Snake session')
mockGameTimer = mockGameTimer + 6000
assertTrue(mockCallbacks['srp_leisure:submitScore'](50, 'snake', 350, arc2.sessionToken).ok, 'saved valid arcade score 350')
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
mockDb.civic['CID50'] = nil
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
local sp1 = mockCallbacks['srp_sports:startSession'](50, 'bowling')
assertTrue(sp1.ok and type(sp1.sessionToken) == 'string', 'started paid bowling session ($50) with session nonce')
mockGameTimer = mockGameTimer + 15000
assertEq(mockCallbacks['srp_sports:submitScore'](50, 'bowling', 301, 'hack', sp1.sessionToken).ok, false, 'rejects bowling score > 300 perfect game cap')
local sp2 = mockCallbacks['srp_sports:startSession'](50, 'bowling')
assertTrue(sp2.ok, 'started 2nd bowling session')
mockGameTimer = mockGameTimer + 15000
assertTrue(mockCallbacks['srp_sports:submitScore'](50, 'bowling', 245, '10 frames', sp2.sessionToken).ok, 'recorded valid bowling score 245')
assertEq(#mockCallbacks['srp_sports:getLeaderboard'](50, 'bowling'), 1, 'bowling leaderboard returns 1 entry')
mockPeds[50] = SRPSportsConfig.sports.pool.venues[1].coords
local sp3 = mockCallbacks['srp_sports:startSession'](50, 'pool')
assertTrue(sp3.ok, 'started paid 8-Ball Pool session ($35)')
mockGameTimer = mockGameTimer + 15000
assertTrue(mockCallbacks['srp_sports:submitScore'](50, 'pool', 920, '8/9 potted', sp3.sessionToken).ok, 'recorded valid pool score 920')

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

-- ============================================================================
-- Load 4 NEW Ultimate City Expansion modules
-- ============================================================================
loadResource('srp_city_pulse', {
    'resources/[custom]/srp_city_pulse/config.lua',
    'resources/[custom]/srp_city_pulse/shared/catalog.lua',
    'resources/[custom]/srp_city_pulse/server/main.lua',
})
loadResource('srp_commerce', {
    'resources/[custom]/srp_commerce/config.lua',
    'resources/[custom]/srp_commerce/server/main.lua',
})
loadResource('srp_exploration', {
    'resources/[custom]/srp_exploration/config.lua',
    'resources/[custom]/srp_exploration/server/main.lua',
})
loadResource('srp_motorsports', {
    'resources/[custom]/srp_motorsports/config.lua',
    'resources/[custom]/srp_motorsports/server/main.lua',
})
mockResourceStates.srp_activities = 'started'
mockResourceStates.srp_leisure = 'started'
mockResourceStates.srp_sports = 'started'
mockResourceStates.srp_rentals = 'started'
mockResourceStates.srp_skills = 'started'
mockResourceStates.srp_venues = 'started'
mockResourceStates.srp_groups = 'started'
mockResourceStates.srp_civic_rep = 'started'
mockResourceStates.srp_commerce = 'started'
mockResourceStates.srp_exploration = 'started'
mockResourceStates.srp_motorsports = 'started'
mockResourceStates.srp_underworld = 'started'
loadResource('srp_crafting', {
    'resources/[custom]/srp_crafting/config.lua',
    'resources/[custom]/srp_crafting/server/main.lua',
})
mockResourceStates.srp_crafting = 'started'

-- ============================================================================
-- 16. Expansion feature flags default-OFF & preservation checks
-- ============================================================================
origPrint('--- Suite 16: Expansion flags default OFF ---')
local newFlags = {
    'cityPulseEnabled', 'scheduledEventsEnabled', 'civilianExpansionEnabled',
    'commerceSupplyChainEnabled', 'explorationEnabled', 'musicIndustryExpansionEnabled',
    'competitiveTournamentsEnabled', 'paidTournamentsEnabled', 'underworldExpansionEnabled', 'civicOpportunitiesEnabled',
    'motorsportLeaguesEnabled',
}
for _, fl in ipairs(newFlags) do
    assertEq(mockExports.srp_config.GetFeatureFlag(fl), false, 'flag defaults OFF: ' .. fl)
end
assertEq(mockExports.srp_config.Get('economy.starterCash', 0), 2500, 'preserves starterCash = 2500')
assertEq(mockExports.srp_config.Get('economy.starterBank', 0), 12500, 'preserves starterBank = 12500')
assertEq(mockCallbacks['srp_city_pulse:get'](50).enabled, false, 'srp_city_pulse gated OFF by default')
assertEq(mockCallbacks['srp_leisure:getCalendar'](50).enabled, false, 'srp_leisure calendar gated OFF by default')
assertEq(mockCallbacks['srp_activities:getChallenges'](50).enabled, false, 'srp_activities challenges gated OFF by default')
assertEq(mockCallbacks['srp_commerce:getOverview'](50).enabled, false, 'srp_commerce gated OFF by default')
assertEq(mockCallbacks['srp_exploration:getOverview'](50).enabled, false, 'srp_exploration gated OFF by default')
assertEq(mockCallbacks['srp_venues:getMusicHub'](50).enabled, false, 'srp_venues music expansion gated OFF by default')
assertEq(mockCallbacks['srp_sports:getTournaments'](50).enabled, false, 'srp_sports tournaments gated OFF by default')
assertEq(mockCallbacks['srp_underworld:getContracts'](50).enabled, false, 'srp_underworld contracts gated OFF by default')
assertEq(mockCallbacks['srp_civic_rep:getOpportunities'](50).enabled, false, 'srp_civic_rep certs gated OFF by default')
assertEq(mockCallbacks['srp_motorsports:getOverview'](50, 'A').enabled, false, 'srp_motorsports gated OFF by default')

-- ============================================================================
-- 17. Workstream J — srp_city_pulse (60-slot PR #1 parity + live counts)
-- ============================================================================
origPrint('--- Suite 17: srp_city_pulse (Workstream J) ---')
mockConvars.srp_flag_cityPulseEnabled = 'true'
mockGameTimer = 1300000
local soloOk = true
for slot = 0, 59 do
    local picks = SRPCityPulseSelect(slot, 1, function() return true end, function() return false end)
    if #picks ~= 3 then soloOk = false end
    for _, item in ipairs(picks) do
        if item.command == 'crew' then soloOk = false end
        if SRPCityPulseConfig.allowedCommands[item.command] ~= true then soloOk = false end
    end
end
assertTrue(soloOk, '60-slot City Pulse deterministic selector avoids min=2 crew when solo & matches allowlist')
local bankBeforePulse = wBank[50]
local pulseRes = mockCallbacks['srp_city_pulse:get'](50, true)
assertTrue(pulseRes.enabled and pulseRes.activePlayers >= 2 and pulseRes.activeEvents == 0, 'City Pulse reports truthful live counts')
assertEq(wBank[50], bankBeforePulse, 'opening City Pulse grants zero rewards')
local noGearPicks = SRPCityPulseSelect(2, 1, function() return true end, function() return false end, function() return false end)
assertTrue(noGearPicks[1].command == 'harvest' or noGearPicks[1].command == 'build', 'City Pulse prefers zero-tool starter activities when player carries no tools')

-- ============================================================================
-- 18. Workstream K — srp_leisure unified calendar, City Cup & drill weather restore
-- ============================================================================
origPrint('--- Suite 18: srp_leisure calendar (Workstream K) ---')
mockConvars.srp_flag_scheduledEventsEnabled = 'true'
mockGameTimer = 1400000
mockAce['50:admin'] = true
mockAce['51:admin'] = false
GlobalState.weather = { weather = 'CLEAR', time = 30, hasSnow = false, windSpeed = 0.1 }
assertEq(mockCallbacks['srp_leisure:scheduleEvent'](51, 'Unauthorized Drill', 'Storm test', 'disaster_drill', 'Fri 8PM', 'storm_rescue').ok, false, 'non-admin blocked from scheduling disaster drill')
local cup = mockCallbacks['srp_leisure:scheduleEvent'](50, '', '', 'city_cup', 'Sat 8PM EST', '')
assertTrue(cup.ok and cup.title == 'Los Santos City Cup', 'admin scheduled 3-stage City Cup from template')
local drill = mockCallbacks['srp_leisure:scheduleEvent'](50, 'Harbor Rescue Drill', 'Optional storm rescue training', 'disaster_drill', 'Sun 7PM EST', 'storm_rescue')
assertTrue(drill.ok, 'admin scheduled reversible storm rescue drill')
local rsvp = mockCallbacks['srp_leisure:toggleCalendarRsvp'](51, drill.id)
assertTrue(rsvp.ok and rsvp.rsvped and rsvp.rsvpCount == 2, 'player 51 RSVPed to scheduled drill')
local launched = mockCallbacks['srp_leisure:activateScheduledEvent'](50, drill.id)
assertTrue(launched.ok and launched.weatherApplied and GlobalState.weather.weather == 'THUNDER', 'launching drill applies temporary THUNDER weather')
assertEq(mockExports.srp_leisure.GetActiveEventCount(), 1, 'GetActiveEventCount reflects mirrored live scheduled event')
local ended = mockCallbacks['srp_leisure:endScheduledEvent'](50, drill.id)
assertTrue(ended.ok and GlobalState.weather.weather == 'CLEAR', 'ending drill restores original CLEAR pre-drill weather')
assertEq(mockExports.srp_leisure.GetActiveEventCount(), 0, 'GetActiveEventCount resets to 0 after ending drill')

-- ============================================================================
-- 19. Workstream C — srp_activities daily/weekly challenges & atomic claim
-- ============================================================================
origPrint('--- Suite 19: srp_activities challenges (Workstream C) ---')
mockConvars.srp_flag_civilianExpansionEnabled = 'true'
mockGameTimer = 1500000
mockPeds[50] = SRPActivitiesConfig.activities.farming.zones[1].coords
for i = 1, 5 do
    mockGameTimer = mockGameTimer + 10000
    assertTrue(mockCallbacks['srp_activities:completeGather'](50, 'farming').ok, 'farming gather #' .. i .. ' succeeds with expansion enabled')
end
local chBefore = wBank[50]
local chClaim = mockCallbacks['srp_activities:claimChallenge'](50, 'daily_harvest')
assertTrue(chClaim.ok and chClaim.reward == 450, 'claimed daily_harvest challenge ($450 bank)')
assertEq(wBank[50], chBefore + 450, 'daily_harvest payout deposited to bank')
assertEq(mockCallbacks['srp_activities:claimChallenge'](50, 'daily_harvest').ok, false, 'blocks duplicate claim on daily_harvest')

-- ============================================================================
-- 20. Workstream L — srp_civic_rep diverse-action certs & cross-module export
-- ============================================================================
origPrint('--- Suite 20: srp_civic_rep certifications (Workstream L) ---')
mockConvars.srp_flag_civicOpportunitiesEnabled = 'true'
mockGameTimer = 1600000
wBank[50] = 30000
wBank[51] = 30000
mockDb.civic['CID51'] = { citizenid = 'CID51', points = 80, positive_actions = 4, bonus_day_key = '2026-12-10', bonus_count_today = 0, total_bonuses_earned = 0 }
mockExports.srp_civic_rep.RecordPositiveAction(51, 'freight_delivery', 10, { bypassCooldown = true, rollValue = 0.99 })
assertEq(mockCallbacks['srp_civic_rep:earnCertification'](51, 'commercial_freight').ok, false, 'blocks cert with only 1 distinct activity type (anti-farming)')
mockExports.srp_civic_rep.RecordPositiveAction(51, 'sell_farming', 10, { bypassCooldown = true, rollValue = 0.99 })
assertTrue(mockCallbacks['srp_civic_rep:earnCertification'](51, 'commercial_freight').ok, 'grants commercial_freight cert with points + 2 distinct activity types')
assertTrue(mockExports.srp_civic_rep.HasCertification(51, 'commercial_freight'), 'HasCertification returns true for certified driver')
assertEq(mockExports.srp_civic_rep.HasCertification(50, 'commercial_freight'), false, 'HasCertification returns false for uncertified citizen')
assertTrue(mockCallbacks['srp_civic_rep:claimOffer'](51, 'freight_grant').ok, 'claims weekly DOT freight grant once')
assertEq(mockCallbacks['srp_civic_rep:claimOffer'](51, 'freight_grant').ok, false, 'blocks duplicate weekly grant claim')

-- ============================================================================
-- 21. Workstreams B+D — srp_commerce persisted treasury & crash-safe intent-WAL
-- ============================================================================
do -- Suite 21a: persistent ownership, audited migration & banking outage fail-closed
origPrint('--- Suite 21: srp_commerce persistent treasury & intent-WAL (Workstreams B+D) ---')
mockConvars.srp_flag_commerceSupplyChainEnabled = 'true'
mockGameTimer = 1700000
assertEq(mockExports.srp_commerce.IsReady(), true, 'srp_commerce marks ready after startup recovery')
-- Presence of a Renewed-Banking job account MUST NOT silently flip persisted 'internal' mode!
mockSocietyAccounts.burgershot = 4000
local bsMode0, bsAvail0 = mockExports.srp_commerce.GetTreasuryMode('burgershot')
local bmMode0, bmAvail0 = mockExports.srp_commerce.GetTreasuryMode('beanmachine')
assertTrue(bsMode0 == 'internal' and bsAvail0 == true, 'burgershot stays persisted internal despite existing society account')
assertTrue(bmMode0 == 'internal' and bmAvail0 == true, 'beanmachine persists internal mode')
-- Non-admin blocked from migrating treasury
assertEq(mockCallbacks['srp_commerce:migrateTreasury'](51, 'burgershot', 'society', 'hijack').ok, false, 'non-admin blocked from migrating business treasury')
-- Explicit, audited admin migration transfers exact $2500 internal -> society (4000 -> 6500)
local mig1 = mockCallbacks['srp_commerce:migrateTreasury'](50, 'burgershot', 'society', 'Move BurgerShot to Renewed-Banking')
assertTrue(mig1.ok and mig1.fromMode == 'internal' and mig1.toMode == 'society' and mig1.transferred == 2500, 'admin explicitly migrated burgershot internal -> society ($2500)')
assertEq(mockSocietyAccounts.burgershot, 6500, 'society treasury received exact $2500 migration transfer')
assertEq(mockDb.commerceBiz.burgershot.balance, 0, 'internal balance zeroed on internal -> society migration')
assertEq(mockDb.commerceMigrations[mig1.idempotencyKey].status, 'completed', 'migration audit row recorded as completed')
-- Temporary Renewed-Banking outage MUST fail closed — zero silent fallback to internal balance!
mockResourceStates['Renewed-Banking'] = 'stopped'
local outMode, outAvail = mockExports.srp_commerce.GetTreasuryMode('burgershot')
assertTrue(outMode == 'society' and outAvail == false, 'during banking outage burgershot remains society (available=false)')
local outOv = mockCallbacks['srp_commerce:getOverview'](50)
local bsOv = nil
for _, b in ipairs(outOv.businesses) do if b.id == 'burgershot' then bsOv = b end end
assertTrue(bsOv ~= nil and bsOv.treasuryMode == 'society' and bsOv.treasuryAvailable == false and bsOv.balance == nil, 'overview reports society unavailable with nil balance (never substitutes internal)')
mockDb.commerceStock['distributor:srp_wheat'].quantity = 10
mockDb.commerceStock['burgershot:srp_gourmet_burger'].quantity = 2
mockDb.commerceBiz.burgershot.balance = 9999 -- Sentinel proving internal balance is NEVER touched during outage
mockPeds[51] = SRPCommerceConfig.businesses.burgershot.coords
local outOrd = mockCallbacks['srp_commerce:createWholesaleOrder'](50, 'burgershot', 'srp_wheat', 2, 'idemp_outage_ord')
assertTrue(outOrd.ok == false and outOrd.treasuryUnavailable == true, 'wholesale order pauses fail-closed during Renewed-Banking outage')
local outBuy = mockCallbacks['srp_commerce:buyFromStorefront'](51, 'burgershot', 'srp_gourmet_burger', 1, 'idemp_outage_buy')
assertTrue(outBuy.ok == false and outBuy.treasuryUnavailable == true, 'storefront checkout pauses fail-closed during Renewed-Banking outage')
mockDb.commerceEmp['burgershot:CID51'] = { business_id = 'burgershot', citizenid = 'CID51', employee_name = 'Bob', role = 'staff', wage = 100 }
local outWage = mockCallbacks['srp_commerce:payWage'](50, 'burgershot', 'CID51', 100, 'idemp_outage_wage')
assertTrue(outWage.ok == false and outWage.treasuryUnavailable == true, 'wage payroll pauses fail-closed during Renewed-Banking outage')
assertEq(mockDb.commerceBiz.burgershot.balance, 9999, 'internal sentinel balance 100% untouched across banking outage')
mockDb.commerceBiz.burgershot.balance = 0
mockDb.commerceEmp['burgershot:CID51'] = nil
mockDb.commerceStock['distributor:srp_wheat'].quantity = 6
mockDb.commerceStock['burgershot:srp_gourmet_burger'].quantity = 0
mockResourceStates['Renewed-Banking'] = 'started'
mockSocietyAccounts.burgershot = 4000
end

do -- Suite 21b: end-to-end supply chain in persisted society mode & active-tx/recovery race lock
local internalMirrorStart = mockDb.commerceBiz.burgershot.balance
mockGameTimer = 1730000
mockInventory[50] = { srp_wheat = 10, srp_tomato = 10 }
mockPeds[50] = SRPCommerceConfig.distributor.coords
assertTrue(mockCallbacks['srp_commerce:supplyDistributor'](50, 'srp_wheat', 8, 'idemp_sup_w1').ok, 'farmer supplied 8 wheat (WAL-journaled)')
assertEq(mockDb.commerceJournal['supply:idemp_sup_w1'].status, 'committed', 'supplyDistributor records committed journal entry')
assertTrue(mockCallbacks['srp_commerce:supplyDistributor'](50, 'srp_tomato', 8, 'idemp_sup_t1').ok, 'farmer supplied 8 tomato to regional distributor')
assertTrue(mockCallbacks['srp_commerce:restockFallback'](50, 'srp_corn', 'idemp_fb_c1').ok, 'bounded low-pop NPC fallback tops distributor corn (WAL-journaled)')
assertEq(mockDb.commerceJournal['fallback:idemp_fb_c1'].status, 'committed', 'restockFallback records committed journal entry')
assertEq(mockCallbacks['srp_commerce:claimBusiness'](50, 'burgershot').ok, true, 'player 50 claimed BurgerShot Supply Co-op')
assertTrue(mockCallbacks['srp_commerce:setBranding'](50, 'burgershot', 'Fresh Grapeseed patties daily.').ok, 'owner updated business branding tagline')
assertEq(mockCallbacks['srp_commerce:setItemPrice'](51, 'burgershot', 'srp_gourmet_burger', 120).ok, false, 'non-member blocked from editing storefront price')
assertEq(mockCallbacks['srp_commerce:setItemPrice'](50, 'burgershot', 'srp_gourmet_burger', 9999).ok, false, 'server rejects out-of-bounds retail price ($9999)')
assertTrue(mockCallbacks['srp_commerce:setItemPrice'](50, 'burgershot', 'srp_gourmet_burger', 130).ok, 'owner updated Gourmet Burger price to $130')
local socBeforeOrd = mockSocietyAccounts.burgershot
local ord1 = mockCallbacks['srp_commerce:createWholesaleOrder'](50, 'burgershot', 'srp_wheat', 4, 'idemp_ord_0001')
local ord2 = mockCallbacks['srp_commerce:createWholesaleOrder'](50, 'burgershot', 'srp_tomato', 4, 'idemp_ord_0002')
assertTrue(ord1.ok and ord2.ok and ord1.treasuryMode == 'society', 'wholesale orders debit persisted society treasury')
assertEq(mockSocietyAccounts.burgershot, socBeforeOrd - ord1.wholesaleCost - ord2.wholesaleCost, 'society account decremented by exact wholesale total')
assertEq(mockDb.commerceBiz.burgershot.balance, internalMirrorStart, 'internal balance untouched in society mode (zero dual balance)')
mockPeds[51] = SRPCommerceConfig.freightDepot.coords
assertTrue(mockCallbacks['srp_commerce:acceptContract'](51, ord1.contractId).ok, 'certified driver accepted wheat freight')
assertTrue(mockCallbacks['srp_commerce:acceptContract'](51, ord2.contractId).ok, 'certified driver accepted tomato freight')
mockPeds[51] = SRPCommerceConfig.businesses.burgershot.coords
assertTrue(mockCallbacks['srp_commerce:completeContract'](51, ord1.contractId).ok, 'driver delivered wheat atomically to BurgerShot')
assertEq(mockCallbacks['srp_commerce:completeContract'](51, ord1.contractId).ok, false, 'blocks duplicate freight completion settlement')
assertTrue(mockCallbacks['srp_commerce:completeContract'](51, ord2.contractId).ok, 'driver delivered tomato atomically to BurgerShot')
mockPeds[50] = SRPCommerceConfig.businesses.burgershot.coords
mockGameTimer = 1760000
assertTrue(mockCallbacks['srp_commerce:prepareProduct'](50, 'burgershot', 'srp_gourmet_burger', 2).ok, 'owner atomically prepared 2 batches (4x Gourmet Burger)')
local socBeforeBuy = mockSocietyAccounts.burgershot
-- Prove WAL recovery refuses to race against an in-flight buyFromStorefront!
local raceResult = nil
mockOnAddItemHook = function()
    raceResult = mockExports.srp_commerce.RecoverPendingTransactions()
    mockOnAddItemHook = nil
end
local buyOk = mockCallbacks['srp_commerce:buyFromStorefront'](51, 'burgershot', 'srp_gourmet_burger', 1, 'idemp_buy_0001')
assertTrue(raceResult ~= nil and raceResult.ok == false and raceResult.busy == true, 'WAL recovery refuses to execute while a transaction is active')
assertTrue(buyOk.ok and buyOk.totalCost == 130 and buyOk.treasuryMode == 'society', 'customer purchased 1x Gourmet Burger at $130')
assertEq(mockSocietyAccounts.burgershot, socBeforeBuy + 130, 'society treasury credited exactly +$130')
assertEq(mockDb.commerceBiz.burgershot.balance, internalMirrorStart, 'internal balance NOT also credited')
assertEq(mockDb.commerceJournal['buy:idemp_buy_0001'].status, 'committed', 'tx journal records committed purchase')
local dupBuy = mockCallbacks['srp_commerce:buyFromStorefront'](51, 'burgershot', 'srp_gourmet_burger', 1, 'idemp_buy_0001')
assertTrue(dupBuy.ok == false and dupBuy.duplicate == true, 'rejects duplicate idempotency_key checkout')
-- Clean ox_inventory:AddItem decline compensates stock + refunds exact customer funds
local stockBeforeFail = mockDb.commerceStock['burgershot:srp_gourmet_burger'].quantity
local fundsBeforeFail = wCash[51] + wBank[51]
mockFailAddItemName = 'srp_gourmet_burger'
local failBuy = mockCallbacks['srp_commerce:buyFromStorefront'](51, 'burgershot', 'srp_gourmet_burger', 1, 'idemp_buy_fail')
mockFailAddItemName = nil
assertEq(failBuy.ok, false, 'checkout fails gracefully on clean AddItem decline')
assertEq(mockDb.commerceStock['burgershot:srp_gourmet_burger'].quantity, stockBeforeFail, 'restores storefront stock on AddItem decline')
assertEq(wCash[51] + wBank[51], fundsBeforeFail, 'refunds exact customer balance on AddItem decline')
assertEq(mockDb.commerceJournal['buy:idemp_buy_fail'].status, 'compensated', 'tx journal records compensated status')
-- Clean Renewed-Banking decline triggers item clawback + stock & customer reversal
mockFailSocietyAdd = true
local failSoc = mockCallbacks['srp_commerce:buyFromStorefront'](51, 'burgershot', 'srp_gourmet_burger', 1, 'idemp_buy_socfail')
mockFailSocietyAdd = false
assertEq(failSoc.ok, false, 'checkout reverses cleanly when society treasury deposit declines')
assertEq(mockDb.commerceStock['burgershot:srp_gourmet_burger'].quantity, stockBeforeFail, 'stock restored after society decline clawback')
assertEq(wCash[51] + wBank[51], fundsBeforeFail, 'customer refunded after society decline clawback')
-- Thrown exception inside external addAccountMoney escalates straight to needs_review (never claws back / double-credits)
mockThrowSocietyAdd = true
local thrSoc = mockCallbacks['srp_commerce:buyFromStorefront'](51, 'burgershot', 'srp_gourmet_burger', 1, 'idemp_buy_socthrow')
mockThrowSocietyAdd = false
assertTrue(thrSoc.ok == false and thrSoc.needsReview == true, 'thrown society credit exception escalates to needs_review')
assertEq(mockDb.commerceJournal['buy:idemp_buy_socthrow'].status, 'needs_review', 'journal persists needs_review after thrown society credit')
-- Migration MUST be blocked while burgershot has an unresolved needs_review entry
assertEq(mockCallbacks['srp_commerce:migrateTreasury'](50, 'burgershot', 'internal', 'blocked test').ok, false, 'blocks treasury migration while needs_review WAL row exists')
assertTrue(mockCallbacks['srp_commerce:resolveReviewTx'](50, 'buy:idemp_buy_socthrow', 'Verified bank log manually').ok, 'admin marked needs_review entry resolved_manual')
-- Thrown exception inside external AddItem escalates straight to needs_review
mockThrowAddItem = true
local thrItem = mockCallbacks['srp_commerce:buyFromStorefront'](51, 'burgershot', 'srp_gourmet_burger', 1, 'idemp_buy_itemthrow')
mockThrowAddItem = false
assertTrue(thrItem.ok == false and thrItem.needsReview == true, 'thrown AddItem exception escalates to needs_review')
assertTrue(mockCallbacks['srp_commerce:resolveReviewTx'](50, 'buy:idemp_buy_itemthrow', 'Verified player inventory manually').ok, 'admin cleared itemthrow review record')
-- Roster guard + employee wage strictly from persisted society treasury
mockGameTimer = 1790000
local unregWage = mockCallbacks['srp_commerce:payWage'](50, 'burgershot', 'CID51', 200, 'idemp_wage_unreg')
assertTrue(unregWage.ok == false and unregWage.message and unregWage.message:find('roster', 1, true) ~= nil, 'unregistered wage blocked citing roster guard')
assertTrue(mockCallbacks['srp_commerce:setEmployee'](50, 'burgershot', 'CID51', 'staff', 200).ok, 'owner added CID51 to roster')
local socBeforeWage = mockSocietyAccounts.burgershot
local b51WagePre = wBank[51]
assertTrue(mockCallbacks['srp_commerce:payWage'](50, 'burgershot', 'CID51', 200, 'idemp_wage_0001').ok, 'paid $200 wage from persisted society treasury')
assertEq(mockSocietyAccounts.burgershot, socBeforeWage - 200, 'society treasury debited -$200 for wage')
assertEq(wBank[51], b51WagePre + 200, 'employee received $200 wage to bank')
assertEq(mockDb.commerceBiz.burgershot.balance, internalMirrorStart, 'internal balance still untouched after society wage')
end

do -- Suite 21c: exhaustive crash-recovery boundaries (before & after every external call)
mockDb.commerceStock['burgershot:srp_gourmet_burger'].quantity = 1
mockDb.commerceStock['distributor:srp_wheat'].quantity = 5
mockDb.commerceBiz.beanmachine.balance = 2000
mockDb.commerceFreight[#mockDb.commerceFreight + 1] = { id = #mockDb.commerceFreight + 1, journal_key = 'crash_ws_exists', business_id = 'beanmachine', item_name = 'srp_wheat', quantity = 2, delivery_fee = 364, status = 'open' }
-- Unambiguous checkpoints
mockDb.commerceJournal['crash_pend'] = { idempotency_key = 'crash_pend', tx_kind = 'storefront_buy', citizenid = 'CID51', amount = 130, status = 'pending', payload_json = '{}' }
mockDb.commerceJournal['crash_stk'] = { idempotency_key = 'crash_stk', tx_kind = 'storefront_buy', citizenid = 'CID51', amount = 130, status = 'stock_reserved', payload_json = json.encode({ stockOwner = 'burgershot', item = 'srp_gourmet_burger', qty = 2 }) }
mockDb.commerceJournal['crash_items_rem'] = { idempotency_key = 'crash_items_rem', tx_kind = 'supply_distributor', citizenid = 'CID_SUP1', amount = 176, status = 'items_removed', payload_json = json.encode({ stockOwner = 'distributor', item = 'srp_wheat', qty = 4 }) }
mockDb.commerceJournal['crash_deb_buy'] = { idempotency_key = 'crash_deb_buy', tx_kind = 'storefront_buy', citizenid = 'CID_OFF99', amount = 260, status = 'customer_debited', payload_json = json.encode({ stockOwner = 'burgershot', item = 'srp_gourmet_burger', qty = 1, payAccount = 'bank' }) }
mockDb.commerceJournal['crash_claim_owned'] = { idempotency_key = 'crash_claim_owned', tx_kind = 'claim_business', citizenid = 'CID50', amount = 15000, status = 'customer_debited', payload_json = json.encode({ bizId = 'burgershot', ownerName = 'Owner Fifty' }) }
mockDb.commerceJournal['crash_grant_soc'] = { idempotency_key = 'crash_grant_soc', tx_kind = 'storefront_buy', citizenid = 'CID51', amount = 130, status = 'item_granted', payload_json = json.encode({ bizId = 'burgershot', job = 'burgershot', qty = 1, treasuryMode = 'society' }) }
mockDb.commerceJournal['crash_grant_int'] = { idempotency_key = 'crash_grant_int', tx_kind = 'storefront_buy', citizenid = 'CID51', amount = 110, status = 'item_granted', payload_json = json.encode({ bizId = 'beanmachine', job = 'beanmachine', qty = 1, treasuryMode = 'internal' }) }
mockDb.commerceJournal['crash_ws_exists'] = { idempotency_key = 'crash_ws_exists', tx_kind = 'wholesale_order', citizenid = 'CID50', amount = 104, status = 'treasury_debited', payload_json = json.encode({ bizId = 'beanmachine', stockOwner = 'distributor', item = 'srp_wheat', qty = 2, treasuryMode = 'internal' }) }
mockDb.commerceJournal['crash_ws_none'] = { idempotency_key = 'crash_ws_none', tx_kind = 'wholesale_order', citizenid = 'CID50', amount = 104, status = 'treasury_debited', payload_json = json.encode({ bizId = 'beanmachine', stockOwner = 'distributor', item = 'srp_wheat', qty = 2, treasuryMode = 'internal' }) }
mockDb.commerceJournal['crash_fr_deliv'] = { idempotency_key = 'crash_fr_deliv', tx_kind = 'freight_complete', citizenid = 'CID_DRV1', amount = 450, status = 'stock_delivered', payload_json = json.encode({ contractId = 77 }) }
-- Ambiguous in-flight external-call intent states MUST ALL escalate to needs_review (zero speculative repeat!)
local ambigStates = {
    'debiting_customer', 'granting_item', 'crediting_treasury', 'debiting_treasury',
    'refunding_treasury', 'refunding_customer', 'clawing_back_item', 'crediting_employee',
    'crediting_driver', 'removing_items', 'crediting_supplier', 'migrating_debit',
    'migrating_credit', 'recovering',
}
for _, ast in ipairs(ambigStates) do
    local k = 'crash_amb_' .. ast
    mockDb.commerceJournal[k] = { idempotency_key = k, tx_kind = 'storefront_buy', citizenid = 'CID51', amount = 99, status = ast, payload_json = '{}' }
end
-- Refund claim interrupted in 'claiming' MUST escalate to 'needs_review' (never reset to 'pending')
mockDb.commerceRefunds[#mockDb.commerceRefunds + 1] = { id = #mockDb.commerceRefunds + 1, idempotency_key = 'stuck_claiming_1', citizenid = 'CID_STUCK', account = 'bank', amount = 500, reason = 'test', status = 'claiming' }
-- First recovery pass with Renewed-Banking OFFLINE proves crash_grant_soc defers without falling back to internal!
mockResourceStates['Renewed-Banking'] = 'stopped'
local socPreRec = mockSocietyAccounts.burgershot
local rec1 = mockExports.srp_commerce.RecoverPendingTransactions()
assertTrue(rec1.ok and rec1.deferred == 1, 'recovery defers persisted society settlement during banking outage (no internal fallback)')
assertEq(mockDb.commerceJournal['crash_grant_soc'].status, 'item_granted', 'deferred society credit remains in item_granted')
assertEq(mockDb.commerceBiz.burgershot.balance, 0, 'burgershot internal balance untouched while society recovery deferred')
assertEq(mockDb.commerceJournal['crash_pend'].status, 'compensated', 'WAL aborts pending tx cleanly')
assertEq(mockDb.commerceJournal['crash_stk'].status, 'compensated', 'WAL atomically restores stock_reserved tx')
assertEq(mockDb.commerceJournal['crash_items_rem'].status, 'refund_queued', 'WAL stocks items_removed supply and queues payout')
assertEq(mockDb.commerceJournal['crash_deb_buy'].status, 'refund_queued', 'WAL atomically restores stock and queues customer_debited refund')
assertEq(mockDb.commerceStock['burgershot:srp_gourmet_burger'].quantity, 4, 'WAL restored exact storefront stock (+2 +1 = 4)')
assertEq(mockDb.commerceJournal['crash_claim_owned'].status, 'committed', 'WAL finalizes claim_business already recorded on owner_cid (no double refund)')
assertEq(mockDb.commerceJournal['crash_grant_int'].status, 'committed', 'WAL atomically commits internal item_granted sale')
assertEq(mockDb.commerceJournal['crash_ws_exists'].status, 'committed', 'WAL finalizes wholesale_order whose freight row already committed')
assertEq(mockDb.commerceJournal['crash_ws_none'].status, 'compensated', 'WAL refunds internal wholesale_order when freight row absent')
assertEq(mockDb.commerceBiz.beanmachine.balance, 2000 + 110 + 104, 'beanmachine internal balance matches exact recovered delta (+110 +104)')
assertEq(mockDb.commerceStock['distributor:srp_wheat'].quantity, 5 + 4 + 2, 'distributor wheat restored (+4 supply +2 aborted wholesale)')
assertEq(mockDb.commerceJournal['crash_fr_deliv'].status, 'refund_queued', 'WAL queues stock_delivered freight payout idempotently')
local allAmbigReview = true
for _, ast in ipairs(ambigStates) do
    if mockDb.commerceJournal['crash_amb_' .. ast].status ~= 'needs_review' then allAmbigReview = false end
end
assertTrue(allAmbigReview and rec1.needsReview == #ambigStates, 'all 14 ambiguous in-flight external-call intent states escalated strictly to needs_review')
assertEq(rec1.refundsNeedsReview, 1, 'interrupted claiming refund row escalated to needs_review')
-- Restore Renewed-Banking and run 2nd recovery pass -> deferred society credit settles exactly once
mockResourceStates['Renewed-Banking'] = 'started'
local rec2 = mockExports.srp_commerce.RecoverPendingTransactions()
assertTrue(rec2.ok and rec2.committed == 1 and mockSocietyAccounts.burgershot == socPreRec + 130, '2nd recovery settles deferred society sale exactly once after banking resumes')
assertEq(mockDb.commerceJournal['crash_grant_soc'].status, 'committed', 'deferred society journal row moved to committed')
-- Offline refund claim: clean decline returns to 'pending'; success marks 'claimed'; duplicate blocked
local offBank = 100
local offMode = 'decline'
mockPlayers[59] = { PlayerData = { source = 59, citizenid = 'CID_OFF99', charinfo = { firstname = 'Sam', lastname = 'Offline' }, job = { name = 'unemployed' } }, Functions = { AddMoney = function(_, a) if offMode == 'decline' then return false elseif offMode == 'throw' then error('bank boom') end offBank = offBank + a; return true end, RemoveMoney = function() return true end } }
assertEq(mockCallbacks['srp_commerce:claimPendingRefunds'](59).ok, false, 'clean bank decline preserves queued refund')
offMode = 'ok'
local rClaim = mockCallbacks['srp_commerce:claimPendingRefunds'](59)
assertTrue(rClaim.ok and rClaim.amount == 260 and offBank == 360, 'reconnected customer claimed exact $260 queued WAL refund')
assertEq(mockCallbacks['srp_commerce:claimPendingRefunds'](59).ok, false, 'blocks duplicate claim of queued refund')
-- Thrown exception during claimPendingRefunds locks row to needs_review (blocks double-claim retry)
mockDb.commerceRefunds[#mockDb.commerceRefunds + 1] = { id = #mockDb.commerceRefunds + 1, idempotency_key = 'throw_claim_1', citizenid = 'CID_OFF99', account = 'bank', amount = 180, reason = 'test', status = 'pending' }
offMode = 'throw'
mockGameTimer = 1820000
local rThrow = mockCallbacks['srp_commerce:claimPendingRefunds'](59)
assertTrue(rThrow.ok == false and rThrow.needsReview == true, 'thrown refund bank deposit escalates row to needs_review')
offMode = 'ok'
assertEq(mockCallbacks['srp_commerce:claimPendingRefunds'](59).ok, false, 'blocks re-claiming refund locked in needs_review')
mockPlayers[59] = nil
-- Reverse audited migration society -> internal succeeds once no unresolved rows exist for burgershot
local socBeforeRev = mockSocietyAccounts.burgershot
local mig2 = mockCallbacks['srp_commerce:migrateTreasury'](50, 'burgershot', 'internal', 'Return to co-op treasury')
assertTrue(mig2.ok and mig2.fromMode == 'society' and mig2.toMode == 'internal' and mig2.transferred == socBeforeRev, 'audited reverse migration society -> internal succeeded')
assertEq(mockSocietyAccounts.burgershot, 0, 'society treasury drained cleanly to $0 after reverse migration')
assertEq(mockDb.commerceBiz.burgershot.balance, socBeforeRev, 'internal balance received exact migrated balance')
local pl = mockCallbacks['srp_commerce:getProfitLoss'](50, 'burgershot')
assertTrue(pl.ok and pl.revenue == 260 and pl.wages == 200 and pl.expenses > 0, 'P&L mirror excludes $0 migration audit rows from expenses and tracks revenue/wages')
end

-- ============================================================================
-- 22. Workstream E — srp_exploration salvage, detect, teleport guard & trail
-- ============================================================================
do -- Suite 22 scope
origPrint('--- Suite 22: srp_exploration (Workstream E) ---')
mockConvars.srp_flag_explorationEnabled = 'true'
mockGameTimer = 1800000
local wreck1 = SRPExplorationConfig.salvageSites[1]
mockPeds[50] = wreck1.coords
local sw = mockCallbacks['srp_exploration:startSalvage'](50, wreck1.id)
assertTrue(sw.ok and type(sw.token) == 'string', 'started shipwreck salvage with single-use token')
assertEq(mockCallbacks['srp_exploration:claimSalvage'](50, wreck1.id, sw.token).ok, false, 'rejects instant (<3s) salvage claim and burns token')
local sw2 = mockCallbacks['srp_exploration:startSalvage'](50, wreck1.id)
mockGameTimer = mockGameTimer + 4000
assertTrue(mockCallbacks['srp_exploration:claimSalvage'](50, wreck1.id, sw2.token).ok, 'valid shipwreck salvage succeeds after min duration')
assertEq(mockCallbacks['srp_exploration:claimSalvage'](50, wreck1.id, sw2.token).ok, false, 'single-use salvage token cannot be replayed')
-- Anti-teleport velocity check: jump ~6.8 km across the map in 9 seconds (~755 m/s > 120 m/s)
local wreck4 = SRPExplorationConfig.salvageSites[4]
mockPeds[50] = wreck4.coords
mockGameTimer = mockGameTimer + 9000
local swTp = mockCallbacks['srp_exploration:startSalvage'](50, wreck4.id)
mockGameTimer = mockGameTimer + 4000
assertEq(mockCallbacks['srp_exploration:claimSalvage'](50, wreck4.id, swTp.token).ok, false, 'anti-teleport velocity guard blocks cross-map rapid claim')
-- 3-stage clue treasure trail with relic codex dedup
local trStart = mockCallbacks['srp_exploration:startTrail'](51, 'smuggler_compass')
assertTrue(trStart.ok and trStart.stage == 1, 'started 3-stage treasure trail')
for si, st in ipairs(SRPExplorationConfig.trails[1].stages) do
    mockGameTimer = mockGameTimer + 120000
    mockPeds[51] = st.coords
    local adv = mockCallbacks['srp_exploration:advanceTrail'](51)
    assertTrue(adv.ok, 'advanced treasure trail stage ' .. si)
    if si == 3 then assertTrue(adv.completed and adv.relic ~= nil, 'trail stage 3 completed & unlocked rare codex relic') end
end
assertEq(mockCallbacks['srp_exploration:getOverview'](51).discoveredCount, 1, 'codex persisted 1 unique discovered relic')
end

-- ============================================================================
-- 23. Workstream F — srp_venues profiles, labels, immutable 10k bps splits & tickets
-- ============================================================================
do -- Suite 23 scope
origPrint('--- Suite 23: srp_venues music expansion (Workstream F) ---')
mockConvars.srp_flag_musicIndustryExpansionEnabled = 'true'
mockGameTimer = 2200000
assertTrue(mockCallbacks['srp_venues:setArtistProfile'](50, 'DJ Shadow', 'Electronic', 'Late night sets').ok, 'saved artist profile')
assertTrue(mockCallbacks['srp_venues:createLabel'](50, 'Vinewood Wax', 2000).ok, 'created record label Vinewood Wax')
assertEq(mockCallbacks['srp_venues:setTrackSplits'](50, 1, { { citizenid = 'CID50', share_bps = 6000 } }).ok, false, 'rejects royalty split sheet summing to != 10000 bps')
assertTrue(mockCallbacks['srp_venues:setTrackSplits'](50, 1, {
    { citizenid = 'CID50', role = 'artist', share_bps = 7000 },
    { citizenid = 'CID_OFFLINE', role = 'producer', share_bps = 3000 },
}).ok, 'locked immutable 70/30 (10000 bps) royalty split on track #1')
assertEq(mockCallbacks['srp_venues:setTrackSplits'](50, 1, { { citizenid = 'CID50', share_bps = 10000 } }).ok, false, 'blocks modifying locked immutable split sheet')
local streamsBefore = mockDb.tracks[1].streams
local p50BeforeSplit = wBank[50]
assertTrue(mockCallbacks['srp_venues:supportTrack'](51, 1, 200).ok, 'fan tipped $200 onto split track #1')
assertEq(wBank[50], p50BeforeSplit + 140, 'online lead artist received exact 70% ($140) split')
assertEq(mockDb.musicSplits['1:CID_OFFLINE'].pending_payout, 60, 'offline producer queued exact 30% ($60) pending split')
assertEq(mockDb.tracks[1].streams, streamsBefore + 1, 'unique listener increments stream count once today')
assertTrue(mockCallbacks['srp_venues:supportTrack'](51, 1, 100).ok, 'repeat tip same day processes royalty')
assertEq(mockDb.tracks[1].streams, streamsBefore + 1, 'same listener same day does NOT inflate unique stream count')
local conc = mockCallbacks['srp_venues:createConcert'](50, 'tequilala', 'Midnight Showcase', 'Fri 10PM', 100, 50, 'https://stream.example.com/live.mp3')
assertTrue(conc.ok and conc.concertId == 1, 'booked concert at Tequi-la-la stage')
assertEq(mockCallbacks['srp_venues:buyConcertTicket'](50, 1).ok, false, 'host blocked from buying own concert ticket')
local tkt = mockCallbacks['srp_venues:buyConcertTicket'](51, 1)
assertTrue(tkt.ok and type(tkt.ticketCode) == 'string', 'fan purchased unique concert ticket')
assertTrue(mockCallbacks['srp_venues:redeemConcertTicket'](50, 1, tkt.ticketCode).ok, 'host redeemed valid ticket once')
assertEq(mockCallbacks['srp_venues:redeemConcertTicket'](50, 1, tkt.ticketCode).ok, false, 'blocks reusing already-redeemed ticket')
assertTrue(mockCallbacks['srp_venues:claimConcertRevenue'](50, 1).amount == 100, 'host claimed $100 box-office revenue')
end

-- ============================================================================
-- 24. Workstream G — honest score tiers, deterministic replay & bound tournaments
-- ============================================================================
do -- Suite 24 scope
origPrint('--- Suite 24: Score replay & bound tournaments (Workstream G) ---')
mockConvars.srp_flag_competitiveTournamentsEnabled = 'true'
mockGameTimer = 2300000
-- Deterministic bowling & golf replay unit tests
local bPerfOk, bPerfSc = mockExports.srp_sports.ReplayBowlingRolls({ 10,10,10,10,10,10,10,10,10,10,10,10 })
assertTrue(bPerfOk and bPerfSc == 300, 'bowling replay computes 12 strikes = 300')
local bOpenOk, bOpenSc = mockExports.srp_sports.ReplayBowlingRolls({ 4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4 })
assertTrue(bOpenOk and bOpenSc == 80, 'bowling replay computes 20 fours = 80')
assertEq(mockExports.srp_sports.ReplayBowlingRolls({ 10,10,10,10,10,10,10,10,10,10,10 }), false, 'bowling replay rejects incomplete 11-strike card')
assertEq(mockExports.srp_sports.ReplayBowlingRolls({ 10,10,10,10,10,10,10,10,10,10,10,10,10 }), false, 'bowling replay rejects trailing 13th roll')
assertEq(mockExports.srp_sports.ReplayBowlingRolls({ 7,6,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4 }), false, 'bowling replay rejects illegal frame sum > 10')
assertEq(mockExports.srp_sports.ReplayBowlingRolls({ 4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,10,8,5 }), false, 'bowling replay rejects illegal 10th-frame bonus pins > 10')
local gParOk, gParSc = mockExports.srp_sports.ReplayGolfStrokes({ 3,4,3,5,4,3,4,5,4 })
assertTrue(gParOk and gParSc == 18, 'golf replay computes all-pars = 18 Stableford pts')
assertEq(mockExports.srp_sports.ReplayGolfStrokes({ 3,4,3 }), false, 'golf replay rejects incomplete hole card')

mockPeds[50] = SRPSportsConfig.sports.bowling.venues[1].coords
mockPeds[51] = SRPSportsConfig.sports.bowling.venues[1].coords
local fastS = mockCallbacks['srp_sports:startSession'](50, 'bowling')
assertEq(mockCallbacks['srp_sports:submitScore'](50, 'bowling', 200, 'fast', fastS.sessionToken).ok, false, 'rejects instant 0ms bowling spoof')
local badTokS = mockCallbacks['srp_sports:startSession'](50, 'bowling')
mockGameTimer = mockGameTimer + 20000
assertEq(mockCallbacks['srp_sports:submitScore'](50, 'bowling', 150, 'badtok', 'forged_nonce').ok, false, 'rejects mismatched session nonce token')
local rateS = mockCallbacks['srp_sports:startSession'](50, 'bowling')
mockGameTimer = mockGameTimer + 4500
assertEq(mockCallbacks['srp_sports:submitScore'](50, 'bowling', 300, 'speedhack', rateS.sessionToken).ok, false, 'rejects implausible score-per-second rate')
-- Character-switch attempt rejected
local swapS = mockCallbacks['srp_sports:startSession'](50, 'bowling')
mockGameTimer = mockGameTimer + 20000
mockPlayers[50].PlayerData.citizenid = 'CID_ALT'
assertEq(mockCallbacks['srp_sports:submitScore'](50, 'bowling', 80, 'swap', swapS.sessionToken).ok, false, 'rejects score submitted after character switch')
mockPlayers[50].PlayerData.citizenid = 'CID50'
-- Casual score does NOT claim verified = true
local casS = mockCallbacks['srp_sports:startSession'](50, 'bowling')
mockGameTimer = mockGameTimer + 20000
local casRes = mockCallbacks['srp_sports:submitScore'](50, 'bowling', 80, 'casual', casS.sessionToken)
assertTrue(casRes.ok and casRes.verified == nil and casRes.validationTier == 'plausibility_checked', 'casual score honestly tagged plausibility_checked (not verified)')
-- Mismatched bowling proof rejected
local misS = mockCallbacks['srp_sports:startSession'](50, 'bowling')
mockGameTimer = mockGameTimer + 20000
assertEq(mockCallbacks['srp_sports:submitScore'](50, 'bowling', 250, 'lie', misS.sessionToken, { rolls = { 4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4 } }).ok, false, 'rejects fabricated score conflicting with bowling roll card')
-- Paid buy-in tournament blocked while paidTournamentsEnabled = false
assertEq(mockCallbacks['srp_sports:createTournament'](50, 'bowling', 'Blocked Cash Open', 500, 4).ok, false, 'blocks paid buy-in tournament while paidTournamentsEnabled is false')
local freeTrn = mockCallbacks['srp_sports:createTournament'](50, 'pool', 'Free Friendly Pool', 0, 4)
assertTrue(freeTrn.ok, 'allows $0 friendly bracket while paidTournamentsEnabled is false')
-- Enable paidTournamentsEnabled on staging to test replay requirement + bound sessions + escrow
mockConvars.srp_flag_paidTournamentsEnabled = 'true'
assertEq(mockCallbacks['srp_sports:createTournament'](50, 'pool', 'Paid Pool Rejected', 500, 4).ok, false, 'blocks buy-in tournament for non-replayed sport (pool)')
local trn = mockCallbacks['srp_sports:createTournament'](50, 'bowling', 'Pier Open', 500, 4)
assertTrue(trn.ok and trn.escrowPot == 500, 'created $500 buy-in bowling tournament when paid flag enabled')
assertEq(mockCallbacks['srp_sports:startTournament'](50, trn.id).ok, false, 'blocks starting tournament with < 2 players')
assertTrue(mockCallbacks['srp_sports:joinTournament'](51, trn.id).ok, 'player 51 joined and escrowed $500 ($1000 pot)')
assertTrue(mockCallbacks['srp_sports:startTournament'](50, trn.id).ok, 'started 2-player tournament')
-- Unbound casual session CANNOT be submitted to tournament
local unbound = mockCallbacks['srp_sports:startSession'](50, 'bowling')
mockGameTimer = mockGameTimer + 20000
assertEq(mockCallbacks['srp_sports:submitTournamentScore'](50, trn.id, 80, 'cheat', unbound.sessionToken, { rolls = { 4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4 } }).ok, false, 'rejects unbound casual session on submitTournamentScore')
-- Disconnect wipes bound tournament session
local dropSess = mockCallbacks['srp_sports:startTournamentMatch'](50, trn.id)
assertTrue(dropSess.ok, 'started bound tournament attempt for CID50')
source = 50
for _, fn in ipairs(mockEvents.playerDropped or {}) do fn() end
mockGameTimer = mockGameTimer + 20000
assertEq(mockCallbacks['srp_sports:submitTournamentScore'](50, trn.id, 80, 'postdrop', dropSess.sessionToken, { rolls = { 4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4 } }).ok, false, 'rejects tournament attempt after playerDropped')
-- Cross-tournament binding check & missing proof rejection on paid bracket
local m50 = mockCallbacks['srp_sports:startTournamentMatch'](50, trn.id)
mockGameTimer = mockGameTimer + 20000
assertEq(mockCallbacks['srp_sports:submitTournamentScore'](50, freeTrn.id, 80, 'wrongtid', m50.sessionToken, { rolls = { 4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4 } }).ok, false, 'rejects cross-tournament score submission')
local m50NoProof = mockCallbacks['srp_sports:startTournamentMatch'](50, trn.id)
mockGameTimer = mockGameTimer + 20000
assertEq(mockCallbacks['srp_sports:submitTournamentScore'](50, trn.id, 80, 'noproof', m50NoProof.sessionToken).ok, false, 'requires deterministic roll proof for paid bowling bracket')
-- Valid bound replay submissions (80 vs 300) + single-submission block
mockGameTimer = mockGameTimer + 65000
local b50Run = mockCallbacks['srp_sports:startTournamentMatch'](50, trn.id)
local b51Run = mockCallbacks['srp_sports:startTournamentMatch'](51, trn.id)
mockGameTimer = mockGameTimer + 25000
local sub50 = mockCallbacks['srp_sports:submitTournamentScore'](50, trn.id, 80, '10 frames', b50Run.sessionToken, { rolls = { 4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4 } })
local sub51 = mockCallbacks['srp_sports:submitTournamentScore'](51, trn.id, 300, 'perfect', b51Run.sessionToken, { rolls = { 10,10,10,10,10,10,10,10,10,10,10,10 } })
assertTrue(sub50.ok and sub50.validationTier == 'input_replayed', 'CID50 bound bowling attempt recorded via input_replayed')
assertTrue(sub51.ok and sub51.validationTier == 'input_replayed', 'CID51 bound bowling attempt recorded via input_replayed')
assertEq(mockCallbacks['srp_sports:startTournamentMatch'](50, trn.id).ok, false, 'blocks launching 2nd attempt after single submission')
local b51Pre = wBank[51]
local settled = mockCallbacks['srp_sports:settleTournament'](50, trn.id)
assertTrue(settled.ok and settled.winnerCid == 'CID51' and settled.pot == 1000, 'settled tournament to highest replayed scorer ($1000)')
assertEq(wBank[51], b51Pre + 1000, 'winner received exact escrowed pot ($1000)')
assertEq(mockCallbacks['srp_sports:claimTournamentPrize'](51, trn.id).ok, false, 'blocks duplicate claim after online tournament payout')
-- Cancel & refund test + offline failed-payout retry rollback
local b50Can = wBank[50]
local trn2 = mockCallbacks['srp_sports:createTournament'](50, 'bowling', 'Cancelled Cup', 300, 4)
assertTrue(mockCallbacks['srp_sports:cancelTournament'](50, trn2.id).ok, 'cancelled open tournament')
assertEq(wBank[50], b50Can, 'cancelled tournament fully refunded host buy-in')
mockDb.tournaments[99] = { id = 99, sport_id = 'bowling', status = 'settled', winner_cid = 'CID50', escrow_pot = 700, payout_claimed = 0, buy_in = 350 }
local origAdd50 = mockPlayers[50].Functions.AddMoney
mockPlayers[50].Functions.AddMoney = function() return false end
assertEq(mockCallbacks['srp_sports:claimTournamentPrize'](50, 99).ok, false, 'failed prize deposit returns error gracefully')
assertEq(mockDb.tournaments[99].payout_claimed, 0, 'failed prize deposit rolls payout_claimed back to 0')
mockPlayers[50].Functions.AddMoney = origAdd50
assertEq(mockCallbacks['srp_sports:claimTournamentPrize'](50, 99).amount, 700, 'winner retries and claims preserved $700 prize')
mockConvars.srp_flag_paidTournamentsEnabled = 'false'
end

-- ============================================================================
-- 25. Workstream H — srp_underworld 3-stage branching contracts
-- ============================================================================
do -- Suite 25 scope
origPrint('--- Suite 25: srp_underworld contracts (Workstream H) ---')
mockConvars.srp_flag_underworldExpansionEnabled = 'true'
mockGameTimer = 2400000
mockResourceStates.knb_cad = 'started'
mockCadCalls = {}
mockPlayers[51].PlayerData.job = { name = 'police', onduty = true, type = 'leo' }
mockPlayers[50].PlayerData.gang = { name = 'ballas', label = 'Ballas' }
local op = mockCallbacks['srp_underworld:startContract'](50, 'dock_ledger')
assertTrue(op.ok and op.stage == 1, 'started 3-stage underworld syndicate contract')
for si, st in ipairs(SRPUnderworldConfig.opsContracts[1].stages) do
    mockPeds[50] = st.coords
    local adv = mockCallbacks['srp_underworld:advanceContract'](50, si == 2 and 'quiet' or nil)
    assertTrue(adv.ok, 'advanced syndicate contract stage ' .. si)
end
assertEq(#mockCadCalls, 1, 'multi-stage contract emits exactly 1 knb_cad police alert')
assertEq(mockCadCalls[1].priority, 3, 'quiet breach approach lowers CAD alert priority to 3')
end

-- ============================================================================
-- 26. Workstream A — srp_motorsports OneSync vehicle & segment validation
-- ============================================================================
do -- Suite 26 scope
origPrint('--- Suite 26: srp_motorsports vehicle validation (Workstream A) ---')
mockConvars.srp_flag_motorsportLeaguesEnabled = 'true'
mockGameTimer = 2500000
local club = mockCallbacks['srp_motorsports:createClub'](50, 'Midnight Touge', 'MTG')
assertTrue(club.ok and club.clubId == 1, 'chartered car club [MTG] Midnight Touge with bank cash (no racing crypto)')
mockPlayers[51].PlayerData.job = { name = 'mechanic', onduty = true }
assertTrue(mockCallbacks['srp_motorsports:sponsorClub'](51, 1, 1000).ok, 'mechanic sponsored car club for $1000')
local track = SRPMotorsportsConfig.tracks.pier_sprint
mockPeds[50] = track.checkpoints[1]
-- On-foot rejected
mockPedVehicles[50] = nil
assertEq(mockCallbacks['srp_motorsports:startTrial'](50, 'pier_sprint', 'D').ok, false, 'rejects on-foot time trial start')
-- Helper to put player 50 in a mocked OneSync vehicle
local function placeInCar(pedId, vehId, hash, vtype, plate, seat, coords, speed)
    mockVehicles[vehId] = { id = vehId, modelHash = hash, vtype = vtype, plate = plate, coords = coords, speed = speed or 25.0 }
    mockPedVehicles[pedId] = { veh = vehId, seat = seat }
    mockPeds[pedId] = coords
end
-- Passenger seat rejected
placeInCar(50, 701, 1002, 'automobile', 'RACER01', 0, track.checkpoints[1], 0.0)
assertEq(mockCallbacks['srp_motorsports:startTrial'](50, 'pier_sprint').ok, false, 'rejects passenger (seat 0) starting trial')
-- Helicopter rejected
placeInCar(50, 702, 1004, 'heli', 'CHOPPA1', -1, track.checkpoints[1], 0.0)
assertEq(mockCallbacks['srp_motorsports:startTrial'](50, 'pier_sprint').ok, false, 'rejects ineligible helicopter vehicle type')
-- Unregistered vehicle hash rejected
placeInCar(50, 703, 99999, 'automobile', 'MOD999', -1, track.checkpoints[1], 0.0)
assertEq(mockCallbacks['srp_motorsports:startTrial'](50, 'pier_sprint').ok, false, 'rejects model hash absent from qbx_core catalog')
-- Client-claimed class spoof ignored (adder hash 1001 is super -> Class S even if client requests 'D')
placeInCar(50, 704, 1001, 'automobile', 'FAST01', -1, track.checkpoints[1], 10.0)
local spoofClass = mockCallbacks['srp_motorsports:startTrial'](50, 'pier_sprint', 'D')
assertTrue(spoofClass.ok and spoofClass.vehicleClass == 'S' and spoofClass.modelName == 'adder', 'derives authoritative Class S from adder hash (ignores spoofed D)')
-- Mid-trial vehicle swap aborts trial
mockGameTimer = mockGameTimer + 20000
placeInCar(50, 705, 1002, 'automobile', 'SWAP02', -1, track.checkpoints[2], 30.0)
assertEq(mockCallbacks['srp_motorsports:hitCheckpoint'](50, 2).aborted, true, 'aborts trial on mid-run vehicle swap')
-- Segment teleport aborts trial (CP1->CP2 is ~600m; 2s = 300 m/s >> 70 m/s)
mockTimeOffset = mockTimeOffset + 120
placeInCar(50, 705, 1002, 'automobile', 'SWAP02', -1, track.checkpoints[1], 10.0)
assertTrue(mockCallbacks['srp_motorsports:startTrial'](50, 'pier_sprint').ok, 'started Sultan [Class A] trial after cooldown')
mockGameTimer = mockGameTimer + 2000
placeInCar(50, 705, 1002, 'automobile', 'SWAP02', -1, track.checkpoints[2], 30.0)
assertEq(mockCallbacks['srp_motorsports:hitCheckpoint'](50, 2).aborted, true, 'aborts trial on impossible CP1->CP2 segment teleport')
-- Exiting vehicle on-foot mid-run aborts trial
mockTimeOffset = mockTimeOffset + 120
placeInCar(50, 705, 1002, 'automobile', 'SWAP02', -1, track.checkpoints[1], 10.0)
assertTrue(mockCallbacks['srp_motorsports:startTrial'](50, 'pier_sprint').ok, 'started trial for exit-vehicle check')
mockGameTimer = mockGameTimer + 20000
mockPedVehicles[50] = nil
mockPeds[50] = track.checkpoints[2]
assertEq(mockCallbacks['srp_motorsports:hitCheckpoint'](50, 2).aborted, true, 'aborts trial when crossing checkpoint on foot')
-- Valid continuous runs + track cooldown + daily 3-run standings farming cap
for runIdx = 1, 4 do
    mockTimeOffset = mockTimeOffset + 120
    mockGameTimer = mockGameTimer + 20000
    placeInCar(50, 705, 1002, 'automobile', 'SWAP02', -1, track.checkpoints[1], 15.0)
    local stRun = mockCallbacks['srp_motorsports:startTrial'](50, 'pier_sprint')
    assertTrue(stRun.ok and stRun.vehicleClass == 'A', 'started valid Sultan run #' .. runIdx)
    if runIdx == 1 then
        assertEq(mockCallbacks['srp_motorsports:startTrial'](50, 'pier_sprint').ok, false, 'enforces 90s per-track cooldown')
    end
    mockGameTimer = mockGameTimer + 18000
    placeInCar(50, 705, 1002, 'automobile', 'SWAP02', -1, track.checkpoints[2], 38.0)
    assertTrue(mockCallbacks['srp_motorsports:hitCheckpoint'](50, 2).ok, 'cleared CP2/3 on run #' .. runIdx)
    mockGameTimer = mockGameTimer + 20000
    placeInCar(50, 705, 1002, 'automobile', 'SWAP02', -1, track.checkpoints[3], 40.0)
    local fin = mockCallbacks['srp_motorsports:hitCheckpoint'](50, 3)
    if runIdx <= 3 then
        assertTrue(fin.ok and fin.finished and fin.pointsAdded == 15, 'run #' .. runIdx .. ' awards +15 Class A standings pts')
    else
        assertTrue(fin.ok and fin.finished and fin.pointsAdded == 0 and fin.dailyCapReached, '4th daily run logs PB with 0 extra standings pts (anti-farming cap)')
    end
end
end

-- ============================================================================
-- 27. srp_staging_tools quintuple production lock & non-weapon pack check
-- ============================================================================
do -- Suite 27 scope
origPrint('--- Suite 27: srp_staging_tools fail-closed production lock ---')
loadResource('srp_staging_tools', {
    'staging/resources/srp_staging_tools/config.lua',
    'staging/resources/srp_staging_tools/server/main.lua',
})
assertEq(mockExports.srp_staging_tools.IsArmed(), false, 'srp_staging_tools defaults LOCKED in production env')
assertEq(mockCallbacks['srp_staging_tools:getState'](50).ok, false, 'blocks even admin while locked by default')
mockConvars.srp_environment = 'private_staging'
mockConvars.srp_staging_tools_enabled = 'true'
mockConvars.srp_staging_tools_ack = 'I_UNDERSTAND_DO_NOT_ENABLE_IN_PRODUCTION'
mockConvars.sv_master1 = 'https://public.example'
mockConvars.sv_maxclients = '8'
assertEq(mockExports.srp_staging_tools.IsArmed(), false, 'refuses to arm when sv_master1 is non-empty (public listing)')
mockConvars.sv_master1 = ''
mockConvars.sv_maxclients = '48'
assertEq(mockExports.srp_staging_tools.IsArmed(), false, 'refuses to arm when sv_maxclients exceeds 12')
mockConvars.sv_maxclients = '8'
assertEq(mockExports.srp_staging_tools.IsArmed(), true, 'arms strictly when all 5 private-staging locks are satisfied')
assertEq(mockCallbacks['srp_staging_tools:addFunds'](51, 5000).ok, false, 'blocks non-admin even when staging tools armed')
assertEq(mockCallbacks['srp_staging_tools:addFunds'](50, 999999).ok, false, 'rejects test funds above $50,000 cap')
local bPre = wBank[50]
assertTrue(mockCallbacks['srp_staging_tools:addFunds'](50, 10000).ok and wBank[50] == bPre + 10000, 'admin adds bounded $10,000 staging test funds')
assertTrue(mockCallbacks['srp_staging_tools:grantPack'](50, 'starter_gear').ok, 'admin grants starter_gear pack')
local hasWeaponOrAmmo = false
for _, pack in pairs(SRPStagingToolsConfig.itemPacks) do
    for _, it in ipairs(pack.items) do
        local u = string.upper(it.name)
        if u:find('^WEAPON_') or u:find('^AMMO%-') then hasWeaponOrAmmo = true end
    end
end
assertEq(hasWeaponOrAmmo, false, 'zero firearms or ammo exist in any staging item pack')
assertEq(mockCallbacks['srp_staging_tools:openCwRacingApp'](50).ok, false, 'openCwRacingApp rejects when cw-racingapp is not loaded')
mockConvars.srp_environment = nil
mockConvars.srp_staging_tools_enabled = nil
mockConvars.srp_staging_tools_ack = nil
mockConvars.sv_master1 = nil
mockConvars.sv_maxclients = nil
end

do -- Suite 28: Realistic Qbox bank overdraft protection on voluntary purchases
origPrint('--- Suite 28: Bank Overdraft Guard (keep debt for bills/fines only) ---')
local odCash, odBank = 0, -250
mockPlayers[77] = {
    PlayerData = {
        source = 77,
        citizenid = 'CID_OD77',
        charinfo = { firstname = 'Debt', lastname = 'Tester' },
        job = { name = 'unemployed', onduty = false },
        money = { cash = odCash, bank = odBank },
    },
    Functions = {
        GetMoney = function(acct) return acct == 'bank' and odBank or odCash end,
        AddMoney = function(acct, amt)
            if acct == 'bank' then odBank = odBank + amt; mockPlayers[77].PlayerData.money.bank = odBank
            else odCash = odCash + amt; mockPlayers[77].PlayerData.money.cash = odCash end
            return true
        end,
        -- Mimics live Qbox dontAllowMinus = { 'cash', 'crypto' }: bank RemoveMoney ALWAYS succeeds!
        RemoveMoney = function(acct, amt)
            if acct == 'bank' then
                odBank = odBank - amt; mockPlayers[77].PlayerData.money.bank = odBank
                return true
            else
                if odCash < amt then return false end
                odCash = odCash - amt; mockPlayers[77].PlayerData.money.cash = odCash
                return true
            end
        end,
    },
}
mockPeds[77] = vector3(0, 0, 0)
mockGameTimer = mockGameTimer + 60000

-- Business claim ($15k+) blocked when bank is negative (reaches debiting_customer -> insufficient_funds)
local odClaim = mockCallbacks['srp_commerce:claimBusiness'](77, 'vinewoodtap', 'od-claim-1')
assertTrue(odClaim.ok == false and tostring(odClaim.message):find('Need %$', 1) ~= nil, 'commerce claimBusiness blocks bank overdraft')
-- Record label ($5k) blocked when bank is negative
local odLabel = mockCallbacks['srp_venues:createLabel'](77, 'Debt Records', 1500)
assertTrue(odLabel.ok == false and tostring(odLabel.message):find('Need %$', 1) ~= nil, 'venues createLabel blocks bank overdraft')
-- Music tip (P2P money-printer prevention!) blocked when bank is negative
local odTip = mockCallbacks['srp_venues:supportTrack'](77, 1, 500)
assertTrue(odTip.ok == false and tostring(odTip.message):find('Need %$', 1) ~= nil, 'venues supportTrack blocks bank overdraft')
-- Car club charter ($4k) blocked when bank is negative
local odClub = mockCallbacks['srp_motorsports:createClub'](77, 'Debt Club', 'DBT')
assertTrue(odClub.ok == false and tostring(odClub.message):find('Need %$', 1) ~= nil, 'motorsports createClub blocks bank overdraft')
-- Family registry ($500) blocked when bank is negative
local odFam = mockCallbacks['srp_families:create'](77, 'Debt Family', 'No overdraft')
assertTrue(odFam.ok == false and tostring(odFam.message):find('Need %$', 1) ~= nil, 'families create blocks bank overdraft')
-- Vehicle rental blocked when bank is negative
mockPeds[77] = SRPRentalsConfig.kiosks[1].coords
local odRent = mockCallbacks['srp_rentals:rent'](77, SRPRentalsConfig.kiosks[1].id, SRPRentalsConfig.vehicles[1].model)
assertTrue(odRent.ok == false and tostring(odRent.message):find('Need %$', 1) ~= nil, 'rentals rent blocks bank overdraft')
-- Activity tool purchase blocked when bank is negative
mockPeds[77] = SRPActivitiesConfig.toolShops[1].coords
local odTool = mockCallbacks['srp_activities:buyTool'](77, 'srp_fishingrod')
assertTrue(odTool.ok == false and tostring(odTool.message):find('Need %$', 1) ~= nil, 'activities buyTool blocks bank overdraft')
-- Arcade token blocked when bank is negative
mockPeds[77] = SRPLeisureConfig.arcadeLocations[1].coords
local odArc = mockCallbacks['srp_leisure:startArcade'](77, 'reflex')
assertTrue(odArc.ok == false and tostring(odArc.message):find('Need %$', 1) ~= nil, 'leisure startArcade blocks bank overdraft')
-- Sports entry blocked when bank is negative
mockPeds[77] = SRPSportsConfig.sports.bowling.venues[1].coords
local odSport = mockCallbacks['srp_sports:startSession'](77, 'bowling')
assertTrue(odSport.ok == false and tostring(odSport.message):find('Need %$', 1) ~= nil, 'sports startSession blocks bank overdraft')
-- Bank debt must remain untouched (-250) after all rejected overdraft attempts
assertEq(odBank, -250, 'bank balance untouched after all rejected voluntary overdraft attempts')
mockPlayers[77] = nil
end

-- ============================================================================
-- 29. Unified Crafting (srp_crafting) & Owned Property Home Workbenches
-- ============================================================================
do -- Suite 29 scope
origPrint('--- Suite 29: srp_crafting (5 Disciplines & Property Home Benches) ---')
mockGameTimer = 2800000
assertEq(mockExports.srp_crafting.IsReady(), true, 'srp_crafting marks ready on boot')
-- Remote crafting rejected when far from matching public station & no home bench
mockPeds[50] = vector3(0.0, 0.0, 0.0)
mockInventory[50] = { srp_iron_ore = 6, srp_stone = 4, srp_concrete_bag = 4, srp_rebar_bundle = 4, srp_steel_beam = 4, srp_wiring_kit = 4, steel = 6, iron = 6, srp_bass = 4, srp_corn = 4 }
assertEq(mockCallbacks['srp_crafting:craft'](50, 'smelt_iron', 1).ok, false, 'rejects remote smelting far from foundry')
-- Smelting at Cypress Foundry succeeds & awards mining XP
mockPeds[50] = SRPCraftingConfig.stations.smelting.coords
local smRes = mockCallbacks['srp_crafting:craft'](50, 'smelt_iron', 2, 0.99)
assertTrue(smRes.ok and smRes.quantity == 4 and smRes.accessMode == 'public', 'smelted 2 batches of iron (4x iron) at public foundry')
assertEq(mockInventory[50].srp_iron_ore, 2, 'consumed exact 4x srp_iron_ore')
assertEq(mockInventory[50].iron, 10, 'added exact 4x iron to inventory')
-- Atomic rollback on output AddItem failure restores 100% of consumed inputs
mockGameTimer = mockGameTimer + 6000
mockFailAddItemName = 'steel'
local ironBeforeFail = mockInventory[50].iron
local stoneBeforeFail = mockInventory[50].srp_stone
local failSm = mockCallbacks['srp_crafting:craft'](50, 'smelt_steel', 1, 0.99)
mockFailAddItemName = nil
assertEq(failSm.ok, false, 'craft fails gracefully when AddItem declines')
assertEq(mockInventory[50].iron, ironBeforeFail, 'atomic rollback restores consumed iron on AddItem failure')
assertEq(mockInventory[50].srp_stone, stoneBeforeFail, 'atomic rollback restores consumed stone on AddItem failure')
-- Skill-level gate enforced on higher-tier Industrial recipe (fab_home_bench_kit requires construction Lv 3)
mockGameTimer = mockGameTimer + 6000
mockPeds[50] = SRPCraftingConfig.stations.industrial.coords
mockDb.skills['CID50:construction'] = { xp = 0, level = 1 }
assertEq(mockCallbacks['srp_crafting:craft'](50, 'fab_home_bench_kit', 1, 0.99).ok, false, 'blocks Tier 3 industrial craft below construction Lv 3')
-- Raise construction to Lv 3 (250 XP) -> crafts BOTH srp_upgrade_kit & srp_home_bench_kit!
mockDb.skills['CID50:construction'] = { xp = 300, level = 3 }
local kitRes = mockCallbacks['srp_crafting:craft'](50, 'fab_upgrade_kit', 1, 0.99)
assertTrue(kitRes.ok and kitRes.output == 'srp_upgrade_kit', 'crafted Business Expansion Crate at Alta Fabrication Yard')
mockGameTimer = mockGameTimer + 6000
local benchKitRes = mockCallbacks['srp_crafting:craft'](50, 'fab_home_bench_kit', 1, 0.99)
assertTrue(benchKitRes.ok and benchKitRes.output == 'srp_home_bench_kit', 'crafted Home Workshop Bench Kit at construction Lv 3')
-- Property ownership check & permanent Home Workbench installation
mockDb.properties[101] = { id = 101, property_name = 'Alta Apt #4', coords = json.encode({ x = -270.0, y = -958.0, z = 31.2 }), owner = 'CID50', keyholders = json.encode({ 'CID51' }) }
-- Non-owner (CID51, keyholder only) blocked from installing bench
mockPeds[51] = vector3(-270.0, -958.0, 31.2)
mockInventory[51] = { srp_home_bench_kit = 1, srp_bass = 4, srp_corn = 4 }
assertEq(mockCallbacks['srp_crafting:installHomeBench'](51, 101).ok, false, 'blocks non-owner keyholder from installing property bench')
-- Owner installs Tier 1 Home Bench while at property
mockPeds[50] = vector3(-270.0, -958.0, 31.2)
local inst = mockCallbacks['srp_crafting:installHomeBench'](50, 101)
assertTrue(inst.ok and inst.benchTier == 1 and mockExports.srp_crafting.HasHomeBench(50) == true, 'owner installed permanent Tier 1 Home Workshop Bench')
assertEq(mockInventory[50].srp_home_bench_kit, 0, 'consumed 1x srp_home_bench_kit on installation')
-- Keyholder CAN craft culinary at owner's Tier 1 home bench, while Industrial remains locked until Tier 2!
mockGameTimer = mockGameTimer + 6000
local homeCook = mockCallbacks['srp_crafting:craft'](51, 'cook_seafood_platter', 1, 0.99)
assertTrue(homeCook.ok and homeCook.accessMode == 'home_bench' and homeCook.output == 'srp_seafood_platter', 'keyholder crafted Seafood Platter at Tier 1 home bench')
mockGameTimer = mockGameTimer + 6000
assertEq(mockCallbacks['srp_crafting:craft'](50, 'fab_upgrade_kit', 1, 0.99).ok, false, 'Tier 1 home bench blocks Industrial crafting until upgraded to Tier 2')
-- Owner upgrades Home Bench to Tier 2 (consumes 1x srp_upgrade_kit) -> unlocks Industrial + +8% masterwork yield!
local upgB = mockCallbacks['srp_crafting:upgradeHomeBench'](50, 101)
assertTrue(upgB.ok and upgB.benchTier == 2, 'owner upgraded Home Workshop Bench to Tier 2')
mockGameTimer = mockGameTimer + 6000
mockInventory[50].srp_concrete_bag = 4
mockInventory[50].srp_rebar_bundle = 4
mockInventory[50].srp_steel_beam = 4
mockInventory[50].srp_wiring_kit = 4
-- Even inside a property routing bucket (bucket 101, coords at interior shell), Tier 2 home bench allows Industrial + masterwork crit (roll=0.01)!
mockRoutingBuckets[50] = 101
mockPeds[50] = vector3(-785.0, 323.0, 211.0)
local homeInd = mockCallbacks['srp_crafting:craft'](50, 'fab_upgrade_kit', 1, 0.01)
mockRoutingBuckets[50] = 0
assertTrue(homeInd.ok and homeInd.accessMode == 'home_bench' and homeInd.bonusQty == 1 and homeInd.quantity == 2, 'Tier 2 home bench works inside property interior bucket & triggers +1 masterwork bonus yield')
end

-- ============================================================================
-- 30. Multi-Industry Business Growth, Direct Stocking, Counter Shifts & Owner Finance
-- ============================================================================
do -- Suite 30 scope
origPrint('--- Suite 30: srp_commerce 8-Industry Growth, Shifts & Owner Finance ---')
mockGameTimer = 2900000
mockTimeOffset = mockTimeOffset + 300
-- Verify all 8 diverse industries seeded cleanly
local ov = mockCallbacks['srp_commerce:getOverview'](50)
assertTrue(ov.enabled and #ov.businesses == 8, 'all 8 diverse player-ownable industry co-ops seeded')
-- Claim Cypress Foundry & Hardware Co-op (internal treasury)
wBank[50] = 80000
wBank[51] = 80000
assertTrue(mockCallbacks['srp_commerce:claimBusiness'](50, 'cypress_foundry', 'claim_cf_1').ok, 'player 50 claimed Cypress Foundry & Hardware Co-op')
-- Owner stocks crafted srp_upgrade_kit straight from pockets onto Cypress Foundry shelves!
mockPeds[50] = SRPCommerceConfig.businesses.cypress_foundry.coords
local stkRes = mockCallbacks['srp_commerce:stockFromInventory'](50, 'cypress_foundry', 'srp_upgrade_kit', 2)
assertTrue(stkRes.ok and stkRes.quantity == 2, 'owner stocked 2x crafted Business Expansion Crate from pockets')
assertEq(mockDb.commerceStock['cypress_foundry:srp_upgrade_kit'].quantity, 2, 'storefront shelf holds exact 2x srp_upgrade_kit')
-- Tier 2 recipe prepareProduct blocked while business is still Tier 1!
assertEq(mockCallbacks['srp_commerce:prepareProduct'](50, 'cypress_foundry', 'srp_upgrade_kit', 1).ok, false, 'blocks Tier 2 batch prep while business is Tier 1')
-- Walk-in counter shift serves real shelf stock, credits persisted internal treasury, and enforces daily cap & cooldown!
local balBeforeShift = mockDb.commerceBiz.cypress_foundry.balance
local sh1 = mockCallbacks['srp_commerce:runCounterShift'](50, 'cypress_foundry', 'srp_upgrade_kit', 2, 'shift_cf_1')
assertTrue(sh1.ok and sh1.revenue == 3300 and sh1.shiftSalesToday == 2, 'counter shift sold 2x Expansion Crate to walk-ins for $3300')
assertEq(mockDb.commerceBiz.cypress_foundry.balance, balBeforeShift + 3300, 'business internal treasury credited exact $3300')
assertEq(mockDb.commerceStock['cypress_foundry:srp_upgrade_kit'].quantity, 0, 'counter shift consumed exact 2x shelf stock')
assertEq(mockCallbacks['srp_commerce:runCounterShift'](50, 'cypress_foundry', 'srp_upgrade_kit', 1, 'shift_cf_cd').ok, false, 'counter shift enforces 60s cooldown')
-- Deposit personal bank capital ($12,000) into Cypress Foundry treasury
local p50PreCap = wBank[50]
local balPreCap = mockDb.commerceBiz.cypress_foundry.balance
local depRes = mockCallbacks['srp_commerce:depositCapital'](50, 'cypress_foundry', 12000, 'cap_cf_1')
assertTrue(depRes.ok and wBank[50] == p50PreCap - 12000 and mockDb.commerceBiz.cypress_foundry.balance == balPreCap + 12000, 'owner deposited $12,000 operating capital into internal treasury')
-- Upgrade Cypress Foundry Tier 1 -> Tier 2 (requires 40 rep, $10,000 treasury, 1x srp_upgrade_kit)
assertEq(mockCallbacks['srp_commerce:upgradeBusiness'](50, 'cypress_foundry', 'upg_cf_lowrep').ok, false, 'blocks Tier 2 upgrade below 40 reputation')
mockDb.commerceBiz.cypress_foundry.reputation = 50
mockInventory[50].srp_upgrade_kit = 1
local balPreUpg = mockDb.commerceBiz.cypress_foundry.balance
local upgRes = mockCallbacks['srp_commerce:upgradeBusiness'](50, 'cypress_foundry', 'upg_cf_2')
assertTrue(upgRes.ok and upgRes.tier == 2 and mockDb.commerceBiz.cypress_foundry.tier == 2, 'upgraded Cypress Foundry to Tier 2 Local Brand')
assertEq(mockDb.commerceBiz.cypress_foundry.balance, balPreUpg - 10000, 'upgrade debited exact $10,000 from treasury')
assertEq(mockInventory[50].srp_upgrade_kit, 0, 'upgrade consumed exact 1x srp_upgrade_kit')
-- Owner withdraws $2,000 profit dividend -> 6% city tax sink ($120) -> $1,880 net bank!
local p50PreDiv = wBank[50]
local balPreDiv = mockDb.commerceBiz.cypress_foundry.balance
local divRes = mockCallbacks['srp_commerce:withdrawDividend'](50, 'cypress_foundry', 2000, 'div_cf_1')
assertTrue(divRes.ok and divRes.tax == 120 and divRes.net == 1880, 'owner dividend applies 6% corporate tax ($120 sink -> $1880 net)')
assertEq(wBank[50], p50PreDiv + 1880, 'owner bank credited exact $1880 net dividend')
assertEq(mockDb.commerceBiz.cypress_foundry.balance, balPreDiv - 2000, 'business treasury debited exact $2000 gross dividend')
-- Deed transfer from CID50 -> CID51 for $15,000 buyout (6% stamp tax = $900, seller net = $14,100)
local p50PreXfer, p51PreXfer = wBank[50], wBank[51]
local xfer = mockCallbacks['srp_commerce:transferBusiness'](50, 'cypress_foundry', 'CID51', 15000, 'xfer_cf_1')
assertTrue(xfer.ok and xfer.newOwnerCid == 'CID51' and xfer.tax == 900 and xfer.sellerNet == 14100, 'deed transferred to CID51 with 6% stamp tax ($900)')
assertEq(wBank[51], p51PreXfer - 15000, 'buyer bank debited exact $15,000 buyout')
assertEq(wBank[50], p50PreXfer + 14100, 'seller bank credited exact $14,100 net after stamp tax')
assertEq(mockDb.commerceBiz.cypress_foundry.owner_cid, 'CID51', 'business owner_cid atomically updated to CID51')
-- Daily counter shift cap guard at Tier 2 (cap = 12)
mockTimeOffset = mockTimeOffset + 120
mockDb.commerceBiz.cypress_foundry.shift_sales_today = 12
mockDb.commerceStock['cypress_foundry:srp_fishingrod'].quantity = 5
mockPeds[51] = SRPCommerceConfig.businesses.cypress_foundry.coords
local capRes = mockCallbacks['srp_commerce:runCounterShift'](51, 'cypress_foundry', 'srp_fishingrod', 1, 'shift_cf_cap')
assertTrue(capRes.ok == false and capRes.dailyCapReached == true, 'enforces Tier 2 daily walk-in customer cap (12/12)')
end

-- ============================================================================
-- 31. End-to-End Closed Game Loop Integration (Gather -> Craft -> Commerce -> City Pulse)
-- ============================================================================
do -- Suite 31 scope
origPrint('--- Suite 31: Closed Economy Loop & Master Artisan Integration ---')
mockGameTimer = 3000000
-- Verify Master Artisan certification grants +10% bonus yield on /craft
mockDb.civic['CID50'] = { citizenid = 'CID50', points = 90, positive_actions = 6, bonus_day_key = '2026-12-18', bonus_count_today = 0, total_bonuses_earned = 0 }
mockExports.srp_civic_rep.RecordPositiveAction(50, 'craft_smelting', 5, { bypassCooldown = true, rollValue = 0.99 })
mockExports.srp_civic_rep.RecordPositiveAction(50, 'business_upgrade', 10, { bypassCooldown = true, rollValue = 0.99 })
local artCert = mockCallbacks['srp_civic_rep:earnCertification'](50, 'master_artisan')
assertTrue(artCert.ok and mockExports.srp_civic_rep.HasCertification(50, 'master_artisan') == true, 'player 50 earned Master Artisan License via diverse crafting + business actions')
-- Verify City Pulse surfaces /craft and /workbench when craftingEnabled = true
local pulseList = SRPCityPulseListEligible(1, function() return true end, function(fl) return fl == 'craftingEnabled' end)
local foundCraft, foundBench = false, false
for _, e in ipairs(pulseList) do
    if e.command == 'craft' then foundCraft = true end
    if e.command == 'workbench' then foundBench = true end
end
assertTrue(foundCraft and foundBench, 'City Pulse surfaces both /craft and /workbench when craftingEnabled is true')
-- Verify Gather (Fishing) -> Craft (Seafood Platter) -> Claim (Vinewood Tap) -> Stock -> Buy loop
mockPeds[50] = SRPActivitiesConfig.activities.fishing.zones[1].coords
mockInventory[50] = { srp_fishingrod = 1, srp_bass = 2, srp_corn = 1 }
local fishRes = mockCallbacks['srp_activities:completeGather'](50, 'fishing')
assertTrue(fishRes.ok, 'closed loop step 1: fishing gather succeeds')
mockPeds[50] = SRPCraftingConfig.stations.culinary.coords
mockGameTimer = mockGameTimer + 6000
local mealRes = mockCallbacks['srp_crafting:craft'](50, 'cook_seafood_platter', 1, 0.99)
assertTrue(mealRes.ok and mealRes.output == 'srp_seafood_platter', 'closed loop step 2: culinary craft converts fish + corn -> Seafood Platter')
assertTrue(mockCallbacks['srp_commerce:claimBusiness'](50, 'vinewoodtap', 'claim_vt_loop').ok, 'closed loop step 3: claimed West Vinewood Tap & Smokehouse')
mockPeds[50] = SRPCommerceConfig.businesses.vinewoodtap.coords
assertTrue(mockCallbacks['srp_commerce:stockFromInventory'](50, 'vinewoodtap', 'srp_seafood_platter', 1).ok, 'closed loop step 4: stocked crafted Seafood Platter onto storefront')
mockPeds[51] = SRPCommerceConfig.businesses.vinewoodtap.coords
local buyMeal = mockCallbacks['srp_commerce:buyFromStorefront'](51, 'vinewoodtap', 'srp_seafood_platter', 1, 'buy_vt_loop')
assertTrue(buyMeal.ok and buyMeal.totalCost == 210, 'closed loop step 5: player customer purchased crafted Seafood Platter ($210 -> business treasury)')
end

origPrint(string.format('\n=== SUMMARY: %d passed, %d failed ===', passed, failed))
if failed > 0 then os.exit(1) end
