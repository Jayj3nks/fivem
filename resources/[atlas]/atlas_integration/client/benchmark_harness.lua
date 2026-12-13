-- SPDX-License-Identifier: GPL-3.0-or-later
-- Project Atlas (atlas-integration) — Client-Side Map QA & Benchmark Harness
-- Strictly gated by `atlas_staging_enabled == "true"`. 0.00 ms idle when no benchmark is active.

local function isStagingEnabled()
    return GetConvar('atlas_staging_enabled', 'false') == 'true'
end

local benchRunning = false
local lastReport = nil

local function logClient(msg)
    print('[AtlasIntegration][CLIENT] ' .. msg)
end

local function probeGroundZ(x, y, hintZ)
    local probes = { (hintZ or 80.0) + 120.0, (hintZ or 80.0) + 30.0, 200.0, 120.0, 60.0 }
    for _, pz in ipairs(probes) do
        local found, gz = GetGroundZFor_3dCoord(x, y, pz, false)
        if found and gz > -50.0 then
            return true, gz
        end
    end
    return false, 0.0
end

local function safeStreamTeleport(x, y, z, heading, exactZ)
    local ped = PlayerPedId()
    SetEntityInvincible(ped, true)
    FreezeEntityPosition(ped, true)
    SetFocusPosAndVel(x, y, z, 0.0, 0.0, 0.0)
    NewLoadSceneStartSphere(x, y, z, 240.0, 0)
    RequestCollisionAtCoord(x, y, z)
    SetEntityCoordsNoOffset(ped, x, y, exactZ and z or (z + 1.5), false, false, false)
    if heading then SetEntityHeading(ped, heading) end

    local t0 = GetGameTimer()
    local found, gz = false, 0.0
    local stalls = 0
    while (GetGameTimer() - t0) < 12000 do
        RequestCollisionAtCoord(x, y, z)
        local sceneReady = (not IsNewLoadSceneActive()) or IsNewLoadSceneLoaded()
        if exactZ then
            found, gz = GetGroundZFor_3dCoord(x, y, z + 1.2, false)
        else
            found, gz = probeGroundZ(x, y, z)
        end
        if found and sceneReady and HasCollisionLoadedAroundEntity(ped) then
            break
        end
        if (GetGameTimer() - t0) > 4000 and not HasCollisionLoadedAroundEntity(ped) then
            stalls = stalls + 1
        end
        Wait(50)
    end
    local loadMs = GetGameTimer() - t0
    if IsNewLoadSceneActive() then
        NewLoadSceneStop()
    end
    ClearFocus()

    local finalZ = exactZ and (found and (gz + 0.95) or z) or (found and (gz + 1.05) or z)
    SetEntityCoordsNoOffset(ped, x, y, finalZ, false, false, false)
    if heading then SetEntityHeading(ped, heading) end
    FreezeEntityPosition(ped, false)
    SetEntityInvincible(ped, false)
    return found, gz, loadMs, HasCollisionLoadedAroundEntity(ped), stalls
end

local function percentile(sortedArr, pct)
    local n = #sortedArr
    if n == 0 then return 0.0 end
    local idx = math.max(1, math.min(n, math.ceil((pct / 100.0) * n)))
    return sortedArr[idx]
end

local function sampleFrames(durationMs)
    local samples = {}
    local t0 = GetGameTimer()
    local stallFrames = 0
    while benchRunning and (GetGameTimer() - t0) < durationMs do
        Wait(0)
        local ftMs = GetFrameTime() * 1000.0
        samples[#samples + 1] = ftMs
        if ftMs > 50.0 then
            stallFrames = stallFrames + 1
        end
    end
    table.sort(samples)
    local sum = 0.0
    for i = 1, #samples do
        sum = sum + samples[i]
    end
    local avgMs = (#samples > 0) and (sum / #samples) or 0.0
    local p50 = percentile(samples, 50)
    local p95 = percentile(samples, 95)
    local p99 = percentile(samples, 99)
    local onePctLowFps = (p99 > 0.001) and (1000.0 / p99) or 0.0
    local avgFps = (avgMs > 0.001) and (1000.0 / avgMs) or 0.0
    return {
        frameCount = #samples,
        avgMs = tonumber(string.format('%.3f', avgMs)),
        p50Ms = tonumber(string.format('%.3f', p50)),
        p95Ms = tonumber(string.format('%.3f', p95)),
        p99Ms = tonumber(string.format('%.3f', p99)),
        avgFps = tonumber(string.format('%.2f', avgFps)),
        onePctLowFps = tonumber(string.format('%.2f', onePctLowFps)),
        stallFramesOver50ms = stallFrames,
    }
end

local function runBenchmarkRoute(runType)
    if not isStagingEnabled() then
        logClient('Blocked: atlas_staging_enabled != true')
        return
    end
    if benchRunning then
        logClient('Benchmark already running.')
        return
    end
    benchRunning = true
    local mode = (runType == 'warm') and 'warm' or 'cold'
    local stops = AtlasIntegrationConfig.benchmarkRoute or {}
    local results = {
        runType = mode,
        stagingMode = GetConvar('atlas_staging_mode', 'unknown'),
        disabledWorktrees = GetConvar('atlas_disabled_worktrees', ''),
        startedAtMs = GetGameTimer(),
        stops = {},
        missingCollisions = 0,
        totalStreamingStalls = 0,
    }

    logClient(string.format('Starting %s benchmark route (%d stops)...', mode, #stops))
    for i, stop in ipairs(stops) do
        if not benchRunning then break end
        -- 1. Long-distance skyline / LOD observation point
        if stop.skyline then
            safeStreamTeleport(stop.skyline.x, stop.skyline.y, stop.skyline.z, stop.coords.w, false)
            Wait(350)
        end
        -- 2. Primary parcel / rapid approach target
        local gFound, gz, loadMs, colOk, stalls = safeStreamTeleport(stop.coords.x, stop.coords.y, stop.coords.z, stop.coords.w, false)
        if not gFound or not colOk then
            results.missingCollisions = results.missingCollisions + 1
        end
        results.totalStreamingStalls = results.totalStreamingStalls + stalls

        -- 3. Day (13:00) & Night (22:30) lighting sampling
        NetworkOverrideClockTime(13, 0, 0)
        SetWeatherTypeNowPersist('EXTRASUNNY')
        local dayStats = sampleFrames(2500)

        NetworkOverrideClockTime(22, 30, 0)
        local nightStats = sampleFrames(1500)

        local ped = PlayerPedId()
        local intId = GetInteriorFromEntity(ped)
        local roomHash = (intId ~= 0) and GetRoomKeyFromEntity(ped) or 0
        local stopEntry = {
            index = i,
            id = stop.id,
            worktree = stop.worktree,
            loadMs = loadMs,
            groundFound = gFound,
            groundZ = tonumber(string.format('%.3f', gz or 0.0)),
            collisionLoaded = colOk,
            interiorId = intId,
            roomHash = roomHash,
            day = dayStats,
            night = nightStats,
        }
        results.stops[#results.stops + 1] = stopEntry
        logClient(string.format(
            '[ATLAS_BENCH] stop=%s avgFps=%.1f 1pctLow=%.1f p95=%.2fms p99=%.2fms loadMs=%d col=%s gnd=%s',
            stop.id, dayStats.avgFps, dayStats.onePctLowFps, dayStats.p95Ms, dayStats.p99Ms, loadMs, tostring(colOk), tostring(gFound)
        ))
    end

    benchRunning = false
    lastReport = results
    TriggerServerEvent('atlas_integration:recordBenchmark', results)
    logClient('Benchmark route finished and transmitted to server log.')
end

RegisterCommand('atlas_bench', function(_, args)
    if not isStagingEnabled() then return end
    CreateThread(function()
        runBenchmarkRoute(args[1] or 'cold')
    end)
end, false)

RegisterCommand('atlas_tp', function(_, args)
    if not isStagingEnabled() then return end
    local q = args[1] and string.lower(args[1]) or ''
    if q == '' then
        logClient('Usage: /atlas_tp <bin_or_uid_or_stop_id>')
        return
    end
    for _, st in ipairs(AtlasIntegrationConfig.benchmarkRoute or {}) do
        if string.lower(st.id) == q then
            CreateThread(function()
                safeStreamTeleport(st.coords.x, st.coords.y, st.coords.z, st.coords.w, false)
            end)
            return
        end
    end
    for _, t in ipairs(AtlasIntegrationConfig.targets or {}) do
        if string.lower(t.bin) == q or string.lower(t.uid) == q then
            CreateThread(function()
                safeStreamTeleport(t.entrance.x, t.entrance.y, t.entrance.z + 1.0, t.anchor.w, false)
            end)
            return
        end
    end
    logClient('Target not found: ' .. q)
end, false)

RegisterCommand('atlas_seam', function(_, args)
    if not isStagingEnabled() then return end
    local q = args[1] and string.lower(args[1]) or ''
    for _, sa in ipairs(AtlasIntegrationConfig.seamAnchors or {}) do
        if q == '' or string.lower(sa.id) == q then
            CreateThread(function()
                safeStreamTeleport(sa.coords.x, sa.coords.y, sa.coords.z, 0.0, false)
            end)
            logClient('Teleported to seam anchor: ' .. sa.id)
            return
        end
    end
    logClient('Seam anchor not found: ' .. q)
end, false)

RegisterCommand('atlas_interior_test', function(_, args)
    if not isStagingEnabled() then return end
    local reps = math.max(1, math.min(20, tonumber(args[1]) or 5))
    CreateThread(function()
        local ped = PlayerPedId()
        local basePos = GetEntityCoords(ped)
        local fwd = GetEntityForwardVector(ped)
        local transitions = {}
        for i = 1, reps do
            SetEntityCoordsNoOffset(ped, basePos.x + fwd.x * 4.0, basePos.y + fwd.y * 4.0, basePos.z, false, false, false)
            Wait(250)
            local intIn = GetInteriorFromEntity(ped)
            local rmIn = (intIn ~= 0) and GetRoomKeyFromEntity(ped) or 0
            SetEntityCoordsNoOffset(ped, basePos.x - fwd.x * 4.0, basePos.y - fwd.y * 4.0, basePos.z, false, false, false)
            Wait(250)
            local intOut = GetInteriorFromEntity(ped)
            transitions[#transitions + 1] = { iter = i, interiorIn = intIn, roomIn = rmIn, interiorOut = intOut }
        end
        SetEntityCoordsNoOffset(ped, basePos.x, basePos.y, basePos.z, false, false, false)
        TriggerServerEvent('atlas_integration:recordInteriorTest', transitions)
        logClient(string.format('Completed %d interior transition cycles.', reps))
    end)
end, false)

RegisterCommand('atlas_bucket', function(_, args)
    if not isStagingEnabled() then return end
    local bucket = tonumber(args[1]) or 0
    TriggerServerEvent('atlas_integration:setRoutingBucket', bucket)
end, false)

AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    benchRunning = false
    local ped = PlayerPedId()
    if ped and ped ~= 0 then
        FreezeEntityPosition(ped, false)
        SetEntityInvincible(ped, false)
    end
end)
