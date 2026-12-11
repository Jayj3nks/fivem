fx_version 'cerulean'
game 'gta5'

name 'srp_arenas'
description 'Isolated optional OneSync routing-bucket competitive arena scaffold with durable pre-entry restore snapshots (Workstream I — keep OFF until 2-player isolation test passes).'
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
    'qbx_core',
    'srp_config',
}
