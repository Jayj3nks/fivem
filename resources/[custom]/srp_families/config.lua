-- Shared config for srp_families (consent-based household & relationship RP registry).
SRPFamiliesConfig = {
    command = 'family',
    registryFee = 500,
    maxMembers = 12,
    inviteExpireMs = 60000,

    relations = {
        { value = 'Spouse',  label = 'Spouse' },
        { value = 'Partner', label = 'Partner' },
        { value = 'Sibling', label = 'Sibling' },
        { value = 'Parent',  label = 'Parent' },
        { value = 'Child',   label = 'Child' },
        { value = 'Cousin',  label = 'Cousin' },
        { value = 'Member',  label = 'Household Member' },
    },
}
