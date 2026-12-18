-- SPDX-License-Identifier: GPL-3.0-or-later
-- Configuration for srp_city_pulse (Workstream J). Strictly read-only — zero rewards for browsing.

SRPCityPulseConfig = {
    featureFlag = 'cityPulseEnabled',
    command = 'citypulse',
    aliasCommand = 'pulse',
    rotationSeconds = 1800, -- Rotate featured slot every 30 minutes
    rateLimitPreset = 'citypulse:get',
    -- Exact command allowlist the client is permitted to execute from the board
    allowedCommands = {
        harvest = true,
        build = true,
        fish = true,
        mine = true,
        hunt = true,
        arcade = true,
        sports = true,
        rentals = true,
        skills = true,
        events = true,
        venues = true,
        charts = true,
        crew = true,
        calendar = true,
        commerce = true,
        freight = true,
        explore = true,
        detect = true,
        label = true,
        concert = true,
        tourney = true,
        contracts = true,
        certs = true,
        league = true,
        craft = true,
        workbench = true,
    },
}
