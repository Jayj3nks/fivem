-- SPDX-License-Identifier: GPL-3.0-or-later
-- Server-authoritative player-owned supply chain, persisted single treasury ownership,
-- intent-checkpointed WAL transaction journal, crash-safe recovery, offline refund queue,
-- and freight exchange (Workstreams B & D — Phase 3 hardened).
-- Zero RegisterNetEvent calls; all mutations execute through validated lib.callback endpoints.
--
-- PERSISTENT TREASURY INVARIANT (Single Authoritative Spendable Balance):
--   Each row in srp_commerce_businesses persists treasury_mode ('internal' | 'society').
--   Runtime banking availability NEVER changes a business's authoritative treasury.
--   If a business is persisted as 'society' and Renewed-Banking is stopped or the job
--   account is missing, affected financial operations FAIL CLOSED (paused) rather than
--   silently falling back to srp_commerce_businesses.balance.
--   Switching treasury_mode requires an explicit, admin-authorized, audited migration
--   via srp_commerce:migrateTreasury / exports.srp_commerce:MigrateBusinessTreasury.
--   srp_commerce_ledger is strictly a non-spendable accounting audit mirror.
--
-- CRASH-RECOVERY INVARIANT (Intent-Before-External-Call):
--   Related database-only mutations execute inside MySQL.transaction.await (InnoDB).
--   External framework API calls (qbx_core AddMoney/RemoveMoney, ox_inventory AddItem/RemoveItem,
--   Renewed-Banking addAccountMoney/removeAccountMoney) cannot join MariaDB transactions.
--   Before every external call, the WAL transitions conditionally into an *_ing intent state.
--   If a crash or thrown exception occurs inside an ambiguous intent state where the external
--   outcome cannot be established, recovery escalates the row to 'needs_review' instead of
--   blindly repeating a potentially completed payment or inventory mutation.

local inFlightLocks = {}
local activeTxCount = 0
local activeBizTx = {}
local migratingBiz = {}
local lastFallbackUnix = 0
local lastShiftUnix = {}
local txSeq = 0
local recoveryRunning = false
local commerceReady = false

local TERMINAL_STATES = {
    committed = true,
    compensated = true,
    refund_queued = true,
    resolved_manual = true,
}

local AMBIGUOUS_INFLIGHT_STATES = {
    debiting_customer = true,
    granting_item = true,
    crediting_treasury = true,
    debiting_treasury = true,
    refunding_treasury = true,
    refunding_customer = true,
    clawing_back_item = true,
    crediting_employee = true,
    crediting_driver = true,
    removing_items = true,
    crediting_supplier = true,
    migrating_debit = true,
    migrating_credit = true,
    recovering = true,
}

local RECOVERABLE_STATES = {
    -- Unambiguous checkpoints (no external side effect in flight at checkpoint write)
    'pending',
    'stock_reserved',
    'items_removed',
    'customer_debited',
    'item_granted',
    'treasury_debited',
    'stock_delivered',
    'contract_completed', -- legacy Phase 2 rows on upgraded DBs
    -- Ambiguous external-call intent checkpoints (always escalated to needs_review)
    'debiting_customer',
    'granting_item',
    'crediting_treasury',
    'debiting_treasury',
    'refunding_treasury',
    'refunding_customer',
    'clawing_back_item',
    'crediting_employee',
    'crediting_driver',
    'removing_items',
    'crediting_supplier',
    'migrating_debit',
    'migrating_credit',
    'recovering',
}

local RECOVERABLE_IN_CLAUSE = '(' .. string.rep('?, ', #RECOVERABLE_STATES - 1) .. '?)'

local function isEnabled()
    local ok, val = pcall(function()
        return exports.srp_config and exports.srp_config:GetFeatureFlag(SRPCommerceConfig.featureFlag or 'commerceSupplyChainEnabled')
    end)
    return ok and val == true
end

local function isValidTreasuryMode(mode)
    return mode == 'internal' or mode == 'society'
end

local function todayUtcKey()
    return tostring(os.date('!%Y-%m-%d')):gsub('^!', ''):sub(1, 10)
end

local function getBusinessTierDef(tier)
    local t = math.max(1, math.min(#SRPCommerceConfig.businessTiers, math.floor(tonumber(tier) or 1)))
    return SRPCommerceConfig.businessTiers[t] or SRPCommerceConfig.businessTiers[1]
end

local function getTaxRateDecimal()
    local ok, pct = pcall(function()
        return exports.srp_config and exports.srp_config:Get('economy.taxRatePercent', 6.0)
    end)
    local rate = (ok and type(pct) == 'number' and pct >= 0 and pct <= 50) and pct or 6.0
    return rate / 100.0
end

local function getBusinessRawItems(bizId)
    local map = {}
    for _, recipe in pairs(SRPCommerceConfig.recipes) do
        if recipe.business == bizId and type(recipe.inputs) == 'table' then
            for i = 1, #recipe.inputs do
                local item = recipe.inputs[i].item
                if SRPCommerceConfig.rawItems[item] then
                    map[item] = true
                end
            end
        end
    end
    return map
end

local function logAudit(severity, rule, src, details)
    pcall(function()
        if exports.srp_security and exports.srp_security.LogAudit ~= nil then
            exports.srp_security:LogAudit({
                severity = severity or 'warn',
                category = 'commerce',
                rule = rule or 'commerce_event',
                source = src or 0,
                details = details or {},
            })
        end
    end)
end

-- Exclusive transaction guard preventing concurrent execution and recovery/migration races.
local function withTxLock(lockKey, bizId, busyMessage, fn)
    if not commerceReady then
        return { ok = false, retryable = true, message = 'Commerce system is initializing; retry in a moment.' }
    end
    if recoveryRunning then
        return { ok = false, retryable = true, recoveryBusy = true, message = 'Commerce reconciliation is running; retry in a moment.' }
    end
    if bizId and migratingBiz[bizId] then
        return { ok = false, retryable = true, message = 'Business treasury migration is in progress; retry shortly.' }
    end
    if inFlightLocks[lockKey] then
        return { ok = false, message = busyMessage or 'Operation already in progress.' }
    end
    inFlightLocks[lockKey] = true
    activeTxCount = activeTxCount + 1
    if bizId then
        activeBizTx[bizId] = (activeBizTx[bizId] or 0) + 1
    end
    local ok, result = pcall(fn)
    inFlightLocks[lockKey] = nil
    activeTxCount = math.max(0, activeTxCount - 1)
    if bizId then
        local left = (activeBizTx[bizId] or 1) - 1
        activeBizTx[bizId] = left > 0 and left or nil
    end
    if not ok then
        print(('[srp_commerce] ERROR in tx lock %s: %s'):format(tostring(lockKey), tostring(result)))
        logAudit('critical', 'tx_handler_exception', 0, { lockKey = lockKey, err = tostring(result):sub(1, 180) })
        return { ok = false, message = 'Internal commerce error; transaction flagged for reconciliation.' }
    end
    return result
end

-- Executes related database-only queries inside a single InnoDB transaction.
-- Never wrap external FiveM framework calls inside runSqlTx.
local function runSqlTx(queries)
    if type(queries) ~= 'table' or #queries == 0 then return true end
    local okCall, committed = pcall(function()
        return MySQL.transaction.await(queries)
    end)
    return okCall and committed == true
end

local function countLoadedPlayers()
    local ok, list = pcall(function()
        return exports.qbx_core and exports.qbx_core:GetQBPlayers()
    end)
    if not ok or type(list) ~= 'table' then return 0 end
    local n = 0
    for _ in pairs(list) do n = n + 1 end
    return n
end

local function getCharName(player, src)
    local ci = player and player.PlayerData and player.PlayerData.charinfo
    if type(ci) == 'table' and (ci.firstname or ci.lastname) then
        return exports.srp_security:SanitizeText(('%s %s'):format(tostring(ci.firstname or ''), tostring(ci.lastname or '')), 64)
    end
    return ('Player #%d'):format(src or 0)
end

local function logTelemetry(kind, key, amount, cid, isCoop)
    if amount <= 0 then return end
    if GetResourceState('srp_telemetry') == 'started' then
        pcall(function()
            if kind == 'faucet' then
                exports.srp_telemetry:LogFaucet(key, amount, cid, isCoop == true)
            else
                exports.srp_telemetry:LogSink(key, amount, cid)
            end
        end)
    end
end

local function hasFreightCert(src)
    if GetResourceState('srp_civic_rep') ~= 'started' then
        return false, false
    end
    local ok, res = pcall(function()
        return exports.srp_civic_rep and exports.srp_civic_rep:HasCertification(src, 'commercial_freight')
    end)
    if not ok then
        return false, false
    end
    return res == true, true
end

local function findOnlinePlayer(srcHint, citizenid)
    if type(citizenid) ~= 'string' or citizenid == '' then return nil end
    if srcHint and srcHint > 0 then
        local bySrc = exports.qbx_core:GetPlayer(srcHint)
        if bySrc and bySrc.PlayerData and bySrc.PlayerData.citizenid == citizenid then
            return bySrc
        end
    end
    if exports.qbx_core and exports.qbx_core.GetPlayerByCitizenId ~= nil then
        local byCid = exports.qbx_core:GetPlayerByCitizenId(citizenid)
        if byCid and byCid.PlayerData and byCid.PlayerData.citizenid == citizenid then
            return byCid
        end
    end
    return nil
end

-- ============================================================================
-- Persistent Single Authoritative Treasury ('society' XOR 'internal', fail-closed)
-- ============================================================================
local function hasSocietyAccount(jobName)
    if type(jobName) ~= 'string' or jobName == '' then return false end
    if GetResourceState('Renewed-Banking') ~= 'started' then return false end
    local ok, acct = pcall(function()
        return exports['Renewed-Banking']:GetJobAccount(jobName)
    end)
    return ok and acct ~= nil and acct ~= false
end

local function getPersistedTreasury(bizId)
    local row = MySQL.single.await(
        'SELECT `treasury_mode`, `job_name`, `balance` FROM `srp_commerce_businesses` WHERE `business_id` = ?',
        { bizId }
    )
    if not row or not isValidTreasuryMode(row.treasury_mode) then
        return nil, nil, nil
    end
    return row.treasury_mode, row.job_name, math.floor(tonumber(row.balance) or 0)
end

-- Never substitutes 'internal' if a business's persisted owner is 'society'.
local function requireAvailableTreasury(bizId)
    local mode, jobName, internalBal = getPersistedTreasury(bizId)
    if not mode then
        return false, nil, nil, nil, 'Business treasury ownership record is missing; operations paused.'
    end
    if mode == 'society' and not hasSocietyAccount(jobName) then
        return false, 'society', jobName, nil, 'Business society bank account is temporarily unavailable. Financial operations are paused to prevent split balances.'
    end
    return true, mode, jobName, internalBal, nil
end

local function getAuthoritativeBalance(bizId, jobName, internalRowBalance, persistedMode)
    local mode = persistedMode
    local job = jobName
    local intBal = internalRowBalance
    if not isValidTreasuryMode(mode) then
        mode, job, intBal = getPersistedTreasury(bizId)
    end
    if not isValidTreasuryMode(mode) then
        return nil, 'invalid', false
    end
    if mode == 'society' then
        if not hasSocietyAccount(job) then
            return nil, 'society', false
        end
        local ok, bal = pcall(function()
            return exports['Renewed-Banking']:getAccountMoney(job)
        end)
        if ok and type(bal) == 'number' then
            return math.floor(bal), 'society', true
        end
        return nil, 'society', false
    end
    if type(intBal) ~= 'number' then
        local row = MySQL.single.await('SELECT `balance` FROM `srp_commerce_businesses` WHERE `business_id` = ?', { bizId })
        intBal = row and math.floor(tonumber(row.balance) or 0) or 0
    end
    return math.floor(intBal), 'internal', true
end

-- External Renewed-Banking wrappers return strict tri-state: 'ok' | 'declined' | 'error'
local function callSocietyCredit(jobName, amount, title, reason, issuerName)
    local amt = math.floor(tonumber(amount) or 0)
    if amt <= 0 then return 'ok' end
    if not hasSocietyAccount(jobName) then
        return 'declined'
    end
    local okAdd, added = pcall(function()
        return exports['Renewed-Banking']:addAccountMoney(jobName, amt)
    end)
    if not okAdd then
        return 'error'
    end
    if added == true then
        pcall(function()
            exports['Renewed-Banking']:handleTransaction(jobName, title or 'Commerce Credit', amt, reason or 'Commerce', issuerName or 'Customer', jobName, 'deposit')
        end)
        return 'ok'
    end
    return 'declined'
end

local function callSocietyDebit(jobName, amount, title, reason, receiverName)
    local amt = math.floor(tonumber(amount) or 0)
    if amt <= 0 then return 'ok' end
    if not hasSocietyAccount(jobName) then
        return 'declined'
    end
    local okRem, removed = pcall(function()
        return exports['Renewed-Banking']:removeAccountMoney(jobName, amt)
    end)
    if not okRem then
        return 'error'
    end
    if removed == true then
        pcall(function()
            exports['Renewed-Banking']:handleTransaction(jobName, title or 'Commerce Debit', amt, reason or 'Expense', jobName, receiverName or 'Vendor', 'withdraw')
        end)
        return 'ok'
    end
    return 'declined'
end

-- External player money wrappers return strict tri-state: 'ok' | 'declined' | 'error'
local function callPlayerRemoveMoney(player, account, amount, reason)
    local okCall, res = pcall(function()
        if account == 'bank' then
            local bal = (player.Functions and player.Functions.GetMoney and player.Functions.GetMoney('bank'))
                or (player.PlayerData and player.PlayerData.money and player.PlayerData.money.bank)
            if type(bal) ~= 'number' or bal < amount then
                return false
            end
        end
        return player.Functions.RemoveMoney(account, amount, reason)
    end)
    if not okCall then return 'error' end
    return res == true and 'ok' or 'declined'
end

local function callPlayerAddMoney(player, account, amount, reason)
    local okCall, res = pcall(function()
        return player.Functions.AddMoney(account, amount, reason)
    end)
    if not okCall then return 'error' end
    return res ~= false and 'ok' or 'declined'
end

local function callInventoryRemove(src, itemName, qty)
    local okCall, res = pcall(function()
        return exports.ox_inventory:RemoveItem(src, itemName, qty)
    end)
    if not okCall then return 'error' end
    return res == true and 'ok' or 'declined'
end

local function callInventoryAdd(src, itemName, qty)
    local okCall, res = pcall(function()
        return exports.ox_inventory:AddItem(src, itemName, qty)
    end)
    if not okCall then return 'error' end
    return res == true and 'ok' or 'declined'
end

-- ============================================================================
-- Durable Intent-Checkpointed WAL Journal & Offline Pending Refund Queue
-- ============================================================================
local function makeIdempotencyKey(prefix, src, clientKey)
    if type(clientKey) == 'string' and #clientKey >= 8 and #clientKey <= 64 then
        local clean = clientKey:gsub('[^%w%-%_:]', '')
        if #clean >= 8 then
            return prefix .. ':' .. clean
        end
    end
    txSeq = txSeq + 1
    return ('%s:%d:%d:%d'):format(prefix, src or 0, os.time(), txSeq)
end

local function beginJournal(idempKey, kind, citizenid, amount, payload)
    local inserted = MySQL.update.await(
        'INSERT IGNORE INTO `srp_commerce_tx_journal` (`idempotency_key`, `tx_kind`, `citizenid`, `amount`, `status`, `payload_json`) VALUES (?, ?, ?, ?, ?, ?)',
        { idempKey, kind, citizenid, math.floor(amount or 0), 'pending', json.encode(payload or {}) }
    )
    return (tonumber(inserted) or 0) == 1
end

local function claimStep(idempKey, expectedStatus, nextStatus, payload, note)
    local cleanNote = note and tostring(note):sub(1, 200) or nil
    local updated
    if payload ~= nil then
        updated = MySQL.update.await(
            'UPDATE `srp_commerce_tx_journal` SET `status` = ?, `payload_json` = ?, `note` = ? WHERE `idempotency_key` = ? AND `status` = ?',
            { nextStatus, json.encode(payload), cleanNote, idempKey, expectedStatus }
        )
    else
        updated = MySQL.update.await(
            'UPDATE `srp_commerce_tx_journal` SET `status` = ?, `note` = ? WHERE `idempotency_key` = ? AND `status` = ?',
            { nextStatus, cleanNote, idempKey, expectedStatus }
        )
    end
    return (tonumber(updated) or 0) == 1
end

local function updateJournalStep(idempKey, status, payload, note)
    local cleanNote = note and tostring(note):sub(1, 200) or nil
    if payload ~= nil then
        MySQL.update.await(
            'UPDATE `srp_commerce_tx_journal` SET `status` = ?, `payload_json` = ?, `note` = ? WHERE `idempotency_key` = ?',
            { status, json.encode(payload), cleanNote, idempKey }
        )
    else
        MySQL.update.await(
            'UPDATE `srp_commerce_tx_journal` SET `status` = ?, `note` = ? WHERE `idempotency_key` = ?',
            { status, cleanNote, idempKey }
        )
    end
end

local function qJournalStatus(idempKey, status, note, payload)
    local cleanNote = note and tostring(note):sub(1, 200) or nil
    if payload ~= nil then
        return {
            query = 'UPDATE `srp_commerce_tx_journal` SET `status` = ?, `payload_json` = ?, `note` = ? WHERE `idempotency_key` = ?',
            values = { status, json.encode(payload), cleanNote, idempKey },
        }
    end
    return {
        query = 'UPDATE `srp_commerce_tx_journal` SET `status` = ?, `note` = ? WHERE `idempotency_key` = ?',
        values = { status, cleanNote, idempKey },
    }
end

local function qRestoreStock(ownerId, itemName, qty)
    return {
        query = 'UPDATE `srp_commerce_stock` SET `quantity` = `quantity` + ? WHERE `owner_id` = ? AND `item_name` = ?',
        values = { qty, ownerId, itemName },
    }
end

local function qReserveStockStrict(ownerId, itemName, qty)
    return {
        query = 'UPDATE `srp_commerce_stock` SET `quantity` = IF(`quantity` >= ?, `quantity` - ?, NULL) WHERE `owner_id` = ? AND `item_name` = ?',
        values = { qty, qty, ownerId, itemName },
    }
end

local function qDebitInternalStrict(bizId, amount)
    return {
        query = 'UPDATE `srp_commerce_businesses` SET `balance` = IF(`balance` >= ?, `balance` - ?, NULL) WHERE `business_id` = ? AND `treasury_mode` = ?',
        values = { amount, amount, bizId, 'internal' },
    }
end

local function qCreditInternal(bizId, amount)
    return {
        query = 'UPDATE `srp_commerce_businesses` SET `balance` = `balance` + ? WHERE `business_id` = ? AND `treasury_mode` = ?',
        values = { amount, bizId, 'internal' },
    }
end

local function qQueueRefund(idempKey, citizenid, account, amount, reason)
    local acct = account == 'cash' and 'cash' or 'bank'
    return {
        query = 'INSERT IGNORE INTO `srp_commerce_pending_refunds` (`idempotency_key`, `citizenid`, `account`, `amount`, `reason`, `status`) VALUES (?, ?, ?, ?, ?, ?)',
        values = { idempKey, citizenid, acct, math.floor(amount), tostring(reason or 'commerce-refund'):sub(1, 120), 'pending' },
    }
end

local function qInsertLedger(businessId, entryType, amount, actorCid, note, treasuryMode)
    return {
        query = 'INSERT INTO `srp_commerce_ledger` (`business_id`, `entry_type`, `amount`, `treasury_mode`, `actor_cid`, `note`) VALUES (?, ?, ?, ?, ?, ?)',
        values = { businessId, entryType, math.floor(amount), treasuryMode or 'internal', actorCid, tostring(note or ''):sub(1, 160) },
    }
end

local function qUpsertStock(ownerId, itemName, qty, defaultPrice)
    return {
        query = 'INSERT INTO `srp_commerce_stock` (`owner_id`, `item_name`, `quantity`, `unit_price`) VALUES (?, ?, ?, ?) ON DUPLICATE KEY UPDATE `quantity` = `quantity` + VALUES(`quantity`)',
        values = { ownerId, itemName, qty, defaultPrice or 0 },
    }
end

-- Performs an intent-guarded online player payout when the exact citizenid is loaded,
-- or atomically queues an idempotent offline refund/payout row inside MariaDB.
-- Returns: 'paid_online' | 'queued_offline' | 'needs_review'
local function settlePlayerPayoutGuarded(opts)
    local amt = math.floor(tonumber(opts.amount) or 0)
    if amt <= 0 or type(opts.citizenid) ~= 'string' or opts.citizenid == '' then
        updateJournalStep(opts.idempKey, 'needs_review', opts.payload, 'invalid_payout_parameters')
        return 'needs_review'
    end
    local acct = opts.account == 'cash' and 'cash' or 'bank'
    local target = findOnlinePlayer(opts.srcHint, opts.citizenid)
    if not target then
        local queued = runSqlTx({
            qQueueRefund(opts.idempKey, opts.citizenid, 'bank', amt, opts.reason),
            qJournalStatus(opts.idempKey, opts.queuedStatus or 'refund_queued', (opts.notePrefix or 'payout') .. '_queued_offline', opts.payload),
        })
        if queued then return 'queued_offline' end
        updateJournalStep(opts.idempKey, 'needs_review', opts.payload, (opts.notePrefix or 'payout') .. '_queue_tx_failed')
        return 'needs_review'
    end

    if not claimStep(opts.idempKey, opts.fromStatus, opts.intentStatus, opts.payload, 'attempting_' .. opts.intentStatus) then
        return 'needs_review'
    end
    local res = callPlayerAddMoney(target, acct, amt, opts.reason)
    if res == 'ok' then
        updateJournalStep(opts.idempKey, opts.paidStatus or 'compensated', opts.payload, (opts.notePrefix or 'payout') .. '_paid_online')
        return 'paid_online'
    elseif res == 'declined' then
        local queued = runSqlTx({
            qQueueRefund(opts.idempKey, opts.citizenid, 'bank', amt, opts.reason),
            qJournalStatus(opts.idempKey, opts.queuedStatus or 'refund_queued', (opts.notePrefix or 'payout') .. '_declined_queued_offline', opts.payload),
        })
        if queued then return 'queued_offline' end
        updateJournalStep(opts.idempKey, 'needs_review', opts.payload, (opts.notePrefix or 'payout') .. '_decline_queue_failed')
        return 'needs_review'
    end
    -- 'error' (threw Lua exception): outcome cannot be proven; escalate instead of double-crediting.
    updateJournalStep(opts.idempKey, 'needs_review', opts.payload, 'ambiguous_' .. opts.intentStatus .. '_exception')
    logAudit('critical', 'ambiguous_player_payout', opts.srcHint or 0, { idempKey = opts.idempKey, cid = opts.citizenid, amount = amt })
    return 'needs_review'
end

local function decodePayload(raw)
    if type(raw) ~= 'string' or raw == '' then return {} end
    local ok, parsed = pcall(json.decode, raw)
    return (ok and type(parsed) == 'table') and parsed or {}
end

local function escalateToReview(idempKey, reason, src, extra)
    updateJournalStep(idempKey, 'needs_review', nil, reason)
    local details = { idempKey = idempKey, reason = reason }
    if type(extra) == 'table' then
        for k, v in pairs(extra) do details[k] = v end
    end
    logAudit('critical', 'wal_needs_review', src or 0, details)
end

local function countUnresolvedJournalForBusiness(bizId)
    local rows = MySQL.query.await(
        'SELECT `idempotency_key`, `status`, `payload_json` FROM `srp_commerce_tx_journal` WHERE `status` IN ' .. RECOVERABLE_IN_CLAUSE .. ' OR `status` = ?',
        (function()
            local args = {}
            for i = 1, #RECOVERABLE_STATES do args[i] = RECOVERABLE_STATES[i] end
            args[#args + 1] = 'needs_review'
            return args
        end)()
    ) or {}
    local n = 0
    for i = 1, #rows do
        local p = decodePayload(rows[i].payload_json)
        if not bizId or p.bizId == bizId or p.stockOwner == bizId then
            n = n + 1
        end
    end
    return n
end

-- Crash-safe WAL recovery. Never runs concurrently with active transactions or another pass.
-- Escalates every ambiguous *_ing external-call intent state to 'needs_review' rather than
-- repeating a potentially completed financial or inventory side effect.
-- Defers (without switching treasury_mode) when a persisted 'society' bank account is offline.
local function recoverPendingTransactions()
    if recoveryRunning then
        return { ok = false, busy = true, message = 'Recovery already running.' }
    end
    if activeTxCount > 0 then
        return { ok = false, busy = true, activeTxCount = activeTxCount, message = ('Cannot run WAL recovery while %d transaction(s) are active.'):format(activeTxCount) }
    end
    for _ in pairs(migratingBiz) do
        return { ok = false, busy = true, message = 'Cannot run WAL recovery while a treasury migration is in progress.' }
    end

    recoveryRunning = true
    local summary = { scanned = 0, committed = 0, compensated = 0, refundsQueued = 0, deferred = 0, needsReview = 0, refundsNeedsReview = 0, migrationsNeedsReview = 0 }

    local okRun, runErr = pcall(function()
        local rows = MySQL.query.await(
            'SELECT `idempotency_key`, `tx_kind`, `citizenid`, `amount`, `status`, `payload_json` FROM `srp_commerce_tx_journal` WHERE `status` IN ' .. RECOVERABLE_IN_CLAUSE .. ' ORDER BY `created_at` ASC LIMIT 100',
            RECOVERABLE_STATES
        ) or {}

        for i = 1, #rows do
            local r = rows[i]
            local origStatus = r.status
            -- Conditionally claim each row so no duplicate worker can process the same record.
            if claimStep(r.idempotency_key, origStatus, 'recovering', nil, 'recovery_claimed_from_' .. tostring(origStatus)) then
                summary.scanned = summary.scanned + 1
                local p = decodePayload(r.payload_json)
                local amt = math.floor(tonumber(r.amount) or tonumber(p.amount) or 0)
                local qty = math.floor(tonumber(p.qty) or 0)
                local kind = r.tx_kind

                if AMBIGUOUS_INFLIGHT_STATES[origStatus] then
                    if kind == 'treasury_migrate' and p.migrationKey then
                        runSqlTx({
                            qJournalStatus(r.idempotency_key, 'needs_review', 'ambiguous_inflight_' .. origStatus .. '_manual_check_required'),
                            { query = 'UPDATE `srp_commerce_treasury_migrations` SET `status` = ?, `note` = ? WHERE `idempotency_key` = ? AND `status` = ?', values = { 'needs_review', 'ambiguous_inflight_' .. origStatus, p.migrationKey, 'in_progress' } },
                        })
                    else
                        escalateToReview(r.idempotency_key, 'ambiguous_inflight_' .. origStatus .. '_manual_check_required', 0, { txKind = kind, origStatus = origStatus, amount = amt })
                    end
                    summary.needsReview = summary.needsReview + 1

                elseif origStatus == 'pending' then
                    if kind == 'treasury_migrate' and p.migrationKey then
                        runSqlTx({
                            qJournalStatus(r.idempotency_key, 'compensated', 'recovered_migration_aborted_before_mutation'),
                            { query = 'UPDATE `srp_commerce_treasury_migrations` SET `status` = ?, `note` = ? WHERE `idempotency_key` = ? AND `status` = ?', values = { 'aborted', 'recovered_before_mutation', p.migrationKey, 'in_progress' } },
                        })
                    else
                        updateJournalStep(r.idempotency_key, 'compensated', nil, 'recovered_aborted_before_mutation')
                    end
                    summary.compensated = summary.compensated + 1

                elseif origStatus == 'stock_reserved' then
                    if p.stockOwner and p.item and qty > 0 then
                        local okTx = runSqlTx({
                            qRestoreStock(p.stockOwner, p.item, qty),
                            qJournalStatus(r.idempotency_key, 'compensated', 'recovered_stock_restored'),
                        })
                        if okTx then
                            summary.compensated = summary.compensated + 1
                        else
                            escalateToReview(r.idempotency_key, 'recovery_stock_restore_tx_failed', 0, { txKind = kind })
                            summary.needsReview = summary.needsReview + 1
                        end
                    else
                        escalateToReview(r.idempotency_key, 'recovery_missing_stock_payload', 0, { txKind = kind })
                        summary.needsReview = summary.needsReview + 1
                    end

                elseif origStatus == 'items_removed' then
                    -- supply_distributor: crops were confirmed removed, stock not yet added and payout not yet started.
                    if p.stockOwner and p.item and qty > 0 and amt > 0 and r.citizenid then
                        local okTx = runSqlTx({
                            qUpsertStock(p.stockOwner, p.item, qty, 0),
                            qQueueRefund(r.idempotency_key, r.citizenid, 'bank', amt, 'srp-commerce-supply-recovery'),
                            qJournalStatus(r.idempotency_key, 'refund_queued', 'recovered_supply_stocked_and_payout_queued'),
                        })
                        if okTx then
                            summary.refundsQueued = summary.refundsQueued + 1
                        else
                            escalateToReview(r.idempotency_key, 'recovery_supply_tx_failed', 0, { txKind = kind })
                            summary.needsReview = summary.needsReview + 1
                        end
                    else
                        escalateToReview(r.idempotency_key, 'recovery_missing_supply_payload', 0, { txKind = kind })
                        summary.needsReview = summary.needsReview + 1
                    end

                elseif origStatus == 'customer_debited' then
                    -- External debit confirmed succeeded and subsequent external grant was NOT yet entered.
                    -- Recovery always enqueues into the idempotent pending_refunds table atomically instead of
                    -- issuing speculative live AddMoney calls.
                    if kind == 'claim_business' and p.bizId then
                        local bizRow = MySQL.single.await('SELECT `owner_cid` FROM `srp_commerce_businesses` WHERE `business_id` = ?', { p.bizId })
                        if bizRow and bizRow.owner_cid == r.citizenid then
                            local okTx = runSqlTx({
                                {
                                    query = 'INSERT INTO `srp_commerce_employees` (`business_id`, `citizenid`, `employee_name`, `role`, `wage`) VALUES (?, ?, ?, ?, 0) ON DUPLICATE KEY UPDATE `role` = VALUES(`role`)',
                                    values = { p.bizId, r.citizenid, p.ownerName or r.citizenid, 'owner' },
                                },
                                qJournalStatus(r.idempotency_key, 'committed', 'recovered_claim_owner_finalized'),
                            })
                            if okTx then
                                summary.committed = summary.committed + 1
                            else
                                escalateToReview(r.idempotency_key, 'recovery_claim_finalize_tx_failed', 0, { bizId = p.bizId })
                                summary.needsReview = summary.needsReview + 1
                            end
                        elseif amt > 0 and r.citizenid then
                            local okTx = runSqlTx({
                                qQueueRefund(r.idempotency_key, r.citizenid, 'bank', amt, 'srp-commerce-claim-recovery'),
                                qJournalStatus(r.idempotency_key, 'refund_queued', 'recovered_claim_refund_queued'),
                            })
                            if okTx then
                                summary.refundsQueued = summary.refundsQueued + 1
                            else
                                escalateToReview(r.idempotency_key, 'recovery_claim_refund_tx_failed', 0, { bizId = p.bizId })
                                summary.needsReview = summary.needsReview + 1
                            end
                        else
                            escalateToReview(r.idempotency_key, 'recovery_claim_missing_amount', 0, { bizId = p.bizId })
                            summary.needsReview = summary.needsReview + 1
                        end
                    elseif kind == 'restock_fallback' and p.stockOwner and p.item and qty > 0 then
                        local okTx = runSqlTx({
                            qUpsertStock(p.stockOwner, p.item, qty, 0),
                            qJournalStatus(r.idempotency_key, 'committed', 'recovered_fallback_stock_applied'),
                        })
                        if okTx then
                            summary.committed = summary.committed + 1
                        else
                            escalateToReview(r.idempotency_key, 'recovery_fallback_tx_failed', 0, { item = p.item })
                            summary.needsReview = summary.needsReview + 1
                        end
                    elseif amt > 0 and r.citizenid then
                        local stmts = {}
                        if p.stockOwner and p.item and qty > 0 then
                            stmts[#stmts + 1] = qRestoreStock(p.stockOwner, p.item, qty)
                        end
                        stmts[#stmts + 1] = qQueueRefund(r.idempotency_key, r.citizenid, 'bank', amt, 'srp-commerce-recovery')
                        stmts[#stmts + 1] = qJournalStatus(r.idempotency_key, 'refund_queued', 'recovered_stock_restored_and_refund_queued')
                        if runSqlTx(stmts) then
                            summary.refundsQueued = summary.refundsQueued + 1
                        else
                            escalateToReview(r.idempotency_key, 'recovery_customer_refund_tx_failed', 0, { txKind = kind })
                            summary.needsReview = summary.needsReview + 1
                        end
                    else
                        escalateToReview(r.idempotency_key, 'recovery_missing_refund_amount', 0, { txKind = kind })
                        summary.needsReview = summary.needsReview + 1
                    end

                elseif origStatus == 'item_granted' then
                    -- storefront_buy: item grant confirmed, treasury credit NOT yet attempted.
                    if p.bizId and amt > 0 then
                        local persistedMode, persistedJob = getPersistedTreasury(p.bizId)
                        local mode = isValidTreasuryMode(p.treasuryMode) and p.treasuryMode or persistedMode
                        if not isValidTreasuryMode(mode) or (persistedMode and mode ~= persistedMode) then
                            escalateToReview(r.idempotency_key, 'recovery_treasury_mode_mismatch', 0, { bizId = p.bizId, payloadMode = p.treasuryMode, persistedMode = persistedMode })
                            summary.needsReview = summary.needsReview + 1
                        elseif mode == 'internal' then
                            local okTx = runSqlTx({
                                qCreditInternal(p.bizId, amt),
                                { query = 'UPDATE `srp_commerce_businesses` SET `reputation` = `reputation` + ? WHERE `business_id` = ?', values = { math.max(0, qty) * 2, p.bizId } },
                                qInsertLedger(p.bizId, 'income', amt, r.citizenid, 'Recovered sale ' .. r.idempotency_key, 'internal'),
                                qJournalStatus(r.idempotency_key, 'committed', 'recovered_internal_credit_settled'),
                            })
                            if okTx then
                                summary.committed = summary.committed + 1
                            else
                                escalateToReview(r.idempotency_key, 'recovery_internal_credit_tx_failed', 0, { bizId = p.bizId })
                                summary.needsReview = summary.needsReview + 1
                            end
                        else
                            local job = p.job or persistedJob
                            if not hasSocietyAccount(job) then
                                -- Never fall back to internal balance; leave at item_granted until Renewed-Banking returns.
                                updateJournalStep(r.idempotency_key, 'item_granted', nil, 'deferred_society_treasury_unavailable')
                                summary.deferred = summary.deferred + 1
                            else
                                claimStep(r.idempotency_key, 'recovering', 'crediting_treasury', nil, 'recovery_attempting_society_credit')
                                local cr = callSocietyCredit(job, amt, 'Commerce Recovery', 'Recovered sale ' .. r.idempotency_key, r.citizenid)
                                if cr == 'ok' then
                                    local okTx = runSqlTx({
                                        { query = 'UPDATE `srp_commerce_businesses` SET `reputation` = `reputation` + ? WHERE `business_id` = ?', values = { math.max(0, qty) * 2, p.bizId } },
                                        qInsertLedger(p.bizId, 'income', amt, r.citizenid, 'Recovered sale ' .. r.idempotency_key, 'society'),
                                        qJournalStatus(r.idempotency_key, 'committed', 'recovered_society_credit_settled'),
                                    })
                                    if okTx then
                                        summary.committed = summary.committed + 1
                                    else
                                        escalateToReview(r.idempotency_key, 'recovery_post_society_credit_ledger_failed', 0, { bizId = p.bizId })
                                        summary.needsReview = summary.needsReview + 1
                                    end
                                elseif cr == 'declined' then
                                    updateJournalStep(r.idempotency_key, 'item_granted', nil, 'deferred_society_credit_declined')
                                    summary.deferred = summary.deferred + 1
                                else
                                    escalateToReview(r.idempotency_key, 'recovery_society_credit_exception', 0, { bizId = p.bizId })
                                    summary.needsReview = summary.needsReview + 1
                                end
                            end
                        end
                    else
                        escalateToReview(r.idempotency_key, 'recovery_missing_credit_payload', 0, { txKind = kind })
                        summary.needsReview = summary.needsReview + 1
                    end

                elseif origStatus == 'treasury_debited' then
                    local persistedMode, persistedJob = p.bizId and getPersistedTreasury(p.bizId) or nil, nil
                    local mode = isValidTreasuryMode(p.treasuryMode) and p.treasuryMode or persistedMode

                    if kind == 'treasury_migrate' then
                        if p.fromMode == 'internal' and p.bizId and amt > 0 and persistedMode == 'internal' then
                            local okTx = runSqlTx({
                                qCreditInternal(p.bizId, amt),
                                { query = 'UPDATE `srp_commerce_treasury_migrations` SET `status` = ?, `note` = ? WHERE `idempotency_key` = ? AND `status` = ?', values = { 'aborted', 'recovered_internal_restored', p.migrationKey or r.idempotency_key, 'in_progress' } },
                                qJournalStatus(r.idempotency_key, 'compensated', 'recovered_migration_internal_restored'),
                            })
                            if okTx then summary.compensated = summary.compensated + 1
                            else
                                escalateToReview(r.idempotency_key, 'recovery_migration_restore_failed', 0, { bizId = p.bizId })
                                summary.needsReview = summary.needsReview + 1
                            end
                        else
                            runSqlTx({
                                qJournalStatus(r.idempotency_key, 'needs_review', 'recovery_migration_requires_manual_reconcile'),
                                { query = 'UPDATE `srp_commerce_treasury_migrations` SET `status` = ?, `note` = ? WHERE `idempotency_key` = ? AND `status` = ?', values = { 'needs_review', 'manual_reconcile_required', p.migrationKey or r.idempotency_key, 'in_progress' } },
                            })
                            summary.needsReview = summary.needsReview + 1
                        end
                    elseif kind == 'wholesale_order' and p.bizId then
                        -- Check whether the freight contract row already committed before the crash.
                        local existingFreight = MySQL.single.await('SELECT `id` FROM `srp_commerce_freight` WHERE `journal_key` = ?', { r.idempotency_key })
                        if existingFreight and existingFreight.id then
                            local okTx = runSqlTx({
                                qInsertLedger(p.bizId, 'wholesale', -amt, r.citizenid, ('Recovered wholesale freight #%s'):format(tostring(existingFreight.id)), mode or 'internal'),
                                qJournalStatus(r.idempotency_key, 'committed', 'recovered_existing_freight_finalized'),
                            })
                            if okTx then summary.committed = summary.committed + 1
                            else
                                escalateToReview(r.idempotency_key, 'recovery_freight_finalize_failed', 0, { bizId = p.bizId })
                                summary.needsReview = summary.needsReview + 1
                            end
                        elseif not isValidTreasuryMode(mode) or (persistedMode and mode ~= persistedMode) or amt <= 0 then
                            escalateToReview(r.idempotency_key, 'recovery_wholesale_treasury_mismatch', 0, { bizId = p.bizId })
                            summary.needsReview = summary.needsReview + 1
                        elseif mode == 'internal' then
                            local stmts = {}
                            if p.stockOwner and p.item and qty > 0 then
                                stmts[#stmts + 1] = qRestoreStock(p.stockOwner, p.item, qty)
                            end
                            stmts[#stmts + 1] = qCreditInternal(p.bizId, amt)
                            stmts[#stmts + 1] = qJournalStatus(r.idempotency_key, 'compensated', 'recovered_internal_wholesale_refunded')
                            if runSqlTx(stmts) then summary.compensated = summary.compensated + 1
                            else
                                escalateToReview(r.idempotency_key, 'recovery_internal_wholesale_tx_failed', 0, { bizId = p.bizId })
                                summary.needsReview = summary.needsReview + 1
                            end
                        else
                            local job = p.job or persistedJob
                            if not hasSocietyAccount(job) then
                                updateJournalStep(r.idempotency_key, 'treasury_debited', nil, 'deferred_society_treasury_unavailable')
                                summary.deferred = summary.deferred + 1
                            else
                                claimStep(r.idempotency_key, 'recovering', 'refunding_treasury', nil, 'recovery_attempting_society_refund')
                                local cr = callSocietyCredit(job, amt, 'Commerce Refund', 'Recovered order ' .. r.idempotency_key, 'System')
                                if cr == 'ok' then
                                    local stmts = {}
                                    if p.stockOwner and p.item and qty > 0 then
                                        stmts[#stmts + 1] = qRestoreStock(p.stockOwner, p.item, qty)
                                    end
                                    stmts[#stmts + 1] = qJournalStatus(r.idempotency_key, 'compensated', 'recovered_society_wholesale_refunded')
                                    if runSqlTx(stmts) then summary.compensated = summary.compensated + 1
                                    else
                                        escalateToReview(r.idempotency_key, 'recovery_post_society_refund_stock_failed', 0, { bizId = p.bizId })
                                        summary.needsReview = summary.needsReview + 1
                                    end
                                elseif cr == 'declined' then
                                    updateJournalStep(r.idempotency_key, 'treasury_debited', nil, 'deferred_society_refund_declined')
                                    summary.deferred = summary.deferred + 1
                                else
                                    escalateToReview(r.idempotency_key, 'recovery_society_refund_exception', 0, { bizId = p.bizId })
                                    summary.needsReview = summary.needsReview + 1
                                end
                            end
                        end
                    elseif (kind == 'pay_wage' or kind == 'withdraw_dividend') and p.bizId and amt > 0 and isValidTreasuryMode(mode) and (not persistedMode or mode == persistedMode) then
                        -- crediting_employee was NOT entered yet, so employee was confirmed not paid.
                        if mode == 'internal' then
                            local okTx = runSqlTx({
                                qCreditInternal(p.bizId, amt),
                                qJournalStatus(r.idempotency_key, 'compensated', 'recovered_internal_wage_restored'),
                            })
                            if okTx then summary.compensated = summary.compensated + 1
                            else
                                escalateToReview(r.idempotency_key, 'recovery_internal_wage_tx_failed', 0, { bizId = p.bizId })
                                summary.needsReview = summary.needsReview + 1
                            end
                        else
                            local job = p.job or persistedJob
                            if not hasSocietyAccount(job) then
                                updateJournalStep(r.idempotency_key, 'treasury_debited', nil, 'deferred_society_treasury_unavailable')
                                summary.deferred = summary.deferred + 1
                            else
                                claimStep(r.idempotency_key, 'recovering', 'refunding_treasury', nil, 'recovery_attempting_wage_treasury_refund')
                                local cr = callSocietyCredit(job, amt, 'Wage Refund', 'Recovered wage ' .. r.idempotency_key, 'System')
                                if cr == 'ok' then
                                    updateJournalStep(r.idempotency_key, 'compensated', nil, 'recovered_society_wage_restored')
                                    summary.compensated = summary.compensated + 1
                                elseif cr == 'declined' then
                                    updateJournalStep(r.idempotency_key, 'treasury_debited', nil, 'deferred_society_refund_declined')
                                    summary.deferred = summary.deferred + 1
                                else
                                    escalateToReview(r.idempotency_key, 'recovery_society_wage_refund_exception', 0, { bizId = p.bizId })
                                    summary.needsReview = summary.needsReview + 1
                                end
                            end
                        end
                    else
                        escalateToReview(r.idempotency_key, 'recovery_unhandled_treasury_debited', 0, { txKind = kind, bizId = p.bizId })
                        summary.needsReview = summary.needsReview + 1
                    end

                elseif origStatus == 'stock_delivered' then
                    -- DB delivery committed atomically; external payout intent was NOT entered yet.
                    local payoutCid = (kind == 'transfer_business' and p.fromCid) or r.citizenid
                    local payoutAmt = (kind == 'transfer_business' and tonumber(p.sellerNet)) or amt
                    if payoutAmt > 0 and payoutCid then
                        local reason = kind == 'supply_distributor' and 'srp-commerce-supply-recovery'
                            or (kind == 'transfer_business' and 'srp-commerce-transfer-recovery' or 'srp-freight-recovery')
                        local okTx = runSqlTx({
                            qQueueRefund(r.idempotency_key, payoutCid, 'bank', payoutAmt, reason),
                            qJournalStatus(r.idempotency_key, 'refund_queued', 'recovered_delivery_payout_queued'),
                        })
                        if okTx then
                            summary.refundsQueued = summary.refundsQueued + 1
                        else
                            escalateToReview(r.idempotency_key, 'recovery_delivery_queue_tx_failed', 0, { txKind = kind })
                            summary.needsReview = summary.needsReview + 1
                        end
                    else
                        escalateToReview(r.idempotency_key, 'recovery_missing_delivery_payout', 0, { txKind = kind })
                        summary.needsReview = summary.needsReview + 1
                    end

                elseif origStatus == 'contract_completed' then
                    local cidNum = tonumber(p.contractId)
                    if cidNum then
                        local okTx = runSqlTx({
                            { query = 'UPDATE `srp_commerce_freight` SET `status` = ?, `completed_at` = NULL WHERE `id` = ? AND `status` = ?', values = { 'accepted', cidNum, 'completed' } },
                            qJournalStatus(r.idempotency_key, 'compensated', 'recovered_legacy_freight_reopened'),
                        })
                        if okTx then summary.compensated = summary.compensated + 1
                        else
                            escalateToReview(r.idempotency_key, 'recovery_freight_reopen_tx_failed', 0, { contractId = cidNum })
                            summary.needsReview = summary.needsReview + 1
                        end
                    else
                        escalateToReview(r.idempotency_key, 'recovery_missing_contract_id', 0, { txKind = kind })
                        summary.needsReview = summary.needsReview + 1
                    end
                end
            end
        end

        -- Any refund claim interrupted mid-AddMoney ('claiming') cannot be safely returned to 'pending'.
        local stuckRefunds = MySQL.update.await(
            'UPDATE `srp_commerce_pending_refunds` SET `status` = ? WHERE `status` = ?',
            { 'needs_review', 'claiming' }
        )
        summary.refundsNeedsReview = tonumber(stuckRefunds) or 0
        if summary.refundsNeedsReview > 0 then
            logAudit('critical', 'refund_claim_needs_review', 0, { count = summary.refundsNeedsReview })
        end

        -- Any orphaned treasury migration left 'in_progress' is escalated for manual inspection.
        local stuckMigs = MySQL.update.await(
            'UPDATE `srp_commerce_treasury_migrations` SET `status` = ?, `note` = ? WHERE `status` = ?',
            { 'needs_review', 'interrupted_inflight_manual_check_required', 'in_progress' }
        )
        summary.migrationsNeedsReview = tonumber(stuckMigs) or 0
    end)

    recoveryRunning = false
    if not okRun then
        print('[srp_commerce] ERROR during WAL recovery: ' .. tostring(runErr))
        return { ok = false, message = 'Recovery encountered an error: ' .. tostring(runErr) }
    end
    summary.ok = true
    return summary
end

-- Explicit, audited, reconciled treasury ownership migration ('internal' <-> 'society').
local function migrateBusinessTreasury(actorCid, bizId, targetMode, rawReason, actorSrc)
    if not commerceReady then
        return { ok = false, message = 'Commerce system is still initializing.' }
    end
    if recoveryRunning then
        return { ok = false, busy = true, message = 'WAL recovery is currently running; retry shortly.' }
    end
    local bdef = SRPCommerceConfig.businesses[bizId]
    if not bdef then
        return { ok = false, message = 'Unknown business.' }
    end
    if not isValidTreasuryMode(targetMode) then
        return { ok = false, message = "Target treasury mode must be 'internal' or 'society'." }
    end
    local cleanReason = tostring(rawReason or 'Admin treasury migration'):sub(1, 160)
    if exports.srp_security and exports.srp_security.SanitizeText ~= nil then
        cleanReason = exports.srp_security:SanitizeText(cleanReason, 160)
    end
    if migratingBiz[bizId] then
        return { ok = false, message = 'A treasury migration is already running for this business.' }
    end
    if (activeBizTx[bizId] or 0) > 0 then
        return { ok = false, busy = true, message = 'Cannot migrate treasury while business transactions are active.' }
    end

    migratingBiz[bizId] = true
    local okCall, res = pcall(function()
        local unresolved = countUnresolvedJournalForBusiness(bizId)
        if unresolved > 0 then
            return { ok = false, unresolved = unresolved, message = ('Resolve %d pending or needs_review WAL record(s) for %s before migrating treasury.'):format(unresolved, bizId) }
        end

        local fromMode, jobName, internalBal = getPersistedTreasury(bizId)
        if not fromMode then
            return { ok = false, message = 'Business treasury row missing.' }
        end
        if fromMode == targetMode then
            return { ok = false, message = ('%s already uses persistent %s treasury.'):format(bdef.label, targetMode) }
        end
        if not hasSocietyAccount(jobName) then
            return { ok = false, treasuryUnavailable = true, message = ('Renewed-Banking society account "%s" must be online and exist before migrating.'):format(tostring(jobName)) }
        end

        local transferAmt = 0
        if fromMode == 'internal' then
            transferAmt = math.max(0, math.floor(tonumber(internalBal) or 0))
        else
            local okBal, socBal = pcall(function()
                return exports['Renewed-Banking']:getAccountMoney(jobName)
            end)
            if not okBal or type(socBal) ~= 'number' then
                return { ok = false, treasuryUnavailable = true, message = 'Unable to read authoritative society balance for migration.' }
            end
            transferAmt = math.max(0, math.floor(socBal))
        end

        local idempKey = makeIdempotencyKey('mig', actorSrc or 0)
        local payload = { bizId = bizId, job = jobName, fromMode = fromMode, toMode = targetMode, amount = transferAmt, migrationKey = idempKey, reason = cleanReason }
        local started = runSqlTx({
            {
                query = 'INSERT INTO `srp_commerce_tx_journal` (`idempotency_key`, `tx_kind`, `citizenid`, `amount`, `status`, `payload_json`, `note`) VALUES (?, ?, ?, ?, ?, ?, ?)',
                values = { idempKey, 'treasury_migrate', actorCid or 'CONSOLE', transferAmt, 'pending', json.encode(payload), ('%s->%s'):format(fromMode, targetMode) },
            },
            {
                query = 'INSERT INTO `srp_commerce_treasury_migrations` (`idempotency_key`, `business_id`, `from_mode`, `to_mode`, `transferred_amount`, `actor_cid`, `reason`, `status`) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                values = { idempKey, bizId, fromMode, targetMode, transferAmt, actorCid or 'CONSOLE', cleanReason, 'in_progress' },
            },
        })
        if not started then
            return { ok = false, message = 'Failed to initialize treasury migration audit record.' }
        end

        if transferAmt == 0 then
            local flipped = runSqlTx({
                { query = 'UPDATE `srp_commerce_businesses` SET `treasury_mode` = ?, `treasury_updated_at` = CURRENT_TIMESTAMP WHERE `business_id` = ? AND `treasury_mode` = ?', values = { targetMode, bizId, fromMode } },
                qInsertLedger(bizId, 'migration', 0, actorCid or 'CONSOLE', ('Migrated treasury %s -> %s ($0): %s'):format(fromMode, targetMode, cleanReason), targetMode),
                { query = 'UPDATE `srp_commerce_treasury_migrations` SET `status` = ?, `note` = ?, `completed_at` = CURRENT_TIMESTAMP WHERE `idempotency_key` = ?', values = { 'completed', 'zero_balance_switch', idempKey } },
                qJournalStatus(idempKey, 'committed', 'migrated_zero_balance'),
            })
            if not flipped then
                escalateToReview(idempKey, 'migration_zero_flip_tx_failed', actorSrc, { bizId = bizId })
                return { ok = false, needsReview = true, message = 'Treasury migration commit failed; flagged for review.' }
            end
            logAudit('high', 'treasury_migrated', actorSrc or 0, payload)
            return { ok = true, fromMode = fromMode, toMode = targetMode, transferred = 0, idempotencyKey = idempKey, message = ('Migrated %s treasury from %s to %s ($0 transferred).'):format(bdef.label, fromMode, targetMode) }
        end

        if fromMode == 'internal' and targetMode == 'society' then
            local debOk = runSqlTx({
                qDebitInternalStrict(bizId, transferAmt),
                { query = 'UPDATE `srp_commerce_tx_journal` SET `status` = ?, `note` = ? WHERE `idempotency_key` = ? AND `status` = ?', values = { 'treasury_debited', 'internal_debited_for_migration', idempKey, 'pending' } },
            })
            if not debOk then
                runSqlTx({
                    { query = 'UPDATE `srp_commerce_treasury_migrations` SET `status` = ?, `note` = ? WHERE `idempotency_key` = ?', values = { 'aborted', 'internal_debit_failed', idempKey } },
                    qJournalStatus(idempKey, 'compensated', 'internal_debit_failed'),
                })
                return { ok = false, message = 'Internal balance changed during migration start; aborted safely.' }
            end
            if not claimStep(idempKey, 'treasury_debited', 'migrating_credit', nil, 'crediting_society_target') then
                return { ok = false, needsReview = true, message = 'Unexpected migration state transition.' }
            end
            local cr = callSocietyCredit(jobName, transferAmt, 'Treasury Migration', cleanReason, actorCid or 'System')
            if cr == 'declined' then
                local rolled = runSqlTx({
                    qCreditInternal(bizId, transferAmt),
                    { query = 'UPDATE `srp_commerce_treasury_migrations` SET `status` = ?, `note` = ? WHERE `idempotency_key` = ?', values = { 'aborted', 'society_credit_declined_restored', idempKey } },
                    qJournalStatus(idempKey, 'compensated', 'society_credit_declined_internal_restored'),
                })
                return { ok = false, compensated = rolled, message = rolled and 'Society account declined deposit; internal balance restored.' or 'Rollback failed; flagged for review.' }
            elseif cr == 'error' then
                runSqlTx({
                    { query = 'UPDATE `srp_commerce_treasury_migrations` SET `status` = ?, `note` = ? WHERE `idempotency_key` = ?', values = { 'needs_review', 'society_credit_exception', idempKey } },
                    qJournalStatus(idempKey, 'needs_review', 'ambiguous_migrating_credit_exception'),
                })
                logAudit('critical', 'treasury_migration_needs_review', actorSrc or 0, payload)
                return { ok = false, needsReview = true, message = 'Society credit threw an error; migration flagged for manual review (balance not duplicated).' }
            end
            local flipped = runSqlTx({
                { query = 'UPDATE `srp_commerce_businesses` SET `treasury_mode` = ?, `treasury_updated_at` = CURRENT_TIMESTAMP WHERE `business_id` = ? AND `treasury_mode` = ?', values = { 'society', bizId, 'internal' } },
                qInsertLedger(bizId, 'migration', 0, actorCid or 'CONSOLE', ('Migrated internal -> society ($%d): %s'):format(transferAmt, cleanReason), 'society'),
                { query = 'UPDATE `srp_commerce_treasury_migrations` SET `status` = ?, `note` = ?, `completed_at` = CURRENT_TIMESTAMP WHERE `idempotency_key` = ?', values = { 'completed', 'ok', idempKey } },
                qJournalStatus(idempKey, 'committed', 'migrated_internal_to_society'),
            })
            if not flipped then
                runSqlTx({
                    { query = 'UPDATE `srp_commerce_treasury_migrations` SET `status` = ?, `note` = ? WHERE `idempotency_key` = ?', values = { 'needs_review', 'mode_flip_tx_failed_after_credit', idempKey } },
                    qJournalStatus(idempKey, 'needs_review', 'mode_flip_tx_failed_after_society_credit'),
                })
                logAudit('critical', 'treasury_migration_needs_review', actorSrc or 0, payload)
                return { ok = false, needsReview = true, message = 'Society credited, but mode flip failed; flagged for manual review.' }
            end
        else
            -- society -> internal
            if not claimStep(idempKey, 'pending', 'migrating_debit', nil, 'debiting_society_source') then
                return { ok = false, needsReview = true, message = 'Unexpected migration state transition.' }
            end
            local dr = callSocietyDebit(jobName, transferAmt, 'Treasury Migration', cleanReason, bizId)
            if dr == 'declined' then
                runSqlTx({
                    { query = 'UPDATE `srp_commerce_treasury_migrations` SET `status` = ?, `note` = ? WHERE `idempotency_key` = ?', values = { 'aborted', 'society_debit_declined', idempKey } },
                    qJournalStatus(idempKey, 'compensated', 'society_debit_declined'),
                })
                return { ok = false, message = 'Society account declined withdrawal; migration aborted cleanly.' }
            elseif dr == 'error' then
                runSqlTx({
                    { query = 'UPDATE `srp_commerce_treasury_migrations` SET `status` = ?, `note` = ? WHERE `idempotency_key` = ?', values = { 'needs_review', 'society_debit_exception', idempKey } },
                    qJournalStatus(idempKey, 'needs_review', 'ambiguous_migrating_debit_exception'),
                })
                logAudit('critical', 'treasury_migration_needs_review', actorSrc or 0, payload)
                return { ok = false, needsReview = true, message = 'Society debit threw an error; migration flagged for manual review.' }
            end
            claimStep(idempKey, 'migrating_debit', 'treasury_debited', nil, 'society_debited_for_migration')
            local flipped = runSqlTx({
                { query = 'UPDATE `srp_commerce_businesses` SET `balance` = `balance` + ?, `treasury_mode` = ?, `treasury_updated_at` = CURRENT_TIMESTAMP WHERE `business_id` = ? AND `treasury_mode` = ?', values = { transferAmt, 'internal', bizId, 'society' } },
                qInsertLedger(bizId, 'migration', 0, actorCid or 'CONSOLE', ('Migrated society -> internal ($%d): %s'):format(transferAmt, cleanReason), 'internal'),
                { query = 'UPDATE `srp_commerce_treasury_migrations` SET `status` = ?, `note` = ?, `completed_at` = CURRENT_TIMESTAMP WHERE `idempotency_key` = ?', values = { 'completed', 'ok', idempKey } },
                qJournalStatus(idempKey, 'committed', 'migrated_society_to_internal'),
            })
            if not flipped then
                runSqlTx({
                    { query = 'UPDATE `srp_commerce_treasury_migrations` SET `status` = ?, `note` = ? WHERE `idempotency_key` = ?', values = { 'needs_review', 'internal_flip_failed_after_debit', idempKey } },
                    qJournalStatus(idempKey, 'needs_review', 'internal_flip_failed_after_society_debit'),
                })
                logAudit('critical', 'treasury_migration_needs_review', actorSrc or 0, payload)
                return { ok = false, needsReview = true, message = 'Society debited, but internal flip failed; flagged for manual review.' }
            end
        end

        logAudit('high', 'treasury_migrated', actorSrc or 0, payload)
        return {
            ok = true,
            fromMode = fromMode,
            toMode = targetMode,
            transferred = transferAmt,
            idempotencyKey = idempKey,
            message = ('Migrated %s treasury from %s to %s ($%d transferred & audited).'):format(bdef.label, fromMode, targetMode, transferAmt),
        }
    end)

    migratingBiz[bizId] = nil
    if not okCall then
        logAudit('critical', 'treasury_migration_exception', actorSrc or 0, { bizId = bizId, err = tostring(res):sub(1, 180) })
        return { ok = false, message = 'Treasury migration threw an exception; inspect WAL journal.' }
    end
    return res
end

local function resolveDriverTier(runs)
    local r = tonumber(runs) or 0
    local best = SRPCommerceConfig.driverTiers[1]
    for i = 1, #SRPCommerceConfig.driverTiers do
        if r >= SRPCommerceConfig.driverTiers[i].minRuns then
            best = SRPCommerceConfig.driverTiers[i]
        end
    end
    return best
end

local function getMemberRoleRank(businessId, player, src)
    if exports.srp_security:AssertAdmin(src, 'admin') then
        return 3, 'admin'
    end
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return 0, nil end
    local biz = MySQL.single.await('SELECT `owner_cid`, `job_name` FROM `srp_commerce_businesses` WHERE `business_id` = ?', { businessId })
    if not biz then return 0, nil end
    if biz.owner_cid == cid then
        return 3, 'owner'
    end
    local emp = MySQL.single.await('SELECT `role` FROM `srp_commerce_employees` WHERE `business_id` = ? AND `citizenid` = ?', { businessId, cid })
    if emp and SRPCommerceConfig.validRoles[emp.role] then
        return SRPCommerceConfig.validRoles[emp.role], emp.role
    end
    local pJob = player.PlayerData.job and player.PlayerData.job.name
    if pJob and biz.job_name and pJob == biz.job_name then
        return 1, 'staff'
    end
    return 0, nil
end

local function seedDefaults()
    for itemName, _ in pairs(SRPCommerceConfig.rawItems) do
        MySQL.query.await(
            'INSERT IGNORE INTO `srp_commerce_stock` (`owner_id`, `item_name`, `quantity`, `unit_price`) VALUES (?, ?, ?, ?)',
            { SRPCommerceConfig.distributorId, itemName, 6, 0 }
        )
    end
    for bizId, def in pairs(SRPCommerceConfig.businesses) do
        local initMode = isValidTreasuryMode(def.defaultTreasuryMode) and def.defaultTreasuryMode or 'internal'
        MySQL.query.await(
            'INSERT IGNORE INTO `srp_commerce_businesses` (`business_id`, `label`, `job_name`, `owner_cid`, `owner_name`, `balance`, `treasury_mode`, `tagline`, `reputation`, `tier`) VALUES (?, ?, ?, NULL, NULL, ?, ?, ?, 0, 1)',
            { bizId, def.label, def.job, def.startingBalance or 2000, initMode, def.defaultTagline or 'Fresh locally sourced goods.' }
        )
        local bizRaw = getBusinessRawItems(bizId)
        for itemName, _ in pairs(bizRaw) do
            MySQL.query.await(
                'INSERT IGNORE INTO `srp_commerce_stock` (`owner_id`, `item_name`, `quantity`, `unit_price`) VALUES (?, ?, ?, ?)',
                { bizId, itemName, 0, 0 }
            )
        end
    end
    for itemName, rdef in pairs(SRPCommerceConfig.recipes) do
        MySQL.query.await(
            'INSERT IGNORE INTO `srp_commerce_stock` (`owner_id`, `item_name`, `quantity`, `unit_price`) VALUES (?, ?, ?, ?)',
            { rdef.business, itemName, 0, rdef.defaultPrice }
        )
    end
end

MySQL.ready(function()
    commerceReady = false
    local ok, err = pcall(function()
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_commerce_businesses` (
                `business_id` VARCHAR(32) NOT NULL,
                `label` VARCHAR(64) NOT NULL,
                `job_name` VARCHAR(32) NOT NULL,
                `owner_cid` VARCHAR(50) NULL,
                `owner_name` VARCHAR(80) NULL,
                `balance` INT NOT NULL DEFAULT 0,
                `treasury_mode` VARCHAR(16) NOT NULL DEFAULT 'internal',
                `treasury_updated_at` TIMESTAMP NULL DEFAULT NULL,
                `tagline` VARCHAR(96) NULL,
                `reputation` INT UNSIGNED NOT NULL DEFAULT 0,
                `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (`business_id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await("ALTER TABLE `srp_commerce_businesses` ADD COLUMN IF NOT EXISTS `treasury_mode` VARCHAR(16) NOT NULL DEFAULT 'internal'")
        MySQL.query.await('ALTER TABLE `srp_commerce_businesses` ADD COLUMN IF NOT EXISTS `treasury_updated_at` TIMESTAMP NULL DEFAULT NULL')
        MySQL.query.await('ALTER TABLE `srp_commerce_businesses` ADD COLUMN IF NOT EXISTS `tagline` VARCHAR(96) NULL')
        MySQL.query.await('ALTER TABLE `srp_commerce_businesses` ADD COLUMN IF NOT EXISTS `reputation` INT UNSIGNED NOT NULL DEFAULT 0')
        MySQL.query.await('ALTER TABLE `srp_commerce_businesses` ADD COLUMN IF NOT EXISTS `tier` TINYINT UNSIGNED NOT NULL DEFAULT 1')
        MySQL.query.await('ALTER TABLE `srp_commerce_businesses` ADD COLUMN IF NOT EXISTS `shift_sales_today` INT UNSIGNED NOT NULL DEFAULT 0')
        MySQL.query.await('ALTER TABLE `srp_commerce_businesses` ADD COLUMN IF NOT EXISTS `shift_day_key` VARCHAR(16) NULL DEFAULT NULL')
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_commerce_treasury_migrations` (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `idempotency_key` VARCHAR(96) NOT NULL,
                `business_id` VARCHAR(32) NOT NULL,
                `from_mode` VARCHAR(16) NOT NULL,
                `to_mode` VARCHAR(16) NOT NULL,
                `transferred_amount` INT UNSIGNED NOT NULL DEFAULT 0,
                `actor_cid` VARCHAR(50) NOT NULL,
                `reason` VARCHAR(160) NOT NULL,
                `status` VARCHAR(24) NOT NULL DEFAULT 'in_progress',
                `note` VARCHAR(200) NULL,
                `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                `completed_at` TIMESTAMP NULL,
                PRIMARY KEY (`id`),
                UNIQUE KEY `uq_srp_comm_mig_key` (`idempotency_key`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_comm_mig_biz` ON `srp_commerce_treasury_migrations` (`business_id`, `id`)')
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_commerce_employees` (
                `business_id` VARCHAR(32) NOT NULL,
                `citizenid` VARCHAR(50) NOT NULL,
                `employee_name` VARCHAR(80) NOT NULL,
                `role` VARCHAR(16) NOT NULL DEFAULT 'staff',
                `wage` INT UNSIGNED NOT NULL DEFAULT 0,
                `hired_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (`business_id`, `citizenid`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_commerce_stock` (
                `owner_id` VARCHAR(32) NOT NULL,
                `item_name` VARCHAR(48) NOT NULL,
                `quantity` INT UNSIGNED NOT NULL DEFAULT 0,
                `unit_price` INT UNSIGNED NOT NULL DEFAULT 0,
                `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (`owner_id`, `item_name`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_commerce_freight` (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `journal_key` VARCHAR(96) NULL,
                `business_id` VARCHAR(32) NOT NULL,
                `item_name` VARCHAR(48) NOT NULL,
                `quantity` INT UNSIGNED NOT NULL,
                `delivery_fee` INT UNSIGNED NOT NULL,
                `status` VARCHAR(16) NOT NULL DEFAULT 'open',
                `requires_cert` TINYINT(1) NOT NULL DEFAULT 0,
                `created_by_cid` VARCHAR(50) NOT NULL,
                `driver_cid` VARCHAR(50) NULL,
                `driver_name` VARCHAR(80) NULL,
                `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                `completed_at` TIMESTAMP NULL,
                PRIMARY KEY (`id`),
                UNIQUE KEY `uq_srp_freight_jkey` (`journal_key`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await('ALTER TABLE `srp_commerce_freight` ADD COLUMN IF NOT EXISTS `journal_key` VARCHAR(96) NULL')
        MySQL.query.await('CREATE UNIQUE INDEX IF NOT EXISTS `uq_srp_freight_jkey` ON `srp_commerce_freight` (`journal_key`)')
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_freight_status` ON `srp_commerce_freight` (`status`, `id`)')
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_commerce_ledger` (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `business_id` VARCHAR(32) NOT NULL,
                `entry_type` VARCHAR(24) NOT NULL,
                `amount` INT NOT NULL,
                `treasury_mode` VARCHAR(16) NOT NULL DEFAULT 'internal',
                `actor_cid` VARCHAR(50) NOT NULL,
                `note` VARCHAR(160) NOT NULL,
                `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (`id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await("ALTER TABLE `srp_commerce_ledger` ADD COLUMN IF NOT EXISTS `treasury_mode` VARCHAR(16) NOT NULL DEFAULT 'internal'")
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_ledger_biz` ON `srp_commerce_ledger` (`business_id`, `id`)')
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_commerce_tx_journal` (
                `idempotency_key` VARCHAR(96) NOT NULL,
                `tx_kind` VARCHAR(32) NOT NULL,
                `citizenid` VARCHAR(50) NOT NULL,
                `amount` INT NOT NULL DEFAULT 0,
                `status` VARCHAR(32) NOT NULL DEFAULT 'pending',
                `payload_json` TEXT NULL,
                `note` VARCHAR(200) NULL,
                `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (`idempotency_key`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await("ALTER TABLE `srp_commerce_tx_journal` MODIFY COLUMN `status` VARCHAR(32) NOT NULL DEFAULT 'pending'")
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_commerce_pending_refunds` (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `idempotency_key` VARCHAR(96) NOT NULL,
                `citizenid` VARCHAR(50) NOT NULL,
                `account` VARCHAR(16) NOT NULL DEFAULT 'bank',
                `amount` INT UNSIGNED NOT NULL,
                `reason` VARCHAR(120) NOT NULL,
                `status` VARCHAR(16) NOT NULL DEFAULT 'pending',
                `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                `claimed_at` TIMESTAMP NULL,
                PRIMARY KEY (`id`),
                UNIQUE KEY `uq_srp_comm_refund_key` (`idempotency_key`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        MySQL.query.await('CREATE INDEX IF NOT EXISTS `idx_srp_comm_refund_cid` ON `srp_commerce_pending_refunds` (`citizenid`, `status`)')
        MySQL.query.await([[
            CREATE TABLE IF NOT EXISTS `srp_commerce_drivers` (
                `citizenid` VARCHAR(50) NOT NULL,
                `completed_runs` INT UNSIGNED NOT NULL DEFAULT 0,
                `reputation` INT UNSIGNED NOT NULL DEFAULT 0,
                `total_earned` INT UNSIGNED NOT NULL DEFAULT 0,
                `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (`citizenid`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ]])
        seedDefaults()
        local rec = recoverPendingTransactions()
        if rec and rec.ok and ((rec.scanned or 0) > 0 or (rec.refundsNeedsReview or 0) > 0 or (rec.migrationsNeedsReview or 0) > 0) then
            print(('[srp_commerce] WAL recovery processed %d tx (committed=%d compensated=%d queued=%d deferred=%d review=%d refundReview=%d migReview=%d).'):format(
                rec.scanned, rec.committed, rec.compensated, rec.refundsQueued, rec.deferred, rec.needsReview, rec.refundsNeedsReview, rec.migrationsNeedsReview
            ))
        end
    end)
    if ok then
        commerceReady = true
        print(('[srp_commerce] Ready (enabled=%s, persistent treasury & intent-WAL active).'):format(tostring(isEnabled())))
    else
        print('[srp_commerce] WARNING: Schema init failed (transactional callbacks paused): ' .. tostring(err))
    end
end)

-- Read overview of distributor, businesses, persisted treasury mode/availability, reputation & pending refunds
lib.callback.register('srp_commerce:getOverview', function(source)
    if not isEnabled() then
        return { enabled = false, message = 'Player supply-chain commerce is currently disabled.' }
    end
    if not commerceReady then
        return { enabled = false, message = 'Commerce system is initializing; retry shortly.' }
    end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid or nil
    local bizRows = MySQL.query.await('SELECT `business_id`, `label`, `job_name`, `owner_cid`, `owner_name`, `balance`, `treasury_mode`, `tagline`, `reputation`, `tier`, `shift_sales_today`, `shift_day_key` FROM `srp_commerce_businesses` ORDER BY `business_id` ASC') or {}
    local stockRows = MySQL.query.await('SELECT `owner_id`, `item_name`, `quantity`, `unit_price` FROM `srp_commerce_stock`') or {}
    local stockMap = {}
    for i = 1, #stockRows do
        local s = stockRows[i]
        stockMap[s.owner_id] = stockMap[s.owner_id] or {}
        stockMap[s.owner_id][s.item_name] = { quantity = tonumber(s.quantity) or 0, unitPrice = tonumber(s.unit_price) or 0 }
    end
    local pendingRefundTotal = 0
    if cid then
        local refRows = MySQL.query.await('SELECT `amount` FROM `srp_commerce_pending_refunds` WHERE `citizenid` = ? AND `status` = ?', { cid, 'pending' }) or {}
        for i = 1, #refRows do pendingRefundTotal = pendingRefundTotal + (tonumber(refRows[i].amount) or 0) end
    end
    local todayKey = todayUtcKey()
    local businesses = {}
    for i = 1, #bizRows do
        local b = bizRows[i]
        local def = SRPCommerceConfig.businesses[b.business_id]
        local rank, role = getMemberRoleRank(b.business_id, player, source)
        local authBal, treasuryMode, treasuryAvailable = getAuthoritativeBalance(b.business_id, b.job_name, tonumber(b.balance) or 0, b.treasury_mode)
        local bStock = stockMap[b.business_id] or {}
        local bizRawMap = getBusinessRawItems(b.business_id)
        local shortages = {}
        local relevantRaw = {}
        for rawItem, _ in pairs(bizRawMap) do
            local rinfo = SRPCommerceConfig.rawItems[rawItem]
            if rinfo then
                relevantRaw[#relevantRaw + 1] = rawItem
                local qty = bStock[rawItem] and bStock[rawItem].quantity or 0
                if qty < (def and def.lowStockThreshold or 6) then
                    shortages[#shortages + 1] = { item = rawItem, label = rinfo.label, quantity = qty }
                end
            end
        end
        table.sort(relevantRaw)
        local tierNum = math.max(1, tonumber(b.tier) or 1)
        local tierDef = getBusinessTierDef(tierNum)
        local nextTierDef = SRPCommerceConfig.businessTiers[tierNum + 1]
        local shiftToday = (b.shift_day_key == todayKey) and (tonumber(b.shift_sales_today) or 0) or 0
        local employees = nil
        if rank >= 2 then
            employees = MySQL.query.await('SELECT `citizenid`, `employee_name`, `role`, `wage` FROM `srp_commerce_employees` WHERE `business_id` = ? ORDER BY `role` ASC', { b.business_id }) or {}
        end
        businesses[#businesses + 1] = {
            id = b.business_id,
            label = b.label,
            job = b.job_name,
            ownerCid = b.owner_cid,
            ownerName = b.owner_name,
            tagline = b.tagline or (def and def.defaultTagline) or 'Locally supplied goods.',
            reputation = tonumber(b.reputation) or 0,
            tier = tierNum,
            tierLabel = tierDef.label,
            maxStaff = tierDef.maxStaff,
            dailyShiftCap = tierDef.dailyShiftCap,
            shiftSalesToday = shiftToday,
            prepBonus = tierDef.prepBonus,
            nextTier = nextTierDef and {
                tier = nextTierDef.tier,
                label = nextTierDef.label,
                cost = nextTierDef.cost,
                minRep = nextTierDef.minRep,
                kits = nextTierDef.kits,
                maxStaff = nextTierDef.maxStaff,
                dailyShiftCap = nextTierDef.dailyShiftCap,
                prepBonus = nextTierDef.prepBonus,
            } or nil,
            claimPrice = def and def.claimPrice or 15000,
            balance = authBal,
            treasuryMode = treasuryMode,
            treasuryAvailable = treasuryAvailable,
            roleRank = rank,
            role = role,
            employees = employees,
            stock = bStock,
            shortages = shortages,
            relevantRawItems = relevantRaw,
            coords = def and { x = def.coords.x, y = def.coords.y, z = def.coords.z } or nil,
        }
    end
    return {
        enabled = true,
        viewerCid = cid,
        isAdmin = exports.srp_security:AssertAdmin(source, 'admin'),
        pendingRefundTotal = pendingRefundTotal,
        activePlayers = countLoadedPlayers(),
        lowPopFallbackEligible = countLoadedPlayers() <= (SRPCommerceConfig.lowPopMaxPlayers or 4),
        distributorStock = stockMap[SRPCommerceConfig.distributorId] or {},
        businesses = businesses,
    }
end)

-- Stage 1: Farmer delivers harvested raw crops into the regional distributor pool (intent-WAL journaled)
lib.callback.register('srp_commerce:supplyDistributor', function(source, rawItem, rawQty, clientIdempKey)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:action') then return { ok = false, message = 'Slow down a moment.' } end
    local okI, itemName = exports.srp_security:AssertString(rawItem, 2, 48)
    local def = okI and SRPCommerceConfig.rawItems[itemName] or nil
    if not def then return { ok = false, message = 'Item is not accepted by the regional distributor.' } end
    local okQ, qty = exports.srp_security:AssertPositiveInt(tonumber(rawQty), SRPCommerceConfig.maxOrderQty or 40)
    if not okQ then return { ok = false, message = 'Enter a valid quantity (1–40).' } end
    if not exports.srp_security:AssertNearCoords(source, SRPCommerceConfig.distributor.coords, SRPCommerceConfig.interactRadius) then
        return { ok = false, message = 'Move closer to the Grapeseed Regional Food Distributor.' }
    end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    return withTxLock('supply:' .. cid, nil, 'Supply transaction in progress.', function()
        local owned = exports.ox_inventory:Search(source, 'count', itemName) or 0
        if owned < qty then
            return { ok = false, message = ('You only have %dx %s.'):format(owned, def.label) }
        end

        local jobMult, isCoop = exports.srp_groups:GetEffectiveJobMultiplier(source)
        local stockRow = MySQL.single.await('SELECT `quantity` FROM `srp_commerce_stock` WHERE `owner_id` = ? AND `item_name` = ?', { SRPCommerceConfig.distributorId, itemName })
        local poolQty = stockRow and tonumber(stockRow.quantity) or 0
        local demandMult = poolQty < 6 and 1.15 or 1.0
        local payout = math.max(1, math.floor((qty * def.farmBuyPrice * jobMult * demandMult) + 0.5))

        local idempKey = makeIdempotencyKey('supply', source, clientIdempKey)
        local payload = { stockOwner = SRPCommerceConfig.distributorId, item = itemName, qty = qty, amount = payout }
        if not beginJournal(idempKey, 'supply_distributor', cid, payout, payload) then
            return { ok = false, duplicate = true, message = 'Duplicate supply submission rejected.' }
        end

        if not claimStep(idempKey, 'pending', 'removing_items', payload, 'removing_farmer_crops') then
            return { ok = false, needsReview = true, message = 'Supply state conflict.' }
        end
        local rem = callInventoryRemove(source, itemName, qty)
        if rem == 'declined' then
            updateJournalStep(idempKey, 'compensated', nil, 'remove_item_declined')
            return { ok = false, message = 'Could not remove crops from inventory.' }
        elseif rem == 'error' then
            escalateToReview(idempKey, 'ambiguous_removing_items_exception', source, payload)
            return { ok = false, needsReview = true, message = 'Inventory check interrupted; flagged for review.' }
        end
        claimStep(idempKey, 'removing_items', 'items_removed', payload, 'crops_removed')

        local stocked = runSqlTx({
            qUpsertStock(SRPCommerceConfig.distributorId, itemName, qty, 0),
            qJournalStatus(idempKey, 'stock_delivered', 'distributor_stocked_awaiting_payout', payload),
        })
        if not stocked then
            return { ok = false, needsReview = true, message = 'Distributor stock update delayed; flagged for safe recovery.' }
        end

        local outcome = settlePlayerPayoutGuarded({
            idempKey = idempKey,
            srcHint = source,
            citizenid = cid,
            account = 'bank',
            amount = payout,
            reason = 'srp-commerce-supply-' .. itemName,
            fromStatus = 'stock_delivered',
            intentStatus = 'crediting_supplier',
            paidStatus = 'committed',
            queuedStatus = 'refund_queued',
            notePrefix = 'supply_payout',
            payload = payload,
        })
        if outcome == 'needs_review' then
            return { ok = false, needsReview = true, message = 'Bank payout status uncertain; flagged for admin reconciliation.' }
        end
        logTelemetry('faucet', 'commerce_supply_' .. itemName, payout, cid, isCoop)
        local note = outcome == 'queued_offline' and ' (queued — claim via /commerce)' or ' bank'
        return {
            ok = true,
            payout = payout,
            payoutOutcome = outcome,
            quantity = qty,
            highDemand = demandMult > 1.0,
            message = ('Supplied %dx %s to distributor for $%d%s%s.'):format(qty, def.label, payout, note, demandMult > 1.0 and ' (+15% high-demand bonus!)' or ''),
        }
    end)
end)

-- Bounded NPC fallback replenishment strictly at low population (locked & intent-WAL journaled)
lib.callback.register('srp_commerce:restockFallback', function(source, rawItem, clientIdempKey)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:action') then return { ok = false, message = 'Slow down a moment.' } end
    local okI, itemName = exports.srp_security:AssertString(rawItem, 2, 48)
    local def = okI and SRPCommerceConfig.rawItems[itemName] or nil
    if not def then return { ok = false, message = 'Unknown commodity.' } end
    local online = countLoadedPlayers()
    if online > (SRPCommerceConfig.lowPopMaxPlayers or 4) and not exports.srp_security:AssertAdmin(source, 'admin') then
        return { ok = false, message = ('Fallback stock is disabled above %d online players — source from local farmers.'):format(SRPCommerceConfig.lowPopMaxPlayers or 4) }
    end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    return withTxLock('fallback:' .. itemName, nil, 'Fallback shipment already in progress.', function()
        local now = os.time()
        local cd = SRPCommerceConfig.fallbackCooldownSec or 300
        if (now - lastFallbackUnix) < cd then
            return { ok = false, message = ('Fallback shipment on cooldown (%ds remaining).'):format(cd - (now - lastFallbackUnix)) }
        end
        local row = MySQL.single.await(
            'SELECT `quantity` FROM `srp_commerce_stock` WHERE `owner_id` = ? AND `item_name` = ?',
            { SRPCommerceConfig.distributorId, itemName }
        )
        local current = row and tonumber(row.quantity) or 0
        local cap = SRPCommerceConfig.fallbackTargetQty or 15
        if current >= cap then
            return { ok = false, message = ('Distributor already holds %d/%d %s.'):format(current, cap, def.label) }
        end
        local delta = cap - current
        local surcharge = math.max(1, math.floor((delta * def.wholesalePrice * (SRPCommerceConfig.fallbackSurchargeMult or 1.35)) + 0.5))

        local idempKey = makeIdempotencyKey('fallback', source, clientIdempKey)
        local payload = { stockOwner = SRPCommerceConfig.distributorId, item = itemName, qty = delta, amount = surcharge }
        if not beginJournal(idempKey, 'restock_fallback', cid, surcharge, payload) then
            return { ok = false, duplicate = true, message = 'Duplicate fallback import rejected.' }
        end
        if not claimStep(idempKey, 'pending', 'debiting_customer', payload, 'debiting_fallback_import') then
            return { ok = false, needsReview = true, message = 'Fallback state conflict.' }
        end
        local deb = callPlayerRemoveMoney(player, 'bank', surcharge, 'srp-commerce-fallback-' .. itemName)
        if deb == 'declined' then
            updateJournalStep(idempKey, 'compensated', nil, 'insufficient_funds')
            return { ok = false, message = ('Need $%d bank for emergency NPC import of %dx %s.'):format(surcharge, delta, def.label) }
        elseif deb == 'error' then
            escalateToReview(idempKey, 'ambiguous_debiting_customer_exception', source, payload)
            return { ok = false, needsReview = true, message = 'Bank charge status uncertain; flagged for reconciliation.' }
        end
        claimStep(idempKey, 'debiting_customer', 'customer_debited', payload, 'fallback_debited')

        local committed = runSqlTx({
            qUpsertStock(SRPCommerceConfig.distributorId, itemName, delta, 0),
            qJournalStatus(idempKey, 'committed', 'ok', payload),
        })
        if not committed then
            return { ok = false, needsReview = true, message = 'Fallback stock commit delayed; recovery will finalize automatically.' }
        end
        lastFallbackUnix = now
        logTelemetry('sink', 'commerce_fallback_' .. itemName, surcharge, cid, false)
        return {
            ok = true,
            added = delta,
            cost = surcharge,
            message = ('Imported %dx fallback %s to distributor for $%d bank.'):format(delta, def.label, surcharge),
        }
    end)
end)

-- Claim ownership of an unowned co-op business (intent-WAL journaled with atomic owner commit)
lib.callback.register('srp_commerce:claimBusiness', function(source, rawBizId, clientIdempKey)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:action') then return { ok = false, message = 'Slow down a moment.' } end
    local okB, bizId = exports.srp_security:AssertString(rawBizId, 2, 32)
    local def = okB and SRPCommerceConfig.businesses[bizId] or nil
    if not def then return { ok = false, message = 'Unknown business.' } end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    return withTxLock('claim:' .. bizId, bizId, 'Claim in progress.', function()
        local row = MySQL.single.await('SELECT `owner_cid` FROM `srp_commerce_businesses` WHERE `business_id` = ?', { bizId })
        if not row or (row.owner_cid ~= nil and row.owner_cid ~= '') then
            return { ok = false, message = 'This business is already owned.' }
        end
        local price = def.claimPrice or 15000
        local ownerName = getCharName(player, source)
        local payload = { bizId = bizId, payAccount = 'bank', amount = price, ownerName = ownerName }
        local idempKey = makeIdempotencyKey('claim', source, clientIdempKey)
        if not beginJournal(idempKey, 'claim_business', cid, price, payload) then
            return { ok = false, duplicate = true, message = 'Duplicate claim request rejected.' }
        end
        if not claimStep(idempKey, 'pending', 'debiting_customer', payload, 'debiting_claim_fee') then
            return { ok = false, needsReview = true, message = 'Claim state conflict.' }
        end
        local deb = callPlayerRemoveMoney(player, 'bank', price, 'srp-commerce-claim-' .. bizId)
        if deb == 'declined' then
            updateJournalStep(idempKey, 'compensated', nil, 'insufficient_funds')
            return { ok = false, message = ('Need $%d bank to register ownership of %s.'):format(price, def.label) }
        elseif deb == 'error' then
            escalateToReview(idempKey, 'ambiguous_debiting_customer_exception', source, payload)
            return { ok = false, needsReview = true, message = 'Claim payment status uncertain; flagged for reconciliation.' }
        end
        claimStep(idempKey, 'debiting_customer', 'customer_debited', payload, 'claim_fee_debited')

        local updated = MySQL.update.await(
            'UPDATE `srp_commerce_businesses` SET `owner_cid` = ?, `owner_name` = ? WHERE `business_id` = ? AND `owner_cid` IS NULL',
            { cid, ownerName, bizId }
        )
        if (tonumber(updated) or 0) ~= 1 then
            local out = settlePlayerPayoutGuarded({
                idempKey = idempKey,
                srcHint = source,
                citizenid = cid,
                account = 'bank',
                amount = price,
                reason = 'srp-commerce-claim-refund',
                fromStatus = 'customer_debited',
                intentStatus = 'refunding_customer',
                paidStatus = 'compensated',
                queuedStatus = 'refund_queued',
                notePrefix = 'already_claimed',
                payload = payload,
            })
            return { ok = false, refundOutcome = out, message = 'Business was already claimed (payment refunded/queued).' }
        end
        runSqlTx({
            {
                query = 'INSERT INTO `srp_commerce_employees` (`business_id`, `citizenid`, `employee_name`, `role`, `wage`) VALUES (?, ?, ?, ?, 0) ON DUPLICATE KEY UPDATE `role` = VALUES(`role`)',
                values = { bizId, cid, ownerName, 'owner' },
            },
            qJournalStatus(idempKey, 'committed', 'ok'),
        })
        logTelemetry('sink', 'commerce_claim_' .. bizId, price, cid, false)
        return { ok = true, message = ('You now own %s!'):format(def.label) }
    end)
end)

-- Update business storefront tagline / branding (owner/manager only)
lib.callback.register('srp_commerce:setBranding', function(source, rawBizId, rawTagline)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:action') then return { ok = false, message = 'Slow down a moment.' } end
    local okB, bizId = exports.srp_security:AssertString(rawBizId, 2, 32)
    if not okB or not SRPCommerceConfig.businesses[bizId] then return { ok = false, message = 'Unknown business.' } end
    local okT, tagline = exports.srp_security:AssertString(rawTagline, 3, 90)
    if not okT then return { ok = false, message = 'Tagline must be 3–90 characters.' } end
    local player = exports.qbx_core:GetPlayer(source)
    if getMemberRoleRank(bizId, player, source) < 2 then
        return { ok = false, message = 'Owner or manager permission required.' }
    end
    local clean = exports.srp_security:SanitizeText(tagline, 90)
    MySQL.update.await('UPDATE `srp_commerce_businesses` SET `tagline` = ? WHERE `business_id` = ?', { clean, bizId })
    return { ok = true, tagline = clean, message = 'Updated business tagline!' }
end)

-- Hire, update role, or remove an employee (owner/manager only)
lib.callback.register('srp_commerce:setEmployee', function(source, rawBizId, rawTargetCid, rawRole, rawWage)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:action') then return { ok = false, message = 'Slow down a moment.' } end
    local okB, bizId = exports.srp_security:AssertString(rawBizId, 2, 32)
    if not okB or not SRPCommerceConfig.businesses[bizId] then return { ok = false, message = 'Unknown business.' } end
    local okC, targetCid = exports.srp_security:AssertString(rawTargetCid, 3, 50)
    if not okC then return { ok = false, message = 'Invalid citizen ID.' } end
    local player = exports.qbx_core:GetPlayer(source)
    local rank = getMemberRoleRank(bizId, player, source)
    if rank < 2 then
        exports.srp_security:RecordViolation(source, 'commerce_forged_permission', { bizId = bizId, action = 'setEmployee' }, 'high')
        return { ok = false, message = 'Owner or manager permission required.' }
    end
    if rawRole == 'fire' or rawRole == 'remove' then
        MySQL.update.await('DELETE FROM `srp_commerce_employees` WHERE `business_id` = ? AND `citizenid` = ? AND `role` <> ?', { bizId, targetCid, 'owner' })
        return { ok = true, message = ('Removed employee %s.'):format(targetCid) }
    end
    if rawRole ~= 'manager' and rawRole ~= 'staff' then
        return { ok = false, message = 'Role must be manager, staff, or remove.' }
    end
    local existingEmp = MySQL.single.await('SELECT `role` FROM `srp_commerce_employees` WHERE `business_id` = ? AND `citizenid` = ?', { bizId, targetCid })
    if not existingEmp then
        local bizTierRow = MySQL.single.await('SELECT `tier` FROM `srp_commerce_businesses` WHERE `business_id` = ?', { bizId })
        local tierDef = getBusinessTierDef(bizTierRow and bizTierRow.tier or 1)
        local roster = MySQL.query.await('SELECT `citizenid` FROM `srp_commerce_employees` WHERE `business_id` = ?', { bizId }) or {}
        if #roster >= (tierDef.maxStaff or 4) then
            return { ok = false, message = ('Roster limit reached (%d/%d for Tier %d %s). Upgrade your business tier to hire more staff.'):format(#roster, tierDef.maxStaff, tierDef.tier, tierDef.label) }
        end
    end
    local wage = math.max(0, math.min(SRPCommerceConfig.maxWagePayout or 5000, math.floor(tonumber(rawWage) or 0)))
    local target = exports.qbx_core:GetPlayerByCitizenId(targetCid)
    local tName = target and getCharName(target, 0) or targetCid
    MySQL.query.await(
        'INSERT INTO `srp_commerce_employees` (`business_id`, `citizenid`, `employee_name`, `role`, `wage`) VALUES (?, ?, ?, ?, ?) ON DUPLICATE KEY UPDATE `role` = VALUES(`role`), `wage` = VALUES(`wage`)',
        { bizId, targetCid, tName, rawRole, wage }
    )
    return { ok = true, message = ('Set %s as %s (suggested wage $%d).'):format(tName, rawRole, wage) }
end)

-- Pay an online registered employee from the persisted authoritative treasury (fails closed if offline)
lib.callback.register('srp_commerce:payWage', function(source, rawBizId, rawTargetCid, rawAmount, clientIdempKey)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:action') then return { ok = false, message = 'Slow down a moment.' } end
    local okB, bizId = exports.srp_security:AssertString(rawBizId, 2, 32)
    local bdef = okB and SRPCommerceConfig.businesses[bizId] or nil
    if not bdef then return { ok = false, message = 'Unknown business.' } end
    local okC, targetCid = exports.srp_security:AssertString(rawTargetCid, 3, 50)
    local okA, amount = exports.srp_security:AssertPositiveInt(tonumber(rawAmount), SRPCommerceConfig.maxWagePayout or 5000)
    if not okC or not okA then return { ok = false, message = 'Invalid employee ID or wage amount.' } end
    local player = exports.qbx_core:GetPlayer(source)
    local actorCid = player and player.PlayerData and player.PlayerData.citizenid
    if not actorCid or getMemberRoleRank(bizId, player, source) < 2 then
        return { ok = false, message = 'Owner or manager permission required.' }
    end
    local target = findOnlinePlayer(nil, targetCid)
    if not target then
        return { ok = false, message = 'Employee must be online to receive direct wage transfer.' }
    end
    local emp = MySQL.single.await('SELECT `role` FROM `srp_commerce_employees` WHERE `business_id` = ? AND `citizenid` = ?', { bizId, targetCid })
    if not emp then
        return { ok = false, message = 'Target citizen is not registered on this business roster.' }
    end

    return withTxLock('wage:' .. bizId, bizId, 'Payroll busy, retry shortly.', function()
        local avail, treasuryMode, jobName, internalBal, errMsg = requireAvailableTreasury(bizId)
        if not avail then
            return { ok = false, treasuryUnavailable = true, treasuryMode = treasuryMode, message = errMsg }
        end
        if treasuryMode == 'internal' and (internalBal or 0) < amount then
            return { ok = false, message = 'Insufficient internal business balance.' }
        end

        local payload = { bizId = bizId, job = jobName or bdef.job, targetCid = targetCid, amount = amount, treasuryMode = treasuryMode }
        local idempKey = makeIdempotencyKey('wage', source, clientIdempKey)
        if not beginJournal(idempKey, 'pay_wage', actorCid, amount, payload) then
            return { ok = false, duplicate = true, message = 'Duplicate wage transfer rejected.' }
        end

        if treasuryMode == 'internal' then
            local debOk = runSqlTx({
                qDebitInternalStrict(bizId, amount),
                { query = 'UPDATE `srp_commerce_tx_journal` SET `status` = ?, `note` = ? WHERE `idempotency_key` = ? AND `status` = ?', values = { 'treasury_debited', 'internal_wage_debited', idempKey, 'pending' } },
            })
            if not debOk then
                updateJournalStep(idempKey, 'compensated', nil, 'insufficient_treasury')
                return { ok = false, message = 'Insufficient business balance.' }
            end
        else
            if not claimStep(idempKey, 'pending', 'debiting_treasury', payload, 'debiting_society_wage') then
                return { ok = false, needsReview = true, message = 'Payroll state conflict.' }
            end
            local dr = callSocietyDebit(jobName, amount, 'Employee Wage', 'Wage to ' .. targetCid, targetCid)
            if dr == 'declined' then
                updateJournalStep(idempKey, 'compensated', nil, 'insufficient_treasury')
                return { ok = false, message = 'Insufficient society business balance.' }
            elseif dr == 'error' then
                escalateToReview(idempKey, 'ambiguous_debiting_treasury_exception', source, payload)
                return { ok = false, needsReview = true, message = 'Society withdrawal status uncertain; flagged for review.' }
            end
            claimStep(idempKey, 'debiting_treasury', 'treasury_debited', payload, 'awaiting_employee_credit')
        end

        local liveTarget = findOnlinePlayer(nil, targetCid)
        if not liveTarget then
            if treasuryMode == 'internal' then
                runSqlTx({ qCreditInternal(bizId, amount), qJournalStatus(idempKey, 'compensated', 'employee_disconnected_before_credit') })
                return { ok = false, compensated = true, message = 'Employee went offline before transfer; treasury restored.' }
            end
            claimStep(idempKey, 'treasury_debited', 'refunding_treasury', payload, 'employee_offline_reversing_society')
            local rr = callSocietyCredit(jobName, amount, 'Wage Reversal', 'Employee offline ' .. idempKey, 'System')
            if rr == 'ok' then
                updateJournalStep(idempKey, 'compensated', nil, 'employee_offline_society_restored')
                return { ok = false, compensated = true, message = 'Employee went offline before transfer; society treasury restored.' }
            end
            escalateToReview(idempKey, 'employee_offline_society_restore_' .. rr, source, payload)
            return { ok = false, needsReview = true, message = 'Employee went offline; treasury reversal queued for review.' }
        end

        if not claimStep(idempKey, 'treasury_debited', 'crediting_employee', payload, 'attempting_employee_bank_credit') then
            return { ok = false, needsReview = true, message = 'Payroll state conflict.' }
        end
        local cr = callPlayerAddMoney(liveTarget, 'bank', amount, 'srp-commerce-wage-' .. bizId)
        if cr == 'declined' then
            if treasuryMode == 'internal' then
                local okRest = runSqlTx({
                    qCreditInternal(bizId, amount),
                    qJournalStatus(idempKey, 'compensated', 'employee_credit_declined_internal_restored'),
                })
                if not okRest then
                    escalateToReview(idempKey, 'employee_credit_declined_internal_restore_failed', source, payload)
                end
                return { ok = false, compensated = okRest, needsReview = not okRest, message = okRest and 'Wage deposit declined; business treasury restored.' or 'Rollback failed; flagged for review.' }
            end
            claimStep(idempKey, 'crediting_employee', 'refunding_treasury', payload, 'employee_credit_declined_reversing_society')
            local rr = callSocietyCredit(jobName, amount, 'Wage Reversal', 'Failed wage ' .. idempKey, 'System')
            if rr == 'ok' then
                updateJournalStep(idempKey, 'compensated', nil, 'employee_credit_declined_society_restored')
                return { ok = false, compensated = true, message = 'Wage deposit failed; society treasury restored.' }
            end
            escalateToReview(idempKey, 'employee_credit_declined_society_restore_' .. rr, source, payload)
            return { ok = false, needsReview = true, message = 'Wage failed and treasury reversal flagged for review.' }
        elseif cr == 'error' then
            escalateToReview(idempKey, 'ambiguous_crediting_employee_exception', source, payload)
            return { ok = false, needsReview = true, message = 'Wage deposit threw an error; flagged for review (not repeated).' }
        end

        runSqlTx({
            qInsertLedger(bizId, 'wage', -amount, actorCid, 'Wage paid to ' .. targetCid, treasuryMode),
            qJournalStatus(idempKey, 'committed', 'ok'),
        })
        return { ok = true, treasuryMode = treasuryMode, message = ('Paid $%d wage to %s (%s treasury).'):format(amount, targetCid, treasuryMode) }
    end)
end)

-- Stage 2: Business places wholesale purchase order from persisted authoritative treasury (fails closed if offline)
lib.callback.register('srp_commerce:createWholesaleOrder', function(source, rawBizId, rawItem, rawQty, clientIdempKey)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:freight') then return { ok = false, message = 'Slow down a moment.' } end
    local okB, bizId = exports.srp_security:AssertString(rawBizId, 2, 32)
    local bdef = okB and SRPCommerceConfig.businesses[bizId] or nil
    if not bdef then return { ok = false, message = 'Unknown business.' } end
    local okI, itemName = exports.srp_security:AssertString(rawItem, 2, 48)
    local rdef = okI and SRPCommerceConfig.rawItems[itemName] or nil
    if not rdef then return { ok = false, message = 'Unknown wholesale commodity.' } end
    local okQ, qty = exports.srp_security:AssertPositiveInt(tonumber(rawQty), SRPCommerceConfig.maxOrderQty or 40)
    if not okQ then return { ok = false, message = 'Order quantity must be 1–40.' } end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid or getMemberRoleRank(bizId, player, source) < 2 then
        return { ok = false, message = 'Owner or manager permission required to place wholesale orders.' }
    end

    local wholesaleCost = qty * rdef.wholesalePrice
    local deliveryFee = (SRPCommerceConfig.freightDepot.baseDeliveryFee or 320) + (qty * (SRPCommerceConfig.freightDepot.perUnitDeliveryFee or 22))

    return withTxLock('order:' .. bizId .. ':' .. itemName, bizId, 'Order already processing.', function()
        local avail, treasuryMode, jobName, internalBal, errMsg = requireAvailableTreasury(bizId)
        if not avail then
            return { ok = false, treasuryUnavailable = true, treasuryMode = treasuryMode, message = errMsg }
        end
        local stkRow = MySQL.single.await('SELECT `quantity` FROM `srp_commerce_stock` WHERE `owner_id` = ? AND `item_name` = ?', { SRPCommerceConfig.distributorId, itemName })
        if (stkRow and tonumber(stkRow.quantity) or 0) < qty then
            return { ok = false, message = ('Insufficient distributor stock for %dx %s. Ask farmers to supply or use low-pop fallback.'):format(qty, rdef.label) }
        end
        if treasuryMode == 'internal' and (internalBal or 0) < wholesaleCost then
            return { ok = false, message = ('Insufficient internal balance (need $%d wholesale).'):format(wholesaleCost) }
        end

        local payload = { bizId = bizId, job = jobName or bdef.job, stockOwner = SRPCommerceConfig.distributorId, item = itemName, qty = qty, amount = wholesaleCost, treasuryMode = treasuryMode }
        local idempKey = makeIdempotencyKey('order', source, clientIdempKey)
        if not beginJournal(idempKey, 'wholesale_order', cid, wholesaleCost, payload) then
            return { ok = false, duplicate = true, message = 'Duplicate wholesale order rejected.' }
        end

        if treasuryMode == 'internal' then
            local reservedAndPaid = runSqlTx({
                qReserveStockStrict(SRPCommerceConfig.distributorId, itemName, qty),
                qDebitInternalStrict(bizId, wholesaleCost),
                { query = 'UPDATE `srp_commerce_tx_journal` SET `status` = ?, `note` = ? WHERE `idempotency_key` = ? AND `status` = ?', values = { 'treasury_debited', 'internal_stock_and_balance_reserved', idempKey, 'pending' } },
            })
            if not reservedAndPaid then
                updateJournalStep(idempKey, 'compensated', nil, 'insufficient_stock_or_treasury')
                return { ok = false, message = ('Unable to reserve %dx %s and $%d internal balance.'):format(qty, rdef.label, wholesaleCost) }
            end
        else
            local reserved = runSqlTx({
                qReserveStockStrict(SRPCommerceConfig.distributorId, itemName, qty),
                { query = 'UPDATE `srp_commerce_tx_journal` SET `status` = ?, `note` = ? WHERE `idempotency_key` = ? AND `status` = ?', values = { 'stock_reserved', 'distributor_stock_reserved', idempKey, 'pending' } },
            })
            if not reserved then
                updateJournalStep(idempKey, 'compensated', nil, 'insufficient_distributor_stock')
                return { ok = false, message = ('Insufficient distributor stock for %dx %s. Ask farmers to supply or use low-pop fallback.'):format(qty, rdef.label) }
            end
            if not claimStep(idempKey, 'stock_reserved', 'debiting_treasury', payload, 'debiting_society_wholesale') then
                return { ok = false, needsReview = true, message = 'Wholesale order state conflict.' }
            end
            local dr = callSocietyDebit(jobName, wholesaleCost, 'Wholesale Order', ('%dx %s'):format(qty, rdef.label), 'Regional Distributor')
            if dr == 'declined' then
                runSqlTx({
                    qRestoreStock(SRPCommerceConfig.distributorId, itemName, qty),
                    qJournalStatus(idempKey, 'compensated', 'insufficient_treasury'),
                })
                return { ok = false, message = ('Insufficient society balance (need $%d wholesale).'):format(wholesaleCost) }
            elseif dr == 'error' then
                escalateToReview(idempKey, 'ambiguous_debiting_treasury_exception', source, payload)
                return { ok = false, needsReview = true, message = 'Society debit status uncertain; flagged for reconciliation.' }
            end
            claimStep(idempKey, 'debiting_treasury', 'treasury_debited', payload, 'wholesale_paid')
        end

        local needsCert = qty > (SRPCommerceConfig.freightDepot.certFeeTierThreshold or 20) and 1 or 0
        local contractId = MySQL.insert.await(
            'INSERT INTO `srp_commerce_freight` (`journal_key`, `business_id`, `item_name`, `quantity`, `delivery_fee`, `status`, `requires_cert`, `created_by_cid`) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            { idempKey, bizId, itemName, qty, deliveryFee, 'open', needsCert, cid }
        )
        if not contractId or tonumber(contractId) == nil or tonumber(contractId) <= 0 then
            if treasuryMode == 'internal' then
                local rolled = runSqlTx({
                    qRestoreStock(SRPCommerceConfig.distributorId, itemName, qty),
                    qCreditInternal(bizId, wholesaleCost),
                    qJournalStatus(idempKey, 'compensated', 'freight_insert_failed'),
                })
                return { ok = false, compensated = rolled, message = 'Failed to create freight contract (order rolled back).' }
            end
            claimStep(idempKey, 'treasury_debited', 'refunding_treasury', payload, 'freight_insert_failed_reversing_society')
            local rr = callSocietyCredit(jobName, wholesaleCost, 'Wholesale Refund', 'Freight post failed ' .. idempKey, 'System')
            if rr == 'ok' then
                runSqlTx({
                    qRestoreStock(SRPCommerceConfig.distributorId, itemName, qty),
                    qJournalStatus(idempKey, 'compensated', 'freight_insert_failed_society_restored'),
                })
                return { ok = false, compensated = true, message = 'Failed to create freight contract (society order rolled back).' }
            end
            escalateToReview(idempKey, 'freight_insert_failed_society_restore_' .. rr, source, payload)
            return { ok = false, needsReview = true, message = 'Freight insert failed and reversal flagged for review.' }
        end

        runSqlTx({
            qInsertLedger(bizId, 'wholesale', -wholesaleCost, cid, ('Ordered %dx %s (freight #%s)'):format(qty, rdef.label, tostring(contractId)), treasuryMode),
            qJournalStatus(idempKey, 'committed', 'ok'),
        })
        logTelemetry('sink', 'commerce_wholesale_' .. itemName, wholesaleCost, cid, false)
        return {
            ok = true,
            contractId = contractId,
            wholesaleCost = wholesaleCost,
            deliveryFee = deliveryFee,
            treasuryMode = treasuryMode,
            message = ('Posted freight #%d: %dx %s -> %s (wholesale $%d paid from %s; driver fee $%d).'):format(contractId, qty, rdef.label, bdef.label, wholesaleCost, treasuryMode, deliveryFee),
        }
    end)
end)

-- Stage 3: Freight Exchange (/freight) linking driver haul contracts directly to wholesale inventory
lib.callback.register('srp_commerce:getFreightBoard', function(source)
    if not isEnabled() then return { enabled = false, message = 'Freight exchange is currently disabled.' } end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid or nil
    local rows = MySQL.query.await(
        'SELECT `id`, `business_id`, `item_name`, `quantity`, `delivery_fee`, `status`, `requires_cert`, `driver_cid`, `driver_name` FROM `srp_commerce_freight` WHERE `status` IN (?, ?) ORDER BY `id` ASC LIMIT 30',
        { 'open', 'accepted' }
    ) or {}
    local driverRow = cid and MySQL.single.await('SELECT `completed_runs`, `reputation`, `total_earned` FROM `srp_commerce_drivers` WHERE `citizenid` = ?', { cid }) or nil
    local runs = driverRow and tonumber(driverRow.completed_runs) or 0
    local tier = resolveDriverTier(runs)
    local certified = hasFreightCert(source)
    local _, isCoop = exports.srp_groups:GetEffectiveJobMultiplier(source)
    local list = {}
    for i = 1, #rows do
        local r = rows[i]
        local bdef = SRPCommerceConfig.businesses[r.business_id]
        local rdef = SRPCommerceConfig.rawItems[r.item_name]
        list[#list + 1] = {
            id = tonumber(r.id),
            businessId = r.business_id,
            businessLabel = bdef and bdef.label or r.business_id,
            itemName = r.item_name,
            itemLabel = rdef and rdef.label or r.item_name,
            quantity = tonumber(r.quantity) or 0,
            deliveryFee = tonumber(r.delivery_fee) or 0,
            status = r.status,
            requiresCert = tonumber(r.requires_cert) == 1,
            driverCid = r.driver_cid,
            driverName = r.driver_name,
            destCoords = bdef and { x = bdef.coords.x, y = bdef.coords.y, z = bdef.coords.z } or nil,
        }
    end
    return {
        enabled = true,
        viewerCid = cid,
        certified = certified,
        inConvoy = isCoop == true,
        driver = { runs = runs, reputation = driverRow and tonumber(driverRow.reputation) or 0, totalEarned = driverRow and tonumber(driverRow.total_earned) or 0, tierLabel = tier.label, tierMult = tier.repBonusMult },
        contracts = list,
    }
end)

lib.callback.register('srp_commerce:acceptContract', function(source, rawContractId)
    if not isEnabled() then return { ok = false, message = 'Freight exchange is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:freight') then return { ok = false, message = 'Slow down a moment.' } end
    local okId, contractId = exports.srp_security:AssertPositiveInt(tonumber(rawContractId))
    if not okId then return { ok = false, message = 'Invalid contract ID.' } end
    local nearDepot = exports.srp_security:AssertNearCoords(source, SRPCommerceConfig.freightDepot.coords, SRPCommerceConfig.interactRadius + 8.0)
        or exports.srp_security:AssertNearCoords(source, SRPCommerceConfig.distributor.coords, SRPCommerceConfig.interactRadius + 8.0)
    if not nearDepot then
        return { ok = false, message = 'Pick up freight at the Port Freight Exchange or Regional Distributor.' }
    end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    local row = MySQL.single.await('SELECT `id`, `business_id`, `status`, `requires_cert` FROM `srp_commerce_freight` WHERE `id` = ?', { contractId })
    if not row or row.status ~= 'open' then
        return { ok = false, message = 'Contract is no longer available.' }
    end
    if tonumber(row.requires_cert) == 1 then
        local hasCert, certSystemReady = hasFreightCert(source)
        if certSystemReady and not hasCert then
            return { ok = false, message = 'Heavy freight (>20 units) requires the Commercial Freight certification (/certs).' }
        end
    end

    local dName = getCharName(player, source)
    local updated = MySQL.update.await(
        'UPDATE `srp_commerce_freight` SET `status` = ?, `driver_cid` = ?, `driver_name` = ? WHERE `id` = ? AND `status` = ?',
        { 'accepted', cid, dName, contractId, 'open' }
    )
    if (tonumber(updated) or 0) ~= 1 then
        return { ok = false, message = 'Another driver already accepted that contract.' }
    end
    local bdef = SRPCommerceConfig.businesses[row.business_id]
    return {
        ok = true,
        contractId = contractId,
        businessId = row.business_id,
        businessLabel = bdef and bdef.label or row.business_id,
        destCoords = bdef and { x = bdef.coords.x, y = bdef.coords.y, z = bdef.coords.z } or nil,
        message = ('Accepted freight #%d — deliver to %s!'):format(contractId, bdef and bdef.label or row.business_id),
    }
end)

lib.callback.register('srp_commerce:completeContract', function(source, rawContractId)
    if not isEnabled() then return { ok = false, message = 'Freight exchange is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:freight') then return { ok = false, message = 'Slow down a moment.' } end
    local okId, contractId = exports.srp_security:AssertPositiveInt(tonumber(rawContractId))
    if not okId then return { ok = false, message = 'Invalid contract ID.' } end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    return withTxLock('freight:' .. tostring(contractId), nil, 'Delivery completion in progress.', function()
        local row = MySQL.single.await(
            'SELECT `id`, `business_id`, `item_name`, `quantity`, `delivery_fee`, `status`, `driver_cid` FROM `srp_commerce_freight` WHERE `id` = ?',
            { contractId }
        )
        if not row or row.status ~= 'accepted' or row.driver_cid ~= cid then
            return { ok = false, message = 'You do not have this freight contract active.' }
        end
        local bdef = SRPCommerceConfig.businesses[row.business_id]
        if not bdef or not exports.srp_security:AssertNearCoords(source, bdef.coords, SRPCommerceConfig.interactRadius + 8.0) then
            return { ok = false, message = ('Deliver closer to %s to sign off the manifest.'):format(bdef and bdef.label or row.business_id) }
        end

        local qty = tonumber(row.quantity) or 0
        local driverRow = MySQL.single.await('SELECT `completed_runs` FROM `srp_commerce_drivers` WHERE `citizenid` = ?', { cid })
        local tier = resolveDriverTier(driverRow and driverRow.completed_runs or 0)
        local jobMult, isCoop = exports.srp_groups:GetEffectiveJobMultiplier(source)
        local hasCert = hasFreightCert(source)
        local certMult = hasCert and (SRPCommerceConfig.freightDepot.certifiedBonusMult or 1.15) or 1.0
        local payout = math.max(1, math.floor(((tonumber(row.delivery_fee) or 320) * jobMult * tier.repBonusMult * certMult) + 0.5))

        local idempKey = 'freight_done:' .. tostring(contractId)
        local payload = { contractId = contractId, bizId = row.business_id, item = row.item_name, qty = qty, amount = payout }
        if not beginJournal(idempKey, 'freight_complete', cid, payout, payload) then
            return { ok = false, duplicate = true, message = 'Contract completion already settled.' }
        end

        -- Atomic DB-only settlement: close contract + add business stock + update driver stats + checkpoint journal.
        local delivered = runSqlTx({
            {
                query = "UPDATE `srp_commerce_freight` SET `status` = IF(`status` = 'accepted' AND `driver_cid` = ?, 'completed', NULL), `completed_at` = CURRENT_TIMESTAMP WHERE `id` = ?",
                values = { cid, contractId },
            },
            qUpsertStock(row.business_id, row.item_name, qty, 0),
            {
                query = 'INSERT INTO `srp_commerce_drivers` (`citizenid`, `completed_runs`, `reputation`, `total_earned`) VALUES (?, 1, ?, ?) ON DUPLICATE KEY UPDATE `completed_runs` = `completed_runs` + 1, `reputation` = `reputation` + VALUES(`reputation`), `total_earned` = `total_earned` + VALUES(`total_earned`)',
                values = { cid, math.max(10, qty), payout },
            },
            qJournalStatus(idempKey, 'stock_delivered', 'awaiting_driver_payout', payload),
        })
        if not delivered then
            updateJournalStep(idempKey, 'compensated', nil, 'contract_atomic_delivery_failed')
            return { ok = false, message = 'Contract already completed or could not be delivered.' }
        end

        local payOutcome = settlePlayerPayoutGuarded({
            idempKey = idempKey,
            srcHint = source,
            citizenid = cid,
            account = 'bank',
            amount = payout,
            reason = 'srp-commerce-freight-' .. contractId,
            fromStatus = 'stock_delivered',
            intentStatus = 'crediting_driver',
            paidStatus = 'committed',
            queuedStatus = 'refund_queued',
            notePrefix = 'driver_payout',
            payload = payload,
        })
        if payOutcome == 'needs_review' then
            return { ok = false, needsReview = true, message = 'Cargo delivered, but bank payout status is uncertain; flagged for reconciliation.' }
        end
        logTelemetry('faucet', 'commerce_freight_delivery', payout, cid, isCoop)
        if GetResourceState('srp_civic_rep') == 'started' then
            pcall(function() exports.srp_civic_rep:RecordPositiveAction(source, 'freight_delivery', 10) end)
        end
        local payNote = payOutcome == 'queued_offline' and ' (payout queued — claim via /commerce)' or ' bank'
        return {
            ok = true,
            payout = payout,
            payoutOutcome = payOutcome,
            isCoop = isCoop,
            tier = tier.label,
            message = ('Delivered %dx %s to %s! Earned $%d%s%s.'):format(qty, row.item_name, bdef.label, payout, payNote, isCoop and ' [convoy bonus]' or ''),
        }
    end)
end)

lib.callback.register('srp_commerce:cancelContract', function(source, rawContractId)
    if not isEnabled() then return { ok = false, message = 'Freight exchange is currently disabled.' } end
    local okId, contractId = exports.srp_security:AssertPositiveInt(tonumber(rawContractId))
    if not okId then return { ok = false, message = 'Invalid contract ID.' } end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end
    return withTxLock('freight:' .. tostring(contractId), nil, 'Contract busy, retry shortly.', function()
        local updated = MySQL.update.await(
            'UPDATE `srp_commerce_freight` SET `status` = ?, `driver_cid` = NULL, `driver_name` = NULL WHERE `id` = ? AND `status` = ? AND `driver_cid` = ?',
            { 'open', contractId, 'accepted', cid }
        )
        if (tonumber(updated) or 0) ~= 1 then
            return { ok = false, message = 'Cannot release this contract.' }
        end
        return { ok = true, message = ('Released freight #%d back to the open board.'):format(contractId) }
    end)
end)

-- Stage 4: Set retail storefront price within server-clamped min/max limits
lib.callback.register('srp_commerce:setItemPrice', function(source, rawBizId, rawItem, rawPrice)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:action') then return { ok = false, message = 'Slow down a moment.' } end
    local okB, bizId = exports.srp_security:AssertString(rawBizId, 2, 32)
    local okI, itemName = exports.srp_security:AssertString(rawItem, 2, 48)
    local recipe = okI and SRPCommerceConfig.recipes[itemName] or nil
    if not okB or not recipe or recipe.business ~= bizId then
        return { ok = false, message = 'Invalid item for this business.' }
    end
    local player = exports.qbx_core:GetPlayer(source)
    if getMemberRoleRank(bizId, player, source) < 2 then
        return { ok = false, message = 'Owner or manager permission required.' }
    end
    local okP, reqPrice = exports.srp_security:AssertPositiveInt(math.floor(tonumber(rawPrice) or 0), recipe.maxPrice * 4)
    if not okP then return { ok = false, message = 'Enter a valid integer price.' } end
    if reqPrice < recipe.minPrice or reqPrice > recipe.maxPrice then
        return { ok = false, message = ('Price must stay between $%d and $%d.'):format(recipe.minPrice, recipe.maxPrice) }
    end
    MySQL.query.await(
        'INSERT INTO `srp_commerce_stock` (`owner_id`, `item_name`, `quantity`, `unit_price`) VALUES (?, ?, 0, ?) ON DUPLICATE KEY UPDATE `unit_price` = VALUES(`unit_price`)',
        { bizId, itemName, reqPrice }
    )
    return { ok = true, price = reqPrice, message = ('Updated %s price to $%d.'):format(recipe.label, reqPrice) }
end)

-- Stage 4b: Restaurant prepares finished retail products atomically inside a single SQL transaction
lib.callback.register('srp_commerce:prepareProduct', function(source, rawBizId, rawItem, rawBatches)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:action') then return { ok = false, message = 'Slow down a moment.' } end
    local okB, bizId = exports.srp_security:AssertString(rawBizId, 2, 32)
    local bdef = okB and SRPCommerceConfig.businesses[bizId] or nil
    local okI, itemName = exports.srp_security:AssertString(rawItem, 2, 48)
    local recipe = okI and SRPCommerceConfig.recipes[itemName] or nil
    if not bdef or not recipe or recipe.business ~= bizId then
        return { ok = false, message = 'Invalid recipe for this business.' }
    end
    local okN, batches = exports.srp_security:AssertPositiveInt(tonumber(rawBatches) or 1, SRPCommerceConfig.maxBatchPrep or 10)
    if not okN then return { ok = false, message = 'Batch count must be 1–10.' } end
    if not exports.srp_security:AssertNearCoords(source, bdef.coords, SRPCommerceConfig.interactRadius) then
        return { ok = false, message = ('Stand inside %s to prepare stock.'):format(bdef.label) }
    end
    local player = exports.qbx_core:GetPlayer(source)
    if getMemberRoleRank(bizId, player, source) < 1 then
        return { ok = false, message = 'You must be an employee of this business to prepare stock.' }
    end

    return withTxLock('prep:' .. bizId, bizId, 'Kitchen prep busy, retry shortly.', function()
        local bizRow = MySQL.single.await('SELECT `tier` FROM `srp_commerce_businesses` WHERE `business_id` = ?', { bizId })
        local bizTier = math.max(1, tonumber(bizRow and bizRow.tier) or 1)
        local minTier = recipe.minTier or 1
        if bizTier < minTier then
            return { ok = false, message = ('Requires Business Tier %d to prepare %s (currently Tier %d). Upgrade your business in /biz!'):format(minTier, recipe.label, bizTier) }
        end
        local tierDef = getBusinessTierDef(bizTier)
        local stmts = {}
        for i = 1, #recipe.inputs do
            local inp = recipe.inputs[i]
            local need = inp.qty * batches
            local row = MySQL.single.await('SELECT `quantity` FROM `srp_commerce_stock` WHERE `owner_id` = ? AND `item_name` = ?', { bizId, inp.item })
            if (row and tonumber(row.quantity) or 0) < need then
                return { ok = false, message = ('Not enough %s in business storage (need %d). Order wholesale freight!'):format(inp.item, need) }
            end
            stmts[#stmts + 1] = qReserveStockStrict(bizId, inp.item, need)
        end
        local bonusPerBatch = tierDef.prepBonus or 0
        local produced = batches * ((recipe.outputQty or 1) + bonusPerBatch)
        stmts[#stmts + 1] = qUpsertStock(bizId, itemName, produced, recipe.defaultPrice)
        if not runSqlTx(stmts) then
            return { ok = false, message = 'Not enough ingredients in business storage; prep rolled back cleanly.' }
        end
        if GetResourceState('srp_skills') == 'started' then
            pcall(function() exports.srp_skills:AddXP(source, 'crafting', batches * 12) end)
        end
        local bonusNote = bonusPerBatch > 0 and (' [Tier ' .. bizTier .. ' +' .. (bonusPerBatch * batches) .. ' bonus]') or ''
        return {
            ok = true,
            produced = produced,
            message = ('Prepared %dx %s and stocked the storefront%s.'):format(produced, recipe.label, bonusNote),
        }
    end)
end)

-- Stage 5: Customer purchases prepared item — intent-checkpointed WAL & persisted single treasury (fails closed if offline)
lib.callback.register('srp_commerce:buyFromStorefront', function(source, rawBizId, rawItem, rawQty, clientIdempKey)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:action') then return { ok = false, message = 'Slow down a moment.' } end
    local okB, bizId = exports.srp_security:AssertString(rawBizId, 2, 32)
    local bdef = okB and SRPCommerceConfig.businesses[bizId] or nil
    local okI, itemName = exports.srp_security:AssertString(rawItem, 2, 48)
    local recipe = okI and SRPCommerceConfig.recipes[itemName] or nil
    if not bdef or not recipe or recipe.business ~= bizId then
        return { ok = false, message = 'Item is not sold at this storefront.' }
    end
    local okQ, qty = exports.srp_security:AssertPositiveInt(tonumber(rawQty) or 1, SRPCommerceConfig.maxPurchaseQty or 10)
    if not okQ then return { ok = false, message = 'Quantity must be 1–10.' } end
    if not exports.srp_security:AssertNearCoords(source, bdef.coords, SRPCommerceConfig.interactRadius) then
        return { ok = false, message = ('Move closer to %s to purchase.'):format(bdef.label) }
    end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    return withTxLock('stock:' .. bizId .. ':' .. itemName, bizId, 'Checkout busy for this item; retry shortly.', function()
        local availTreasury, treasuryMode, jobName, _, errMsg = requireAvailableTreasury(bizId)
        if not availTreasury then
            return { ok = false, treasuryUnavailable = true, treasuryMode = treasuryMode, message = errMsg }
        end
        local stockRow = MySQL.single.await(
            'SELECT `quantity`, `unit_price` FROM `srp_commerce_stock` WHERE `owner_id` = ? AND `item_name` = ?',
            { bizId, itemName }
        )
        local avail = stockRow and tonumber(stockRow.quantity) or 0
        if avail < qty then
            return { ok = false, message = ('Out of stock (%d available).'):format(avail) }
        end
        local unitPrice = stockRow and tonumber(stockRow.unit_price) or recipe.defaultPrice
        if unitPrice < recipe.minPrice or unitPrice > recipe.maxPrice then
            unitPrice = recipe.defaultPrice
        end
        local totalCost = unitPrice * qty

        if not exports.ox_inventory:CanCarryItem(source, itemName, qty) then
            return { ok = false, message = 'Your inventory is too full.' }
        end

        local buyerName = getCharName(player, source)
        local payload = { bizId = bizId, job = jobName or bdef.job, stockOwner = bizId, item = itemName, qty = qty, unitPrice = unitPrice, amount = totalCost, treasuryMode = treasuryMode, payAccount = 'cash' }
        local idempKey = makeIdempotencyKey('buy', source, clientIdempKey)
        if not beginJournal(idempKey, 'storefront_buy', cid, totalCost, payload) then
            return { ok = false, duplicate = true, message = 'Duplicate transaction rejected.' }
        end

        -- Step A (atomic DB-only tx): decrement storefront stock & checkpoint stock_reserved together
        local reserved = runSqlTx({
            qReserveStockStrict(bizId, itemName, qty),
            { query = 'UPDATE `srp_commerce_tx_journal` SET `status` = ?, `note` = ? WHERE `idempotency_key` = ? AND `status` = ?', values = { 'stock_reserved', 'stock_decremented', idempKey, 'pending' } },
        })
        if not reserved then
            updateJournalStep(idempKey, 'compensated', nil, 'insufficient_stock_race')
            return { ok = false, message = 'Stock sold out before checkout completed.' }
        end

        -- Step B (intent-guarded external debit): cash preferred, fallback bank
        if not claimStep(idempKey, 'stock_reserved', 'debiting_customer', payload, 'attempting_customer_debit') then
            return { ok = false, needsReview = true, message = 'Checkout state conflict.' }
        end
        local payAccount = 'cash'
        local deb = callPlayerRemoveMoney(player, 'cash', totalCost, 'srp-store-' .. bizId)
        if deb == 'declined' then
            payAccount = 'bank'
            deb = callPlayerRemoveMoney(player, 'bank', totalCost, 'srp-store-' .. bizId)
        end
        if deb == 'declined' then
            runSqlTx({
                qRestoreStock(bizId, itemName, qty),
                qJournalStatus(idempKey, 'compensated', 'insufficient_funds'),
            })
            return { ok = false, message = ('Need $%d (cash or bank).'):format(totalCost) }
        elseif deb == 'error' then
            escalateToReview(idempKey, 'ambiguous_debiting_customer_exception', source, payload)
            return { ok = false, needsReview = true, message = 'Payment status uncertain; flagged for reconciliation.' }
        end
        payload.payAccount = payAccount
        claimStep(idempKey, 'debiting_customer', 'customer_debited', payload, 'debited_' .. payAccount)

        -- Step C (intent-guarded external item grant): ensure exact same character is still loaded
        local liveBuyer = findOnlinePlayer(source, cid)
        if not liveBuyer then
            runSqlTx({
                qRestoreStock(bizId, itemName, qty),
                qQueueRefund(idempKey, cid, 'bank', totalCost, 'srp-store-refund-' .. bizId),
                qJournalStatus(idempKey, 'refund_queued', 'buyer_changed_before_grant_refund_queued', payload),
            })
            return { ok = false, compensated = true, refundQueued = true, message = 'Character session changed; refund queued safely.' }
        end
        if not claimStep(idempKey, 'customer_debited', 'granting_item', payload, 'attempting_item_grant') then
            return { ok = false, needsReview = true, message = 'Checkout state conflict.' }
        end
        local gr = callInventoryAdd(source, itemName, qty)
        if gr == 'declined' then
            local restOk = runSqlTx({
                qRestoreStock(bizId, itemName, qty),
                qJournalStatus(idempKey, 'customer_debited', 'additem_declined_stock_restored', payload),
            })
            if not restOk then
                escalateToReview(idempKey, 'additem_declined_stock_restore_tx_failed', source, payload)
                return { ok = false, needsReview = true, message = 'Item delivery failed and stock restore flagged for reconciliation.' }
            end
            local refOut = settlePlayerPayoutGuarded({
                idempKey = idempKey,
                srcHint = source,
                citizenid = cid,
                account = payAccount,
                amount = totalCost,
                reason = 'srp-store-refund-' .. bizId,
                fromStatus = 'customer_debited',
                intentStatus = 'refunding_customer',
                paidStatus = 'compensated',
                queuedStatus = 'refund_queued',
                notePrefix = 'additem_failed',
                payload = payload,
            })
            if refOut == 'queued_offline' then
                return { ok = false, compensated = true, refundQueued = true, message = 'Could not deliver item; refund queued for safe bank claim.' }
            elseif refOut == 'needs_review' then
                return { ok = false, needsReview = true, message = 'Item delivery failed and refund status flagged for reconciliation.' }
            end
            return { ok = false, compensated = true, message = 'Could not deliver item to inventory (payment refunded).' }
        elseif gr == 'error' then
            escalateToReview(idempKey, 'ambiguous_granting_item_exception', source, payload)
            return { ok = false, needsReview = true, message = 'Inventory delivery interrupted; flagged for reconciliation.' }
        end
        claimStep(idempKey, 'granting_item', 'item_granted', payload, 'awaiting_treasury_credit')

        -- Step D: credit the SINGLE persisted authoritative treasury (internal is fully atomic in SQL; society is intent-guarded)
        if treasuryMode == 'internal' then
            local committed = runSqlTx({
                qCreditInternal(bizId, totalCost),
                { query = 'UPDATE `srp_commerce_businesses` SET `reputation` = `reputation` + ? WHERE `business_id` = ?', values = { qty * 2, bizId } },
                qInsertLedger(bizId, 'income', totalCost, cid, ('Sold %dx %s @ $%d'):format(qty, recipe.label, unitPrice), 'internal'),
                qJournalStatus(idempKey, 'committed', 'ok_internal'),
            })
            if not committed then
                return { ok = false, needsReview = true, message = 'Treasury settlement delayed; queued for automatic recovery.' }
            end
        else
            if not claimStep(idempKey, 'item_granted', 'crediting_treasury', payload, 'attempting_society_sale_credit') then
                return { ok = false, needsReview = true, message = 'Checkout state conflict.' }
            end
            local cr = callSocietyCredit(jobName, totalCost, 'Commerce Sale', ('%dx %s'):format(qty, recipe.label), buyerName)
            if cr == 'declined' then
                local stillHere = findOnlinePlayer(source, cid)
                local claw = 'declined'
                if stillHere then
                    claimStep(idempKey, 'crediting_treasury', 'clawing_back_item', payload, 'reversing_item_after_society_decline')
                    claw = callInventoryRemove(source, itemName, qty)
                end
                if claw == 'ok' then
                    local restOk = runSqlTx({
                        qRestoreStock(bizId, itemName, qty),
                        qJournalStatus(idempKey, 'customer_debited', 'society_declined_item_clawed_back', payload),
                    })
                    if not restOk then
                        escalateToReview(idempKey, 'clawback_stock_restore_tx_failed', source, payload)
                        return { ok = false, needsReview = true, message = 'Item returned, but stock/refund restore flagged for reconciliation.' }
                    end
                    local refOut = settlePlayerPayoutGuarded({
                        idempKey = idempKey,
                        srcHint = source,
                        citizenid = cid,
                        account = payAccount,
                        amount = totalCost,
                        reason = 'srp-store-creditfail-' .. bizId,
                        fromStatus = 'customer_debited',
                        intentStatus = 'refunding_customer',
                        paidStatus = 'compensated',
                        queuedStatus = 'refund_queued',
                        notePrefix = 'treasury_declined_reversed',
                        payload = payload,
                    })
                    if refOut == 'needs_review' then
                        return { ok = false, needsReview = true, message = 'Society declined sale and refund flagged for review.' }
                    end
                    return { ok = false, compensated = true, refundQueued = refOut == 'queued_offline', message = 'Business society treasury unavailable; purchase cleanly reversed.' }
                end
                escalateToReview(idempKey, 'society_credit_declined_clawback_' .. claw, source, { totalCost = totalCost, mode = 'society' })
                return { ok = false, needsReview = true, message = 'Treasury settlement delayed and flagged for reconciliation.' }
            elseif cr == 'error' then
                escalateToReview(idempKey, 'ambiguous_crediting_treasury_exception', source, { totalCost = totalCost, mode = 'society' })
                return { ok = false, needsReview = true, message = 'Treasury deposit uncertain; flagged for reconciliation.' }
            end

            runSqlTx({
                { query = 'UPDATE `srp_commerce_businesses` SET `reputation` = `reputation` + ? WHERE `business_id` = ?', values = { qty * 2, bizId } },
                qInsertLedger(bizId, 'income', totalCost, cid, ('Sold %dx %s @ $%d'):format(qty, recipe.label, unitPrice), 'society'),
                qJournalStatus(idempKey, 'committed', 'ok_society'),
            })
        end

        return {
            ok = true,
            idempotencyKey = idempKey,
            totalCost = totalCost,
            treasuryMode = treasuryMode,
            message = ('Bought %dx %s for $%d (%s).'):format(qty, recipe.label, totalCost, payAccount),
        }
    end)
end)

-- Claim queued offline refunds using intermediate 'claiming' intent state.
-- Definitive bank decline returns rows to 'pending'; thrown exception or crash leaves them for 'needs_review'.
lib.callback.register('srp_commerce:claimPendingRefunds', function(source)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:action') then return { ok = false, message = 'Slow down.' } end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid then return { ok = false, message = 'Character not loaded.' } end

    return withTxLock('refund:' .. cid, nil, 'Refund claim in progress.', function()
        local rows = MySQL.query.await(
            'SELECT `id`, `amount`, `reason` FROM `srp_commerce_pending_refunds` WHERE `citizenid` = ? AND `status` = ?',
            { cid, 'pending' }
        ) or {}
        if #rows == 0 then
            return { ok = false, message = 'No pending commerce refunds.' }
        end
        local claimedIds = {}
        local total = 0
        for i = 1, #rows do
            local rid = tonumber(rows[i].id)
            local amt = math.floor(tonumber(rows[i].amount) or 0)
            if rid and amt > 0 then
                local upd = MySQL.update.await(
                    'UPDATE `srp_commerce_pending_refunds` SET `status` = ? WHERE `id` = ? AND `citizenid` = ? AND `status` = ?',
                    { 'claiming', rid, cid, 'pending' }
                )
                if (tonumber(upd) or 0) == 1 then
                    claimedIds[#claimedIds + 1] = rid
                    total = total + amt
                end
            end
        end
        if total <= 0 then
            return { ok = false, message = 'No pending commerce refunds.' }
        end

        local addRes = callPlayerAddMoney(player, 'bank', total, 'srp-commerce-refund-claim')
        if addRes == 'declined' then
            local stmts = {}
            for i = 1, #claimedIds do
                stmts[#stmts + 1] = {
                    query = 'UPDATE `srp_commerce_pending_refunds` SET `status` = ?, `claimed_at` = NULL WHERE `id` = ? AND `status` = ?',
                    values = { 'pending', claimedIds[i], 'claiming' },
                }
            end
            runSqlTx(stmts)
            return { ok = false, message = 'Bank transfer failed; queued refunds preserved.' }
        elseif addRes == 'error' then
            local stmts = {}
            for i = 1, #claimedIds do
                stmts[#stmts + 1] = {
                    query = 'UPDATE `srp_commerce_pending_refunds` SET `status` = ? WHERE `id` = ? AND `status` = ?',
                    values = { 'needs_review', claimedIds[i], 'claiming' },
                }
            end
            runSqlTx(stmts)
            logAudit('critical', 'refund_claim_exception', source, { cid = cid, total = total, count = #claimedIds })
            return { ok = false, needsReview = true, message = 'Refund transfer outcome uncertain; flagged for admin review (not duplicated).' }
        end

        local doneStmts = {}
        for i = 1, #claimedIds do
            doneStmts[#doneStmts + 1] = {
                query = 'UPDATE `srp_commerce_pending_refunds` SET `status` = ?, `claimed_at` = CURRENT_TIMESTAMP WHERE `id` = ? AND `status` = ?',
                values = { 'claimed', claimedIds[i], 'claiming' },
            }
        end
        runSqlTx(doneStmts)
        return { ok = true, amount = total, count = #claimedIds, message = ('Claimed $%d in queued commerce refunds/payouts!'):format(total) }
    end)
end)

-- Admin-triggered WAL journal reconciliation pass
lib.callback.register('srp_commerce:reconcileJournal', function(source)
    if not exports.srp_security:AssertAdmin(source, 'admin') then
        return { ok = false, message = 'Admin permission required.' }
    end
    return recoverPendingTransactions()
end)

-- Admin-triggered explicit, audited business treasury ownership migration
lib.callback.register('srp_commerce:migrateTreasury', function(source, rawBizId, rawTargetMode, rawReason)
    if not exports.srp_security:AssertAdmin(source, 'admin') then
        exports.srp_security:RecordViolation(source, 'commerce_unauthorized_migration', { bizId = tostring(rawBizId) }, 'high')
        return { ok = false, message = 'Admin permission required.' }
    end
    local okB, bizId = exports.srp_security:AssertString(rawBizId, 2, 32)
    local okM, targetMode = exports.srp_security:AssertString(rawTargetMode, 7, 16)
    if not okB or not okM then
        return { ok = false, message = 'Invalid business ID or target treasury mode.' }
    end
    local player = exports.qbx_core:GetPlayer(source)
    local actorCid = player and player.PlayerData and player.PlayerData.citizenid or ('ADMIN:' .. tostring(source))
    return migrateBusinessTreasury(actorCid, bizId, targetMode, rawReason, source)
end)

-- Admin manual resolution marker for 'needs_review' journal entries (audit-only; does not move funds)
lib.callback.register('srp_commerce:resolveReviewTx', function(source, rawIdempKey, rawResolutionNote)
    if not exports.srp_security:AssertAdmin(source, 'admin') then
        return { ok = false, message = 'Admin permission required.' }
    end
    local okK, idempKey = exports.srp_security:AssertString(rawIdempKey, 4, 96)
    local okN, note = exports.srp_security:AssertString(rawResolutionNote, 4, 180)
    if not okK or not okN then
        return { ok = false, message = 'Provide valid idempotency key and resolution note (4–180 chars).' }
    end
    local player = exports.qbx_core:GetPlayer(source)
    local actorCid = player and player.PlayerData and player.PlayerData.citizenid or ('ADMIN:' .. tostring(source))
    local cleanNote = ('resolved_by_%s: %s'):format(actorCid, exports.srp_security:SanitizeText(note, 140)):sub(1, 200)
    if not claimStep(idempKey, 'needs_review', 'resolved_manual', nil, cleanNote) then
        return { ok = false, message = 'Transaction not found in needs_review state.' }
    end
    logAudit('high', 'wal_resolved_manual', source, { idempKey = idempKey, actorCid = actorCid, note = cleanNote })
    return { ok = true, message = ('Marked %s as resolved_manual.'):format(idempKey) }
end)

-- Profit & Loss accounting mirror summary for owners/managers (non-spendable audit entries)
lib.callback.register('srp_commerce:getProfitLoss', function(source, rawBizId)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    local okB, bizId = exports.srp_security:AssertString(rawBizId, 2, 32)
    local bdef = okB and SRPCommerceConfig.businesses[bizId] or nil
    if not bdef then return { ok = false, message = 'Unknown business.' } end
    local player = exports.qbx_core:GetPlayer(source)
    if getMemberRoleRank(bizId, player, source) < 2 then
        return { ok = false, message = 'Owner or manager permission required.' }
    end
    local rows = MySQL.query.await(
        'SELECT `entry_type`, `amount`, `treasury_mode`, `note`, `created_at` FROM `srp_commerce_ledger` WHERE `business_id` = ? ORDER BY `id` DESC LIMIT 25',
        { bizId }
    ) or {}
    local revenue, expenses, wages = 0, 0, 0
    for i = 1, #rows do
        local amt = tonumber(rows[i].amount) or 0
        if rows[i].entry_type == 'income' then
            revenue = revenue + amt
        elseif rows[i].entry_type == 'wage' then
            wages = wages + math.abs(amt)
        elseif rows[i].entry_type ~= 'migration' and rows[i].entry_type ~= 'capital' and rows[i].entry_type ~= 'dividend' then
            expenses = expenses + math.abs(amt)
        end
    end
    local authBal, mode, available = getAuthoritativeBalance(bizId, bdef.job, nil, nil)
    return {
        ok = true,
        authoritativeBalance = authBal,
        treasuryMode = mode,
        treasuryAvailable = available,
        revenue = revenue,
        expenses = expenses,
        wages = wages,
        net = revenue - expenses - wages,
        entries = rows,
    }
end)

-- ============================================================================
-- Unified Economy Extensions:
--   1. Direct crafted stocking from player pockets onto storefront shelves
--   2. Bounded walk-in customer counter shifts (solo/low-pop business gameplay)
--   3. 4-Tier business growth upgrades (consumes srp_upgrade_kit + treasury + rep)
--   4. Owner capital deposit, taxed profit dividend withdrawal & deed transfer
-- ============================================================================

-- Stage 4c: Stock finished crafted goods directly from player inventory onto business shelves
lib.callback.register('srp_commerce:stockFromInventory', function(source, rawBizId, rawItem, rawQty)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:action') then return { ok = false, message = 'Slow down a moment.' } end
    local okB, bizId = exports.srp_security:AssertString(rawBizId, 2, 32)
    local bdef = okB and SRPCommerceConfig.businesses[bizId] or nil
    local okI, itemName = exports.srp_security:AssertString(rawItem, 2, 48)
    local recipe = okI and SRPCommerceConfig.recipes[itemName] or nil
    if not bdef or not recipe or recipe.business ~= bizId then
        return { ok = false, message = 'This item cannot be stocked at this storefront.' }
    end
    local okQ, qty = exports.srp_security:AssertPositiveInt(tonumber(rawQty) or 1, SRPCommerceConfig.maxDirectStockQty or 20)
    if not okQ then return { ok = false, message = 'Quantity must be 1–20.' } end
    if not exports.srp_security:AssertNearCoords(source, bdef.coords, SRPCommerceConfig.interactRadius) then
        return { ok = false, message = ('Stand inside %s to stock shelves.'):format(bdef.label) }
    end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid or getMemberRoleRank(bizId, player, source) < 1 then
        return { ok = false, message = 'You must be an employee or owner of this business to stock shelves.' }
    end

    return withTxLock('dstock:' .. bizId .. ':' .. itemName, bizId, 'Shelf stocking busy, retry shortly.', function()
        local have = exports.ox_inventory:Search(source, 'count', itemName) or 0
        if have < qty then
            return { ok = false, message = ('You only have %dx %s in your pockets.'):format(have, recipe.label) }
        end
        local rem = callInventoryRemove(source, itemName, qty)
        if rem ~= 'ok' then
            return { ok = false, message = 'Could not remove item from your inventory.' }
        end
        local stocked = runSqlTx({
            qUpsertStock(bizId, itemName, qty, recipe.defaultPrice),
            { query = 'UPDATE `srp_commerce_businesses` SET `reputation` = `reputation` + ? WHERE `business_id` = ?', values = { qty, bizId } },
        })
        if not stocked then
            pcall(function() exports.ox_inventory:AddItem(source, itemName, qty) end)
            return { ok = false, message = 'Could not update storefront shelves — items returned to pockets.' }
        end
        if GetResourceState('srp_skills') == 'started' then
            pcall(function() exports.srp_skills:AddXP(source, 'crafting', math.min(40, qty * 4)) end)
        end
        return {
            ok = true,
            quantity = qty,
            message = ('Stocked %dx %s onto %s shelves (+%d rep).'):format(qty, recipe.label, bdef.label, qty),
        }
    end)
end)

-- Stage 5b: Serve walk-in NPC customers from REAL storefront stock (bounded by tier daily cap & cooldown)
lib.callback.register('srp_commerce:runCounterShift', function(source, rawBizId, rawItem, rawQty, clientIdempKey)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:action') then return { ok = false, message = 'Slow down a moment.' } end
    local okB, bizId = exports.srp_security:AssertString(rawBizId, 2, 32)
    local bdef = okB and SRPCommerceConfig.businesses[bizId] or nil
    local okI, itemName = exports.srp_security:AssertString(rawItem, 2, 48)
    local recipe = okI and SRPCommerceConfig.recipes[itemName] or nil
    if not bdef or not recipe or recipe.business ~= bizId then
        return { ok = false, message = 'Item is not sold at this storefront.' }
    end
    local maxServe = SRPCommerceConfig.shiftMaxQtyPerServe or 3
    local okQ, qty = exports.srp_security:AssertPositiveInt(tonumber(rawQty) or 1, maxServe)
    if not okQ then return { ok = false, message = ('Serve 1–%d units per counter shift.'):format(maxServe) } end
    if not exports.srp_security:AssertNearCoords(source, bdef.coords, SRPCommerceConfig.interactRadius) then
        return { ok = false, message = ('Stand behind the counter at %s to serve walk-in customers.'):format(bdef.label) }
    end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid or getMemberRoleRank(bizId, player, source) < 1 then
        return { ok = false, message = 'Only business owners or employees can run counter shifts.' }
    end

    local now = os.time()
    local cd = SRPCommerceConfig.shiftCooldownSec or 60
    if lastShiftUnix[source] and (now - lastShiftUnix[source]) < cd then
        return { ok = false, message = ('Next walk-in rush arrives in %ds.'):format(cd - (now - lastShiftUnix[source])) }
    end

    return withTxLock('shift:' .. bizId, bizId, 'Counter shift busy, retry shortly.', function()
        local availTreasury, treasuryMode, jobName, _, errMsg = requireAvailableTreasury(bizId)
        if not availTreasury then
            return { ok = false, treasuryUnavailable = true, treasuryMode = treasuryMode, message = errMsg }
        end

        local bizRow = MySQL.single.await('SELECT `tier`, `shift_sales_today`, `shift_day_key` FROM `srp_commerce_businesses` WHERE `business_id` = ?', { bizId })
        if not bizRow then return { ok = false, message = 'Business record missing.' } end
        local tierDef = getBusinessTierDef(bizRow.tier)
        local todayKey = todayUtcKey()
        local soldToday = (bizRow.shift_day_key == todayKey) and (tonumber(bizRow.shift_sales_today) or 0) or 0
        local dailyCap = tierDef.dailyShiftCap or 6
        if (soldToday + qty) > dailyCap then
            local rem = math.max(0, dailyCap - soldToday)
            return { ok = false, dailyCapReached = true, remaining = rem, message = ('Daily walk-in customer cap reached (%d/%d for Tier %d). Upgrade tier or sell directly to players!'):format(soldToday, dailyCap, tierDef.tier) }
        end

        local stockRow = MySQL.single.await('SELECT `quantity`, `unit_price` FROM `srp_commerce_stock` WHERE `owner_id` = ? AND `item_name` = ?', { bizId, itemName })
        local avail = stockRow and tonumber(stockRow.quantity) or 0
        if avail < qty then
            return { ok = false, message = ('Not enough %s stocked on shelves (%d available). Prepare or stock crafted items first!'):format(recipe.label, avail) }
        end
        local unitPrice = stockRow and tonumber(stockRow.unit_price) or recipe.defaultPrice
        if unitPrice < recipe.minPrice or unitPrice > recipe.maxPrice then
            unitPrice = recipe.defaultPrice
        end
        local totalRev = unitPrice * qty

        local idempKey = makeIdempotencyKey('shift', source, clientIdempKey)
        local payload = { bizId = bizId, job = jobName or bdef.job, stockOwner = bizId, item = itemName, qty = qty, amount = totalRev, treasuryMode = treasuryMode }
        if not beginJournal(idempKey, 'counter_shift', cid, totalRev, payload) then
            return { ok = false, duplicate = true, message = 'Duplicate counter shift rejected.' }
        end

        if treasuryMode == 'internal' then
            local committed = runSqlTx({
                qReserveStockStrict(bizId, itemName, qty),
                qCreditInternal(bizId, totalRev),
                { query = 'UPDATE `srp_commerce_businesses` SET `reputation` = `reputation` + ?, `shift_sales_today` = ?, `shift_day_key` = ? WHERE `business_id` = ?', values = { qty * 2, soldToday + qty, todayKey, bizId } },
                qInsertLedger(bizId, 'income', totalRev, cid, ('Walk-in shift: %dx %s @ $%d'):format(qty, recipe.label, unitPrice), 'internal'),
                qJournalStatus(idempKey, 'committed', 'ok_internal_shift'),
            })
            if not committed then
                updateJournalStep(idempKey, 'compensated', nil, 'shift_stock_race')
                return { ok = false, message = 'Stock changed before shift completed; retry.' }
            end
        else
            local reserved = runSqlTx({
                qReserveStockStrict(bizId, itemName, qty),
                { query = 'UPDATE `srp_commerce_tx_journal` SET `status` = ?, `note` = ? WHERE `idempotency_key` = ? AND `status` = ?', values = { 'stock_reserved', 'shift_stock_reserved', idempKey, 'pending' } },
            })
            if not reserved then
                updateJournalStep(idempKey, 'compensated', nil, 'shift_stock_race')
                return { ok = false, message = 'Insufficient shelf stock for walk-in shift.' }
            end
            if not claimStep(idempKey, 'stock_reserved', 'crediting_treasury', payload, 'attempting_society_shift_credit') then
                return { ok = false, needsReview = true, message = 'Counter shift state conflict.' }
            end
            local cr = callSocietyCredit(jobName, totalRev, 'Walk-In Counter Shift', ('%dx %s'):format(qty, recipe.label), 'Walk-In Customer')
            if cr == 'declined' then
                runSqlTx({
                    qRestoreStock(bizId, itemName, qty),
                    qJournalStatus(idempKey, 'compensated', 'society_shift_credit_declined_stock_restored'),
                })
                return { ok = false, compensated = true, message = 'Society treasury declined walk-in deposit; shelf stock restored.' }
            elseif cr == 'error' then
                escalateToReview(idempKey, 'ambiguous_crediting_treasury_exception', source, payload)
                return { ok = false, needsReview = true, message = 'Society deposit uncertain; flagged for reconciliation.' }
            end
            runSqlTx({
                { query = 'UPDATE `srp_commerce_businesses` SET `reputation` = `reputation` + ?, `shift_sales_today` = ?, `shift_day_key` = ? WHERE `business_id` = ?', values = { qty * 2, soldToday + qty, todayKey, bizId } },
                qInsertLedger(bizId, 'income', totalRev, cid, ('Walk-in shift: %dx %s @ $%d'):format(qty, recipe.label, unitPrice), 'society'),
                qJournalStatus(idempKey, 'committed', 'ok_society_shift'),
            })
        end

        lastShiftUnix[source] = now
        logTelemetry('faucet', 'commerce_counter_shift_' .. bizId, totalRev, cid, false)
        if GetResourceState('srp_civic_rep') == 'started' then
            pcall(function() exports.srp_civic_rep:RecordPositiveAction(source, 'business_shift', math.min(10, qty * 3)) end)
        end
        return {
            ok = true,
            revenue = totalRev,
            shiftSalesToday = soldToday + qty,
            dailyShiftCap = dailyCap,
            treasuryMode = treasuryMode,
            message = ('Served walk-in customers %dx %s for $%d (%s treasury | %d/%d daily cap).'):format(qty, recipe.label, totalRev, treasuryMode, soldToday + qty, dailyCap),
        }
    end)
end)

-- Stage 6: Upgrade business Tier 1 -> 2 -> 3 -> 4 (consumes srp_upgrade_kit + persisted treasury + rep gate)
lib.callback.register('srp_commerce:upgradeBusiness', function(source, rawBizId, clientIdempKey)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:action') then return { ok = false, message = 'Slow down a moment.' } end
    local okB, bizId = exports.srp_security:AssertString(rawBizId, 2, 32)
    local bdef = okB and SRPCommerceConfig.businesses[bizId] or nil
    if not bdef then return { ok = false, message = 'Unknown business.' } end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid or getMemberRoleRank(bizId, player, source) < 3 then
        return { ok = false, message = 'Only the business owner can authorize a Tier Expansion upgrade.' }
    end

    return withTxLock('upgrade:' .. bizId, bizId, 'Business upgrade in progress.', function()
        local availTreasury, treasuryMode, jobName, internalBal, errMsg = requireAvailableTreasury(bizId)
        if not availTreasury then
            return { ok = false, treasuryUnavailable = true, treasuryMode = treasuryMode, message = errMsg }
        end
        local bizRow = MySQL.single.await('SELECT `tier`, `reputation`, `owner_cid` FROM `srp_commerce_businesses` WHERE `business_id` = ?', { bizId })
        if not bizRow or not bizRow.owner_cid then
            return { ok = false, message = 'Business must be claimed before upgrading.' }
        end
        local curTier = math.max(1, tonumber(bizRow.tier) or 1)
        local nextCfg = SRPCommerceConfig.businessTiers[curTier + 1]
        if not nextCfg then
            return { ok = false, message = ('%s is already at maximum Tier %d!'):format(bdef.label, curTier) }
        end
        local rep = tonumber(bizRow.reputation) or 0
        if rep < nextCfg.minRep then
            return { ok = false, message = ('Requires %d business reputation for Tier %d %s (currently %d).'):format(nextCfg.minRep, nextCfg.tier, nextCfg.label, rep) }
        end
        local kitItem = SRPCommerceConfig.upgradeKitItem or 'srp_upgrade_kit'
        local haveKits = exports.ox_inventory:Search(source, 'count', kitItem) or 0
        if haveKits < nextCfg.kits then
            return { ok = false, message = ('Requires %dx Business Expansion Crate (have %d). Craft at Alta Fabrication Yard or buy from Cypress Foundry!'):format(nextCfg.kits, haveKits) }
        end
        if treasuryMode == 'internal' and (internalBal or 0) < nextCfg.cost then
            return { ok = false, message = ('Need $%d in business treasury for Tier %d upgrade (have $%d).'):format(nextCfg.cost, nextCfg.tier, internalBal or 0) }
        end

        local idempKey = makeIdempotencyKey('upg', source, clientIdempKey)
        local payload = { bizId = bizId, job = jobName or bdef.job, fromTier = curTier, toTier = nextCfg.tier, kits = nextCfg.kits, amount = nextCfg.cost, treasuryMode = treasuryMode }
        if not beginJournal(idempKey, 'upgrade_business', cid, nextCfg.cost, payload) then
            return { ok = false, duplicate = true, message = 'Duplicate upgrade request rejected.' }
        end

        local rem = callInventoryRemove(source, kitItem, nextCfg.kits)
        if rem ~= 'ok' then
            updateJournalStep(idempKey, 'compensated', nil, 'kit_remove_failed')
            return { ok = false, message = 'Could not consume Business Expansion Crate(s).' }
        end

        if treasuryMode == 'internal' then
            local okTx = runSqlTx({
                qDebitInternalStrict(bizId, nextCfg.cost),
                { query = 'UPDATE `srp_commerce_businesses` SET `tier` = ? WHERE `business_id` = ? AND `tier` = ?', values = { nextCfg.tier, bizId, curTier } },
                qInsertLedger(bizId, 'upgrade', -nextCfg.cost, cid, ('Upgraded to Tier %d (%s)'):format(nextCfg.tier, nextCfg.label), 'internal'),
                qJournalStatus(idempKey, 'committed', 'ok_internal_upgrade'),
            })
            if not okTx then
                pcall(function() exports.ox_inventory:AddItem(source, kitItem, nextCfg.kits) end)
                updateJournalStep(idempKey, 'compensated', nil, 'insufficient_internal_treasury_kits_restored')
                return { ok = false, compensated = true, message = 'Insufficient business balance; expansion crates returned to inventory.' }
            end
        else
            if not claimStep(idempKey, 'pending', 'debiting_treasury', payload, 'debiting_society_upgrade') then
                pcall(function() exports.ox_inventory:AddItem(source, kitItem, nextCfg.kits) end)
                return { ok = false, needsReview = true, message = 'Upgrade state conflict.' }
            end
            local dr = callSocietyDebit(jobName, nextCfg.cost, 'Business Tier Upgrade', ('Tier %d %s'):format(nextCfg.tier, nextCfg.label), 'City Commerce Registry')
            if dr == 'declined' then
                pcall(function() exports.ox_inventory:AddItem(source, kitItem, nextCfg.kits) end)
                updateJournalStep(idempKey, 'compensated', nil, 'insufficient_society_treasury_kits_restored')
                return { ok = false, compensated = true, message = ('Insufficient society balance (need $%d); expansion crates returned.'):format(nextCfg.cost) }
            elseif dr == 'error' then
                escalateToReview(idempKey, 'ambiguous_debiting_treasury_exception', source, payload)
                return { ok = false, needsReview = true, message = 'Society upgrade debit uncertain; flagged for reconciliation.' }
            end
            runSqlTx({
                { query = 'UPDATE `srp_commerce_businesses` SET `tier` = ? WHERE `business_id` = ? AND `tier` = ?', values = { nextCfg.tier, bizId, curTier } },
                qInsertLedger(bizId, 'upgrade', -nextCfg.cost, cid, ('Upgraded to Tier %d (%s)'):format(nextCfg.tier, nextCfg.label), 'society'),
                qJournalStatus(idempKey, 'committed', 'ok_society_upgrade'),
            })
        end

        logTelemetry('sink', 'commerce_upgrade_t' .. tostring(nextCfg.tier), nextCfg.cost, cid, false)
        if GetResourceState('srp_civic_rep') == 'started' then
            pcall(function() exports.srp_civic_rep:RecordPositiveAction(source, 'business_upgrade', 15) end)
        end
        return {
            ok = true,
            tier = nextCfg.tier,
            tierLabel = nextCfg.label,
            treasuryMode = treasuryMode,
            message = ('Upgraded %s to Tier %d — %s! Unlocked new recipes, %d staff slots & %d daily walk-in cap.'):format(bdef.label, nextCfg.tier, nextCfg.label, nextCfg.maxStaff, nextCfg.dailyShiftCap),
        }
    end)
end)

-- Stage 6b: Owner deposits personal bank capital into persisted authoritative business treasury (overdraft-guarded)
lib.callback.register('srp_commerce:depositCapital', function(source, rawBizId, rawAmount, clientIdempKey)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:action') then return { ok = false, message = 'Slow down a moment.' } end
    local okB, bizId = exports.srp_security:AssertString(rawBizId, 2, 32)
    local bdef = okB and SRPCommerceConfig.businesses[bizId] or nil
    if not bdef then return { ok = false, message = 'Unknown business.' } end
    local okA, amount = exports.srp_security:AssertPositiveInt(math.floor(tonumber(rawAmount) or 0), SRPCommerceConfig.maxCapitalDeposit or 250000)
    if not okA or amount < 100 then return { ok = false, message = 'Minimum capital deposit is $100.' } end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid or getMemberRoleRank(bizId, player, source) < 3 then
        return { ok = false, message = 'Only the business owner can deposit operating capital.' }
    end

    return withTxLock('cap:' .. bizId, bizId, 'Treasury operation busy, retry shortly.', function()
        local availTreasury, treasuryMode, jobName, _, errMsg = requireAvailableTreasury(bizId)
        if not availTreasury then
            return { ok = false, treasuryUnavailable = true, treasuryMode = treasuryMode, message = errMsg }
        end
        local idempKey = makeIdempotencyKey('cap', source, clientIdempKey)
        local payload = { bizId = bizId, job = jobName or bdef.job, amount = amount, treasuryMode = treasuryMode }
        if not beginJournal(idempKey, 'capital_deposit', cid, amount, payload) then
            return { ok = false, duplicate = true, message = 'Duplicate capital deposit rejected.' }
        end
        if not claimStep(idempKey, 'pending', 'debiting_customer', payload, 'debiting_owner_capital') then
            return { ok = false, needsReview = true, message = 'Capital deposit state conflict.' }
        end
        local deb = callPlayerRemoveMoney(player, 'bank', amount, 'srp-commerce-capital-' .. bizId)
        if deb == 'declined' then
            updateJournalStep(idempKey, 'compensated', nil, 'insufficient_owner_bank')
            return { ok = false, message = ('Need $%d bank to deposit into %s.'):format(amount, bdef.label) }
        elseif deb == 'error' then
            escalateToReview(idempKey, 'ambiguous_debiting_customer_exception', source, payload)
            return { ok = false, needsReview = true, message = 'Bank transfer status uncertain; flagged for reconciliation.' }
        end
        claimStep(idempKey, 'debiting_customer', 'customer_debited', payload, 'owner_debited')

        if treasuryMode == 'internal' then
            local okTx = runSqlTx({
                qCreditInternal(bizId, amount),
                qInsertLedger(bizId, 'capital', amount, cid, 'Owner capital injection', 'internal'),
                qJournalStatus(idempKey, 'committed', 'ok_internal_capital'),
            })
            if not okTx then
                return { ok = false, needsReview = true, message = 'Treasury credit delayed; queued for recovery.' }
            end
        else
            if not claimStep(idempKey, 'customer_debited', 'crediting_treasury', payload, 'crediting_society_capital') then
                return { ok = false, needsReview = true, message = 'Capital state conflict.' }
            end
            local cr = callSocietyCredit(jobName, amount, 'Owner Capital Deposit', 'Operating capital', getCharName(player, source))
            if cr == 'declined' then
                local out = settlePlayerPayoutGuarded({
                    idempKey = idempKey, srcHint = source, citizenid = cid, account = 'bank', amount = amount,
                    reason = 'srp-commerce-capital-refund', fromStatus = 'crediting_treasury',
                    intentStatus = 'refunding_customer', paidStatus = 'compensated', queuedStatus = 'refund_queued',
                    notePrefix = 'capital_soc_declined', payload = payload,
                })
                return { ok = false, refundOutcome = out, message = 'Society account declined deposit; bank funds refunded/queued.' }
            elseif cr == 'error' then
                escalateToReview(idempKey, 'ambiguous_crediting_treasury_exception', source, payload)
                return { ok = false, needsReview = true, message = 'Society credit uncertain; flagged for review.' }
            end
            runSqlTx({
                qInsertLedger(bizId, 'capital', amount, cid, 'Owner capital injection', 'society'),
                qJournalStatus(idempKey, 'committed', 'ok_society_capital'),
            })
        end
        return { ok = true, amount = amount, treasuryMode = treasuryMode, message = ('Deposited $%d operating capital into %s (%s treasury).'):format(amount, bdef.label, treasuryMode) }
    end)
end)

-- Stage 6c: Owner withdraws profits to personal bank (applies city corporate tax sink from srp_config)
lib.callback.register('srp_commerce:withdrawDividend', function(source, rawBizId, rawAmount, clientIdempKey)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:action') then return { ok = false, message = 'Slow down a moment.' } end
    local okB, bizId = exports.srp_security:AssertString(rawBizId, 2, 32)
    local bdef = okB and SRPCommerceConfig.businesses[bizId] or nil
    if not bdef then return { ok = false, message = 'Unknown business.' } end
    local okA, amount = exports.srp_security:AssertPositiveInt(math.floor(tonumber(rawAmount) or 0), SRPCommerceConfig.maxDividendWithdraw or 100000)
    if not okA or amount < 100 then return { ok = false, message = 'Minimum dividend withdrawal is $100.' } end
    local player = exports.qbx_core:GetPlayer(source)
    local cid = player and player.PlayerData and player.PlayerData.citizenid
    if not cid or getMemberRoleRank(bizId, player, source) < 3 then
        return { ok = false, message = 'Only the business owner can withdraw profit dividends.' }
    end

    return withTxLock('div:' .. bizId, bizId, 'Dividend payout busy, retry shortly.', function()
        local availTreasury, treasuryMode, jobName, internalBal, errMsg = requireAvailableTreasury(bizId)
        if not availTreasury then
            return { ok = false, treasuryUnavailable = true, treasuryMode = treasuryMode, message = errMsg }
        end
        if treasuryMode == 'internal' and (internalBal or 0) < amount then
            return { ok = false, message = ('Insufficient business balance (have $%d).'):format(internalBal or 0) }
        end

        local taxRate = getTaxRateDecimal()
        local taxAmt = math.floor((amount * taxRate) + 0.5)
        local netPayout = math.max(1, amount - taxAmt)
        local idempKey = makeIdempotencyKey('div', source, clientIdempKey)
        local payload = { bizId = bizId, job = jobName or bdef.job, amount = amount, tax = taxAmt, netPayout = netPayout, treasuryMode = treasuryMode }
        if not beginJournal(idempKey, 'withdraw_dividend', cid, amount, payload) then
            return { ok = false, duplicate = true, message = 'Duplicate dividend withdrawal rejected.' }
        end

        if treasuryMode == 'internal' then
            local debOk = runSqlTx({
                qDebitInternalStrict(bizId, amount),
                { query = 'UPDATE `srp_commerce_tx_journal` SET `status` = ?, `note` = ? WHERE `idempotency_key` = ? AND `status` = ?', values = { 'treasury_debited', 'internal_dividend_debited', idempKey, 'pending' } },
            })
            if not debOk then
                updateJournalStep(idempKey, 'compensated', nil, 'insufficient_treasury')
                return { ok = false, message = 'Insufficient business balance.' }
            end
        else
            if not claimStep(idempKey, 'pending', 'debiting_treasury', payload, 'debiting_society_dividend') then
                return { ok = false, needsReview = true, message = 'Dividend state conflict.' }
            end
            local dr = callSocietyDebit(jobName, amount, 'Owner Dividend', 'Profit withdrawal', getCharName(player, source))
            if dr == 'declined' then
                updateJournalStep(idempKey, 'compensated', nil, 'insufficient_society_treasury')
                return { ok = false, message = 'Insufficient society business balance.' }
            elseif dr == 'error' then
                escalateToReview(idempKey, 'ambiguous_debiting_treasury_exception', source, payload)
                return { ok = false, needsReview = true, message = 'Society withdrawal uncertain; flagged for reconciliation.' }
            end
            claimStep(idempKey, 'debiting_treasury', 'treasury_debited', payload, 'society_dividend_debited')
        end

        if not claimStep(idempKey, 'treasury_debited', 'crediting_employee', payload, 'crediting_owner_dividend') then
            return { ok = false, needsReview = true, message = 'Dividend state conflict.' }
        end
        local cr = callPlayerAddMoney(player, 'bank', netPayout, 'srp-commerce-dividend-' .. bizId)
        if cr == 'declined' then
            if treasuryMode == 'internal' then
                runSqlTx({ qCreditInternal(bizId, amount), qJournalStatus(idempKey, 'compensated', 'dividend_declined_internal_restored') })
                return { ok = false, compensated = true, message = 'Bank deposit declined; business treasury restored.' }
            end
            claimStep(idempKey, 'crediting_employee', 'refunding_treasury', payload, 'dividend_declined_reversing_society')
            local rr = callSocietyCredit(jobName, amount, 'Dividend Reversal', 'Failed payout ' .. idempKey, 'System')
            if rr == 'ok' then
                updateJournalStep(idempKey, 'compensated', nil, 'dividend_declined_society_restored')
                return { ok = false, compensated = true, message = 'Bank deposit declined; society treasury restored.' }
            end
            escalateToReview(idempKey, 'dividend_society_restore_' .. rr, source, payload)
            return { ok = false, needsReview = true, message = 'Dividend reversal flagged for review.' }
        elseif cr == 'error' then
            escalateToReview(idempKey, 'ambiguous_crediting_employee_exception', source, payload)
            return { ok = false, needsReview = true, message = 'Dividend payout uncertain; flagged for reconciliation.' }
        end

        runSqlTx({
            qInsertLedger(bizId, 'dividend', -amount, cid, ('Owner dividend ($%d net, $%d city tax)'):format(netPayout, taxAmt), treasuryMode),
            qJournalStatus(idempKey, 'committed', 'ok_dividend'),
        })
        if taxAmt > 0 then
            logTelemetry('sink', 'commerce_dividend_tax', taxAmt, cid, false)
        end
        return {
            ok = true,
            gross = amount,
            tax = taxAmt,
            net = netPayout,
            treasuryMode = treasuryMode,
            message = ('Withdrew $%d dividend ($%d net to bank after $%d city tax).'):format(amount, netPayout, taxAmt),
        }
    end)
end)

-- Stage 6d: Transfer business ownership deed to another online player (optional taxed bank buyout)
lib.callback.register('srp_commerce:transferBusiness', function(source, rawBizId, rawTargetCid, rawBuyoutPrice, clientIdempKey)
    if not isEnabled() then return { ok = false, message = 'Commerce supply chain is currently disabled.' } end
    if not exports.srp_security:CheckRateLimit(source, 'commerce:action') then return { ok = false, message = 'Slow down a moment.' } end
    local okB, bizId = exports.srp_security:AssertString(rawBizId, 2, 32)
    local bdef = okB and SRPCommerceConfig.businesses[bizId] or nil
    if not bdef then return { ok = false, message = 'Unknown business.' } end
    local okC, targetCid = exports.srp_security:AssertString(rawTargetCid, 3, 50)
    if not okC then return { ok = false, message = 'Invalid buyer Citizen ID.' } end
    local buyout = math.floor(tonumber(rawBuyoutPrice) or 0)
    if buyout < 0 or buyout > (SRPCommerceConfig.maxTransferBuyout or 500000) then
        return { ok = false, message = 'Buyout price must be between $0 and $500,000.' }
    end

    local seller = exports.qbx_core:GetPlayer(source)
    local sellerCid = seller and seller.PlayerData and seller.PlayerData.citizenid
    if not sellerCid or getMemberRoleRank(bizId, seller, source) < 3 then
        return { ok = false, message = 'Only the business owner can transfer the deed.' }
    end
    if targetCid == sellerCid then
        return { ok = false, message = 'You already own this business.' }
    end
    local buyer = findOnlinePlayer(nil, targetCid)
    if not buyer then
        return { ok = false, message = 'New owner must be online to sign the business deed transfer.' }
    end
    local buyerName = getCharName(buyer, buyer.PlayerData and buyer.PlayerData.source or 0)

    return withTxLock('xfer:' .. bizId, bizId, 'Deed transfer in progress.', function()
        local row = MySQL.single.await('SELECT `owner_cid` FROM `srp_commerce_businesses` WHERE `business_id` = ?', { bizId })
        if not row or (row.owner_cid ~= sellerCid and not exports.srp_security:AssertAdmin(source, 'admin')) then
            return { ok = false, message = 'Ownership mismatch; transfer aborted.' }
        end

        local taxRate = getTaxRateDecimal()
        local stampTax = buyout > 0 and math.floor((buyout * taxRate) + 0.5) or 0
        local sellerNet = math.max(0, buyout - stampTax)
        local idempKey = makeIdempotencyKey('xfer', source, clientIdempKey)
        local payload = { bizId = bizId, fromCid = sellerCid, toCid = targetCid, buyout = buyout, tax = stampTax, sellerNet = sellerNet }
        if not beginJournal(idempKey, 'transfer_business', targetCid, buyout, payload) then
            return { ok = false, duplicate = true, message = 'Duplicate deed transfer rejected.' }
        end

        if buyout > 0 then
            if not claimStep(idempKey, 'pending', 'debiting_customer', payload, 'debiting_buyer_buyout') then
                return { ok = false, needsReview = true, message = 'Transfer state conflict.' }
            end
            local deb = callPlayerRemoveMoney(buyer, 'bank', buyout, 'srp-commerce-buyout-' .. bizId)
            if deb == 'declined' then
                updateJournalStep(idempKey, 'compensated', nil, 'buyer_insufficient_bank')
                return { ok = false, message = ('Buyer needs $%d bank to complete this deed buyout.'):format(buyout) }
            elseif deb == 'error' then
                escalateToReview(idempKey, 'ambiguous_debiting_customer_exception', source, payload)
                return { ok = false, needsReview = true, message = 'Buyout debit uncertain; flagged for reconciliation.' }
            end
            claimStep(idempKey, 'debiting_customer', 'customer_debited', payload, 'buyer_debited')
        end

        local okTx = runSqlTx({
            { query = 'UPDATE `srp_commerce_businesses` SET `owner_cid` = ?, `owner_name` = ? WHERE `business_id` = ?', values = { targetCid, buyerName, bizId } },
            { query = 'DELETE FROM `srp_commerce_employees` WHERE `business_id` = ? AND `citizenid` = ?', values = { bizId, sellerCid } },
            { query = 'INSERT INTO `srp_commerce_employees` (`business_id`, `citizenid`, `employee_name`, `role`, `wage`) VALUES (?, ?, ?, ?, 0) ON DUPLICATE KEY UPDATE `role` = VALUES(`role`)', values = { bizId, targetCid, buyerName, 'owner' } },
            qInsertLedger(bizId, 'migration', 0, sellerCid, ('Deed transferred %s -> %s ($%d)'):format(sellerCid, targetCid, buyout), 'internal'),
            qJournalStatus(idempKey, buyout > 0 and 'stock_delivered' or 'committed', 'deed_transferred', payload),
        })
        if not okTx then
            if buyout > 0 then
                settlePlayerPayoutGuarded({
                    idempKey = idempKey, srcHint = buyer.PlayerData and buyer.PlayerData.source, citizenid = targetCid, account = 'bank',
                    amount = buyout, reason = 'srp-commerce-buyout-refund', fromStatus = 'customer_debited',
                    intentStatus = 'refunding_customer', paidStatus = 'compensated', queuedStatus = 'refund_queued',
                    notePrefix = 'deed_tx_failed', payload = payload,
                })
            else
                updateJournalStep(idempKey, 'compensated', nil, 'deed_tx_failed')
            end
            return { ok = false, message = 'Failed to record deed transfer (funds safely reversed).' }
        end

        if sellerNet > 0 then
            settlePlayerPayoutGuarded({
                idempKey = idempKey, srcHint = source, citizenid = sellerCid, account = 'bank',
                amount = sellerNet, reason = 'srp-commerce-sale-' .. bizId, fromStatus = 'stock_delivered',
                intentStatus = 'crediting_employee', paidStatus = 'committed', queuedStatus = 'refund_queued',
                notePrefix = 'seller_buyout', payload = payload,
            })
        end
        if stampTax > 0 then
            logTelemetry('sink', 'commerce_deed_tax', stampTax, targetCid, false)
        end
        return {
            ok = true,
            newOwnerCid = targetCid,
            buyout = buyout,
            tax = stampTax,
            sellerNet = sellerNet,
            message = buyout > 0
                and ('Transferred %s deed to %s for $%d ($%d net after $%d transfer tax).'):format(bdef.label, buyerName, buyout, sellerNet, stampTax)
                or ('Transferred %s deed to %s.'):format(bdef.label, buyerName),
        }
    end)
end)

AddEventHandler('QBCore:Server:PlayerLoaded', function(player)
    if not isEnabled() or not commerceReady then return end
    local src = type(player) == 'table' and player.PlayerData and player.PlayerData.source or nil
    local cid = type(player) == 'table' and player.PlayerData and player.PlayerData.citizenid or nil
    if not src or not cid then return end
    local rows = MySQL.query.await('SELECT `amount` FROM `srp_commerce_pending_refunds` WHERE `citizenid` = ? AND `status` = ?', { cid, 'pending' }) or {}
    local sum = 0
    for i = 1, #rows do sum = sum + (tonumber(rows[i].amount) or 0) end
    if sum > 0 then
        TriggerClientEvent('ox_lib:notify', src, {
            title = 'Commerce Refund Ready',
            description = ('You have $%d in queued refunds/payouts — open /commerce to claim.'):format(sum),
            type = 'inform',
            duration = 9000,
        })
    end
end)

AddEventHandler('playerDropped', function()
    lastShiftUnix[source] = nil
end)

AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    inFlightLocks = {}
    lastShiftUnix = {}
    activeTxCount = 0
    activeBizTx = {}
    migratingBiz = {}
    recoveryRunning = false
    commerceReady = false
end)

exports('RecoverPendingTransactions', recoverPendingTransactions)
exports('MigrateBusinessTreasury', migrateBusinessTreasury)
exports('GetTreasuryMode', function(bizId)
    local mode, job = getPersistedTreasury(bizId)
    if not mode then return nil, false end
    local available = mode == 'internal' or hasSocietyAccount(job)
    return mode, available
end)
exports('IsReady', function()
    return commerceReady == true
end)
