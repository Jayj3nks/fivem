-- SPDX-License-Identifier: GPL-3.0-or-later
fx_version 'cerulean'
game 'gta5'
lua54 'yes'

name 'srp_crafting'
author 'Project SRP'
description 'Unified multi-discipline crafting (Smelting, Mechanical, Outfitter, Culinary, Industrial) & persistent owned-property home workbenches.'
version '1.0.0'

shared_scripts {
    '@ox_lib/init.lua',
    'config.lua',
}

client_scripts {
    'client/main.lua',
}

server_scripts {
    '@oxmysql/lib/MySQL.lua',
    'server/main.lua',
}

-- Never declare server_only resources (srp_security / srp_telemetry) here.
dependencies {
    'ox_lib',
    'qbx_core',
    'ox_inventory',
    'ox_target',
    'srp_config',
    'srp_skills',
}
