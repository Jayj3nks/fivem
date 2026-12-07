fx_version 'cerulean'
game 'gta5'

name 'srp_venues'
description 'Social venues (restaurants, cafes, nightclubs), zone-scoped DJ booths (xsound + /streamer mute), and player-driven music studio & /charts.'
author 'Jeremi / ChatGPT / Google Antigravity'
version '0.1.0'
license 'GPL-3.0-or-later'

lua54 'yes'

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

dependencies {
    'ox_lib',
    'oxmysql',
    'ox_inventory',
    'ox_target',
    'qbx_core',
    'srp_config',
    'srp_security',
    'srp_skills',
}
