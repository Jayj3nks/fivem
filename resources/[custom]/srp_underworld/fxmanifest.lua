fx_version 'cerulean'
game 'gta5'
lua54 'yes'

name 'srp_underworld'
description 'Rotating scarcity-aware black market, illegal crafting bench, tiered vehicle boosting, and gang turf contestation.'
version '1.0.0'
license 'GPL-3.0-or-later'

shared_scripts {
    '@ox_lib/init.lua',
    'config.lua',
}

server_scripts {
    '@oxmysql/lib/MySQL.lua',
    '@qbx_core/modules/lib.lua',
    'server/main.lua',
}

client_scripts {
    'client/main.lua',
}

dependencies {
    'oxmysql',
    'ox_lib',
    'ox_target',
    'ox_inventory',
    'qbx_core',
    'qbx_vehiclekeys',
    'srp_config',
    'srp_security',
    'srp_skills',
}
