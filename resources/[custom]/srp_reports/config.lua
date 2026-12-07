-- Shared configuration for srp_reports (transparent player reporting & staff audit trail).

SRPReportsConfig = {
    autoEnsureSchema = true,
    reportCommand = 'report',
    adminCommand = 'reports',
    adminAcePermission = 'admin', -- Matches permissions.cfg group.admin ('admin allow')
    modAcePermission = 'mod',     -- Also allows group.mod staff to view/claim/close tickets

    minMessageLength = 8,
    maxMessageLength = 350,
    maxResolutionLength = 250,
    maxOpenListRows = 25,

    categories = {
        { value = 'bug', label = 'Bug / Glitch' },
        { value = 'player', label = 'Player Rule Break' },
        { value = 'stuck', label = 'Stuck / Character Help' },
        { value = 'general', label = 'General Question' },
    },
}
