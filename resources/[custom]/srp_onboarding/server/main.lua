-- Server-authoritative onboarding state, verification, and atomic reward payout.

local stepById = {}
local requiredStepIds = {}

for i = 1, #SRPOnboardingConfig.steps do
    local s = SRPOnboardingConfig.steps[i]
    stepById[s.id] = s
    if s.required ~= false then
        requiredStepIds[#requiredStepIds + 1] = s.id
    end
end

local function isEnabled()
    return exports.srp_config:GetFeatureFlag('onboardingEnabled') == true
end

local function getCompletionReward()
    local amount = exports.srp_config:Get('onboarding.completionRewardBank', 0)
    if type(amount) ~= 'number' or amount ~= amount or amount < 0 then
        return 0
    end
    return math.floor(amount)
end

local function decodeSteps(raw)
    if type(raw) == 'table' then
        return raw
    end
    if type(raw) ~= 'string' or raw == '' then
        return {}
    end
    local ok, parsed = pcall(json.decode, raw)
    if ok and type(parsed) == 'table' then
        return parsed
    end
    return {}
end

local function allRequiredDone(completed)
    for i = 1, #requiredStepIds do
        if completed[requiredStepIds[i]] ~= true then
            return false
        end
    end
    return true
end

local function getPlayerCitizenId(src)
    local player = exports.qbx_core:GetPlayer(src)
    if not player or not player.PlayerData or not player.PlayerData.citizenid then
        return nil, nil
    end
    return player.PlayerData.citizenid, player
end

local function ensureRow(citizenid)
    local row = MySQL.single.await(
        'SELECT `citizenid`, `completed_steps`, `skipped`, `reward_claimed`, `reward_amount`, `completed_at` FROM `srp_onboarding_progress` WHERE `citizenid` = ?',
        { citizenid }
    )
    if row then
        return row
    end
    MySQL.query.await(
        'INSERT IGNORE INTO `srp_onboarding_progress` (`citizenid`, `completed_steps`, `skipped`, `reward_claimed`) VALUES (?, ?, 0, 0)',
        { citizenid, '{}' }
    )
    return MySQL.single.await(
        'SELECT `citizenid`, `completed_steps`, `skipped`, `reward_claimed`, `reward_amount`, `completed_at` FROM `srp_onboarding_progress` WHERE `citizenid` = ?',
        { citizenid }
    )
end

local function formatState(row)
    local completed = decodeSteps(row and row.completed_steps)
    local doneCount = 0
    for i = 1, #requiredStepIds do
        if completed[requiredStepIds[i]] == true then
            doneCount = doneCount + 1
        end
    end
    return {
        enabled = isEnabled(),
        completedSteps = completed,
        doneCount = doneCount,
        totalRequired = #requiredStepIds,
        allComplete = doneCount == #requiredStepIds,
        skipped = row and (row.skipped == 1 or row.skipped == true) or false,
        rewardClaimed = row and (row.reward_claimed == 1 or row.reward_claimed == true) or false,
        rewardAmount = getCompletionReward(),
        showOnFirstSpawn = exports.srp_config:Get('onboarding.showOnFirstSpawn', true) == true,
        allowSkip = exports.srp_config:Get('onboarding.allowSkip', true) == true,
        profileName = exports.srp_config:GetActiveProfileName(),
    }
end

local function isNearAnyLocation(src, locations)
    if type(locations) ~= 'table' or #locations == 0 then
        return false
    end
    for i = 1, #locations do
        local loc = locations[i]
        local ok = exports.srp_security:AssertNearCoords(src, loc.coords, loc.radius or 25.0)
        if ok then
            return true
        end
    end
    return false
end

local function hasAnyItem(src, items)
    if type(items) ~= 'table' or #items == 0 then
        return false
    end
    if GetResourceState('ox_inventory') ~= 'started' then
        return false
    end
    for i = 1, #items do
        local ok, count = pcall(function()
            return exports.ox_inventory:Search(src, 'count', items[i])
        end)
        if ok and type(count) == 'number' and count > 0 then
            return true
        end
    end
    return false
end

local function verifyStep(src, player, step)
    local mode = step.verifyMode
    if mode == 'acknowledge' then
        return true, nil
    end
    if mode == 'coords' then
        if isNearAnyLocation(src, step.locations) then
            return true, nil
        end
        return false, 'Move closer to the marked waypoint first.'
    end
    if mode == 'coords_or_item' then
        if hasAnyItem(src, step.items) or isNearAnyLocation(src, step.locations) then
            return true, nil
        end
        return false, 'Visit City Hall or pick up your ID card / driver\'s license first.'
    end
    if mode == 'coords_or_job' then
        local currentJob = player.PlayerData.job and player.PlayerData.job.name
        if type(step.jobs) == 'table' and currentJob then
            for i = 1, #step.jobs do
                if step.jobs[i] == currentJob then
                    return true, nil
                end
            end
        end
        if isNearAnyLocation(src, step.locations) then
            return true, nil
        end
        return false, 'Visit one of the starter job depots (Trucking, Garbage, or Taxi) first.'
    end
    return false, 'Unknown verification mode.'
end

-- Callback: fetch current player onboarding state
lib.callback.register('srp_onboarding:getState', function(source)
    if not isEnabled() then
        return { enabled = false }
    end
    local allowed = exports.srp_security:CheckRateLimit(source, 'onboarding:get_state')
    if not allowed then
        return nil
    end
    local citizenid = getPlayerCitizenId(source)
    if not citizenid then
        return nil
    end
    local row = ensureRow(citizenid)
    return formatState(row)
end)

-- Callback: verify & mark a single allowlisted step complete
lib.callback.register('srp_onboarding:completeStep', function(source, stepId)
    if not isEnabled() then
        return { ok = false, message = 'Onboarding is currently disabled.' }
    end
    local allowed, retryMs = exports.srp_security:CheckRateLimit(source, 'onboarding:complete_step')
    if not allowed then
        return { ok = false, message = ('Please wait %ds and try again.'):format(math.ceil(retryMs / 1000)) }
    end

    local validStr, cleanId = exports.srp_security:AssertString(stepId, 1, 48)
    local step = validStr and stepById[cleanId] or nil
    if not step then
        exports.srp_security:RecordViolation(source, 'onboarding_invalid_step_id', { stepId = tostring(stepId) }, 'warn')
        return { ok = false, message = 'Invalid onboarding step.' }
    end

    local citizenid, player = getPlayerCitizenId(source)
    if not citizenid or not player then
        return { ok = false, message = 'Character not loaded.' }
    end

    local row = ensureRow(citizenid)
    local completed = decodeSteps(row and row.completed_steps)
    if completed[cleanId] == true then
        return { ok = true, alreadyDone = true, state = formatState(row) }
    end

    local verified, reason = verifyStep(source, player, step)
    if not verified then
        return { ok = false, message = reason, state = formatState(row) }
    end

    completed[cleanId] = true
    local nowAllDone = allRequiredDone(completed)
    local encoded = json.encode(completed)

    if nowAllDone then
        MySQL.update.await(
            'UPDATE `srp_onboarding_progress` SET `completed_steps` = ?, `completed_at` = COALESCE(`completed_at`, UTC_TIMESTAMP()) WHERE `citizenid` = ?',
            { encoded, citizenid }
        )
    else
        MySQL.update.await(
            'UPDATE `srp_onboarding_progress` SET `completed_steps` = ? WHERE `citizenid` = ?',
            { encoded, citizenid }
        )
    end

    local updated = ensureRow(citizenid)
    return { ok = true, state = formatState(updated) }
end)

-- Callback: atomically claim one-time completion bonus (double-claim impossible)
lib.callback.register('srp_onboarding:claimReward', function(source)
    if not isEnabled() then
        return { ok = false, message = 'Onboarding is currently disabled.' }
    end
    local allowed, retryMs = exports.srp_security:CheckRateLimit(source, 'onboarding:claim_reward')
    if not allowed then
        exports.srp_security:RecordViolation(source, 'onboarding_reward_rate_limit', { retryMs = retryMs }, 'warn')
        return { ok = false, message = 'Too many attempts. Please wait a moment.' }
    end

    local citizenid, player = getPlayerCitizenId(source)
    if not citizenid or not player then
        return { ok = false, message = 'Character not loaded.' }
    end

    local row = ensureRow(citizenid)
    if row.skipped == 1 or row.skipped == true then
        return { ok = false, message = 'Onboarding was skipped; reward is unavailable.', state = formatState(row) }
    end
    if row.reward_claimed == 1 or row.reward_claimed == true then
        return { ok = false, message = 'Starter bonus already claimed.', state = formatState(row) }
    end

    local completed = decodeSteps(row.completed_steps)
    if not allRequiredDone(completed) then
        exports.srp_security:RecordViolation(source, 'onboarding_premature_reward_claim', { citizenid = citizenid }, 'high')
        return { ok = false, message = 'Complete all checklist steps first.', state = formatState(row) }
    end

    local reward = getCompletionReward()
    local affected = MySQL.update.await(
        'UPDATE `srp_onboarding_progress` SET `reward_claimed` = 1, `reward_amount` = ?, `completed_at` = COALESCE(`completed_at`, UTC_TIMESTAMP()) WHERE `citizenid` = ? AND `reward_claimed` = 0 AND `skipped` = 0',
        { reward, citizenid }
    )
    if not affected or affected ~= 1 then
        return { ok = false, message = 'Starter bonus already claimed.', state = formatState(ensureRow(citizenid)) }
    end

    if reward > 0 then
        local ok, added = pcall(function()
            return player.Functions.AddMoney('bank', reward, 'srp-onboarding-complete')
        end)
        if not ok or added == false then
            -- Roll back claim flag so player is not cheated on transient error
            MySQL.update.await(
                'UPDATE `srp_onboarding_progress` SET `reward_claimed` = 0, `reward_amount` = 0 WHERE `citizenid` = ?',
                { citizenid }
            )
            exports.srp_security:LogAudit({
                severity = 'high',
                category = 'onboarding',
                rule = 'reward_payout_failed',
                source = source,
                citizenid = citizenid,
                details = { reward = reward, error = tostring(added) },
            })
            return { ok = false, message = 'Could not deposit reward right now. Please try again.' }
        end
    end

    exports.srp_security:LogAudit({
        severity = 'info',
        category = 'onboarding',
        rule = 'reward_claimed',
        source = source,
        citizenid = citizenid,
        details = {
            rewardBank = reward,
            profile = exports.srp_config:GetActiveProfileName(),
        },
    })

    return {
        ok = true,
        reward = reward,
        message = reward > 0 and ('Deposited $%d starter bonus into your bank account!'):format(reward) or 'Onboarding complete!',
        state = formatState(ensureRow(citizenid)),
    }
end)

-- Callback: skip onboarding anytime (player can still view /guide waypoints & /keys)
lib.callback.register('srp_onboarding:skip', function(source)
    if not isEnabled() then
        return { ok = false }
    end
    local allowed = exports.srp_security:CheckRateLimit(source, 'onboarding:skip')
    if not allowed then
        return { ok = false }
    end
    if exports.srp_config:Get('onboarding.allowSkip', true) ~= true then
        return { ok = false, message = 'Skipping is disabled by server config.' }
    end
    local citizenid = getPlayerCitizenId(source)
    if not citizenid then
        return { ok = false }
    end
    ensureRow(citizenid)
    MySQL.update.await(
        'UPDATE `srp_onboarding_progress` SET `skipped` = 1 WHERE `citizenid` = ? AND `reward_claimed` = 0',
        { citizenid }
    )
    return { ok = true, state = formatState(ensureRow(citizenid)) }
end)

-- Non-destructive schema verification once oxmysql is ready
MySQL.ready(function()
    if not SRPOnboardingConfig.autoEnsureSchema then
        return
    end
    local ok, err = pcall(function()
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_onboarding_progress` (
                `citizenid` VARCHAR(50) NOT NULL,
                `completed_steps` LONGTEXT NOT NULL DEFAULT '{}' CHECK (JSON_VALID(`completed_steps`)),
                `skipped` TINYINT(1) NOT NULL DEFAULT 0,
                `reward_claimed` TINYINT(1) NOT NULL DEFAULT 0,
                `reward_amount` INT UNSIGNED NOT NULL DEFAULT 0,
                `started_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                `completed_at` TIMESTAMP NULL DEFAULT NULL,
                `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (`citizenid`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_onboarding_completed` ON `srp_onboarding_progress` (`completed_at`)')
    end)
    if ok then
        print(('[srp_onboarding] Ready (enabled=%s, rewardBank=$%d, steps=%d)'):format(
            tostring(isEnabled()),
            getCompletionReward(),
            #SRPOnboardingConfig.steps
        ))
    else
        print('[srp_onboarding] WARNING: Failed to verify schema: ' .. tostring(err))
    end
end)
