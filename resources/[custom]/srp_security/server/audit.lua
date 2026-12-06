-- Async MariaDB audit logging & player identifier extraction for srp_security.

SRPAudit = {}

local VALID_SEVERITIES = {
    info = true,
    warn = true,
    high = true,
    critical = true,
}

local dbReady = false

function SRPAudit.IsEnforceMode()
    local raw = string.lower(GetConvar('srp_security_enforce', 'true'))
    return raw ~= 'false' and raw ~= '0' and raw ~= 'no' and raw ~= 'off'
end

function SRPAudit.GetPlayerContext(source)
    local src = tonumber(source)
    if not src or src <= 0 then
        return { sourceId = 0, citizenid = nil, license = 'console' }
    end

    local license = nil
    if type(GetPlayerIdentifierByType) == 'function' then
        license = GetPlayerIdentifierByType(src, 'license2') or GetPlayerIdentifierByType(src, 'license')
    end

    local citizenid = nil
    if GetResourceState('qbx_core') == 'started' then
        local ok, player = pcall(function()
            return exports.qbx_core:GetPlayer(src)
        end)
        if ok and type(player) == 'table' and type(player.PlayerData) == 'table' then
            citizenid = player.PlayerData.citizenid
        end
    end

    return {
        sourceId = math.floor(src),
        citizenid = citizenid,
        license = license,
    }
end

local function truncateString(str, maxLen)
    if type(str) ~= 'string' then
        return nil
    end
    if #str <= maxLen then
        return str
    end
    return string.sub(str, 1, maxLen)
end

local function encodeDetails(details)
    if details == nil then
        return nil
    end
    local ok, encoded = pcall(json.encode, details)
    if not ok or type(encoded) ~= 'string' then
        return json.encode({ error = 'details_encode_failed' })
    end
    local cap = SRPSecurityConfig.maxAuditDetailsBytes or 4096
    if #encoded <= cap then
        return encoded
    end
    return json.encode({
        truncated = true,
        originalBytes = #encoded,
        preview = string.sub(encoded, 1, math.max(64, cap - 128)),
    })
end

function SRPAudit.EnsureSchema()
    if not SRPSecurityConfig.autoEnsureSchema then
        dbReady = true
        return
    end
    if type(MySQL) ~= 'table' or not MySQL.query then
        print('[srp_security] WARNING: oxmysql unavailable; audit logs will write to console only.')
        return
    end

    local ok, err = pcall(function()
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_security_audit` (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `created_at` TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
                `severity` ENUM('info', 'warn', 'high', 'critical') NOT NULL DEFAULT 'info',
                `category` VARCHAR(48) NOT NULL,
                `rule` VARCHAR(64) NOT NULL,
                `source_id` INT NULL,
                `citizenid` VARCHAR(50) NULL,
                `license` VARCHAR(80) NULL,
                `resource` VARCHAR(64) NULL,
                `details` LONGTEXT NULL CHECK (`details` IS NULL OR JSON_VALID(`details`)),
                PRIMARY KEY (`id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_sec_audit_created` ON `srp_security_audit` (`created_at`)')
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_sec_audit_citizen` ON `srp_security_audit` (`citizenid`, `created_at`)')
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_sec_audit_rule` ON `srp_security_audit` (`severity`, `rule`, `created_at`)')
    end)

    if ok then
        dbReady = true
        print('[srp_security] Audit table srp_security_audit verified.')
    else
        dbReady = false
        print('[srp_security] WARNING: Failed to verify srp_security_audit schema: ' .. tostring(err))
    end
end

function SRPAudit.Log(entry)
    if type(entry) ~= 'table' then
        return false
    end

    local severity = VALID_SEVERITIES[entry.severity] and entry.severity or 'info'
    local category = truncateString(tostring(entry.category or 'general'), 48)
    local rule = truncateString(tostring(entry.rule or 'unspecified'), 64)
    local resource = truncateString(tostring(entry.resource or GetInvokingResource() or GetCurrentResourceName()), 64)
    local ctx = SRPAudit.GetPlayerContext(entry.source)
    local citizenid = truncateString(entry.citizenid or ctx.citizenid, 50)
    local license = truncateString(entry.license or ctx.license, 80)
    local detailsJson = encodeDetails(entry.details)

    if severity == 'high' or severity == 'critical' or not dbReady then
        print(('[srp_security][%s][%s/%s] src=%s cid=%s res=%s details=%s'):format(
            string.upper(severity),
            category,
            rule,
            tostring(ctx.sourceId),
            tostring(citizenid or 'none'),
            tostring(resource),
            tostring(detailsJson or '{}')
        ))
    end

    if dbReady and type(MySQL) == 'table' and MySQL.insert then
        MySQL.insert(
            'INSERT INTO `srp_security_audit` (`severity`, `category`, `rule`, `source_id`, `citizenid`, `license`, `resource`, `details`) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            { severity, category, rule, ctx.sourceId, citizenid, license, resource, detailsJson }
        )
    end

    return true
end
