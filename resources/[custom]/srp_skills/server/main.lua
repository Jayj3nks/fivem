-- Server-authoritative skill XP tracking and bonus multiplier exports.

local validSkills = {}
for i = 1, #SRPSkillsConfig.skills do
    validSkills[SRPSkillsConfig.skills[i].id] = SRPSkillsConfig.skills[i]
end

local function computeLevel(xp)
    local thresholds = SRPSkillsConfig.levelThresholds
    local maxLvl = math.min(SRPSkillsConfig.maxLevel or 10, #thresholds)
    local lvl = 1
    for i = 1, maxLvl do
        if xp >= thresholds[i] then
            lvl = i
        else
            break
        end
    end
    return lvl
end

local function getCitizenId(src)
    local p = exports.qbx_core:GetPlayer(src)
    return p and p.PlayerData and p.PlayerData.citizenid or nil
end

local function getSkillByCid(citizenid, skillId)
    if not citizenid or not validSkills[skillId] then
        return { skill = skillId, xp = 0, level = 1, bonus = 1.0 }
    end
    local row = MySQL.single.await(
        'SELECT `xp`, `level` FROM `srp_player_skills` WHERE `citizenid` = ? AND `skill` = ?',
        { citizenid, skillId }
    )
    local xp = row and tonumber(row.xp) or 0
    local level = computeLevel(xp)
    local bonus = 1.0 + ((level - 1) * (SRPSkillsConfig.bonusPerLevel or 0.025))
    return {
        skill = skillId,
        xp = xp,
        level = level,
        maxLevel = SRPSkillsConfig.maxLevel or 10,
        nextThreshold = SRPSkillsConfig.levelThresholds[level + 1],
        currentThreshold = SRPSkillsConfig.levelThresholds[level] or 0,
        bonus = bonus,
    }
end

local function addXp(src, skillId, baseAmount)
    if not validSkills[skillId] then return nil end
    local okAmt, amt = exports.srp_security:AssertPositiveInt(math.floor(tonumber(baseAmount) or 0), SRPSkillsConfig.maxXpGrantPerCall or 250)
    if not okAmt then return nil end
    local cid = getCitizenId(src)
    if not cid then return nil end

    local mult = exports.srp_config:Get('economy.skillXpMultiplier', 1.0)
    if type(mult) ~= 'number' or mult ~= mult or mult <= 0 then mult = 1.0 end
    local grant = math.max(1, math.floor((amt * mult) + 0.5))

    local before = getSkillByCid(cid, skillId)
    local newXp = before.xp + grant
    local newLvl = computeLevel(newXp)

    MySQL.query.await(
        'INSERT INTO `srp_player_skills` (`citizenid`, `skill`, `xp`, `level`) VALUES (?, ?, ?, ?) ON DUPLICATE KEY UPDATE `xp` = VALUES(`xp`), `level` = VALUES(`level`)',
        { cid, skillId, newXp, newLvl }
    )

    if newLvl > before.level then
        TriggerClientEvent('ox_lib:notify', src, {
            title = ('%s Level Up!'):format(validSkills[skillId].label),
            description = ('Reached Level %d (+%.1f%% payout bonus)'):format(
                newLvl,
                (newLvl - 1) * (SRPSkillsConfig.bonusPerLevel or 0.025) * 100
            ),
            type = 'success',
            duration = 6000,
        })
    end

    return {
        skill = skillId,
        gained = grant,
        xp = newXp,
        level = newLvl,
        leveledUp = newLvl > before.level,
        bonus = 1.0 + ((newLvl - 1) * (SRPSkillsConfig.bonusPerLevel or 0.025)),
    }
end

local function getAllSkills(src)
    local cid = getCitizenId(src)
    if not cid then return {} end
    local rows = MySQL.query.await(
        'SELECT `skill`, `xp` FROM `srp_player_skills` WHERE `citizenid` = ?',
        { cid }
    ) or {}
    local bySkill = {}
    for i = 1, #rows do
        bySkill[rows[i].skill] = tonumber(rows[i].xp) or 0
    end
    local out = {}
    for i = 1, #SRPSkillsConfig.skills do
        local def = SRPSkillsConfig.skills[i]
        local xp = bySkill[def.id] or 0
        local lvl = computeLevel(xp)
        local curT = SRPSkillsConfig.levelThresholds[lvl] or 0
        local nextT = SRPSkillsConfig.levelThresholds[lvl + 1]
        local pct = 100
        if nextT and nextT > curT then
            pct = math.max(0, math.min(100, math.floor(((xp - curT) / (nextT - curT)) * 100)))
        end
        out[#out + 1] = {
            id = def.id,
            label = def.label,
            icon = def.icon,
            desc = def.desc,
            xp = xp,
            level = lvl,
            maxLevel = SRPSkillsConfig.maxLevel or 10,
            nextThreshold = nextT,
            progressPct = pct,
            bonusPct = (lvl - 1) * (SRPSkillsConfig.bonusPerLevel or 0.025) * 100,
        }
    end
    return out
end

lib.callback.register('srp_skills:getAll', function(source)
    if not exports.srp_security:CheckRateLimit(source, 'skills:get') then
        return nil
    end
    return getAllSkills(source)
end)

MySQL.ready(function()
    local ok, err = pcall(function()
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_player_skills` (
                `citizenid` VARCHAR(50) NOT NULL,
                `skill` VARCHAR(32) NOT NULL,
                `xp` INT UNSIGNED NOT NULL DEFAULT 0,
                `level` TINYINT UNSIGNED NOT NULL DEFAULT 1,
                `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (`citizenid`, `skill`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
    end)
    if ok then
        print(('[srp_skills] Ready (%d skills, maxLevel=%d).'):format(#SRPSkillsConfig.skills, SRPSkillsConfig.maxLevel))
    else
        print('[srp_skills] WARNING: Schema check failed: ' .. tostring(err))
    end
end)

exports('AddXP', addXp)
exports('GetSkill', function(src, skillId)
    return getSkillByCid(getCitizenId(src), skillId)
end)
exports('GetBonusMultiplier', function(src, skillId)
    return getSkillByCid(getCitizenId(src), skillId).bonus
end)
exports('GetAllSkills', getAllSkills)
