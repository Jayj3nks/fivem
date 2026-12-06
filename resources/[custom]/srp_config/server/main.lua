-- Server startup validation & read-only admin diagnostic command for srp_config.

local function validateProfiles()
    local requested = GetConvar('srp_economy_profile', SRPProfiles.defaultProfile)
    if SRPProfiles.profiles[requested] == nil then
        print(('[srp_config] WARNING: Unknown srp_economy_profile "%s"; falling back to "%s".'):format(
            tostring(requested),
            SRPProfiles.defaultProfile
        ))
    end

    local active = exports.srp_config:GetActiveProfileName()
    local soloMult = exports.srp_config:GetJobMultiplier(false)
    local coopMult = exports.srp_config:GetJobMultiplier(true)
    local coopFlag = exports.srp_config:GetFeatureFlag('coopTrialEnabled')
    local maxClients = GetConvarInt('sv_maxclients', 0)

    if maxClients > SRPProfiles.serverDefaults.maxSlotsFreeTier then
        print(('[srp_config] WARNING: sv_maxclients=%d exceeds free OneSync tier cap (%d). Verify Cfx.re tier.'):format(
            maxClients,
            SRPProfiles.serverDefaults.maxSlotsFreeTier
        ))
    end

    print(('[srp_config] Loaded profile="%s" soloMult=%.2fx coopMult=%.2fx (coopTrial=%s)'):format(
        active,
        soloMult,
        coopMult,
        tostring(coopFlag)
    ))
end

AddEventHandler('onResourceStart', function(resourceName)
    if resourceName ~= GetCurrentResourceName() then
        return
    end
    validateProfiles()
end)

-- Console or ACE-authorized admin inspection command (read-only, no secrets)
RegisterCommand('srp_config_dump', function(source)
    if source ~= 0 and not IsPlayerAceAllowed(source, 'command.srp_config_dump') then
        return
    end
    local active = exports.srp_config:GetActiveProfileName()
    local profile = exports.srp_config:GetProfile(active)
    local flags = {}
    for k in pairs(SRPProfiles.featureFlags) do
        flags[k] = exports.srp_config:GetFeatureFlag(k)
    end
    local payload = json.encode({
        activeProfile = active,
        availableProfiles = exports.srp_config:GetListOfProfiles(),
        soloJobMultiplier = exports.srp_config:GetJobMultiplier(false),
        coopJobMultiplier = exports.srp_config:GetJobMultiplier(true),
        featureFlags = flags,
        profile = profile,
    })
    print('[srp_config] ' .. payload)
end, true)
