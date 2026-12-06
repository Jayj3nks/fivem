-- Server-authoritative validation primitives (reject NaN, +/-inf, spoofed coords, invalid types).

SRPValidators = {}

local function isFiniteNumber(val)
    return type(val) == 'number' and val == val and val ~= math.huge and val ~= -math.huge
end

function SRPValidators.AssertFiniteNumber(val, minVal, maxVal)
    if not isFiniteNumber(val) then
        return false, nil, 'expected_finite_number'
    end
    if minVal ~= nil and val < minVal then
        return false, nil, 'number_below_min'
    end
    if maxVal ~= nil and val > maxVal then
        return false, nil, 'number_above_max'
    end
    return true, val, nil
end

function SRPValidators.AssertPositiveInt(val, maxVal)
    if not isFiniteNumber(val) then
        return false, nil, 'expected_positive_int'
    end
    if val < 1 or math.floor(val) ~= val then
        return false, nil, 'expected_positive_int'
    end
    if maxVal ~= nil and val > maxVal then
        return false, nil, 'int_above_max'
    end
    return true, math.floor(val), nil
end

function SRPValidators.SanitizeText(val, maxLen)
    if type(val) ~= 'string' then
        return ''
    end
    -- Remove ASCII control characters (0x00-0x1F, 0x7F) except spaces
    local cleaned = string.gsub(val, '[%z\1-\31\127]', ' ')
    cleaned = string.gsub(cleaned, '^%s*(.-)%s*$', '%1')
    if type(maxLen) == 'number' and maxLen > 0 and #cleaned > maxLen then
        cleaned = string.sub(cleaned, 1, math.floor(maxLen))
    end
    return cleaned
end

function SRPValidators.AssertString(val, minLen, maxLen)
    if type(val) ~= 'string' then
        return false, nil, 'expected_string'
    end
    local cleaned = SRPValidators.SanitizeText(val, nil)
    if minLen ~= nil and #cleaned < minLen then
        return false, nil, 'string_too_short'
    end
    if maxLen ~= nil and #cleaned > maxLen then
        return false, nil, 'string_too_long'
    end
    return true, cleaned, nil
end

local function toVec3(coords)
    if type(coords) == 'vector3' then
        return coords
    end
    if type(coords) == 'vector4' then
        return vector3(coords.x, coords.y, coords.z)
    end
    if type(coords) == 'table' then
        local x = coords.x or coords[1]
        local y = coords.y or coords[2]
        local z = coords.z or coords[3]
        if isFiniteNumber(x) and isFiniteNumber(y) and isFiniteNumber(z) then
            return vector3(x, y, z)
        end
    end
    return nil
end

function SRPValidators.AssertNearCoords(source, targetCoords, maxDistance)
    local src = tonumber(source)
    if not src or src <= 0 then
        return false, nil, 'invalid_source'
    end
    local target = toVec3(targetCoords)
    if not target then
        return false, nil, 'invalid_target_coords'
    end
    local limit = isFiniteNumber(maxDistance) and maxDistance > 0 and maxDistance or (SRPSecurityConfig.defaultMaxDistance or 8.0)

    local ped = GetPlayerPed(math.floor(src))
    if not ped or ped == 0 or not DoesEntityExist(ped) then
        return false, nil, 'missing_player_ped'
    end

    local playerCoords = GetEntityCoords(ped)
    local dist = #(playerCoords - target)
    if not isFiniteNumber(dist) then
        return false, nil, 'distance_calc_error'
    end
    if dist > limit then
        if not SRPAudit.IsEnforceMode() then
            return true, dist, nil
        end
        return false, dist, 'out_of_range'
    end
    return true, dist, nil
end

function SRPValidators.AssertJobDuty(source, allowedJobs, requireOnDuty)
    local src = tonumber(source)
    if not src or src <= 0 then
        return false, nil, 'invalid_source'
    end
    if GetResourceState('qbx_core') ~= 'started' then
        return false, nil, 'qbx_core_not_started'
    end
    local player = exports.qbx_core:GetPlayer(math.floor(src))
    if not player or not player.PlayerData or not player.PlayerData.job then
        return false, nil, 'player_not_loaded'
    end

    local job = player.PlayerData.job
    local matched = false
    if type(allowedJobs) == 'string' then
        matched = (job.name == allowedJobs)
    elseif type(allowedJobs) == 'table' then
        if allowedJobs[job.name] == true then
            matched = true
        else
            for i = 1, #allowedJobs do
                if allowedJobs[i] == job.name then
                    matched = true
                    break
                end
            end
        end
    end

    if not matched then
        return false, nil, 'unauthorized_job'
    end
    if requireOnDuty ~= false and not job.onduty then
        return false, nil, 'off_duty'
    end
    return true, job, nil
end

function SRPValidators.AssertAdmin(source, acePerm)
    local src = tonumber(source)
    if src == 0 then
        return true
    end
    if not src or src < 0 then
        return false
    end
    local perm = (type(acePerm) == 'string' and acePerm ~= '') and acePerm or 'command'
    return IsPlayerAceAllowed(math.floor(src), perm) == true
end
