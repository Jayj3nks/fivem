-- Lifecycle, violation tracking, and public server exports for srp_security.

local sessionStrikes = {}

local SEVERITY_WEIGHTS = {
    info = 0,
    warn = 1,
    high = 2,
    critical = 5,
}

local function recordViolation(source, rule, details, severity)
    local src = tonumber(source)
    local sev = (severity and SEVERITY_WEIGHTS[severity] ~= nil) and severity or 'warn'
    local weight = SEVERITY_WEIGHTS[sev]
    local invoking = GetInvokingResource() or GetCurrentResourceName()

    local totalStrikes = 0
    if src and src > 0 then
        src = math.floor(src)
        sessionStrikes[src] = (sessionStrikes[src] or 0) + weight
        totalStrikes = sessionStrikes[src]
    end

    local payload = type(details) == 'table' and details or { message = tostring(details or '') }
    payload.sessionStrikes = totalStrikes
    payload.enforceMode = SRPAudit.IsEnforceMode()

    SRPAudit.Log({
        severity = sev,
        category = 'violation',
        rule = tostring(rule or 'unknown_violation'),
        source = src,
        resource = invoking,
        details = payload,
    })

    local threshold = SRPSecurityConfig.alertStrikeThreshold or 5
    if src and src > 0 and totalStrikes >= threshold then
        print(('[srp_security][ALERT] src=%d reached %d violation strikes (latest rule=%s from %s)'):format(
            src,
            totalStrikes,
            tostring(rule),
            invoking
        ))
        if SRPSecurityConfig.autoKickOnCritical and sev == 'critical' and SRPAudit.IsEnforceMode() then
            DropPlayer(src, 'Disconnected by server security check. If unexpected, open a staff ticket.')
        end
    end

    return totalStrikes
end

AddEventHandler('playerDropped', function()
    local src = source
    SRPRateLimit.ClearPlayer(src)
    sessionStrikes[tonumber(src) or -1] = nil
end)

-- Note: oxmysql exposes MySQL.ready as a callable table (__call metatable), not a raw function.
local isMySqlReadyCallable = type(MySQL) == 'table' and (type(MySQL.ready) == 'function' or type(MySQL.ready) == 'table')
if isMySqlReadyCallable then
    MySQL.ready(function()
        SRPAudit.EnsureSchema()
        print(('[srp_security] Ready (enforceMode=%s, alertThreshold=%d, autoKick=%s)'):format(
            tostring(SRPAudit.IsEnforceMode()),
            SRPSecurityConfig.alertStrikeThreshold or 5,
            tostring(SRPSecurityConfig.autoKickOnCritical == true)
        ))
    end)
else
    AddEventHandler('onResourceStart', function(resourceName)
        if resourceName ~= GetCurrentResourceName() then
            return
        end
        print('[srp_security] WARNING: oxmysql not ready; running in console-only audit mode.')
    end)
end

-- Register server-side exports
exports('IsEnforceMode', SRPAudit.IsEnforceMode)
exports('CheckRateLimit', SRPRateLimit.Check)
exports('AssertFiniteNumber', SRPValidators.AssertFiniteNumber)
exports('AssertPositiveInt', SRPValidators.AssertPositiveInt)
exports('AssertString', SRPValidators.AssertString)
exports('SanitizeText', SRPValidators.SanitizeText)
exports('AssertNearCoords', SRPValidators.AssertNearCoords)
exports('AssertJobDuty', SRPValidators.AssertJobDuty)
exports('AssertAdmin', SRPValidators.AssertAdmin)
exports('LogAudit', SRPAudit.Log)
exports('RecordViolation', recordViolation)
