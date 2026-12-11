fx_version 'cerulean'
game 'gta5'

name 'srp_exploration'
description 'Server-authoritative underwater salvage, 3-stage clue treasure trails, shoreline metal detecting, and rare relic codex (Workstream E).'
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
    'ox_inventory',
    'ox_target',
    'qbx_core',
    'srp_config',
    'srp_groups',
}
