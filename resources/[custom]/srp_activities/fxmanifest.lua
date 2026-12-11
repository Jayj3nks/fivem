fx_version 'cerulean'
game 'gta5'

name 'srp_activities'
description 'Modular outdoor activities: Fishing, Mining, Farming, and Hunting with skill XP & co-op crew bonuses.'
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
    'oxmysql',
    'ox_lib',
    'ox_inventory',
    'ox_target',
    'qbx_core',
    'srp_config',
    'srp_skills',
    'srp_groups',
}
