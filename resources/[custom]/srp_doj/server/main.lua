-- Server-authoritative DOJ court docket, filings, judge rulings, and audited expungements.

local validTypes = {}
for i = 1, #SRPDojConfig.caseTypes do validTypes[SRPDojConfig.caseTypes[i].value] = true end
local validStatuses = {}
for i = 1, #SRPDojConfig.statuses do validStatuses[SRPDojConfig.statuses[i].value] = true end

local function getRoleInfo(src)
    local p = exports.qbx_core:GetPlayer(src)
    if not p or not p.PlayerData then return nil end
    local job = p.PlayerData.job or {}
    local jname = tostring(job.name or 'unemployed')
    local isAdmin = exports.srp_security:AssertAdmin(src, 'admin')
    local ci = p.PlayerData.charinfo
    local name = (type(ci) == 'table' and (ci.firstname or ci.lastname))
        and exports.srp_security:SanitizeText(('%s %s'):format(tostring(ci.firstname or ''), tostring(ci.lastname or '')), 72)
        or ('Citizen #' .. src)
    return {
        cid = p.PlayerData.citizenid,
        name = name,
        job = jname,
        canFile = isAdmin or (SRPDojConfig.filerJobs[jname] == true),
        isJudge = isAdmin or (SRPDojConfig.judgeJobs[jname] == true),
    }
end

local function genCaseNumber()
    local ym = tostring(os.date('!%y%m')):gsub('^!', '')
    return ('SA-%s-%04d'):format(ym, math.random(1000, 9999))
end

lib.callback.register('srp_doj:list', function(source)
    if not exports.srp_security:CheckRateLimit(source, 'doj:action') then
        return { ok = false, message = 'Slow down a moment.' }
    end
    local info = getRoleInfo(source)
    if not info then return { ok = false, message = 'Character not loaded.' } end
    local limit = math.min(50, math.max(5, tonumber(SRPDojConfig.maxListRows) or 25))
    local rows = MySQL.query.await(
        'SELECT `id`, `case_number`, `case_type`, `status`, `title`, `filer_name`, `filer_role`, `defendant_name`, `defendant_cid`, `hearing_at`, `summary`, `judge_name`, `verdict`, `created_at` FROM `srp_court_dockets` ORDER BY FIELD(`status`, ?, ?, ?, ?), `id` DESC LIMIT ?',
        { 'scheduled', 'filed', 'resolved', 'dismissed', limit }
    ) or {}
    return {
        ok = true,
        rows = rows,
        canFile = info.canFile,
        isJudge = info.isJudge,
    }
end)

lib.callback.register('srp_doj:fileCase', function(source, rawType, rawTitle, rawDefName, rawDefCid, rawSummary)
    if not exports.srp_security:CheckRateLimit(source, 'doj:action') then
        return { ok = false, message = 'Rate limited.' }
    end
    local info = getRoleInfo(source)
    if not info or not info.canFile then
        exports.srp_security:RecordViolation(source, 'doj_unauthorized_file', {}, 'warn')
        return { ok = false, message = 'Only Lawyers, Judges, or Law Enforcement may file docket cases.' }
    end

    local ctype = validTypes[rawType] and rawType or 'criminal'
    local okT, title = exports.srp_security:AssertString(rawTitle, 4, 76)
    if not okT then return { ok = false, message = 'Case title must be 4–76 characters.' } end
    local okD, defName = exports.srp_security:AssertString(rawDefName, 2, 72)
    if not okD then return { ok = false, message = 'Enter the defendant/party name.' } end
    local _, defCid = exports.srp_security:AssertString(rawDefCid or '', 0, 50)
    if defCid == '' then defCid = nil end
    local okS, summary = exports.srp_security:AssertString(rawSummary, 8, 380)
    if not okS then return { ok = false, message = 'Summary must be 8–380 characters.' } end

    local caseNum = genCaseNumber()
    local id = MySQL.insert.await(
        'INSERT INTO `srp_court_dockets` (`case_number`, `case_type`, `status`, `title`, `filer_cid`, `filer_name`, `filer_role`, `defendant_name`, `defendant_cid`, `summary`) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
        { caseNum, ctype, 'filed', title, info.cid, info.name, info.job, defName, defCid, summary }
    )
    if not id then
        return { ok = false, message = 'Failed filing case — try again.' }
    end

    exports.srp_security:LogAudit({
        severity = 'info',
        category = 'doj',
        rule = 'case_filed',
        source = source,
        citizenid = info.cid,
        details = { id = id, caseNumber = caseNum, caseType = ctype, defendant = defName },
    })
    return { ok = true, id = id, caseNumber = caseNum, message = ('Filed case %s on the public court docket.'):format(caseNum) }
end)

lib.callback.register('srp_doj:updateCase', function(source, rawId, rawStatus, rawHearing, rawVerdict)
    if not exports.srp_security:CheckRateLimit(source, 'doj:action') then
        return { ok = false, message = 'Rate limited.' }
    end
    local info = getRoleInfo(source)
    if not info or not info.isJudge then
        exports.srp_security:RecordViolation(source, 'doj_unauthorized_ruling', { caseId = tostring(rawId) }, 'high')
        return { ok = false, message = 'Only a presiding Judge (or admin) can rule on docket cases.' }
    end
    local okId, id = exports.srp_security:AssertPositiveInt(tonumber(rawId))
    if not okId then return { ok = false, message = 'Invalid case ID.' } end
    if not validStatuses[rawStatus] then return { ok = false, message = 'Invalid docket status.' } end

    local _, hearing = exports.srp_security:AssertString(rawHearing or '', 0, 60)
    if hearing == '' then hearing = nil end
    local _, verdict = exports.srp_security:AssertString(rawVerdict or '', 0, 280)
    if verdict == '' then verdict = nil end

    local affected = MySQL.update.await(
        'UPDATE `srp_court_dockets` SET `status` = ?, `hearing_at` = COALESCE(?, `hearing_at`), `verdict` = COALESCE(?, `verdict`), `judge_name` = ? WHERE `id` = ?',
        { rawStatus, hearing, verdict, info.name, id }
    )
    if not affected or affected ~= 1 then
        return { ok = false, message = 'Case not found.' }
    end

    exports.srp_security:LogAudit({
        severity = 'info',
        category = 'doj',
        rule = 'case_updated',
        source = source,
        citizenid = info.cid,
        details = { id = id, status = rawStatus, hearing = hearing, verdict = verdict, judge = info.name },
    })
    return { ok = true, message = ('Updated case #%d to "%s".'):format(id, rawStatus) }
end)

lib.callback.register('srp_doj:logExpungement', function(source, rawTargetCid, rawReason)
    if not exports.srp_security:CheckRateLimit(source, 'doj:action') then
        return { ok = false, message = 'Rate limited.' }
    end
    local info = getRoleInfo(source)
    if not info or not info.isJudge then
        exports.srp_security:RecordViolation(source, 'doj_unauthorized_expunge', {}, 'high')
        return { ok = false, message = 'Only a Judge (or admin) may authorize record expungements.' }
    end
    local okC, targetCid = exports.srp_security:AssertString(rawTargetCid, 3, 50)
    if not okC then return { ok = false, message = 'Enter a valid Citizen ID.' } end
    local okR, reason = exports.srp_security:AssertString(rawReason, 6, 240)
    if not okR then return { ok = false, message = 'Provide court order rationale (6–240 chars).' } end

    local caseNum = genCaseNumber()
    MySQL.insert.await(
        'INSERT INTO `srp_court_dockets` (`case_number`, `case_type`, `status`, `title`, `filer_cid`, `filer_name`, `filer_role`, `defendant_name`, `defendant_cid`, `summary`, `judge_name`, `verdict`) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
        { caseNum, 'expungement', 'resolved', 'Expungement Order — ' .. targetCid, info.cid, info.name, info.job, targetCid, targetCid, reason, info.name, 'APPROVED — Record Sealed' }
    )
    exports.srp_security:LogAudit({
        severity = 'high',
        category = 'doj',
        rule = 'record_expungement_approved',
        source = source,
        citizenid = info.cid,
        details = { targetCid = targetCid, caseNumber = caseNum, judge = info.name, reason = reason },
    })
    return { ok = true, caseNumber = caseNum, message = ('Expungement order %s logged & audited for %s.'):format(caseNum, targetCid) }
end)

MySQL.ready(function()
    local ok, err = pcall(function()
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_court_dockets` (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                `case_number` VARCHAR(24) NOT NULL,
                `case_type` VARCHAR(24) NOT NULL DEFAULT 'criminal',
                `status` ENUM('filed', 'scheduled', 'resolved', 'dismissed') NOT NULL DEFAULT 'filed',
                `title` VARCHAR(80) NOT NULL,
                `filer_cid` VARCHAR(50) NOT NULL,
                `filer_name` VARCHAR(80) NOT NULL,
                `filer_role` VARCHAR(24) NOT NULL,
                `defendant_name` VARCHAR(80) NOT NULL,
                `defendant_cid` VARCHAR(50) NULL DEFAULT NULL,
                `hearing_at` VARCHAR(64) NULL DEFAULT NULL,
                `summary` VARCHAR(400) NOT NULL,
                `judge_name` VARCHAR(80) NULL DEFAULT NULL,
                `verdict` VARCHAR(300) NULL DEFAULT NULL,
                PRIMARY KEY (`id`),
                UNIQUE KEY `uq_srp_docket_case` (`case_number`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_docket_status` ON `srp_court_dockets` (`status`, `created_at`)')
    end)
    if ok then
        print(('[srp_doj] Ready (DOJ court docket active — /%s).'):format(SRPDojConfig.command))
    else
        print('[srp_doj] WARNING: Schema check failed: ' .. tostring(err))
    end
end)
