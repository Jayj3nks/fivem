-- Server-authoritative consent-based family / household registry.

local pendingInvites = {} -- [targetSrc] = { familyId, familyName, fromName, relation, expiresAt }

local validRelations = {}
for i = 1, #SRPFamiliesConfig.relations do
    validRelations[SRPFamiliesConfig.relations[i].value] = true
end

local function getCharInfo(src)
    local p = exports.qbx_core:GetPlayer(src)
    if not p or not p.PlayerData or not p.PlayerData.citizenid then return nil end
    local ci = p.PlayerData.charinfo
    local name = (type(ci) == 'table' and (ci.firstname or ci.lastname))
        and exports.srp_security:SanitizeText(('%s %s'):format(tostring(ci.firstname or ''), tostring(ci.lastname or '')), 64)
        or ('Citizen #' .. src)
    return p, p.PlayerData.citizenid, name
end

local function loadFamilyState(src, cid)
    local membership = MySQL.single.await(
        'SELECT `family_id`, `relation_tag`, `is_owner` FROM `srp_family_members` WHERE `citizenid` = ?',
        { cid }
    )
    if not membership then
        local inv = pendingInvites[src]
        local validInv = nil
        if inv and inv.expiresAt > GetGameTimer() then
            validInv = { familyId = inv.familyId, familyName = inv.familyName, fromName = inv.fromName, relation = inv.relation }
        end
        return { inFamily = false, pendingInvite = validInv, registryFee = SRPFamiliesConfig.registryFee or 500 }
    end

    local fam = MySQL.single.await(
        'SELECT `id`, `name`, `motto`, `notice`, `owner_cid` FROM `srp_families` WHERE `id` = ?',
        { membership.family_id }
    )
    if not fam then
        MySQL.update.await('DELETE FROM `srp_family_members` WHERE `citizenid` = ?', { cid })
        return { inFamily = false, registryFee = SRPFamiliesConfig.registryFee or 500 }
    end

    local members = MySQL.query.await(
        'SELECT `citizenid`, `member_name`, `relation_tag`, `is_owner` FROM `srp_family_members` WHERE `family_id` = ? ORDER BY `is_owner` DESC, `member_name` ASC',
        { fam.id }
    ) or {}

    return {
        inFamily = true,
        id = fam.id,
        name = fam.name,
        motto = fam.motto,
        notice = fam.notice,
        isOwner = (fam.owner_cid == cid),
        myCid = cid,
        maxMembers = SRPFamiliesConfig.maxMembers or 12,
        members = members,
    }
end

lib.callback.register('srp_families:getState', function(source)
    if not exports.srp_security:CheckRateLimit(source, 'families:action') then return nil end
    local _, cid = getCharInfo(source)
    if not cid then return nil end
    return loadFamilyState(source, cid)
end)

lib.callback.register('srp_families:create', function(source, rawName, rawMotto)
    if not exports.srp_security:CheckRateLimit(source, 'families:action') then
        return { ok = false, message = 'Slow down a moment.' }
    end
    local player, cid, charName = getCharInfo(source)
    if not player then return { ok = false, message = 'Character not loaded.' } end

    local existing = MySQL.single.await('SELECT `family_id` FROM `srp_family_members` WHERE `citizenid` = ?', { cid })
    if existing then return { ok = false, message = 'Leave your current family first.' } end

    local okN, name = exports.srp_security:AssertString(rawName, 2, 42)
    if not okN then return { ok = false, message = 'Family name must be 2–42 characters.' } end
    local _, motto = exports.srp_security:AssertString(rawMotto or '', 0, 110)
    if motto == '' then motto = nil end

    local dupe = MySQL.single.await('SELECT `id` FROM `srp_families` WHERE LOWER(`name`) = LOWER(?)', { name })
    if dupe then return { ok = false, message = 'That family name is already registered.' } end

    local fee = SRPFamiliesConfig.registryFee or 500
    if fee > 0 then
        local bankBal = (player.Functions and player.Functions.GetMoney and player.Functions.GetMoney('bank'))
            or (player.PlayerData and player.PlayerData.money and player.PlayerData.money.bank)
        local paid = (type(bankBal) == 'number' and bankBal >= fee and player.Functions.RemoveMoney('bank', fee, 'srp-family-registry'))
            or player.Functions.RemoveMoney('cash', fee, 'srp-family-registry')
        if not paid then return { ok = false, message = ('Need $%d to register a family household.'):format(fee) } end
    end

    local fid = MySQL.insert.await(
        'INSERT INTO `srp_families` (`name`, `motto`, `owner_cid`) VALUES (?, ?, ?)',
        { name, motto, cid }
    )
    if not fid then
        if fee > 0 then player.Functions.AddMoney('bank', fee, 'srp-family-refund') end
        return { ok = false, message = 'Could not register family (name may be taken).' }
    end

    MySQL.query.await(
        'INSERT INTO `srp_family_members` (`citizenid`, `family_id`, `member_name`, `relation_tag`, `is_owner`) VALUES (?, ?, ?, ?, 1)',
        { cid, fid, charName, 'Founder' }
    )
    if fee > 0 and GetResourceState('srp_telemetry') == 'started' then
        pcall(function() exports.srp_telemetry:LogSink('family_registry', fee, cid) end)
    end
    pendingInvites[source] = nil
    return { ok = true, id = fid, message = ('Registered the "%s" household!'):format(name) }
end)

lib.callback.register('srp_families:invite', function(source, rawTargetId, rawRelation)
    if not exports.srp_security:CheckRateLimit(source, 'families:action') then
        return { ok = false, message = 'Slow down a moment.' }
    end
    local _, cid, fromName = getCharInfo(source)
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    local fam = MySQL.single.await('SELECT `id`, `name` FROM `srp_families` WHERE `owner_cid` = ?', { cid })
    if not fam then return { ok = false, message = 'Only the household founder can send invites.' } end

    local countRow = MySQL.single.await('SELECT COUNT(*) AS cnt FROM `srp_family_members` WHERE `family_id` = ?', { fam.id })
    if (countRow and tonumber(countRow.cnt) or 0) >= (SRPFamiliesConfig.maxMembers or 12) then
        return { ok = false, message = 'Household is at max capacity.' }
    end

    local okT, target = exports.srp_security:AssertPositiveInt(tonumber(rawTargetId))
    if not okT or target == source then return { ok = false, message = 'Invalid player server ID.' } end
    local tPlayer, tCid, tName = getCharInfo(target)
    if not tPlayer then return { ok = false, message = 'Player is not online.' } end

    local already = MySQL.single.await('SELECT `family_id` FROM `srp_family_members` WHERE `citizenid` = ?', { tCid })
    if already then return { ok = false, message = 'That citizen already belongs to a household.' } end

    local rel = validRelations[rawRelation] and rawRelation or 'Member'
    pendingInvites[target] = {
        familyId = fam.id,
        familyName = fam.name,
        fromName = fromName,
        relation = rel,
        expiresAt = GetGameTimer() + (SRPFamiliesConfig.inviteExpireMs or 60000),
    }
    TriggerClientEvent('ox_lib:notify', target, {
        title = 'Family Invite',
        description = ('%s invited you to join "%s" as %s. Type /%s to accept or decline!'):format(fromName, fam.name, rel, SRPFamiliesConfig.command),
        type = 'inform',
        duration = 10000,
    })
    return { ok = true, message = ('Sent invite to %s (%s) — waiting for mutual consent.'):format(tName, rel) }
end)

lib.callback.register('srp_families:respondInvite', function(source, accept)
    local inv = pendingInvites[source]
    pendingInvites[source] = nil
    if not inv or inv.expiresAt < GetGameTimer() then
        return { ok = false, message = 'Invite expired or not found.' }
    end
    if accept ~= true then
        return { ok = true, message = 'Declined family invite.' }
    end
    local _, cid, charName = getCharInfo(source)
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    local already = MySQL.single.await('SELECT `family_id` FROM `srp_family_members` WHERE `citizenid` = ?', { cid })
    if already then return { ok = false, message = 'You already belong to a household.' } end

    local fam = MySQL.single.await('SELECT `id`, `name` FROM `srp_families` WHERE `id` = ?', { inv.familyId })
    if not fam then return { ok = false, message = 'That family was disbanded.' } end

    local countRow = MySQL.single.await('SELECT COUNT(*) AS cnt FROM `srp_family_members` WHERE `family_id` = ?', { fam.id })
    if (countRow and tonumber(countRow.cnt) or 0) >= (SRPFamiliesConfig.maxMembers or 12) then
        return { ok = false, message = 'Household is full.' }
    end

    MySQL.query.await(
        'INSERT INTO `srp_family_members` (`citizenid`, `family_id`, `member_name`, `relation_tag`, `is_owner`) VALUES (?, ?, ?, ?, 0)',
        { cid, fam.id, charName, inv.relation }
    )
    return { ok = true, message = ('Joined "%s" as %s!'):format(fam.name, inv.relation) }
end)

lib.callback.register('srp_families:setNotice', function(source, rawNotice)
    if not exports.srp_security:CheckRateLimit(source, 'families:action') then
        return { ok = false, message = 'Slow down.' }
    end
    local _, cid = getCharInfo(source)
    if not cid then return { ok = false, message = 'Character not loaded.' } end
    local mem = MySQL.single.await('SELECT `family_id` FROM `srp_family_members` WHERE `citizenid` = ?', { cid })
    if not mem then return { ok = false, message = 'Not in a family.' } end

    local okN, notice = exports.srp_security:AssertString(rawNotice, 1, 240)
    if not okN then return { ok = false, message = 'Notice must be 1–240 characters.' } end

    MySQL.update.await('UPDATE `srp_families` SET `notice` = ? WHERE `id` = ?', { notice, mem.family_id })
    return { ok = true, message = 'Updated family noticeboard!' }
end)

lib.callback.register('srp_families:setRelation', function(source, rawTargetCid, rawRelation)
    local _, cid = getCharInfo(source)
    if not cid then return { ok = false } end
    local fam = MySQL.single.await('SELECT `id` FROM `srp_families` WHERE `owner_cid` = ?', { cid })
    if not fam then return { ok = false, message = 'Only the founder can update relationship tags.' } end
    if not validRelations[rawRelation] then return { ok = false, message = 'Invalid relation tag.' } end
    local okC, tCid = exports.srp_security:AssertString(rawTargetCid, 2, 50)
    if not okC or tCid == cid then return { ok = false, message = 'Invalid member.' } end

    local aff = MySQL.update.await(
        'UPDATE `srp_family_members` SET `relation_tag` = ? WHERE `family_id` = ? AND `citizenid` = ?',
        { rawRelation, fam.id, tCid }
    )
    return (aff == 1) and { ok = true, message = 'Updated relationship tag.' } or { ok = false, message = 'Member not found.' }
end)

lib.callback.register('srp_families:removeMember', function(source, rawTargetCid)
    local _, cid = getCharInfo(source)
    if not cid then return { ok = false } end
    local fam = MySQL.single.await('SELECT `id` FROM `srp_families` WHERE `owner_cid` = ?', { cid })
    if not fam then return { ok = false, message = 'Only the founder can remove members.' } end
    local okC, tCid = exports.srp_security:AssertString(rawTargetCid, 2, 50)
    if not okC or tCid == cid then return { ok = false, message = 'Use Disband to close the family.' } end

    local aff = MySQL.update.await(
        'DELETE FROM `srp_family_members` WHERE `family_id` = ? AND `citizenid` = ?',
        { fam.id, tCid }
    )
    return (aff == 1) and { ok = true, message = 'Member removed cleanly.' } or { ok = false, message = 'Member not found.' }
end)

lib.callback.register('srp_families:leaveOrDisband', function(source)
    local _, cid = getCharInfo(source)
    if not cid then return { ok = false } end
    local mem = MySQL.single.await('SELECT `family_id`, `is_owner` FROM `srp_family_members` WHERE `citizenid` = ?', { cid })
    if not mem then return { ok = false, message = 'You are not in a family.' } end

    if mem.is_owner == 1 or mem.is_owner == true then
        MySQL.update.await('DELETE FROM `srp_family_members` WHERE `family_id` = ?', { mem.family_id })
        MySQL.update.await('DELETE FROM `srp_families` WHERE `id` = ?', { mem.family_id })
        return { ok = true, message = 'Family household disbanded cleanly.' }
    else
        MySQL.update.await('DELETE FROM `srp_family_members` WHERE `citizenid` = ?', { cid })
        return { ok = true, message = 'Left the family household.' }
    end
end)

AddEventHandler('QBCore:Server:OnPlayerUnload', function(src)
    local s = tonumber(src)
    if s then pendingInvites[s] = nil end
end)

AddEventHandler('playerDropped', function()
    pendingInvites[source] = nil
end)

MySQL.ready(function()
    local ok, err = pcall(function()
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_families` (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                `name` VARCHAR(48) NOT NULL,
                `motto` VARCHAR(120) NULL DEFAULT NULL,
                `notice` VARCHAR(260) NULL DEFAULT NULL,
                `owner_cid` VARCHAR(50) NOT NULL,
                PRIMARY KEY (`id`),
                UNIQUE KEY `uq_srp_family_name` (`name`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_family_members` (
                `citizenid` VARCHAR(50) NOT NULL,
                `family_id` BIGINT UNSIGNED NOT NULL,
                `member_name` VARCHAR(80) NOT NULL,
                `relation_tag` VARCHAR(24) NOT NULL DEFAULT 'Member',
                `is_owner` TINYINT(1) NOT NULL DEFAULT 0,
                `joined_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (`citizenid`),
                KEY `idx_srp_fam_members_fid` (`family_id`),
                CONSTRAINT `fk_srp_fam_members_family` FOREIGN KEY (`family_id`) REFERENCES `srp_families` (`id`) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
    end)
    if ok then
        print(('[srp_families] Ready (consent-based household registry — /%s).'):format(SRPFamiliesConfig.command))
    else
        print('[srp_families] WARNING: Schema check failed: ' .. tostring(err))
    end
end)
