-- Shared config for srp_doj (Court Docket, Legal Filings & Audited Expungements).
SRPDojConfig = {
    command = 'docket',
    maxListRows = 25,

    courthouse = {
        label = 'San Andreas Courthouse (City Hall)',
        coords = vec3(-544.9, -204.4, 38.2),
        blip = { sprite = 419, color = 46, scale = 0.78 },
    },

    -- Roles authorized to file new motions / cases on the docket
    filerJobs = {
        judge = true,
        lawyer = true,
        police = true,
        bcso = true,
        sasp = true,
    },

    -- Roles authorized to schedule, set verdicts, close cases, and log expungements
    judgeJobs = {
        judge = true,
    },

    caseTypes = {
        { value = 'criminal',    label = 'Criminal Trial / Appeal' },
        { value = 'civil',       label = 'Civil Lawsuit / Dispute' },
        { value = 'motion',      label = 'Legal Motion / Bail Hearing' },
        { value = 'expungement', label = 'Record Expungement Petition' },
        { value = 'warrant',     label = 'Warrant / Subpoena Review' },
    },

    statuses = {
        { value = 'filed',     label = 'Filed (Pending Review)' },
        { value = 'scheduled', label = 'Hearing Scheduled' },
        { value = 'resolved',  label = 'Resolved / Verdict Issued' },
        { value = 'dismissed', label = 'Dismissed' },
    },
}
