-- Per-player, per-action monotonic sliding-window rate limiter with bounded memory.

SRPRateLimit = {}

-- buckets[source] = { _keyCount = n, [actionKey] = { timestampMs1, timestampMs2, ... } }
local buckets = {}

local function resolveLimit(action, opts)
    local preset = SRPSecurityConfig.actionPresets[action]
    local fallback = SRPSecurityConfig.defaultRateLimit
    local maxHits = (type(opts) == 'table' and opts.maxHits) or (preset and preset.maxHits) or fallback.maxHits
    local windowMs = (type(opts) == 'table' and opts.windowMs) or (preset and preset.windowMs) or fallback.windowMs

    if type(maxHits) ~= 'number' or maxHits < 1 then maxHits = 1 end
    if type(windowMs) ~= 'number' or windowMs < 100 then windowMs = 100 end

    return math.floor(maxHits), math.floor(windowMs)
end

function SRPRateLimit.Check(source, action, opts)
    local src = tonumber(source)
    if not src or src <= 0 then
        -- Server console is never rate-limited
        return true, 0
    end
    src = math.floor(src)

    if type(action) ~= 'string' or action == '' or #action > 96 then
        return false, 1000
    end

    local now = GetGameTimer()
    local maxHits, windowMs = resolveLimit(action, opts)
    local cutoff = now - windowMs

    local playerBucket = buckets[src]
    if not playerBucket then
        playerBucket = { _keyCount = 0 }
        buckets[src] = playerBucket
    end

    local hits = playerBucket[action]
    if not hits then
        local cap = SRPSecurityConfig.maxActionKeysPerPlayer or 64
        if playerBucket._keyCount >= cap then
            -- Refuse unbounded bucket allocation (potential abuse of dynamic action names)
            SRPAudit.Log({
                severity = 'high',
                category = 'ratelimit',
                rule = 'bucket_key_cap_exceeded',
                source = src,
                details = { action = action, cap = cap },
            })
            return false, windowMs
        end
        hits = {}
        playerBucket[action] = hits
        playerBucket._keyCount = playerBucket._keyCount + 1
    end

    -- Compact expired timestamps in-place
    local writeIdx = 1
    for i = 1, #hits do
        if hits[i] > cutoff then
            hits[writeIdx] = hits[i]
            writeIdx = writeIdx + 1
        end
    end
    for i = writeIdx, #hits do
        hits[i] = nil
    end

    if #hits >= maxHits then
        local oldest = hits[1] or now
        local retryAfterMs = math.max(1, (oldest + windowMs) - now)
        if not SRPAudit.IsEnforceMode() then
            return true, 0
        end
        return false, retryAfterMs
    end

    hits[#hits + 1] = now
    return true, 0
end

function SRPRateLimit.ClearPlayer(source)
    local src = tonumber(source)
    if src then
        buckets[math.floor(src)] = nil
    end
end
