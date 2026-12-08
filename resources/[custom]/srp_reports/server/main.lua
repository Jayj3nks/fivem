-- Server-authoritative player ticket creation and accountable staff queue.

local validCategories = {}
for i = 1, #SRPReportsConfig.categories do
    validCategories[SRPReportsConfig.categories[i].value] = true
end

local function isStaff(src)
    if exports.srp_security:AssertAdmin(src, SRPReportsConfig.adminAcePermission or 'admin') then
        return true
    end
    if SRPReportsConfig.modAcePermission and exports.srp_security:AssertAdmin(src, SRPReportsConfig.modAcePermission) then
        return true
    end
    return false
end

local function getPlayerIdentity(src)
    local player = exports.qbx_core:GetPlayer(src)
    local cid = player and player.PlayerData and player.PlayerData.citizenid or nil
    local ci = player and player.PlayerData and player.PlayerData.charinfo or nil
    local name = (type(ci) == 'table' and (ci.firstname or ci.lastname))
        and exports.srp_security:SanitizeText(('%s %s'):format(tostring(ci.firstname or ''), tostring(ci.lastname or '')), 72)
        or exports.srp_security:SanitizeText(tostring(GetPlayerName(src) or ('Player #' .. src)), 72)
    local license = type(GetPlayerIdentifierByType) == 'function'
        and (GetPlayerIdentifierByType(src, 'license2') or GetPlayerIdentifierByType(src, 'license'))
        or nil
    return cid, name, license
end

local function notifyOnlineStaff(reportId, category, reporterName, src, preview)
    local players = exports.qbx_core:GetQBPlayers()
    if type(players) ~= 'table' then return end
    for k, p in pairs(players) do
        local target = tonumber((type(p) == 'table' and p.PlayerData and p.PlayerData.source) or k)
        if target and target > 0 and isStaff(target) then
            TriggerClientEvent('ox_lib:notify', math.floor(target), {
                title = ('New Ticket #%d [%s]'):format(reportId, category),
                description = ('%s (ID %d): %s — use /%s'):format(reporterName, src, preview, SRPReportsConfig.adminCommand),
                type = 'warning',
                duration = 9000,
            })
        end
    end
end

lib.callback.register('srp_reports:create', function(source, category, rawMessage)
    local allowed, retryMs = exports.srp_security:CheckRateLimit(source, 'reports:create')
    if not allowed then
        return { ok = false, message = ('Please wait %ds before submitting another report.'):format(math.max(1, math.ceil((retryMs or 1000) / 1000))) }
    end

    local catOk, cleanCat = exports.srp_security:AssertString(category or 'general', 1, 32)
    if not catOk or not validCategories[cleanCat] then
        cleanCat = 'general'
    end

    local msgOk, cleanMsg, msgErr = exports.srp_security:AssertString(
        rawMessage,
        SRPReportsConfig.minMessageLength or 8,
        SRPReportsConfig.maxMessageLength or 350
    )
    if not msgOk then
        return {
            ok = false,
            message = msgErr == 'string_too_long'
                and ('Keep report under %d characters.'):format(SRPReportsConfig.maxMessageLength or 350)
                or ('Please enter at least %d characters describing the issue.'):format(SRPReportsConfig.minMessageLength or 8),
        }
    end

    local cid, name, license = getPlayerIdentity(source)
    local reportId = MySQL.insert.await(
        'INSERT INTO `srp_player_reports` (`status`, `category`, `reporter_source`, `reporter_cid`, `reporter_name`, `reporter_license`, `message`) VALUES (?, ?, ?, ?, ?, ?, ?)',
        { 'open', cleanCat, source, cid, name, license, cleanMsg }
    )
    if not reportId then
        return { ok = false, message = 'Failed to save report. Please try again.' }
    end

    exports.srp_security:LogAudit({
        severity = 'info',
        category = 'reports',
        rule = 'report_created',
        source = source,
        citizenid = cid,
        details = { reportId = reportId, reportCategory = cleanCat },
    })

    local preview = #cleanMsg > 80 and (string.sub(cleanMsg, 1, 77) .. '...') or cleanMsg
    notifyOnlineStaff(reportId, cleanCat, name, source, preview)

    return { ok = true, id = reportId, message = ('Ticket #%d submitted. Staff have been notified.'):format(reportId) }
end)

lib.callback.register('srp_reports:list', function(source)
    if not isStaff(source) then
        exports.srp_security:RecordViolation(source, 'reports_unauthorized_list', {}, 'warn')
        return { ok = false, message = 'Staff permission required.' }
    end
    local allowed = exports.srp_security:CheckRateLimit(source, 'reports:list')
    if not allowed then
        return { ok = false, message = 'Rate limited.' }
    end
    local limit = math.min(50, math.max(5, tonumber(SRPReportsConfig.maxOpenListRows) or 25))
    local rows = MySQL.query.await(
        'SELECT `id`, `status`, `category`, `reporter_source`, `reporter_name`, `reporter_cid`, `message`, `claimed_by_name`, `created_at` FROM `srp_player_reports` WHERE `status` IN (?, ?) ORDER BY `id` DESC LIMIT ?',
        { 'open', 'claimed', limit }
    )
    return { ok = true, rows = rows or {} }
end)

lib.callback.register('srp_reports:claim', function(source, reportId)
    if not isStaff(source) then
        exports.srp_security:RecordViolation(source, 'reports_unauthorized_claim', { reportId = tostring(reportId) }, 'high')
        return { ok = false, message = 'Staff permission required.' }
    end
    if not exports.srp_security:CheckRateLimit(source, 'reports:manage') then
        return { ok = false, message = 'Rate limited.' }
    end
    local okId, id = exports.srp_security:AssertPositiveInt(tonumber(reportId))
    if not okId then
        return { ok = false, message = 'Invalid report ID.' }
    end

    local staffCid, staffName = getPlayerIdentity(source)
    local affected = MySQL.update.await(
        'UPDATE `srp_player_reports` SET `status` = ?, `claimed_by_cid` = ?, `claimed_by_name` = ? WHERE `id` = ? AND `status` = ?',
        { 'claimed', staffCid, staffName, id, 'open' }
    )
    if not affected or affected ~= 1 then
        return { ok = false, message = 'Report already claimed or closed.' }
    end

    exports.srp_security:LogAudit({
        severity = 'info',
        category = 'reports',
        rule = 'report_claimed',
        source = source,
        citizenid = staffCid,
        details = { reportId = id, staffName = staffName },
    })
    return { ok = true, message = ('Claimed ticket #%d.'):format(id) }
end)

lib.callback.register('srp_reports:close', function(source, reportId, rawNote)
    if not isStaff(source) then
        exports.srp_security:RecordViolation(source, 'reports_unauthorized_close', { reportId = tostring(reportId) }, 'high')
        return { ok = false, message = 'Staff permission required.' }
    end
    if not exports.srp_security:CheckRateLimit(source, 'reports:manage') then
        return { ok = false, message = 'Rate limited.' }
    end
    local okId, id = exports.srp_security:AssertPositiveInt(tonumber(reportId))
    if not okId then
        return { ok = false, message = 'Invalid report ID.' }
    end
    local okNote, note = exports.srp_security:AssertString(rawNote, 3, SRPReportsConfig.maxResolutionLength or 250)
    if not okNote then
        return { ok = false, message = 'Provide a short resolution reason (at least 3 characters).' }
    end

    local staffCid, staffName = getPlayerIdentity(source)
    local affected = MySQL.update.await(
        'UPDATE `srp_player_reports` SET `status` = ?, `claimed_by_cid` = COALESCE(`claimed_by_cid`, ?), `claimed_by_name` = COALESCE(`claimed_by_name`, ?), `resolution_note` = ?, `closed_at` = UTC_TIMESTAMP() WHERE `id` = ? AND `status` IN (?, ?)',
        { 'closed', staffCid, staffName, note, id, 'open', 'claimed' }
    )
    if not affected or affected ~= 1 then
        return { ok = false, message = 'Report already closed or not found.' }
    end

    exports.srp_security:LogAudit({
        severity = 'info',
        category = 'reports',
        rule = 'report_closed',
        source = source,
        citizenid = staffCid,
        details = { reportId = id, staffName = staffName, note = note },
    })
    return { ok = true, message = ('Closed ticket #%d.'):format(id) }
end)

MySQL.ready(function()
    if not SRPReportsConfig.autoEnsureSchema then return end
    local ok, err = pcall(function()
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_player_reports` (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                `status` ENUM('open', 'claimed', 'closed') NOT NULL DEFAULT 'open',
                `category` VARCHAR(32) NOT NULL DEFAULT 'general',
                `reporter_source` INT NOT NULL,
                `reporter_cid` VARCHAR(50) NULL,
                `reporter_name` VARCHAR(80) NOT NULL,
                `reporter_license` VARCHAR(80) NULL,
                `message` VARCHAR(400) NOT NULL,
                `claimed_by_cid` VARCHAR(50) NULL,
                `claimed_by_name` VARCHAR(80) NULL,
                `resolution_note` VARCHAR(300) NULL,
                `closed_at` TIMESTAMP NULL DEFAULT NULL,
                PRIMARY KEY (`id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_reports_status` ON `srp_player_reports` (`status`, `created_at`)')
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_reports_reporter` ON `srp_player_reports` (`reporter_cid`, `created_at`)')
    end)
    if ok then
        print(('[srp_reports] Ready (/%s & staff /%s active with DB audit trail).'):format(
            SRPReportsConfig.reportCommand,
            SRPReportsConfig.adminCommand
        ))
    else
        print('[srp_reports] WARNING: Failed verifying schema: ' .. tostring(err))
    end
end)
