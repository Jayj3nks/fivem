-- Shared profile loader & read-only accessors for srp_config.

local function deepCopy(value)
    if type(value) ~= 'table' then
        return value
    end
    local copy = {}
    for k, v in pairs(value) do
        copy[deepCopy(k)] = deepCopy(v)
    end
    return copy
end

local function parseBoolConvar(name, defaultValue)
    local raw = GetConvar(name, '')
    if raw == '' then
        return defaultValue
    end
    local lowered = string.lower(raw)
    if lowered == 'true' or lowered == '1' or lowered == 'yes' or lowered == 'on' then
        return true
    end
    if lowered == 'false' or lowered == '0' or lowered == 'no' or lowered == 'off' then
        return false
    end
    return defaultValue
end

local function resolveActiveProfileName()
    local requested = GetConvar('srp_economy_profile', SRPProfiles.defaultProfile)
    if type(requested) == 'string' and SRPProfiles.profiles[requested] ~= nil then
        return requested
    end
    return SRPProfiles.defaultProfile
end

local function getActiveProfileName()
    return resolveActiveProfileName()
end

local function getProfile(profileName)
    local key = profileName or resolveActiveProfileName()
    local profile = SRPProfiles.profiles[key]
    if not profile then
        return nil
    end
    return deepCopy(profile)
end

local function getByPath(path, defaultValue, profileName)
    if type(path) ~= 'string' or path == '' then
        return defaultValue
    end
    local current = SRPProfiles.profiles[profileName or resolveActiveProfileName()]
    if type(current) ~= 'table' then
        return defaultValue
    end
    for segment in string.gmatch(path, '[^%.]+') do
        if type(current) ~= 'table' then
            return defaultValue
        end
        current = current[segment]
        if current == nil then
            return defaultValue
        end
    end
    return deepCopy(current)
end

local function getFeatureFlag(flagName)
    if type(flagName) ~= 'string' or flagName == '' then
        return false
    end
    local base = SRPProfiles.featureFlags[flagName]
    if base == nil then
        return false
    end
    -- Allow ConVar override: setr srp_flag_coopTrialEnabled "false"
    return parseBoolConvar('srp_flag_' .. flagName, base)
end

-- Returns exact job payout multiplier:
--   solo (default): economy.legalPayMultiplier (1.00 in balanced_community)
--   eligible co-op completion (when coopTrialEnabled = true): legalPayMultiplier * coopBonusMultiplier
local function getJobMultiplier(isCoopEligible)
    local base = getByPath('economy.legalPayMultiplier', 1.0)
    if type(base) ~= 'number' or base ~= base or base <= 0 then
        base = 1.0
    end
    if isCoopEligible == true and getFeatureFlag('coopTrialEnabled') then
        local coop = getByPath('economy.coopBonusMultiplier', 1.0)
        if type(coop) == 'number' and coop == coop and coop >= 1.0 then
            return base * coop
        end
    end
    return base
end

local function getHeistMinPolice(tier)
    if type(tier) ~= 'string' then
        return 4
    end
    local val = getByPath('crime.minPolice.' .. tier, nil)
    if type(val) ~= 'number' or val ~= val or val < 0 then
        return 4
    end
    return math.floor(val)
end

local function getMaxSlots()
    local configured = GetConvarInt('sv_maxclients', SRPProfiles.serverDefaults.maxSlotsFreeTier)
    if configured <= 0 then
        return SRPProfiles.serverDefaults.maxSlotsFreeTier
    end
    return configured
end

local function getStarterJobs()
    return deepCopy(SRPProfiles.serverDefaults.starterJobs)
end

local function getListOfProfiles()
    local names = {}
    for k in pairs(SRPProfiles.profiles) do
        names[#names + 1] = k
    end
    table.sort(names)
    return names
end

exports('GetActiveProfileName', getActiveProfileName)
exports('GetProfile', getProfile)
exports('Get', getByPath)
exports('GetFeatureFlag', getFeatureFlag)
exports('GetJobMultiplier', getJobMultiplier)
exports('GetHeistMinPolice', getHeistMinPolice)
exports('GetMaxSlots', getMaxSlots)
exports('GetStarterJobs', getStarterJobs)
exports('GetListOfProfiles', getListOfProfiles)
