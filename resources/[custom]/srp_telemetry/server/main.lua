-- Lightweight async MariaDB logger for economy faucets/sinks & session duration.

local dbReady = false
local activeSessions = {} -- [source] = { id = rowId, startedMs = GetGameTimer(), citizenid = cid }

local function isEnabled()
    return dbReady and exports.srp_config:GetFeatureFlag('telemetryEnabled') == true
end

local function logEconomy(direction, sourceKey, amount, citizenid, isCoop)
    if not isEnabled() then return false end
    if direction ~= 'faucet' and direction ~= 'sink' then return false end
    local num = tonumber(amount)
    if not num or num ~= num or num <= 0 then return false end
    local cleanAmt = math.floor(math.min(num, 2000000000))
    local cleanKey = tostring(sourceKey or 'unknown'):sub(1, 64)
    local cleanCid = citizenid and tostring(citizenid):sub(1, 50) or nil
    local profile = tostring(exports.srp_config:GetActiveProfileName() or 'balanced_community'):sub(1, 32)
    local online = type(GetNumPlayerIndices) == 'function' and GetNumPlayerIndices() or 0

    MySQL.insert(
        'INSERT INTO `srp_telemetry_economy` (`citizenid`, `direction`, `source_key`, `amount`, `is_coop`, `profile`, `online_count`) VALUES (?, ?, ?, ?, ?, ?, ?)',
        { cleanCid, direction, cleanKey, cleanAmt, isCoop == true and 1 or 0, profile, online }
    )
    return true
end

local function startSession(src, citizenid)
    if not isEnabled() or not citizenid then return end
    local s = tonumber(src)
    if not s or s <= 0 then return end
    s = math.floor(s)
    activeSessions[s] = {
        citizenid = tostring(citizenid):sub(1, 50),
        startedMs = GetGameTimer(),
        rowId = nil,
    }
    MySQL.insert(
        'INSERT INTO `srp_telemetry_sessions` (`citizenid`) VALUES (?)',
        { activeSessions[s].citizenid },
        function(insertId)
            if activeSessions[s] and insertId then
                activeSessions[s].rowId = insertId
            end
        end
    )
end

local function endSession(src)
    local s = tonumber(src)
    if not s then return end
    s = math.floor(s)
    local sess = activeSessions[s]
    activeSessions[s] = nil
    if not sess or not dbReady or not sess.rowId then return end
    local durSec = math.max(0, math.floor((GetGameTimer() - sess.startedMs) / 1000))
    MySQL.update(
        'UPDATE `srp_telemetry_sessions` SET `left_at` = CURRENT_TIMESTAMP, `duration_sec` = ? WHERE `id` = ?',
        { durSec, sess.rowId }
    )
end

AddEventHandler('QBCore:Server:PlayerLoaded', function(player)
    if type(player) == 'table' and type(player.PlayerData) == 'table' then
        startSession(player.PlayerData.source, player.PlayerData.citizenid)
    end
end)

AddEventHandler('QBCore:Server:OnPlayerUnload', function(src)
    endSession(src)
end)

AddEventHandler('playerDropped', function()
    endSession(source)
end)

RegisterCommand('srp_telemetry_summary', function(source)
    if source ~= 0 and not IsPlayerAceAllowed(source, 'admin') then
        return
    end
    if not dbReady then
        print('[srp_telemetry] DB not ready.')
        return
    end
    local econ = MySQL.query.await([[
        SELECT `source_key`, `direction`, `is_coop`, COUNT(*) AS tx_count, SUM(`amount`) AS total_amount
        FROM `srp_telemetry_economy`
        WHERE `created_at` >= NOW() - INTERVAL 24 HOUR
        GROUP BY `source_key`, `direction`, `is_coop`
        ORDER BY total_amount DESC
    ]]) or {}
    local sess = MySQL.single.await([[
        SELECT COUNT(*) AS sessions, COUNT(DISTINCT `citizenid`) AS unique_chars, COALESCE(ROUND(AVG(`duration_sec`)/60, 1), 0) AS avg_minutes
        FROM `srp_telemetry_sessions`
        WHERE `joined_at` >= NOW() - INTERVAL 24 HOUR
    ]]) or {}
    print('[srp_telemetry] 24h summary: ' .. json.encode({ sessions = sess, economy = econ }))
end, true)

MySQL.ready(function()
    local ok, err = pcall(function()
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_telemetry_economy` (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                `citizenid` VARCHAR(50) NULL,
                `direction` ENUM('faucet', 'sink') NOT NULL,
                `source_key` VARCHAR(64) NOT NULL,
                `amount` INT UNSIGNED NOT NULL,
                `is_coop` TINYINT(1) NOT NULL DEFAULT 0,
                `profile` VARCHAR(32) NOT NULL DEFAULT 'balanced_community',
                `online_count` SMALLINT UNSIGNED NOT NULL DEFAULT 0,
                PRIMARY KEY (`id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_tel_econ_created` ON `srp_telemetry_economy` (`created_at`, `source_key`)')
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_telemetry_sessions` (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `citizenid` VARCHAR(50) NOT NULL,
                `joined_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                `left_at` TIMESTAMP NULL DEFAULT NULL,
                `duration_sec` INT UNSIGNED NULL DEFAULT NULL,
                PRIMARY KEY (`id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_tel_sess_cid` ON `srp_telemetry_sessions` (`citizenid`, `joined_at`)')
    end)
    if ok then
        dbReady = true
        print('[srp_telemetry] Ready (24h faucet/sink & retention logging active; cmd: srp_telemetry_summary).')
    else
        print('[srp_telemetry] WARNING: Schema check failed: ' .. tostring(err))
    end
end)

exports('LogEconomy', logEconomy)
exports('LogFaucet', function(sourceKey, amount, citizenid, isCoop)
    return logEconomy('faucet', sourceKey, amount, citizenid, isCoop)
end)
exports('LogSink', function(sourceKey, amount, citizenid)
    return logEconomy('sink', sourceKey, amount, citizenid, false)
end)
