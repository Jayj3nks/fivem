-- SPDX-License-Identifier: GPL-3.0-or-later
-- Project Atlas (atlas-integration) — Server Staging Telemetry, Bucket Instance & Profiler Hooks
-- Strictly gated by `atlas_staging_enabled == "true"`.

local function isStagingEnabled()
    return GetConvar('atlas_staging_enabled', 'false') == 'true'
end

local benchLogCount = 0

AddEventHandler('onResourceStart', function(res)
    if res ~= GetCurrentResourceName() then return end
    if not isStagingEnabled() then
        print('^3[AtlasIntegration]^7 atlas_integration started in INACTIVE mode (atlas_staging_enabled != true).')
        return
    end
    local readyMsg = string.format(
        '^2[AtlasIntegration]^7 Staging QA harness READY (mode=%s, disabled=%s, targets=%d, stops=%d).',
        GetConvar('atlas_staging_mode', 'unknown'),
        GetConvar('atlas_disabled_worktrees', ''),
        #(AtlasIntegrationConfig.targets or {}),
        #(AtlasIntegrationConfig.benchmarkRoute or {})
    )
    print(readyMsg)
    if GetConvar('atlas_staging_smoke_sentinel', '0') == '1' then
        SaveResourceFile(GetCurrentResourceName(), '.smoke_ready_sentinel.json', json.encode({
            ready = true,
            mode = GetConvar('atlas_staging_mode', 'unknown'),
            disabled = GetConvar('atlas_disabled_worktrees', ''),
            targets = #(AtlasIntegrationConfig.targets or {}),
            stops = #(AtlasIntegrationConfig.benchmarkRoute or {}),
        }), -1)
        if GetConvar('atlas_staging_smoke_autoquit', '0') == '1' then
            ExecuteCommand('quit')
        end
    end
end)

RegisterNetEvent('atlas_integration:recordBenchmark', function(payload)
    if not isStagingEnabled() then return end
    local src = source
    if type(payload) ~= 'table' then return end
    benchLogCount = benchLogCount + 1
    local outName = string.format('staging_bench_%s_%d.json', tostring(payload.runType or 'run'), benchLogCount)
    SaveResourceFile(GetCurrentResourceName(), outName, json.encode(payload), -1)
    print(string.format('[AtlasIntegration][BENCH] Saved %s from src=%s (stalls=%s missingCol=%s)',
        outName, tostring(src), tostring(payload.totalStreamingStalls), tostring(payload.missingCollisions)))
end)

RegisterNetEvent('atlas_integration:recordInteriorTest', function(transitions)
    if not isStagingEnabled() then return end
    local src = source
    if type(transitions) ~= 'table' then return end
    SaveResourceFile(GetCurrentResourceName(), 'staging_interior_transitions.json', json.encode({
        src = src,
        count = #transitions,
        transitions = transitions,
    }), -1)
    print(string.format('[AtlasIntegration][MLO] Recorded %d interior transitions from src=%s.', #transitions, tostring(src)))
end)

RegisterNetEvent('atlas_integration:setRoutingBucket', function(bucketId)
    if not isStagingEnabled() then return end
    local src = source
    local b = math.max(0, math.min(64, math.floor(tonumber(bucketId) or 0)))
    SetPlayerRoutingBucket(src, b)
    print(string.format('[AtlasIntegration][BUCKET] Player src=%s moved to routing bucket %d.', tostring(src), b))
end)

RegisterCommand('atlas_staging_status', function(source)
    if source ~= 0 then return end
    if not isStagingEnabled() then
        print('[AtlasIntegration] Staging disabled (atlas_staging_enabled != true).')
        return
    end
    local total = GetNumResources()
    local started = 0
    local atlasStarted = {}
    for i = 0, total - 1 do
        local name = GetResourceByFindIndex(i)
        if GetResourceState(name) == 'started' then
            started = started + 1
            if string.sub(name, 1, 6) == 'atlas_' or string.sub(name, 1, 3) == 'si_' then
                atlasStarted[#atlasStarted + 1] = name
            end
        end
    end
    table.sort(atlasStarted)
    print(string.format('[AtlasIntegration] Started=%d/%d | Atlas/SI resources=%d | mode=%s',
        started, total, #atlasStarted, GetConvar('atlas_staging_mode', 'unknown')))
    print('[AtlasIntegration] Active map list: ' .. table.concat(atlasStarted, ', '))
end, true)

RegisterCommand('atlas_profile_capture', function(source, args)
    if source ~= 0 then return end
    if not isStagingEnabled() then return end
    local frames = math.max(100, math.min(2000, tonumber(args[1]) or 500))
    ExecuteCommand(string.format('profiler record %d', frames))
    print(string.format('[AtlasIntegration][PROFILER] Triggered `profiler record %d`. Save via `profiler save <file>` once complete.', frames))
end, true)
