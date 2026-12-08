fx_version 'cerulean'
game 'gta5'
lua54 'yes'

name 'srp_civic_rep'
description 'Subtle opt-in civic reputation tracking and daily-capped Good Samaritan tax rebates.'
version '1.0.0'
license 'GPL-3.0-or-later'

shared_scripts {
    '@ox_lib/init.lua',
    'config.lua',
}

server_scripts {
    '@oxmysql/lib/MySQL.lua',
    'server/main.lua',
}

client_scripts {
    'client/main.lua',
}

dependencies {
    'oxmysql',
    'ox_lib',
    'qbx_core',
    'srp_config',
    'srp_security',
}
