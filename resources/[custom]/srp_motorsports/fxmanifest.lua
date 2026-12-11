fx_version 'cerulean'
game 'gta5'

name 'srp_motorsports'
description 'Non-competing legal motorsport league, car clubs, mechanic sponsorships, and server-timed checkpoint trials (Workstream A).'
author 'Jeremi / ChatGPT / Google Antigravity'
version '0.1.0'
license 'GPL-3.0-or-later'

lua54 'yes'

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
    'ox_target',
    'qbx_core',
    'srp_config',
}
