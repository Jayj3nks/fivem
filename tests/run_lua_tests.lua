-- Executable Lua 5.3 unit test suite for srp_config, srp_security, srp_onboarding, and srp_dispatch_lite.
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
    KNB_CAD = 'missing',
}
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
function DoesEntityExist(ent) return mockPeds[ent] ~= nil end
function GetEntityCoords(ent) return mockPeds[ent] end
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
mockExports.ox_inventory = {
    Search = function(src, mode, item)
        if mode == 'count' then
            return (mockInventory[src] and mockInventory[src][item]) or 0
        end
        return 0
    end,
    CanCarryItem = function() return true end,
    AddItem = function(src, item, qty)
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
            elseif sql:find('FROM `srp_music_tracks`', 1, true) then
                return mockDb.tracks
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
            elseif sql:find('FROM `srp_music_tracks`', 1, true) then
                return mockDb.tracks[params[1]]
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
            elseif sql:find('UPDATE `srp_music_tracks` SET `streams`', 1, true) then
                local amt, tid = params[1], params[2]
                local t = mockDb.tracks[tid]
                if t then t.streams = t.streams + 1; t.royalties_earned = t.royalties_earned + amt; return 1 end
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
                    title = params[4], genre = params[5], quality_score = params[6], streams = 1, royalties_earned = 0,
                }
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

-- Complete all 5 steps legitimately (item, acknowledge, coords, coords, job)
mockInventory[30] = { id_card = 1 }
assertTrue(mockCallbacks['srp_onboarding:completeStep'](30, 'get_id').ok, 'get_id verified by id_card item')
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

origPrint(string.format('\n=== SUMMARY: %d passed, %d failed ===', passed, failed))
if failed > 0 then os.exit(1) end
