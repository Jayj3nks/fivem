fx_version 'cerulean'
game 'gta5'

name 'srp_groups'
description 'Co-op crew / party system (/crew) enabling the eligible 1.25x co-op payout trial.'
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
    'server/main.lua',
}

dependencies {
    'ox_lib',
    'qbx_core',
    'srp_config',
    'srp_security',
}
