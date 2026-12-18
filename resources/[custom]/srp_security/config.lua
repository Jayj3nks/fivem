-- Configuration for srp_security (server-only).
-- Override enforcement at runtime with ConVar: set srp_security_enforce "true"|"false"

SRPSecurityConfig = {
    -- Default sliding-window rate limit when caller does not specify explicit options
    defaultRateLimit = {
        maxHits = 8,
        windowMs = 5000,
    },

    -- Named per-action presets (prevents repetitive magic numbers across modules)
    actionPresets = {
        ['onboarding:get_state'] = { maxHits = 6, windowMs = 10000 },
        ['onboarding:complete_step'] = { maxHits = 8, windowMs = 10000 },
        ['onboarding:claim_reward'] = { maxHits = 3, windowMs = 15000 },
        ['onboarding:skip'] = { maxHits = 3, windowMs = 15000 },
        ['dispatch:call_911'] = { maxHits = 2, windowMs = 30000 },
        ['reports:create'] = { maxHits = 2, windowMs = 60000 },
        ['reports:list'] = { maxHits = 10, windowMs = 10000 },
        ['reports:manage'] = { maxHits = 15, windowMs = 10000 },
        ['skills:get'] = { maxHits = 10, windowMs = 10000 },
        ['groups:action'] = { maxHits = 10, windowMs = 10000 },
        ['activities:gather'] = { maxHits = 12, windowMs = 60000 },
        ['activities:sell'] = { maxHits = 6, windowMs = 15000 },
        ['activities:buy_tool'] = { maxHits = 6, windowMs = 15000 },
        ['venues:order'] = { maxHits = 8, windowMs = 15000 },
        ['venues:dj'] = { maxHits = 4, windowMs = 15000 },
        ['venues:record'] = { maxHits = 2, windowMs = 120000 },
        ['venues:tip'] = { maxHits = 6, windowMs = 30000 },
        ['venues:royalties'] = { maxHits = 4, windowMs = 15000 },
        ['venues:invoice'] = { maxHits = 6, windowMs = 20000 },
        ['leisure:arcade_start'] = { maxHits = 8, windowMs = 60000 },
        ['leisure:arcade_score'] = { maxHits = 8, windowMs = 60000 },
        ['leisure:event'] = { maxHits = 8, windowMs = 15000 },
        ['leisure:seasonal'] = { maxHits = 6, windowMs = 15000 },
        ['rentals:rent'] = { maxHits = 4, windowMs = 30000 },
        ['rentals:return'] = { maxHits = 6, windowMs = 15000 },
        ['underworld:buy'] = { maxHits = 6, windowMs = 20000 },
        ['underworld:craft'] = { maxHits = 8, windowMs = 20000 },
        ['underworld:boost'] = { maxHits = 6, windowMs = 20000 },
        ['underworld:turf'] = { maxHits = 6, windowMs = 20000 },
        ['doj:action'] = { maxHits = 8, windowMs = 15000 },
        ['sports:start'] = { maxHits = 8, windowMs = 60000 },
        ['sports:score'] = { maxHits = 8, windowMs = 60000 },
        ['families:action'] = { maxHits = 8, windowMs = 15000 },
        ['civic:action'] = { maxHits = 8, windowMs = 15000 },
        ['economy:payout'] = { maxHits = 4, windowMs = 10000 },
        -- Ultimate City Expansion presets (total stays well under maxActionKeysPerPlayer = 64)
        ['citypulse:get'] = { maxHits = 6, windowMs = 10000 },
        ['leisure:calendar'] = { maxHits = 8, windowMs = 15000 },
        ['activities:challenge'] = { maxHits = 8, windowMs = 15000 },
        ['commerce:action'] = { maxHits = 10, windowMs = 15000 },
        ['commerce:freight'] = { maxHits = 8, windowMs = 15000 },
        ['exploration:action'] = { maxHits = 8, windowMs = 15000 },
        ['venues:music_ext'] = { maxHits = 8, windowMs = 15000 },
        ['sports:tourney'] = { maxHits = 8, windowMs = 15000 },
        ['underworld:contract'] = { maxHits = 6, windowMs = 20000 },
        ['civic:cert'] = { maxHits = 8, windowMs = 15000 },
        ['motorsports:action'] = { maxHits = 8, windowMs = 15000 },
        ['crafting:craft'] = { maxHits = 10, windowMs = 20000 },
        ['crafting:bench'] = { maxHits = 6, windowMs = 20000 },
    },

    -- Hard cap on distinct rate-limit bucket keys tracked per connected source
    -- (defends against memory exhaustion if any script forwards dynamic action keys)
    maxActionKeysPerPlayer = 64,

    -- Maximum serialized byte length stored in srp_security_audit.details
    maxAuditDetailsBytes = 4096,

    -- Violation score threshold per session that emits a high-visibility admin/console alert.
    -- Auto-ban is intentionally OFF in P0 to avoid false positives prior to live calibration.
    alertStrikeThreshold = 5,
    autoKickOnCritical = false,

    -- Default distance check tolerance (meters) to allow modest client-server latency
    defaultMaxDistance = 8.0,

    -- Whether to auto-verify/create srp_security_audit table on startup (non-destructive)
    autoEnsureSchema = true,
}
