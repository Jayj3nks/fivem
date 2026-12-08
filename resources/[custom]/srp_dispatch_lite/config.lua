-- Shared configuration for srp_dispatch_lite (P0 interim staffed 911/311 flow).
-- Automatically yields when srp_config flag 'knbCadTrialEnabled' is true OR KNB_CAD is started
-- so responders never receive duplicate alerts.

SRPDispatchLiteConfig = {
    emergencyCommand = '911',
    nonEmergencyCommand = '311',
    clearBlipCommand = '911clear',

    minMessageLength = 4,
    maxMessageLength = 240,

    -- Temporary map blip lifetime (seconds) shown only to on-duty responders
    blipDurationSeconds = 120,
    maxActiveBlipsPerClient = 6,

    -- Job names eligible to receive alerts (strictly on-duty only!)
    responderJobs = {
        ['911'] = { 'police', 'bcso', 'sasp', 'ambulance', 'fire' },
        ['311'] = { 'police', 'bcso', 'sasp', 'ambulance', 'fire' },
    },

    -- Resources that supersede this interim P0 module
    supersedingResources = {
        'KNB_CAD',
        'knb_cad',
        'bub-mdt',
        'ps-dispatch',
    },

    blips = {
        ['911'] = { sprite = 161, color = 1, scale = 1.15, labelPrefix = '[911]' },
        ['311'] = { sprite = 280, color = 3, scale = 0.95, labelPrefix = '[311]' },
    },
}
