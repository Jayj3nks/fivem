fx_version 'cerulean'
game 'gta5'

name 'srp_commerce'
description 'Additive player-owned business supply chain, durable transaction journal, and shortage-linked freight logistics (Workstreams B & D).'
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
